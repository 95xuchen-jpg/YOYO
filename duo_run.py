"""One public two-character PvE run, driven by visible game screens."""
from dataclasses import dataclass, field
from math import dist
import time

from duo_trail import party_visible, same_portrait
from duo_vision import Action, Vision, atlas_world, fruit_atlas_point, matching_rosters
from duo_lobby import card_label, catalog_view
from duo_reward import FruitRewardEvidence


# Character positions recorded at each Fruit Troupe encounter, in route order.
FRUIT_ENCOUNTERS = (
    ((5205,4264),(6729,2709),(5090,1272),(4072,2201),(2847,3044),(1566,4636),(3332,6197)),
    ((5496,6330),(8689,4989),(7790,4037)),
)


@dataclass
class Role:
    index: int = 0
    routed: bool = False
    targeted: bool = False
    model_clicks: int = 0
    model_reapproached: bool = False
    fought: bool = False
    entered: bool = False
    settled: bool = False
    returned: bool = False
    early_return_since: float | None = None
    aborted: bool = False
    close_to_goal: bool = False
    last_walk: float = -100
    position: tuple | None = None
    walk_goal: tuple | None = None
    motion_anchor: tuple | None = None
    motion_time: float = 0
    walk_failures: int = 0
    map_redraws: int = 0
    intermediates: set = field(default_factory=set)
    last_action: str = ''
    attempts: int = 0
    last_time: float = -100
    scene: str = ''
    since: float = 0

    def move_to(self, index):
        self.close_to_goal = False
        self.map_redraws = 0
        self.walk_goal = None
        self.walk_failures = 0
        self.model_clicks = 0
        self.model_reapproached = False
        self.index = index
        self.routed = self.targeted = self.fought = False
        self.intermediates.clear()

    def advance(self):
        self.move_to(self.index+1)


class RunStalled(ValueError):
    """A bounded flow timed out; only observed ordinary maps may authorize continuation."""


class EntryUnavailable(ValueError):
    """Visible selected detail has no verified create button."""


