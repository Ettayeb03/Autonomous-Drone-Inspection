from pathlib import Path
import argparse, json, struct, time, csv
import cv2
import numpy as np
import torch
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parent
STREAM = Path.home() / 'DroneInspectionData'
parser = argparse.ArgumentParser()
parser.add_argument('--conf', type=float, default=0.25)
parser.add_argument('--imgsz', type=int, default=640)
parser.add_argument('--image', type=Path, help='Optional independent image test')
args = parser.parse_args()
device = 0 if torch.cuda.is_available() else 'cpu'
models = [(n, YOLO(ROOT / 'models' / (n+'.pt'))) for n in ('buildings','fuites')]
for n,m in models: print(n, m.names, 'task:',m.task, flush=True)
print('Device:',device,flush=True)
out = STREAM / ('results_' + time.strftime('%Y%m%d_%H%M%S'))
out.mkdir(parents=True,exist_ok=True)
last = None
with (out/'detections.csv').open('w',newline='',encoding='utf-8') as f:
    writer=csv.writer(f); writer.writerow(['frame','sim_time','drone_x','drone_y','drone_z','model','class','confidence','x1','y1','x2','y2'])
    count=0
    try:
        while True:
            if args.image:
                frame=cv2.imread(str(args.image)); meta={}; key=0
                if frame is None: raise ValueError('Cannot read image')
            else:
                try:
                    path=STREAM/'latest.frame'; key=path.stat().st_mtime_ns
                    if key==last:
                        if cv2.waitKey(30)&255 in (27,ord('q')): break
                        time.sleep(.03); continue
                    if time.time()-path.stat().st_mtime>10:
                        time.sleep(.1)
                        if cv2.waitKey(1)&255 in (27,ord('q')): break
                        continue
                    raw=path.read_bytes(); n=struct.unpack_from('<I',raw)[0]; meta=json.loads(raw[4:4+n]); frame=np.frombuffer(raw[4+n:],np.uint8).reshape(meta['height'],meta['width'],4); frame=cv2.cvtColor(frame,cv2.COLOR_BGRA2BGR)
                except (OSError,ValueError,KeyError,struct.error):
                    time.sleep(.1)
                    if cv2.waitKey(1)&255 in (27,ord('q')): break
                    continue
            last=key; count+=1; annotated=frame.copy(); hits=0
            for (name,model),color in zip(models,[(0,180,255),(255,160,0)]):
                result=model.predict(frame,conf=args.conf,imgsz=args.imgsz,device=device,verbose=False)[0]
                if result.boxes is None: continue
                for box in result.boxes:
                    x1,y1,x2,y2=map(int,box.xyxy[0].tolist()); cls=int(box.cls.item()); score=float(box.conf.item()); label=str(model.names[cls]); hits+=1
                    cv2.rectangle(annotated,(x1,y1),(x2,y2),color,2); cv2.putText(annotated,f'{name}: {label} {score:.2f}',(x1,max(12,y1-4)),cv2.FONT_HERSHEY_SIMPLEX,.4,color,1,cv2.LINE_AA)
                    writer.writerow([count,meta.get('t'),meta.get('x'),meta.get('y'),meta.get('z'),name,label,score,x1,y1,x2,y2])
            f.flush()
            if hits:
                cv2.imwrite(str(out/f'{count:06d}_raw.jpg'),frame); cv2.imwrite(str(out/f'{count:06d}_annotated.jpg'),annotated)
            cv2.imshow('Drone inspection - YOLO',cv2.resize(annotated,None,fx=2,fy=2))
            print(f'Frame {count} | t={meta.get("t")} | detections={hits}',flush=True)
            if cv2.waitKey(0 if args.image else 1)&255 in (27,ord('q')) or args.image: break
    finally: cv2.destroyAllWindows()
