from controller import Robot  # pyright: ignore[reportMissingImports]
import math
import random
import os
import json
import struct
from pathlib import Path

STREAM = Path.home() / "DroneInspectionData"
STREAM.mkdir(exist_ok=True)
FRAME = STREAM / "latest.frame"
FRAME.unlink(missing_ok=True)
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

def clear_segment(a, b):
    # Exact segment / expanded rectangle intersection (slab method).
    if any(abs(v) > LIMIT for v in (*a, *b)):
        return False
    for x0, x1, y0, y1 in OBSTACLES:
        lo, hi = 0., 1.
        for start, end, mn, mx in ((a[0], b[0], x0-MARGIN, x1+MARGIN),
                                   (a[1], b[1], y0-MARGIN, y1+MARGIN)):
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

def choose_goal(pos):
    for _ in range(120):
        heading = rng.uniform(-math.pi, math.pi)
        distance = rng.uniform(3, 9)
        goal = (pos[0]+distance*math.cos(heading), pos[1]+distance*math.sin(heading))
        if clear_segment(pos, goal):
            return goal
    return None

motors = [robot.getDevice(n) for n in ('front left propeller','front right propeller','rear left propeller','rear right propeller')]
for m in motors:
    m.setPosition(float('inf')); m.setVelocity(0)
imu, gps, gyro, camera = [robot.getDevice(n) for n in ('inertial unit','gps','gyro','camera')]
for s in (imu,gps,gyro,camera): s.enable(step)
print('[START] RANDOM INSPECTION V3', flush=True)
prev = None
vx = vy = vz = integ = 0.
ref_z = None
ref_x = ref_y = 0.
goal = None
stable = 0.
state = 'TAKEOFF'
last = -1.
yaw_target = 0.
while robot.step(step) != -1:
    t = robot.getTime()
    x,y,z = gps.getValues()
    roll,pitch,yaw = imu.getRollPitchYaw()
    rr,pr,yr = gyro.getValues()
    if not all(math.isfinite(v) for v in (x,y,z,roll,pitch,yaw,rr,pr,yr)): continue
    if prev is not None:
        vx,vy,vz = [0.8*v+0.2*(a-b)/dt for v,a,b in zip((vx,vy,vz),(x,y,z),prev)]
    else:
        ref_z=z; ref_x=x; ref_y=y; yaw_target=yaw
    prev=(x,y,z)
    ref_z=min(ALTITUDE,ref_z+0.45*dt)
    if state=='TAKEOFF':
        stable = stable+dt if abs(z-ALTITUDE)<0.2 and abs(vz)<0.2 and math.hypot(vx,vy)<0.2 else 0.
        if stable>2: state='EXPLORE'
    if state=='EXPLORE':
        if goal is not None and (not clear_segment((x,y),goal) or not clear_segment((x,y),(x+vx*1.5,y+vy*1.5))):
            goal=None; ref_x=x; ref_y=y; state='BRAKE'
        if state=='EXPLORE' and (goal is None or math.hypot(x-goal[0],y-goal[1])<0.4):
            goal=choose_goal((x,y)); ref_x=x; ref_y=y
            if goal: print('[GOAL]',tuple(round(v,2) for v in goal),flush=True)
            else: state='BRAKE'
        if state=='EXPLORE' and goal:
            dx,dy=goal[0]-ref_x,goal[1]-ref_y
            d=math.hypot(dx,dy)
            if d>1e-6:
                move=min(d,SPEED*dt); ref_x+=move*dx/d; ref_y+=move*dy/d
            yaw_target=math.atan2(goal[1]-y,goal[0]-x)
    if state=='BRAKE' and math.hypot(vx,vy)<0.15:
        goal=choose_goal((x,y))
        if goal: state='EXPLORE'; ref_x=x; ref_y=y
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
    yi=clamp(2*angle(yaw_target-yaw)-0.5*yr,-1.5,1.5)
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
            meta = json.dumps(dict(t=t, x=x, y=y, z=z, yaw=yaw, width=camera.getWidth(), height=camera.getHeight())).encode('utf-8')
            tmp = STREAM / 'latest.tmp'
            try:
                with tmp.open('wb') as f:
                    f.write(struct.pack('<I', len(meta)) + meta + raw)
                os.replace(tmp, FRAME)
            except OSError as exc:
                print('[CAMERA] Export skipped:', exc, flush=True)
