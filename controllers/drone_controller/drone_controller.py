from controller import Robot  # pyright: ignore[reportMissingImports]
import math
import random
import os
import json
import struct
import time
import csv
from pathlib import Path

STREAM = Path.home() / "DroneInspectionData"
STREAM.mkdir(exist_ok=True)
FRAME = STREAM / "latest.frame"
SLOTS = [FRAME, *(STREAM / f"camera_{i}.frame" for i in (1,2))]
for slot in SLOTS:
    try:
        slot.unlink(missing_ok=True)
    except PermissionError:
        pass
last_frame = -1.0

# Static map generated together with drone_world.wbt.
MAP = json.loads((Path(__file__).resolve().parents[2] / "worlds" / "world_obstacles.json").read_text(encoding="utf-8"))
OBSTACLES = MAP["obstacles"]
MARGIN = 2.0
ALTITUDE = 2.5
LIMIT = float(MAP["limit"])
SPEED = 0.5
rng = random.Random()  # Set a seed for repeatable tests.
robot = Robot()
step = int(robot.getBasicTimeStep())
dt = step / 1000

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

def angle(v):
    return math.atan2(math.sin(v), math.cos(v))

def clear_segment(a, b, margin=MARGIN):
    # Exact segment / expanded rectangle intersection (slab method).
    if any(abs(v) > LIMIT for v in (*a, *b)):
        return False
    for x0, x1, y0, y1 in OBSTACLES:
        lo, hi = 0., 1.
        for start, end, mn, mx in ((a[0], b[0], x0-margin, x1+margin),
                                   (a[1], b[1], y0-margin, y1+margin)):
            d = end-start
            if abs(d) < 1e-9:
                if not mn <= start <= mx:
                    lo, hi = 1., 0.
                    break
            else:
                t1, t2 = sorted(((mn-start)/d, (mx-start)/d))
                lo, hi = max(lo,t1), min(hi,t2)
            if lo > hi:
                break
        if lo <= hi:
            return False
    return True

# Extra clearance for turns, in addition to the in-flight guard.
def free(a,b):
    return clear_segment(a,b,MARGIN+0.55)


def build_graph():
    from collections import deque
    graph={(0,0):[]}
    queue=deque(graph)
    while queue:
        x,y=queue.popleft()
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,1),(1,-1),(-1,-1)):
            node=x+dx,y+dy
            if max(map(abs,node))>LIMIT-1 or not free((x,y),node):
                continue
            graph[x,y].append(node)
            if node not in graph:
                graph[node]=[]
                queue.append(node)
    return graph


