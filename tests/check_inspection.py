import sys,os,json,tempfile,urllib.request
from pathlib import Path
os.chdir(Path(__file__).resolve().parents[1])
sys.path.insert(0,str(Path.cwd()))

import inspect_yolo as i,inspection_store as a
from datetime import datetime
with tempfile.TemporaryDirectory() as tmp:
 p=Path(tmp)
 a.DB=p/'test.db'
 i.RAW_DIR=p/'raw';i.ANNOTATED_DIR=p/'draw';i.CSV_PATH=p/'test.csv';i.RESULTS=p
 i.initialize_results()
 server=a.serve(0)
 def get(path):
  return urllib.request.urlopen(f'http://127.0.0.1:{server.server_port}/'+path).read()
 for f in ('','app.js','style.css','react.production.min.js','react-dom.production.min.js'):assert get(f)
 models=i.YOLO(i.MODEL_PATH),i.YOLO(i.GAS_PATH)
 assert models[0].names==i.CLASSES
 for n in range(4):
  im=i.cv2.imread(f'worlds/textures/gas/{n}.png')
  img,ds,ms=i.detect(models,im,i.DEVICE!='cpu')
  print(n,[(d['class_name'],round(d['confidence'],2)) for d in ds])
  assert any(d['class_id']==0 and d['class_name']=='gas_leakage' for d in ds)
  i.create_panel(i.state,ds)
 tr=a.ScreenTracker()
 def step(t,boxes=ds):
  tr.update(dict(frame_id=t,received_at=t,detections=boxes,metadata={'x':1},annotated=img,original=im),t,i.enqueue_capture)
 for t in range(3):step(t)
 assert i.save_queue.empty()
 step(3,[])
 for t in range(4,7):step(t)
 assert i.save_queue.empty()
 for t in range(7,12):step(t)
 assert i.save_queue.qsize()==1
 i.save_capture(i.save_queue.get())
 assert json.loads(get('api/captures'))['total']==1
 for f in ('original/1','annotated/1'):assert get(f).startswith(b'\xff\xd8')
 server.shutdown();server.server_close()
 print('OK')

