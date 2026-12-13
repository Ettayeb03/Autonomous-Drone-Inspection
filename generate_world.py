import json
import random
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
W = ROOT / 'worlds'
CLASSES = ['crack', 'leakage', 'abscission', 'corrosion', 'bulge']
IMAGES_PER_FACE = 1
rng = random.Random(42)
objects, obstacles, manifest = [], [], []

def appearance(color, metal=0):
    return f'PBRAppearance {{ baseColor {color} roughness 0.8 metalness {metal} }}'

def solid(name, x, y, z, geometry, color, bounds=None, metal=0):
    collision = f' boundingObject {geometry}' if bounds else ''
    objects.append(f'Solid {{ name "{name}" translation {x} {y} {z} children [ Shape {{ appearance {appearance(color, metal)} geometry {geometry} }} ]{collision} }}')
    if bounds:
        a,b = bounds
        obstacles.append([x-a/2,x+a/2,y-b/2,y+b/2])

def box(name,x,y,z,a,b,c,color,collision=False,metal=0):
    solid(name,x,y,z,f'Box {{ size {a} {b} {c} }}',color,(a,b) if collision else None,metal)

def cylinder(name,x,y,z,r,h,color,collision=False):
    solid(name,x,y,z,f'Cylinder {{ radius {r} height {h} subdivision 24 }}',color,(2*r,2*r) if collision else None,0.35)

def facade(name, vertices, texture):
    points = ', '.join(' '.join(map(str,p)) for p in vertices)
    url = texture.relative_to(W).as_posix()
    objects.append(f'''Solid {{ name "{name}" children [ Shape {{ appearance PBRAppearance {{ baseColorMap ImageTexture {{ url [ "{url}" ] repeatS FALSE repeatT FALSE }} roughness 0.95 metalness 0 }} geometry IndexedFaceSet {{ coord Coordinate {{ point [ {points} ] }} coordIndex [ 0 1 2 3 -1 ] texCoord TextureCoordinate {{ point [ 0 0, 1 0, 1 1, 0 1 ] }} texCoordIndex [ 0 1 2 3 -1 ] }} }} ] }}''')

def building(i,x,y,a,b,h,textures,sequence):
    box(f'building_{i}',x,y,h/2,a,b,h,'0.58 0.57 0.54',True)
    box(f'roof_{i}',x,y,h+.15,a+.4,b+.4,.3,'0.23 0.28 0.31')
    for k in (-1,1):
        box(f'vent_{i}_{k}',x+k*a/4,y,h+.6,1.3,1.1,.6,'0.45 0.48 0.5',metal=.4)
    e=.005
    for face in ('north','south','east','west'):
        length=a if face in ('north','south') else b
        for j in range(IMAGES_PER_FACE):
            l=-length/2+j*length/IMAGES_PER_FACE; r=l+length/IMAGES_PER_FACE
            if face=='north':
                q=y+b/2+e; v=[(x+r,q,0),(x+l,q,0),(x+l,q,h),(x+r,q,h)]
            elif face=='south':
                q=y-b/2-e; v=[(x+l,q,0),(x+r,q,0),(x+r,q,h),(x+l,q,h)]
            elif face=='east':
                q=x+a/2+e; v=[(q,y+l,0),(q,y+r,0),(q,y+r,h),(q,y+l,h)]
            else:
                q=x-a/2-e; v=[(q,y+r,0),(q,y+l,0),(q,y+l,h),(q,y+r,h)]
            cls=next(sequence); tex=textures[cls].pop()
            name=f'facade_{i}_{face}_{j}_{cls}'
            facade(name,v,tex)
            manifest.append(dict(id=name,building=i,face=face,class_name=cls,class_id=CLASSES.index(cls),texture=tex.relative_to(W).as_posix(),position=dict(zip('xyz',[sum(p[k] for p in v)/4 for k in range(3)])),position_type='facade_center'))
    box(f'door_{i}',x,y-b/2-.06,1.4,2.5,.1,2.8,'0.22 0.25 0.27')
    for k in (-1,1):
        box(f'window_{i}_{k}',x+k*a/3,y-b/2-.06,h*.72,1.5,.1,.8,'0.13 0.29 0.36')

