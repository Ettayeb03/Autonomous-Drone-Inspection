"""Run with python tests/test_dedup.py. No Webots or model required."""
import math
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import inspection_store as store


class Revisit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(setattr, store, 'DB', store.DB)
        store.DB = Path(tmp.name)/'test.db'
        store.initialize()
        self.tracker = store.ScreenTracker()
        self.now = 0
        self.jobs = []

    def submit(self, result, kind):
        self.jobs.append(result)
        store.save(dict(result,timestamp=datetime.now()),b'raw',b'annotated')
        return True

    def visit(self, x, y, yaw, boxes=((130,40,270,210),), name='gas_leakage', duration=4):
        meta = dict(x=x,y=y,yaw=yaw,width=400,fov=1.)
        for tick in range(duration+1):
            self.now += 1
            ds = [dict(class_name=name,bbox=b) for b in boxes] if tick<duration else []
            self.tracker.update(dict(frame_id=self.now,received_at=self.now,
                               metadata=meta,detections=ds), self.now,self.submit)

    def test_four_stations_and_revisits(self):
        for x,y in ((14,-26),(28,-26),(-13,33),(13,33)):
            self.visit(x,y,math.copysign(math.pi/2,y))
            self.visit(x+1,y,math.atan2(math.copysign(6,y),-1))
        self.assertEqual(len(self.jobs),4)
        self.tracker=store.ScreenTracker()
        self.visit(14,-26,-math.pi/2)
        self.assertEqual(len(self.jobs),4)

    def test_confirmation_and_duplicate_boxes(self):
        self.visit(14,-26,-math.pi/2,duration=3)
        self.assertFalse(self.jobs)
        self.visit(14,-26,-math.pi/2,[(110,30,210,160),(195,50,290,190)])
        self.assertEqual(len(self.jobs[0]['detections']),1)

    def test_legacy_and_other_facade(self):
        store.save(dict(timestamp=datetime.now(),metadata=dict(x=0,y=5,yaw=0,width=400),
                   detections=[dict(class_name='crack',bbox=[120,20,280,200])]),b'a',b'b')
        self.tracker=store.ScreenTracker()
        self.visit(6,5,0,name='crack')
        self.assertFalse(self.jobs)
        self.visit(6,24,0,name='crack')
        self.assertEqual(len(self.jobs),1)


    def test_two_on_same_facade_and_restart(self):
        # One pair side by side, another pair vertically aligned.
        for name, second in [('crack',(227,88,257,118)),('bulge',(145,145,175,175))]:
            with self.subTest(name=name):
                self.jobs.clear()
                first=(145,88,175,118)
                self.visit(6,5,0,[first,second,first],name)
                self.assertEqual(len(self.jobs),2)
                a,b=[job['detections'][0] for job in self.jobs]
                self.assertEqual(a['location']['surface'],b['location']['surface'])
                self.assertNotEqual(a['object_id'],b['object_id'])
                self.assertTrue(all(len(j['detections'])==1 for j in self.jobs))
                self.tracker=store.ScreenTracker()
                self.visit(6,5,0,[second,(147,87,177,117)],name)
                self.assertEqual(len(self.jobs),2)

    def test_oblique_view_and_later_defect(self):
        # Project fixed points on the west wall from three distinct viewpoints.
        def box(x,y,yaw,wall_y,z):
            c,s=math.cos(yaw),math.sin(yaw)
            dx,dy=16.995-x,wall_y-y
            scale=200/math.tan(.5)/(dx*c+dy*s)
            px=round(200-scale*(-dx*s+dy*c))
            py=round(120-scale*(z-2.5))
            return px-10,py-12,px+10,py+12
        for i,cam in enumerate([(5,5,0),(9,3,.23),(7,6,-.18)]):
            boxes=[box(*cam,5,2.6)]
            if i: boxes.append(box(*cam,5.9,2.6))
            self.visit(*cam,boxes=boxes,name='corrosion')
            self.assertEqual(len(self.jobs),min(i+1,2))
            self.tracker=store.ScreenTracker()

    def test_old_panel_id_does_not_block_new_defect(self):
        store.save(dict(timestamp=datetime.now(),metadata=dict(x=6,y=5,yaw=0,width=400),
                   detections=[dict(class_name='crack',bbox=[140,70,160,100],
                                    object_id='facade_4_west_0_corrosion:crack')]),b'a',b'b')
        self.tracker=store.ScreenTracker()
        self.visit(6,5,0,[(140,70,160,100),(200,70,220,100)],'crack')
        self.assertEqual(len(self.jobs),1)
        self.assertEqual(self.jobs[0]['detections'][0]['bbox'][0],200)


if __name__=='__main__':
    unittest.main()