class Run:
    def __init__(self, dungeon):
        self.vision = Vision(dungeon)
        self.roles = [Role(), Role()]
        self.reward_evidence = [FruitRewardEvidence(), FruitRewardEvidence()] if self.vision.key=='fruit' else None
        self.host_created = self.join_selected = self.started = False
        self.swipe_before = None
        self.swipe_back = False
        self.catalog_image = None
        self.public_confirmed = False
        self.create_attempts = 0
        self.create_sent_at = -100
        self.join_attempts = 0
        self.last_join = -100
        self.search_since = None
        self.search_refreshes = 0
        self.owner_frame = None
        self.owner_seen_at = None
        self.entry_seen = [False,False]
        self.spawn_since = None
        self.start_sent_at = None
        self.start_attempts = 0
        self.partial_entry = False
        self.both_inside_since = None
        self.entry_return_since = None
        self.slime_boss = False
        self.invited = self.accepted = self.in_party = self.kills_done = False
        self.counter_seen = [False,False]
        self.party_seen_at = [None,None]

        self.accept_time = -100
        self.invite_time = -100
        self.invite_attempts = 0

    def world_target(self,i):
        v,r = self.vision,self.roles[i]
        goal = v.route[i][r.index]
        if v.trail:
            return tuple(goal[:2])
        if v.key == 'fruit':
            return FRUIT_ENCOUNTERS[i][r.index]
        return atlas_world(v.key,goal)

    def observe(self, images, scenes, now):
        if not self.started and self.start_sent_at is not None:
            inside = [sc in ('field', 'map', 'battle') for sc in scenes]
            self.partial_entry = self.partial_entry or any(inside)
            for i,sc in enumerate(scenes):
                if sc in ('field','map'):
                    self.entry_seen[i]=True
            verified=all(inside) and all(self.entry_seen)
            elapsed = now-self.start_sent_at
            if all(sc in ('port','beach','north_south') for sc in scenes):
                if self.entry_return_since is None:
                    self.entry_return_since=now
            else:
                self.entry_return_since=None
            if not verified:
                self.both_inside_since = None
            if verified:
                if self.both_inside_since is None:
                    self.both_inside_since = now
                if now-self.both_inside_since >= .35:
                    self.started = True
                    self.start_sent_at = None
                elif elapsed < 25:
                    return
                else:
                    raise ValueError('双端入场画面尚未稳定')
            elif elapsed >= 25:
                if self.entry_return_since is not None and now-self.entry_return_since>=1:
                    # No confirmed entry or settlement: only allow safe continuation
                    # after both clients have returned to known ordinary maps.
                    for role in self.roles:
                        role.aborted=True
                    self.start_sent_at=None
                    return
                if self.entry_return_since is not None and elapsed<27:
                    return
                raise RunStalled(f'开始挑战后双端入场未确认：主号 {scenes[0]}，副号 {scenes[1]}')
            elif elapsed >= 8 and scenes == ['room', 'room'] and not self.partial_entry:
                # Only retry when both clients demonstrably remain in the lobby.
                self.start_sent_at = None
            else:
                return
        if not self.started:
            if scenes == ['room', 'list'] and self.vision.host_waiting(images[0]):
                self.owner_frame = images[0].copy()
                self.owner_seen_at = now
                if self.search_since is None:
                    self.search_since = now
            # Only adopt an already-entered run at the recorded two-player starting point.
            spawn = None
            if self.vision.key == 'fruit':
                spawn = (4255,7488)
            elif self.vision.trail:
                first, second = (route[0][:2] for route in self.vision.route)
                if first == second:
                    spawn = tuple(first)
            at_spawn = (spawn is not None and scenes == ['field', 'field'] and
                        all(self.vision.find(im,'two_of_eight') and
                            (self.vision.key=='fruit' or self.vision.find(im,self.vision.key+'_mapname')) and
                            self.vision.coords.read(im,False) == spawn for im in images))
            if not at_spawn:
                self.spawn_since = None
            elif self.spawn_since is None:
                self.spawn_since = now
            elif now-self.spawn_since >= .35:
                self.started = True
        for i, (r, sc, im) in enumerate(zip(self.roles, scenes, images)):
            if i==0 and not self.started and sc in ('detail','other_detail','list','catalog','daily','port','beach','north_south'):
                # A confirmation click may return to the previous page without making a room.
                if (self.host_created or self.owner_frame is not None or self.join_selected) and now-max(r.since,self.create_sent_at)>=2.5:
                    self.host_created = self.public_confirmed = self.join_selected = False
                    self.join_attempts = 0
                    self.last_join = -100
                    self.search_since = None
                    self.search_refreshes = 0
                    self.start_attempts = 0
                    self.partial_entry = False
                    self.owner_frame = None
                    self.owner_seen_at = None
                    self.swipe_before = None
                    self.swipe_back = False
            if i==0 and not self.started and sc=='catalog':
                self.catalog_image=catalog_view(im)
            if sc != r.scene:
                r.scene, r.since = sc, now
                r.last_action, r.attempts = '', 0
            if self.started and sc in ('field','map','battle'):
                r.entered = True
            tr=self.vision.trail
            if self.started and sc in ('field','map'):
                r.position = self.vision.coords.read(im, sc=='map')
                if r.walk_goal and r.position is not None:
                    if r.motion_anchor is None or dist(r.position, r.motion_anchor) >= 75:
                        r.motion_anchor = r.position
                        r.motion_time = now
                    direct = r.index < len(self.vision.route[i]) and r.walk_goal == tuple(self.vision.route[i][r.index])
                    goal = r.walk_goal if tr else atlas_world(self.vision.key,r.walk_goal)
                    tolerance = 130 if tr else (425 if direct and not r.model_reapproached else 200)
                    if self.vision.key == 'clip7' and not self.slime_boss:
                        tolerance = 60
                    if dist(r.position,goal) <= tolerance:
                        if not tr:
                            r.intermediates.add(r.walk_goal)
                        r.walk_goal = None
                        r.routed = direct
                        r.walk_failures = 0
            if tr and self.started and r.entered:
                if tr.counter is not None and not self.counter_seen[i] and sc in ('field','map','battle'):
                    self.counter_seen[i]=bool(self.vision.find(im,'quest_finished',threshold=.82) or
                        self.vision.find(im,'quest_heading',threshold=.72) and tr.counter_state(im)=='complete')
                if self.accepted and tr.party_at is not None and sc in ('field','map','party_panel') and party_visible(im):
                    self.party_seen_at[i]=now
                if sc in ('field','map') and r.index<len(tr.routes[i]):
                    gx,gy,kind,_=tr.routes[i][r.index]
                    pos=r.position
                    r.close_to_goal=bool(pos is not None and kind!='walk' and dist(pos,(gx,gy))<=330)
            heading_to_target = (r.walk_goal is not None and r.index < len(self.vision.route[i]) and
                                 r.walk_goal == tuple(self.vision.route[i][r.index]))
            # A battle far from the intended Fruit encounter is not proof that
            # the encounter was reached. The last observed coordinate must agree.
            fruit_near = (self.vision.key=='fruit' and heading_to_target and r.position is not None
                          and dist(r.position,self.world_target(i))<=650)
            if self.started and r.entered and sc == 'battle' and (r.targeted or (tr and r.close_to_goal) or
                                   (not tr and self.vision.key != 'clip7' and (r.routed or fruit_near))):
                r.fought = True
            if r.fought and sc in ('field','map'):
                r.advance()
            if self.reward_evidence is not None and self.started and r.entered:
                self.reward_evidence[i].observe(im,sc,now)
            if self.started and r.entered and not r.aborted and sc == 'settle':
                r.settled = True
                if tr and tr.counter is not None:
                    self.counter_seen[i]=True
            if self.started and r.entered and not r.settled and sc in ('port','beach','north_south'):
                if r.early_return_since is None:
                    r.early_return_since=now
                elif now-r.early_return_since>=1.5:
                    r.aborted = True
            else:
                r.early_return_since=None
            if r.settled and sc in ('port', 'beach', 'north_south'):
                r.returned = True
            if (self.vision.key == 'clip7' and r.entered and not self.slime_boss
                and sc in ('map','field','battle') and self.vision.find(im,'slime_ready')):
                self.slime_boss = True
                for player in self.roles:
                    player.move_to(2)
        tr=self.vision.trail
        if tr and tr.counter is not None and all(self.counter_seen):
            self.kills_done=True
        if tr and tr.party_at is not None and self.accepted and all(t is not None and now-t<=3 for t in self.party_seen_at):
            self.in_party=True

    def party_ready(self):
        at=self.vision.trail.party_at
        return at is not None and (self.vision.trail.patrol is None or self.kills_done) and all(r.entered and not r.aborted and r.index>=n for r,n in zip(self.roles,at))

    def party_action(self,i,images,scenes,now):
        v=self.vision
        im=images[i]
        if i==1:
            if (self.invited and scenes[i] in ('map','field','unknown') and v.find(im,'party_deny')
                and v.find(im,'party_confirm') and same_portrait(im[187:215,45:74],images[0])):
                return Action('接受主号邀请',v.find(im,'party_confirm'))
            return None
        pending = (self.invited and (now-self.accept_time<12 or now-self.invite_time<9 or
                   v.find(images[1],'party_deny') and v.find(images[1],'party_confirm')))
        if self.invite_attempts>=3 and not pending and not self.in_party:
            raise ValueError('三次组队邀请后仍未确认副号入队，请检查两号的组队面板。')
        if scenes[0]=='party_panel':
            if self.in_party:
                return Action('关闭邀请列表',v.find(im,'party_close')) if v.find(im,'party_close') else None
            button=v.find(im,'party_send') or v.find(im,'invite_plain',threshold=.75)
            second=(v.find(im,'party_send',(444,168,520,204)) or
                    v.find(im,'invite_plain',(444,168,520,204),.75))
            if not pending and button and not second and same_portrait(im[125:154,299:329],images[1]):
                return Action('邀请已绑定的副号',button)
            return None
        if self.in_party:return None
        if scenes[0]=='map':return Action('收起地图',(781,114))
        if scenes[0]!='field' or pending:return None
        invite=v.find(im,'party_open')
        if invite:return Action('打开组队邀请',invite)
        tab=v.find(im,'party_tab',threshold=.72)
        return Action('打开队伍页签',tab) if tab else None

    def model_action(self, im, i):
        role = self.roles[i]
        if role.model_clicks >= 3:
            if not self.vision.trail and not role.model_reapproached:
                return Action('重新靠近目标')
            raise ValueError('已尝试点击人物模型，仍未触发交互，请检查目标前方是否有遮挡。')
        point = self.vision.npc(im, i, role.index, role.model_clicks)
        if point:
            return Action('与目标交互', point)
        fold = self.vision.fold_button(im)
        if fold:
            return Action('收起左侧面板', fold)
        return None

    def stalled_action(self,i,pos,now):
        r = self.roles[i]
        if now-r.motion_time < 5:
            return None
        if r.walk_failures >= 2:
            who = '主号' if i == 0 else '副号'
            raise ValueError(f'{who}寻路三次未确认位移，当前坐标 {pos}，目标 {self.world_target(i)}，画面 {r.scene}')
        return Action('坐标未推进，重新寻路')

    def redraw(self,i,pos,now):
        r = self.roles[i]
        if r.scene!='map' or now-r.since<4:
            return None
        if r.map_redraws>=2:
            raise ValueError(f'路线第 {r.index+1} 段地图无法定位，当前坐标 {pos}，目标 {self.world_target(i)}')
        return Action('地图未定位，重新展开', (781,114))

    def atlas_action(self, i, im, sc, now):
        r, v = self.roles[i], self.vision
        if not r.entered or sc not in ('field','map') or r.index >= len(v.route[i]):
            return None
        target = self.world_target(i)
        pos = v.coords.read(im, sc=='map')
        patrol = v.key == 'clip7' and not self.slime_boss
        near = pos is not None and dist(pos, target) <= (60 if patrol else 450)
        if r.walk_goal is not None:
            return self.stalled_action(i,pos,now)
        if near and patrol:
            return Action('切换巡逻路点')
        if near and (not r.model_reapproached or r.routed):
            if sc == 'map':
                return Action('收起地图',(781,114))
            if not r.targeted or now-r.last_time > 4:
                action = self.model_action(im, i)
                if action:
                    return action
                if now-max(r.since, r.motion_time, r.last_time) > 5:
                    if not r.model_reapproached:
                        return Action('重新靠近目标')
                    raise ValueError(f'已抵达 {pos}，仍无法确认路线第 {r.index+1} 个目标人物')
            return None
        if sc == 'field':
            return Action('展开副本地图',(737,54))
        if v.key == 'fruit' and i == 0 and r.index == 0 and r.walk_failures == 1 and pos and dist(pos,(4255,7488)) < 800:
            # Use the first turning point actually traversed by the host in the recording.
            via = fruit_atlas_point((5167,7667))
            route = v.destination(im, via, r.intermediates, pos)
            if isinstance(route, Action):
                return Action('途经地图路点', route.point), via
        destination = v.destination(im, v.route[i][r.index], r.intermediates, pos)
        return destination or self.redraw(i,pos,now)

    def trail_action(self,i,images,scenes,now):
        v=self.vision
        tr=v.trail
        r=self.roles[i];im=images[i];sc=scenes[i]
        gate=tr.party_at
        if (sc=='party_panel' and self.in_party) or (self.party_ready() and not self.in_party):
            return self.party_action(i,images,scenes,now)
        if sc not in ('field','map') or not r.entered:return None
        if gate is not None and not self.in_party and r.index>=gate[i]:
            # The other role can still be clearing its kill objective.
            if not tr.patrol or self.kills_done:return None
        if i==1 and self.in_party:return None
        if tr.patrol and not self.kills_done:
            lo,hi=tr.patrol[i]
            if r.index>=hi:
                if self.counter_seen[i]:
                    return None
                # A hidden quest tracker cannot confirm that the kill gate has opened.
                if tr.counter_state(im) is None and v.find(im,'party_open'):
                    return Action('查看过关条件',(20,163))
                return Action('重复清怪巡逻'),lo
        if r.index>=len(v.route[i]):return None
        gx,gy,kind,_=v.route[i][r.index]
        pos=tr.ocr.read(im,sc=='map')
        if pos is None:
            if r.walk_goal:return self.stalled_action(i,pos,now)
            if sc=='map':return self.redraw(i,pos,now)
            if v.find(im,v.key+'_mapname'):return Action('展开副本地图',(737,54))
            return None
        distance=dist(pos,(gx,gy))
        if distance<= (155 if kind=='walk' else 205):
            if kind=='walk':return Action('已到路线坐标'),r.index
            if sc=='map':return Action('收起地图',(781,114))
            if kind=='visit' and r.targeted and now-r.last_time>3:return Action('已到路线坐标'),r.index
            if not r.targeted or now-r.last_time>=4:
                action = self.model_action(im, i)
                if action:return action
                if kind=='visit':return Action('已到路线坐标'),r.index
            return None
        if r.walk_goal:return self.stalled_action(i,pos,now)
        if sc=='field':
            return Action('展开副本地图',(737,54))
        leg=tr.destination(im,pos,(gx,gy),r.walk_failures)
        if leg:
            point,goal=leg
            return Action('按当前坐标寻路',point),goal
        return self.redraw(i,pos,now)

    def catalog_action(self,im,now):
        role=self.roles[0]
        if now-role.last_time<1.0:return None
        v = self.vision
        caption = v.patterns.get(v.key+'_caption')
        point = card_label(im,caption[1]) if caption else None
        if not point:
            # The detail text is drawn in a different font size. Verify the title
            # again in the detail dialog before allowing any room creation.
            point = card_label(im,v.patterns[v.key+'_detailname'][1],.76)
        if point:
            return Action('选择队列副本',(point[0],point[1]-54))
        reverse=self.swipe_back
        if self.swipe_before is not None and abs(catalog_view(im)-self.swipe_before).mean()<4:
            if reverse:
                raise ValueError('已查看副本目录，未找到所选副本，请检查开放条件。')
            reverse=True
        return Action('向前翻副本目录',(240,268)) if reverse else Action('向后翻副本目录',(613,268))

    def propose(self, i, images, scenes, now):
        v, r, im, sc = self.vision, self.roles[i], images[i], scenes[i]
        if r.returned or r.aborted or r.early_return_since is not None:
            return None
        if not self.started:
            if self.start_sent_at is not None:
                return None
            if i == 0 and sc == 'detail' and not self.public_confirmed:
                if now-self.create_sent_at<2.5:
                    return None
                if self.create_attempts>=3:
                    raise ValueError('主号三次点击创建房间后仍在副本详情，请检查次数、入场条件或提示框。')
                button = v.create_button(im)
                return Action('创建房间', button) if button else None
            if i==0 and self.host_created and sc=='private_settings':
                return Action('改为公开房间',(386,205))
            if i==0 and self.host_created and sc=='public_settings':
                ok=v.find(im,'orange_ok')
                if ok:return Action('确认创建公开房',ok)
            if sc in ('port','beach','north_south'):
                button=v.find(im,'port_daily',threshold=.72) or v.find(im,'dailybutton',threshold=.72)
                return Action('打开日常',button) if button else None
            if sc=='daily':
                return Action('打开副本目录',(750,165))
            if i==0 and sc=='list' and not self.host_created:
                return Action('打开副本资讯',(83,99))
            if i==0 and sc=='other_detail' and not self.host_created and now-r.since>=2:
                if v.find(im,v.key+'_detailname'):
                    raise EntryUnavailable('所选副本的创建按钮不可用，请检查入场次数和条件。')
                close=v.find(im,'detail_close')
                return Action('返回副本目录',close) if close else None
            if i==0 and sc=='catalog' and not self.host_created:
                return self.catalog_action(im,now)
            if i==1 and sc=='join_pin':
                raise ValueError('副号出现了私房密码框，队列已停止。')
            if i == 1:
                if sc in ('detail','other_detail') and not self.join_selected:
                    close=v.find(im,'detail_close')
                    return Action('返回副本目录',close) if close else None
                if sc == 'catalog':
                    return Action('打开房间列表',(82,140))
                if (sc == 'list' and scenes[0] == 'room' and
                    v.host_waiting(images[0])):
                    if v.room_title_conflict(images[0]):
                        raise ValueError('主号房间副本名称与任务冲突，禁止加入')
                    if now-self.last_join < 4:
                        return None
                    row = v.room_row(im,images[0])
                    if row:
                        if self.join_attempts >= 3:
                            raise ValueError('已核对房主并尝试加入三次，副号仍在房间列表。')
                        return Action('加入主号公开房',row)
                    if self.search_refreshes>=8 or (self.search_since is not None and now-self.search_since>=45):
                        raise ValueError('房间搜索超时：未确认唯一的主号公开房，请核对频道及房间列表')
                    if now-r.since>5:
                        return Action('刷新房间列表',(220,402))
            if (i==0 and scenes==['room','room'] and self.join_selected
                and v.find(im,'host_kick') and v.find(images[1],'guest')
                and v.find(im,'third_empty') and v.find(images[1],'third_empty')
                and v.find(im,'empty4') and v.find(images[1],'empty4')
                and (matching_rosters(images) or
                     self.owner_frame is not None and self.owner_seen_at is not None
                     and 0<=now-self.owner_seen_at<=10
                     and 0<=self.last_join-self.owner_seen_at<=3
                     and matching_rosters(images, self.owner_frame))):
                if any(v.room_title_conflict(frame) for frame in images):
                    raise ValueError('房间副本名称与当前任务冲突，禁止开始挑战')
                if self.start_attempts >= 3:
                    raise ValueError('三次开始挑战后仍未确认双端入场')
                button=v.find(im,'host_start_label')
                return Action('双号到齐，开始挑战',button) if button else None
            return None
        if sc=='idle' and r.entered:
            return Action('解除游戏省电模式',(380,225))
        if sc=='settle' and r.settled:
            button = v.find(im,'reward') or (v.find(im,'reward_alt',threshold=.65) if v.trail else None)
            # Never click a fixed fallback point on an unverified reward screen.
            return Action('前往领奖', button) if button else None
        if r.settled:
            # Never restart navigation after settlement, even if another stage
            # or a transient false map recognition appears during exit.
            return None
        if sc=='dialog' and r.entered:
            button = v.find(im,'skip')
            return Action('继续副本对话',button) if button else None
        if (v.key == 'clip7' and sc == 'field' and v.find(im, 'team_invite_text') and
                not v.find(im, v.key+'_fieldname')):
            return Action('查看过关条件', (20,163))
        if v.trail:return self.trail_action(i,images,scenes,now)
        return self.atlas_action(i,im,sc,now)

    def sent(self, i, action, intermediate, now):
        r=self.roles[i]
        key=action.name
        if key=='创建房间':
            self.host_created=True
            self.join_selected = False
            self.join_attempts = 0
            self.last_join = -100
            self.search_since = None
            self.search_refreshes = 0
            self.owner_frame = None
            self.owner_seen_at = None
            self.start_attempts = 0
            self.partial_entry = False
            self.create_attempts+=1
            self.create_sent_at=now
        elif key=='加入主号公开房':
            self.join_selected=True
            self.join_attempts+=1
            self.last_join=now
        elif key=='刷新房间列表':
            self.search_refreshes+=1
        elif key=='确认创建公开房':
            self.public_confirmed=True
            self.create_sent_at=now
        elif key in ('向后翻副本目录','向前翻副本目录'):
            self.swipe_before=self.catalog_image
            self.swipe_back=key=='向前翻副本目录'
        elif key=='双号到齐，开始挑战':
            self.start_sent_at = now
            self.start_attempts += 1
            self.partial_entry = False
            self.entry_seen = [False,False]
            self.both_inside_since = None
            self.entry_return_since = None
        elif key=='邀请已绑定的副号':
            self.invited=True
            self.invite_attempts+=1
            self.invite_time=now
        elif key=='接受主号邀请':
            self.accepted=True
            self.accept_time=now
            self.party_seen_at=[None,None]
        elif key=='已到路线坐标': r.advance()
        elif key=='重复清怪巡逻':
            r.move_to(intermediate)
        elif key=='地图未定位，重新展开':
            r.map_redraws += 1
        elif key in ('按当前坐标寻路','前往目标','途经地图路点'):
            r.map_redraws = 0
            r.walk_goal = tuple(intermediate or self.vision.route[i][r.index])
            r.motion_time = r.last_walk = now
            r.motion_anchor = r.position
            r.routed = False
        elif key=='坐标未推进，重新寻路':
            if not self.vision.trail and r.walk_goal != tuple(self.vision.route[i][r.index]):
                r.intermediates.add(r.walk_goal)
            r.walk_goal = None
            r.walk_failures += 1
            r.routed = False
        elif key=='与目标交互':
            r.targeted=True
            r.model_clicks+=1
        elif key=='切换巡逻路点':
            r.move_to(1-r.index)
        elif key=='重新靠近目标':
            r.walk_goal=None
            r.model_reapproached=True
            r.model_clicks=0
            r.targeted=r.routed=False
            r.intermediates.clear()
        elif key=='重新定位目标':
            r.routed=False
            r.intermediates.clear()
        r.attempts = r.attempts+1 if r.last_action==key else 1
        r.last_action, r.last_time = key, now


