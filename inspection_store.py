"""Confirmed observations, local SQLite archive and local gallery service."""
from uuid import uuid4
import math
import json
import re
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit, parse_qs

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'captures.sqlite3'


def overlap(a, b):
    x,y,r,s = a
    u,v,w,h = b
    area = max(0,min(r,w)-max(x,u))*max(0,min(s,h)-max(y,v))
    return area / max(1,(r-x)*(s-y)+(w-u)*(h-v)-area)


def load_targets():
    """One gas plume per station and one textured panel per facade in this world."""
    world = ROOT / 'worlds'
    gas = json.loads((world/'gas_positions.json').read_text(encoding='utf8'))
    panels = json.loads((world/'defect_positions.json').read_text(encoding='utf8'))
    buildings = json.loads((world/'world_obstacles.json').read_text(encoding='utf8'))['obstacles']
    targets = []
    for item in gas:
        x, y, _ = item['position']
        targets.append((f"gas:{item['id']}", x, y, 0, -1 if y > 0 else 1, 2.5))
    for item in panels:
        x, y = item['position']['x'], item['position']['y']
        nx, ny = {'north':(0,1),'south':(0,-1),'east':(1,0),'west':(-1,0)}[item['face']]
        a,b,c,d = buildings[item['building']-1]
        targets.append((item['id'], x, y, nx, ny, (b-a if ny else d-c)/2))
    return targets


TARGETS = load_targets()


def locate(d, pose):
    """Intersect a camera ray with the nearest front-facing mapped surface."""
    if not all(k in pose for k in ('x', 'y', 'yaw', 'width')) or not pose['width']:
        return None
    x, y = pose['x'], pose['y']
    width = pose['width']
    height = pose.get('height', width * .6)
    f = width / (2 * math.tan(pose.get('fov', 1.) / 2))
    left, top, right, bottom = d['bbox']
    # Webots ENU camera: forward = +X, left = +Y, up = +Z.
    lateral = (width-left-right) / (2*f)
    vertical = (height-top-bottom) / (2*f)
    roll, pitch = pose.get('roll', 0.), pose.get('pitch', 0.)
    side = math.cos(roll)*lateral - math.sin(roll)*vertical
    up = math.sin(roll)*lateral + math.cos(roll)*vertical
    forward = math.cos(pitch) + math.sin(pitch)*up
    dz = -math.sin(pitch) + math.cos(pitch)*up
    c, s = math.cos(pose['yaw']), math.sin(pose['yaw'])
    dx, dy = c*forward-s*side, s*forward+c*side
    hits = []
    for name, cx, cy, nx, ny, half in TARGETS:
        dot = dx*nx + dy*ny
        if dot >= -1e-6:
            continue
        depth = ((cx-x)*nx + (cy-y)*ny)/dot
        if not 0 < depth <= 45:
            continue
        u = (x+depth*dx-cx)*ny - (y+depth*dy-cy)*nx
        if abs(u) <= half + .5:
            z = pose.get('z', 2.5) + depth*dz
            w = (right-left)*depth/(f*max(.25, abs(dot)))
            h = (bottom-top)*depth/f
            hits.append((depth, name, u, z, w, h))
    if hits:
        _, surface, u, z, w, h = min(hits)
        return dict(surface=surface, u=u, z=z, width=w, height=h)
    return None


def same_object(a, b):
    da, pa = a
    db, pb = b
    if da['class_name'] != db['class_name']:
        return False
    first, second = da.get('location'), db.get('location')
    if first and second:
        if first['surface'] != second['surface']:
            return False
        # The four gas stations each have a single plume, whose shape varies.
        if first['surface'].startswith('gas:') and da['class_name']=='gas_leakage':
            return True
        # Continuous metric distances avoid splitting a defect at a grid boundary.
        for axis, size in (('u','width'), ('z','height')):
            tolerance = max(.10, min(.55, .35*min(first[size],second[size])))
            if axis == 'z' and ('height' not in pa or 'height' not in pb):
                # Older records without a vertical calibration are less precise.
                tolerance = max(tolerance, min(.7, .35*min(first[size],second[size])))
            if abs(first[axis]-second[axis]) > tolerance:
                return False
        return True
    if all(k in pa and k in pb for k in ('x','y','yaw')):
        if math.hypot(pa['x']-pb['x'],pa['y']-pb['y']) > 3:
            return False
        if abs(math.remainder(pa['yaw']-pb['yaw'], 2*math.pi)) > .40:
            return False
    return overlap(da['bbox'],db['bbox']) >= .3