def new_cycle():
    zones={}
    for x,y in graph:
        zones.setdefault(((x+44)//15,(y+44)//15),[]).append((x,y))
    # Random sample in every reachable sector; include the four camera stops.
    stops=[(rng.choice(points),None) for points in zones.values()]
    for x,y in ((14,-26),(28,-26),(-13,33),(13,33)):
        near=min(graph,key=lambda pt:math.dist(pt,(x,y)))
        if free(near,(x,y)):
            stops.append(((x,y),math.copysign(math.pi/2,y)))
    return stops


def plan(pos,target):
    from collections import deque
    if free(pos,target):
        return [target]
    start=next((v for v in sorted(graph,key=lambda v:math.dist(pos,v))
                if clear_segment(pos,v)),None)
    if start is None:
        return []
    queue=deque([start])
    parent={start:None}
    while queue:
        node=queue.popleft()
        if math.dist(node,target)<4 and free(node,target):
            path=[target]
            while node is not None:
                path.append(node)
                node=parent[node]
            path.reverse()
            # Skip intermediate points only when the entire shortcut is clear.
            result=[]
            anchor=pos
            while path:
                k=len(path)-1
                while k and not free(anchor,path[k]):
                    k-=1
                anchor=path[k]
                result.append(anchor)
                path=path[k+1:]
            return result
        for v in graph[node]:
            if v not in parent:
                parent[v]=node
                queue.append(v)
    return []


motors = [robot.getDevice(n) for n in ('front left propeller','front right propeller','rear left propeller','rear right propeller')]
for m in motors:
    m.setPosition(float('inf')); m.setVelocity(0)
imu, gps, gyro, camera = [robot.getDevice(n) for n in ('inertial unit','gps','gyro','camera')]
for s in (imu,gps,gyro): s.enable(step)
camera.enable(4*step)
graph=build_graph()
pending=[]
path=[]
dwell=0.
heading=None
retry=0.
print('[START] RANDOM COVERAGE',len(graph),'nodes',flush=True)
prev = None
vx = vy = vz = integ = 0.
ref_z = None
ref_x = ref_y = 0.
goal = None
stable = 0.
state = 'TAKEOFF'
last = -1.
yaw_target = yaw_ref = 0.
yaw_speed = 0.
visited = set()
cycle = 0
errors = frames = 0
report_at = 0.
log_path = STREAM / ("flight_" + time.strftime("%Y%m%d_%H%M%S") + ".csv")
log_file = log_path.open("w", newline="", encoding="utf8", buffering=1)
report = csv.writer(log_file)
report.writerow(["cycle","t","x","y","z","yaw","yaw_rate","state","zone","visited","pending","frames","errors"])

while robot.step(step) != -1:
    t = robot.getTime()
    x,y,z = gps.getValues()
    roll,pitch,yaw = imu.getRollPitchYaw()
    rr,pr,yr = gyro.getValues()
    if not all(math.isfinite(v) for v in (x,y,z,roll,pitch,yaw,rr,pr,yr)): continue
    if prev is not None:
        vx,vy,vz = [0.8*v+0.2*(a-b)/dt for v,a,b in zip((vx,vy,vz),(x,y,z),prev)]
    else:
        ref_z=z; ref_x=x; ref_y=y; yaw_target=yaw_ref=yaw
    prev=(x,y,z)
    ref_z=min(ALTITUDE,ref_z+0.45*dt)
    if state=='TAKEOFF':
        stable = stable+dt if abs(z-ALTITUDE)<0.2 and abs(vz)<0.2 and math.hypot(vx,vy)<0.2 else 0.
        if stable>2: state='EXPLORE'
    if state=='BRAKE' and math.hypot(vx,vy)<0.15 and t>=retry:
        state='EXPLORE'
    if state=='EXPLORE':
        pos=(x,y)
        if not path:
            if not pending:
                pending=new_cycle()
                cycle+=1
                visited.clear()
                print('[CYCLE]',len(pending),'destinations',flush=True)
            options=sorted(pending,key=lambda item:math.dist(pos,item[0]))
            stop=rng.choice(options[:3])
            target,heading=stop
            path=plan(pos,target)
            ref_x,ref_y=pos
            dwell=0.
            print('[TARGET]',target,'remaining',len(pending),flush=True)
        if not path or not clear_segment(pos,path[0]) or not clear_segment(pos,(x+vx*1.5,y+vy*1.5)):
            state='BRAKE'
            retry=t+0.5
            path=[]
            ref_x,ref_y=pos
        else:
            gx,gy=path[0]
            distance=math.hypot(gx-ref_x,gy-ref_y)
            ratio=min(1.,SPEED*dt/max(1e-6,distance))
            ref_x+=(gx-ref_x)*ratio
            ref_y+=(gy-ref_y)*ratio
            remaining=math.dist(pos,path[0])
            final=len(path)==1
            if final and heading is not None and remaining<1.5:
                yaw_target=heading
            elif remaining>0.5:
                yaw_target=math.atan2(gy-y,gx-x)
            if remaining<0.32 and math.hypot(vx,vy)<0.22:
                if not final:
                    path.pop(0)
                else:
                    aligned=heading is None or abs(angle(heading-yaw))<0.14
                    dwell=dwell+dt if aligned else 0.
                    if dwell >= (8. if heading is not None else 0.35):
                        pending.remove(stop)
                        path.clear()
            else:
                dwell=0.
        goal=path[0] if path else None
    ez=ref_z-z
    integ=clamp(integ+ez*dt,-5,5)
    thrust=68.5+clamp(3*ez+0.4*integ-4*vz,-12,12)
    cx=0.08*(ref_x-x)-0.18*vx; cy=0.08*(ref_y-y)-0.18*vy
    forward=math.cos(yaw)*cx+math.sin(yaw)*cy
    lateral=-math.sin(yaw)*cx+math.cos(yaw)*cy
    dp=clamp(forward,-0.12,0.12); dr=clamp(-lateral,-0.12,0.12)
    if z<0.25: dp=dr=0.
    ri=50*clamp(roll-dr,-1,1)+rr
    pi=30*clamp(pitch-dp,-1,1)+pr
    # Smooth the wrapped reference and damp measured rotation at each step.
    desired_rate=clamp(1.8*angle(yaw_target-yaw_ref),-0.65,0.65)
    yaw_speed+=clamp(desired_rate-yaw_speed,-0.8*dt,0.8*dt)
    yaw_ref=angle(yaw_ref+yaw_speed*dt)
    yi=clamp(1.15*angle(yaw_ref-yaw)-1.05*yr,-0.85,0.85)
    speeds=(thrust-ri+pi-yi,thrust+ri+pi+yi,thrust-ri-pi+yi,thrust+ri-pi-yi)
    for m,v,sign in zip(motors,speeds,(1,-1,-1,1)):
        m.setVelocity(sign*clamp(v,0,m.getMaxVelocity()))
    if t-last>=1:
        print(f'[{state}] T={t:.1f} X={x:.2f} Y={y:.2f} Z={z:.2f} V={vx:.2f},{vy:.2f},{vz:.2f} RPY={roll:.3f},{pitch:.3f},{yaw:.3f} goal={goal}',flush=True); last=t

    # Latest-frame mailbox: atomic replacement, no YOLO in flight loop.
    if t - last_frame >= 0.064:
        last_frame = t
        raw = camera.getImage()
        if raw:
            meta = json.dumps(dict(t=t, x=x, y=y, z=z, yaw=yaw, roll=roll, pitch=pitch, fov=camera.getFov(), width=camera.getWidth(), height=camera.getHeight())).encode('utf-8')
            tmp = STREAM / 'latest.tmp'
            try:
                with tmp.open('wb') as f:
                    f.write(struct.pack('<I', len(meta)) + meta + raw)
                # Prefer the legacy name. A reader can hold it open on Windows.
                # Publish the same complete snapshot in another slot if locked.
                for slot in SLOTS:
                    try:
                        os.replace(tmp,slot)
                        frames+=1
                        break
                    except PermissionError:
                        if slot == SLOTS[-1]:
                            raise
            except OSError as exc:
                errors+=1
                print('[CAMERA] Export skipped:', exc, flush=True)



    if cycle and t>=report_at:
        report_at=t+0.25
        col,row=int((x+44)//15),int((y+44)//15)
        zone=1+col+6*row
        if 0<=col<6 and 0<=row<6 and abs(z-ALTITUDE)<0.25:
            if zone not in visited:
                visited.add(zone)
                print(f'[GPS] {len(visited)}/36 zone={zone} t={t:.2f}',flush=True)
        report.writerow([cycle,round(t,3),round(x,5),round(y,5),round(z,5),
                         round(yaw,5),round(yr,5),state,zone,len(visited),len(pending),frames,errors])