def main():
    if IMAGES_PER_FACE not in (1,2): raise ValueError('1 ou 2 images par facade')
    textures={}
    for cls in CLASSES:
        textures[cls]=sorted(p for p in (W/'textures'/'defects'/cls).glob('*') if p.is_file() and p.suffix.lower() in ('.jpg','.jpeg','.png'))
        rng.shuffle(textures[cls])
        if len(textures[cls]) < (24*IMAGES_PER_FACE+4)//5: raise ValueError(f'Textures insuffisantes: {cls}')
    seq=[]
    while len(seq)<24*IMAGES_PER_FACE:
        group=CLASSES.copy(); rng.shuffle(group); seq.extend(group)
    sequence=iter(seq)
    for i,(x,y,a,b,h) in enumerate([(-23,24,12,9,7),(23,24,12,9,8),(-23,5,12,8,6),(23,5,12,8,6),(-23,-15,12,9,7),(23,-15,12,9,6)],1):
        building(i,x,y,a,b,h,textures,sequence)
    # Flat road surfaces, no collision above the arena floor.
    box('main_road',0,0,.012,10,78,.02,'0.15 0.16 0.17')
    for y in (-25,15): box(f'cross_road_{y}',0,y,.012,78,6,.02,'0.15 0.16 0.17')
    for y in range(-36,37,4): box(f'road_mark_{y}',0,y,.025,.12,1.6,.005,'0.9 0.8 0.3')
    for i in range(5):
        x=-32+i*4
        cylinder(f'tank_{i}',x,-32,2.5,1.6,5,'0.63 0.66 0.68',True)
        cylinder(f'tank_cap_{i}',x,-32,5.1,1.65,.2,'0.43 0.46 0.48')
    box('pipe_manifold',-24,-29,1.4,19,.3,.3,'0.65 0.39 0.12',True,.3)
    for i in range(5): box(f'pipe_support_{i}',-32+i*4,-29,.65,.2,.2,1.3,'0.32 0.34 0.36',True)
    for i in range(3):
        x=-32+i*4
        cylinder(f'chimney_{i}',x,34,5,.65,10,'0.45 0.47 0.49',True)
        cylinder(f'chimney_band_{i}',x,34,8.8,.68,.5,'0.65 0.15 0.12')
    for i in range(12):
        x=12+(i%6)*4; y=-31-(i//6)*4
        box(f'solar_{i}',x,y,1.1,3,2,.15,'0.08 0.19 0.36',True,.25)
        box(f'solar_support_{i}',x,y,.5,.2,.2,1,'0.4 0.42 0.44')
        for j in (-1,0,1): box(f'solar_grid_{i}_{j}',x+j*.75,y,1.18,.025,2,.01,'0.55 0.6 0.65')
    for i in range(8):
        x=(-1 if i%2 else 1)*8; y=-30+(i//2)*20
        cylinder(f'lamp_{i}',x,y,2.5,.12,5,'0.35 0.37 0.39',True)
        box(f'lamp_head_{i}',x,y,5,.7,.35,.15,'0.8 0.8 0.7')
    for x in (-39,39): box(f'fence_x_{x}',x,0,1,.15,78,2,'0.36 0.39 0.41',True)
    for y in (-39,39): box(f'fence_y_{y}',0,y,1,78,.15,2,'0.36 0.39 0.41',True)
    box('landing_pad',0,0,.035,3,3,.025,'0.16 0.35 0.23')
    for x in (-.65,.65): box(f'H_{x}',x,0,.055,.16,1.8,.01,'0.95 0.95 0.95')
    box('H_center',0,0,.055,1.3,.16,.01,'0.95 0.95 0.95')
    header='''#VRML_SIM R2025a utf8
EXTERNPROTO "https://raw.githubusercontent.com/cyberbotics/webots/R2025a/projects/robots/dji/mavic/protos/Mavic2Pro.proto"
EXTERNPROTO "https://raw.githubusercontent.com/cyberbotics/webots/R2025a/projects/objects/floors/protos/RectangleArena.proto"
WorldInfo { basicTimeStep 16 coordinateSystem "ENU" title "Industrial Drone Inspection" }
Viewpoint { position 52 -65 58 orientation 0.8012956357220741 0.27878575403186107 0.5293428071879734 1.1629315550497437 }
Background { skyColor [ 0.55 0.72 0.90 ] }
DirectionalLight { direction -0.4 -0.6 -1 intensity 1 castShadows TRUE }
RectangleArena { floorSize 80 80 floorTileSize 5 5 }
Mavic2Pro { translation 0 0 0.23 name "inspection_drone" controller "drone_controller" }
'''
    world=W/'drone_world.wbt'; backup=W/'drone_world_before_factory.wbt'
    if world.exists() and not backup.exists(): shutil.copy2(world,backup)
    world.write_text(header+'\n'.join(objects)+'\n',encoding='utf-8')
    (W/'world_obstacles.json').write_text(json.dumps(dict(limit=36,obstacles=obstacles),indent=2),encoding='utf-8')
    (W/'defect_positions.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(f'[OK] {len(manifest)} facades, {len(obstacles)} obstacles: {world}')

if __name__=='__main__': main()