class ScreenTracker:
    """Short tracks confirm visibility; archived observations survive lost tracks."""
    def __init__(self):
        self.tracks = []
        self.frame = self.last = None
        self.seen = []
        if DB.exists():
            with closing(sqlite3.connect(DB)) as con:
                for pose, defects in con.execute('SELECT pose, defects FROM captures'):
                    meta = json.loads(pose)
                    for d in json.loads(defects):
                        if 'bbox' in d and 'class_name' in d:
                            if not d.get('location'):
                                d['location'] = locate(d, meta)
                            self.seen.append((d, meta))

    def update(self, result, now, submit):
        if not result or now-result['received_at'] > 1:
            self.tracks.clear()
            return
        if self.last is not None and now-self.last > 1:
            self.tracks.clear()
        if result['frame_id'] == self.frame:
            return
        self.frame, self.last = result['frame_id'], now
        previous, self.tracks = self.tracks, []
        pose = result.get('metadata', {})
        for d in sorted(result['detections'], key=lambda d: -d.get('confidence', 0)):
            observation = (dict(d, location=locate(d, pose)), pose)
            # Match each prior track at most once, independently of YOLO ordering.
            candidates = [(overlap(d['bbox'], t['last'][0]['bbox']), i)
                          for i,t in enumerate(previous)
                          if same_object(observation, t['last'])]
            if candidates:
                track = previous.pop(max(candidates)[1])
            else:
                track = dict(start=now, saved=False)
            track['last'] = observation
            self.tracks.append(track)
            if track['saved'] or now-track['start'] < 3:
                continue
            if any(same_object(observation, old) for old in self.seen):
                track['saved'] = True
                continue
            # Separate gallery records even when two defects mature together.
            detection = observation[0]
            detection['object_id'] = uuid4().hex
            if submit(dict(result, detections=[detection]), 'automatic'):
                self.seen.append(observation)
                track['saved'] = True


def initialize():
    with closing(sqlite3.connect(DB)) as con, con:
        con.execute('PRAGMA journal_mode=WAL')
        con.execute('''CREATE TABLE IF NOT EXISTS captures (
            id INTEGER PRIMARY KEY, stamp TEXT, pose TEXT, defects TEXT,
            original BLOB, annotated BLOB)''')


def save(job, raw, annotated):
    with closing(sqlite3.connect(DB)) as con, con:
        con.execute('INSERT INTO captures VALUES(NULL,?,?,?,?,?)',
                    (job['timestamp'].isoformat(),json.dumps(job['metadata']),
                     json.dumps(job['detections']),raw,annotated))


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_DELETE(self):
        # Only the local gallery can issue a deletion. A timestamp protects
        # against a stale browser tab if SQLite reuses the last row id.
        port = self.server.server_port
        host = self.headers.get('Host')
        if (host not in (f'127.0.0.1:{port}', f'localhost:{port}')
                or self.headers.get('Origin') != 'http://' + host):
            return self.send_error(403)
        match = re.fullmatch(r'/api/captures/([0-9]{1,18})', self.path)
        if not match:
            return self.send_error(404)
        stamp = self.headers.get('X-Capture-Stamp')
        if not stamp:
            return self.send_error(400)
        try:
            with closing(sqlite3.connect(DB)) as con, con:
                deleted = con.execute('DELETE FROM captures WHERE id=? AND stamp=?',
                                      (match[1], stamp)).rowcount
        except sqlite3.Error:
            return self.send_error(503)
        if not deleted:
            return self.send_error(409)
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        url = urlsplit(self.path)
        path = url.path
        if path in ('/', '/app.js', '/style.css','/react.production.min.js','/react-dom.production.min.js'):
            file = ROOT/'web'/('index.html' if path=='/' else path[1:])
            mime = {'.html':'text/html','.js':'text/javascript','.css':'text/css'}[file.suffix]
            return self.reply(file.read_bytes(),mime+'; charset=utf-8')
        with closing(sqlite3.connect(DB)) as con:
            if path=='/api/captures':
                offset = parse_qs(url.query).get('offset', ['0'])[0]
                if not re.fullmatch('[0-9]{1,18}', offset):
                    return self.send_error(400)
                rows = con.execute('SELECT id,stamp,pose,defects FROM captures ORDER BY id DESC LIMIT 12 OFFSET ?', (int(offset),))
                items = [dict(id=i,stamp=s,pose=json.loads(p),defects=json.loads(d)) for i,s,p,d in rows]
                total = con.execute('SELECT count(*) FROM captures').fetchone()[0]
                return self.reply(json.dumps(dict(total=total,items=items)).encode(),'application/json')
            image = re.fullmatch(r'/(original|annotated)/([0-9]{1,18})', path)
            if image:
                row = con.execute(f'SELECT {image[1]} FROM captures WHERE id=?', (image[2],)).fetchone()
                if row: return self.reply(row[0],'image/jpeg')
        self.send_error(404)

    def reply(self,data,mime):
        self.send_response(200)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store' if not mime.startswith('image/') else 'private, no-cache')
        self.end_headers()
        self.wfile.write(data)


def serve(port=8765):
    initialize()
    server = ThreadingHTTPServer(('127.0.0.1',port),Handler)
    Thread(target=server.serve_forever,daemon=True).start()
    print('Galerie sur http://127.0.0.1:%d' % server.server_port)
    return server


if __name__=='__main__':
    from threading import Event
    serve()
    Event().wait()
