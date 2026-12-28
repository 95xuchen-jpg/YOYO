"""Local queue evidence; not a proof of server entry eligibility."""
import json
from pathlib import Path


def safe_preentry_skip(run,scenes):
    return (not run.started and run.start_sent_at is None and
            not run.host_created and not run.join_selected and
            run.start_attempts==run.create_attempts==run.join_attempts==0 and
            not any(r.entered for r in run.roles) and scenes[0]=='other_detail' and
            scenes[1] in ('port','beach','north_south','daily','catalog','list','detail','other_detail'))


class QueueCheckpoint:
    def __init__(self,path):
        self.path=Path(path)
        self.items=[]

    def record(self,event):
        state=event['state']
        if state=='started':
            self.items=[dict(index=i,dungeon=n,status='pending',reason='') for i,n in enumerate(event['plan'],1)]
        elif event['index']:
            item=self.items[event['index']-1]
            statuses={'item_started':'in_progress','item_complete':'settled_returned',
                      'item_skipped':'skipped_unavailable','item_failed_returned':'failed_safe_return',
                      'item_blocked':'blocked_after_failure','failed':'unconfirmed','incomplete':'unconfirmed'}
            if state in statuses:
                item.update(status=statuses[state],reason=event['reason'])
            elif state=='stopped' and item['status']=='in_progress':
                item.update(status='unconfirmed',reason=event['reason'])
        data=dict(schema=1,queue_state=state,completed=event['completed'],skipped=event['skipped'],
                  pending=event['pending'],items=self.items,resume_policy='manual_review_server_counts')
        temporary=self.path.with_suffix('.tmp')
        temporary.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
        temporary.replace(self.path)
