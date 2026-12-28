"""Local, structured failure evidence. No network and no new game input."""
import json
from pathlib import Path


def failure_record(run, error, index, dungeon, last_capture_age=None):
    reason=str(error)
    phase=('settlement' if any(r.settled for r in run.roles) else
           'instance' if run.started else 'entry' if run.start_sent_at is not None else 'lobby')
    return dict(schema=1,dungeon=dungeon,queue_index=index,phase=phase,
                error_type=type(error).__name__,reason=reason,
                last_capture_age_seconds=last_capture_age,
                lobby=dict(create_attempts=run.create_attempts,join_attempts=run.join_attempts,
                           search_refreshes=run.search_refreshes,start_attempts=run.start_attempts,
                           partial_entry=run.partial_entry),
                roles=[dict(role=i,scene=r.scene,route_index=r.index,
                            position=r.position,walk_goal=r.walk_goal,last_action=r.last_action,
                            entered=r.entered,settled=r.settled,returned=r.returned,aborted=r.aborted,
                            walk_failures=r.walk_failures,map_redraws=r.map_redraws)
                       for i,r in enumerate(run.roles)],
                recovery='manual_review_required',server_state_verified=False)


def save_failure(path,data):
    path=Path(path)
    temp=path.with_suffix('.tmp')
    temp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    temp.replace(path)
