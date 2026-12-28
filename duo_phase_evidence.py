"""Bounded local phase evidence for game client validation."""
from pathlib import Path
import cv2
from duo_diagnostics import save_failure

PHASES={'detail','room','list','field','map','battle','settle','port','beach','north_south'}

class PhaseEvidence:
    def __init__(self,folder,index,dungeon):
        self.folder=Path(folder)
        self.index=index
        self.dungeon=dungeon
        self.samples={}
    def observe(self,images,scenes,run,now):
        for i,sc in enumerate(scenes):
            if sc not in PHASES:
                continue
            role=run.roles[i]
            phase=('returned' if role.returned else 'aborted' if role.aborted else
                   'settlement' if role.settled else 'instance' if run.started else 'lobby')
            key=(i,phase,sc)
            if key in self.samples or len(self.samples)>=24:
                continue
            self.samples[key]=dict(role=i,phase=phase,scene=sc,seconds=round(now,3),
                                   frame=images[i].copy(),
                                   auto_label_visible=bool(sc=='battle' and run.vision.find(images[i],'battle_auto_label')))
    def save(self,outcome):
        self.folder.mkdir(parents=True,exist_ok=True)
        metadata=[]
        for n,item in enumerate(self.samples.values(),1):
            row={k:v for k,v in item.items() if k!='frame'}
            filename='%02d-r%d-%s-%s.png' % (n,row['role'],row['phase'],row['scene'])
            try:
                ok,data=cv2.imencode('.png',item['frame'])
                if not ok:raise ValueError('PNG encode failed')
                (self.folder/filename).write_bytes(data.tobytes())
                row['file']=filename
            except (OSError,ValueError,cv2.error) as exc:
                row['file_error']=str(exc)
            metadata.append(row)
        save_failure(self.folder/'index.json',dict(schema=1,dungeon=self.dungeon,queue_index=self.index,
            outcome=outcome,auto_battle_state_verified=False,server_state_verified=False,samples=metadata))


class EvidenceBudget:
    def __init__(self):
        self.seen=set()
    def claim(self,dungeon,outcome):
        category='success' if outcome=='both_returned_after_settlement' else 'failure'
        key=(dungeon,category)
        if key in self.seen or len(self.seen)>=20:
            return False
        self.seen.add(key)
        return True
