"""UI configuration contains only non-sensitive task preferences."""
import json
from pathlib import Path
from duo_vision import DUNGEONS

AUTHOR='杜蕾斯'
PRODUCT='飘流幻境新世界 · 双账号副本助手'
VERSION='2.2.1-rc4'
DEFAULT={'dungeons':['水果剧团'],'rounds':1,'title_filter':'飘流'}

def validate_config(value):
    if not isinstance(value,dict):
        return dict(DEFAULT,dungeons=list(DEFAULT['dungeons']))
    tasks=value.get('dungeons')
    if not isinstance(tasks,list) or not tasks or any(not isinstance(n,str) or n not in DUNGEONS for n in tasks) or len(set(tasks))!=len(tasks):
        tasks=list(DEFAULT['dungeons'])
    rounds=value.get('rounds')
    if type(rounds) is not int or not 1<=rounds<=99:
        rounds=1
    title=value.get('title_filter')
    if not isinstance(title,str) or not title.strip() or len(title)>128:
        title=DEFAULT['title_filter']
    return dict(dungeons=tasks,rounds=rounds,title_filter=title.strip())

def load_config(path):
    try:
        return validate_config(json.loads(Path(path).read_text(encoding='utf-8')))
    except (OSError,ValueError,UnicodeError):
        return validate_config(None)

def save_config(path,config):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix('.tmp')
    temp.write_text(json.dumps(validate_config(config),ensure_ascii=False,indent=2),encoding='utf-8')
    temp.replace(path)

def strict_config(tasks,rounds,title):
    if not isinstance(tasks,(list,tuple)) or not tasks or any(not isinstance(n,str) or n not in DUNGEONS for n in tasks) or len(set(tasks))!=len(tasks):
        raise ValueError('请至少选择一个有效且不重复的副本')
    if type(rounds) is not int or not 1<=rounds<=99:
        raise ValueError('轮数须为1～99的整数')
    if not isinstance(title,str) or not title.strip() or len(title.strip())>128:
        raise ValueError('请填写有效的游戏窗口标题筛选')
    return dict(dungeons=list(tasks),rounds=rounds,title_filter=title.strip())


def progress_summary(event):
    completed=event['completed']
    skipped=event['skipped']
    total=event['total']
    pending=event['pending']
    return f'已完成 {completed}/{total} · 跳过 {skipped} · 未处理或未确认 {pending}'


def move_task(tasks,index,delta):
    result=list(tasks)
    target=index+delta
    if not (0<=index<len(result) and 0<=target<len(result)):
        return result,index
    result[index],result[target]=result[target],result[index]
    return result,target