INTERNAL_ACTIONS=frozenset(('坐标未推进，重新寻路','重新靠近目标','切换巡逻路点','重新定位目标','已到路线坐标','重复清怪巡逻'))


def matching_action(first,second,step,second_step):
    if second is None or first.name!=second.name:
        return False
    same_step=step==second_step or (first.name=='按当前坐标寻路' and step is not None and second_step is not None and dist(step,second_step)<=60)
    if not same_step:
        return False
    if first.name in INTERNAL_ACTIONS:
        return first.point in (None,(0,0)) and second.point in (None,(0,0))
    def valid(point):
        return point is not None and 0<point[0]<800 and 0<point[1]<448
    return valid(first.point) and valid(second.point) and dist(first.point,second.point)<=5


def unpack(proposal):
    return proposal if isinstance(proposal,tuple) else (proposal,None)


def poll_interval(scenes):
    return .25 if scenes==['battle','battle'] else .12


def drive(run, capture, send, stopped, wait, log, *, duration=None, clock=time.monotonic, on_observation=None):
    if duration is None:duration=1850 if run.vision.key in ('dark','ghost') else 1250
    started=clock()
    last_progress=[started, started]
    signatures=[None,None]
    turn=0
    return_since = return_deadline = None
    safe_maps = ('port','beach','north_south')
    while not stopped():
        now=clock()
        if now-started >= duration:
            raise RunStalled('本轮超过时限')
        images=capture()
        if stopped():
            return 'stopped'
        now=clock()
        if now-started >= duration:
            raise RunStalled('本轮超过时限')
        scenes=[run.vision.scene(im) for im in images]
        run.observe(images,scenes,now)
        if on_observation is not None:
            on_observation(images,scenes,run,now)
        for i,r in enumerate(run.roles):
            sig=(scenes[i],r.index,r.settled,r.returned,r.aborted)
            if r.aborted and (signatures[i] is None or not signatures[i][-1]):
                log(i,'未结算提前返城，停止该端输入，等待另一端安全结束',r.index+1)
            if signatures[i]!=sig:
                log(i,scenes[i],r.index+1)
                signatures[i]=sig
                last_progress[i]=now
            if r.walk_goal and r.motion_time>last_progress[i]:
                last_progress[i]=r.motion_time
            # Only intentional party rendezvous/standby may bypass the short
            # watchdog. Unknown, battle and reward screens are still monitored.
            waiting=(scenes[i] in ('field','map','party_panel') and run.vision.trail
                and r.entered and (i==1 and run.in_party or
                run.vision.trail.party_at and not run.in_party and
                r.index>=run.vision.trail.party_at[i] and not run.party_ready()
                or run.vision.trail.patrol and not run.kills_done and run.counter_seen[i]
                and r.index>=run.vision.trail.patrol[i][1]))
            if not waiting and not r.returned and not r.aborted:
                route_done = r.entered and r.index>=len(run.vision.route[i])
                limit = 360 if scenes[i]=='battle' else 120 if route_done else 85
                if now-last_progress[i] > limit:
                    reason = '路线已结束但未确认结算' if route_done else '长时间未推进'
                    raise RunStalled(f'{"主号" if i==0 else "副号"}{reason}：{scenes[i]}，路线第 {r.index+1} 段')
        if all(r.returned or r.aborted for r in run.roles):
            if return_deadline is None:
                return_deadline = now+15
            if all(sc in safe_maps for sc in scenes):
                if return_since is None:
                    return_since = now
                elif now-return_since >= .35:
                    return 'failed_safe_return' if any(r.aborted for r in run.roles) else 'both_returned_after_settlement'
            else:
                return_since = None
            if now>=return_deadline:
                raise RunStalled('双端结算后未同时稳定处于安全起始地图，停止切换副本')
            wait(.12)
            continue
        for i in (turn,1-turn):
            r=run.roles[i]
            action,step=unpack(run.propose(i,images,scenes,now))
            if not action or now-r.last_time<.6:
                continue
            if action.name==r.last_action:
                if r.attempts>=3 and action.name not in ('刷新房间列表','已到路线坐标','按当前坐标寻路','向前翻副本目录','向后翻副本目录'):
                    raise ValueError('同一步骤未生效：'+action.name)
                if now-r.last_time<(5 if action.name=='刷新房间列表' else 2):
                    continue
            fresh=capture()
            if stopped():
                return 'stopped'
            if clock()-started >= duration:
                raise RunStalled('本轮超过时限')
            current=[run.vision.scene(im) for im in fresh]
            independent = run.started and r.entered and action.name in (
                '展开副本地图','前往目标','按当前坐标寻路','途经地图路点','与目标交互','收起左侧面板')
            if current[i]!=scenes[i] or (not independent and current!=scenes):
                continue
            second,second_step=unpack(run.propose(i,fresh,current,clock()))
            if not matching_action(action,second,step,second_step) or stopped():
                continue
            if second.name not in INTERNAL_ACTIONS:
                if send(i,second) is False:
                    break
            run.sent(i,second,second_step,clock())
            event = second.name
            if r.entered and r.index < len(run.vision.route[i]):
                event += f' · 当前 {r.position} · 目标 {run.world_target(i)}'
            log(i,event,r.index+1)
            turn=1-i
            break
        wait(poll_interval(scenes))
    return 'stopped'
