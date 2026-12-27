"""Identify controls and localize the expanded map against filmed terrain outlines."""
from collections import Counter
from dataclasses import dataclass
import base64
import json
from pathlib import Path

import cv2
import numpy as np


DUNGEONS = {"水果剧团": "fruit", "挑战十二生肖": "zodiac", "史莱姆居地": "clip7", "十八铜人阵": "clip2"}
from duo_trail import NAMES, Trail, arrow
from duo_lobby import same_owner
from duo_coords import Coordinates
DUNGEONS.update(NAMES)

MAP_X, MAP_Y = 562, 129
# World coordinates to pixels in the stitched map for each recording.
ATLAS_SCALE = {
    'fruit': (.032783,168.406,.032932,90.519),
    'zodiac': (.03243545,219.78858,.03170403,156.91839),
    'clip2': (.04924846,219.66370,.04891589,94.67924),
    'clip7': (.02910393,226.11900,.02831247,149.07278),
}


def atlas_point(key,pos):
    sx,ox,sy,oy = ATLAS_SCALE[key]
    return round(pos[0]*sx+ox), round(pos[1]*sy+oy)


def atlas_world(key,point):
    sx,ox,sy,oy = ATLAS_SCALE[key]
    return round((point[0]-ox)/sx), round((point[1]-oy)/sy)


def fruit_atlas_point(pos):
    return atlas_point('fruit',pos)


@dataclass(frozen=True)
class Action:
    name: str
    point: tuple = (0, 0)


def peak(image, pattern):
    if any(x < y for x, y in zip(image.shape[:2], pattern.shape[:2])):
        return 0., (0, 0)
    scores = cv2.matchTemplate(image, pattern, cv2.TM_CCOEFF_NORMED)
    _, score, _, point = cv2.minMaxLoc(scores)
    return score, point


def outline(image):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    return cv2.Canny(cv2.GaussianBlur(gray, (3, 3), 0), 10, 28)


def map_origin(atlas, image):
    """Vote across separated map patches; moving arrows and characters are outliers."""
    if atlas is None:
        return None
    local = outline(image[129:338, 562:765])
    votes = Counter()
    for y in (3, 59, 115, 159):
        for x in (4, 56, 104, 148):
            patch = local[y:y+43, x:x+46]
            if cv2.countNonZero(patch) < 45:
                continue
            scores = cv2.matchTemplate(atlas, patch, cv2.TM_CCORR_NORMED)
            _, score, _, (u, v) = cv2.minMaxLoc(scores)
            if score >= .52:
                votes[u-x, v-y] += 1
    candidates = []
    for u, v in votes:
        cluster = [(x, y) for (x, y), n in votes.items() for _ in range(n)
                   if max(abs(x-u), abs(y-v)) <= 2]
        candidates.append((len(cluster), tuple(int(round(z)) for z in np.median(cluster, axis=0))))
    candidates.sort(reverse=True)
    if not candidates or candidates[0][0] < 3:
        return None
    n, best = candidates[0]
    if any(count >= n-1 and np.linalg.norm(np.subtract(best, pos)) > 6 for count, pos in candidates[1:]):
        return None
    return best


class Vision:
    def __init__(self, dungeon):
        data = json.loads(Path(__file__).with_name('duo_profiles.json').read_text(encoding='utf8'))
        self.key = DUNGEONS[dungeon]
        routes,paths=data.pop('routes'),data.pop('paths')
        self.trail=Trail(self.key) if self.key in NAMES.values() else None
        self.route=self.trail.routes if self.trail else routes[self.key]
        self.path=paths.get(self.key,[])
        if not self.trail:
            party_file = Path(__file__).with_name('duo_trails')/'party.json'
            self.map_flag = np.asarray(json.loads(party_file.read_text())['flag'], bool)
        if self.trail:
            data.update(self.trail.profile['patterns'])
            data.update(self.trail.party['patterns'])
        data.update(json.loads((Path(__file__).with_name('duo_trails')/'public_lobby.json').read_text()))
        data.update(json.loads((Path(__file__).with_name('duo_trails')/'instance_ui.json').read_text()))
        data.update(json.loads((Path(__file__).with_name('duo_trails')/'battle_ui.json').read_text()))
        data.update(json.loads((Path(__file__).with_name('duo_trails')/'catalog_captions.json').read_text()))
        self.coords = self.trail.ocr if self.trail else Coordinates()
        self.patterns = {}
        for name, (box, encoded) in data.items():
            if name.endswith('_atlas') and name != self.key + '_atlas':
                continue
            flags = cv2.IMREAD_COLOR if box else cv2.IMREAD_GRAYSCALE
            self.patterns[name] = box, cv2.imdecode(np.frombuffer(base64.b64decode(encoded), np.uint8), flags)
        self.atlas = None if self.trail else self.patterns[self.key+'_atlas'][1]

    def find(self, im, name, region=None, threshold=.81):
        box, template = self.patterns[name]
        if region is None:
            x, y, u, v = box
            region = (max(0, x-12), max(0, y-9), min(800, u+12), min(448, v+9))
        x, y, u, v = region
        score, (px, py) = peak(im[y:v, x:u], template)
        if score < threshold:
            return None
        h, w = template.shape[:2]
        return x+px+w//2, y+py+h//2

    def host_waiting(self, im):
        return all(self.find(im, control) for control in
                   ('owner_badge', 'host_start_label', 'emptyrow'))

    def room_title_conflict(self, im):
        # Four recorded profiles have a room-title template. For the remaining
        # profiles the matched public-list row and both rosters are the evidence.
        selected=self.key+'_roomname'
        if selected in self.patterns and self.find(im,selected,threshold=.86):
            return False
        return any(name!=selected and name.endswith('_roomname') and
                   self.find(im,name,threshold=.88) for name in self.patterns)

    def room_row(self, im, host):
        matches = []
        for y in (134, 173, 212, 252, 291, 330, 369):
            if not same_owner(host, im, y):
                continue
            region = (182, y-14, 231, y+15)
            public = any(self.find(im, label, region, .84) for label in
                         ('public_type', 'public_type_compact'))
            if public and self.find(im, self.key+'_rowname', (293,y-15,416,y+17), .78):
                matches.append(self.find(im, 'plus', (638,y-15,674,y+15)))
        return matches[0] if len(matches) == 1 else None

    def create_button(self, im):
        button = self.find(im, 'create')
        if button:
            return button
        # The cursor can cover the caption. Both blue ends must remain visible.
        left = self.find(im, 'create_left_edge', threshold=.88)
        right = self.find(im, 'create_right_edge', threshold=.88)
        if left and right and 73 <= right[0]-left[0] <= 86 and abs(left[1]-right[1]) <= 2:
            b, g, r = im[left[1], left[0]].astype(int)
            if b-r > 45 and b > g:
                return ((left[0]+right[0])//2, (left[1]+right[1])//2)
        return None

    def scene(self, im):
        has = lambda key: self.find(im, key) is not None
        if has('battle_info') and has('round_suffix'): return 'battle'
        if self.trail and has('idle_gesture'): return 'idle'
        if self.trail and has('success') and (has('rewardtext') or has('reward_label')): return 'settle'
        if has('reward') and has('rewardtext'):
            return 'settle'
        if has('skip') and has('storybox'):
            return 'dialog'
        if has('join'):
            return 'join_pin'
        if has('settings'):
            if has('checked_public'):return 'public_settings'
            if has('unchecked_public'):return 'private_settings'
            return 'unknown'
        if has('room'):
            return 'room'
        if has('detail') or has('detail_close') and has(self.key+'_detailname'):
            return 'detail' if has(self.key+'_detailname') and self.create_button(im) else 'other_detail'
        if has('list'):
            return 'list'
        if has('daily'):
            return 'daily'
        if has('catalog'):
            return 'catalog'
        if has('north_south_title') and self.find(im, 'port_daily', threshold=.75):
            return 'north_south'
        if has('beach_title') and self.find(im, 'port_daily', threshold=.75):
            return 'beach'
        if self.trail:
            if has('party_panel'): return 'party_panel'
            if has('battle'): return 'battle'
            if has('big') and has(self.key+'_bigtitle'): return 'map'
            if has(self.key+'_mapname') and not has('big'): return 'field'
            if has(self.key+'_fieldname') and not has('big') and self.trail.ocr.read(im,False):
                return 'field'
            if has('port') or has('port_big'): return 'port'
            return 'unknown'
        if (self.find(im, self.key+'_mapname', threshold=.86) and
            (has('instance_exit') or self.panel_unfolded_button(im) and self.coords.read(im, False))):
            return 'field'
        if has('big') and has(self.key+'_map_title'):
            return 'map'
        if has('battle') and has('battle_auto_label'):
            return 'battle'
        if has(self.key+'_fieldname'):
            if has('battle'):
                return 'battle'
            if has('big'):
                return 'map'
            if has(self.key+'_mapname'):
                return 'field'
        if not has('instance_exit') and (has('port') or has('port_big')):
            return 'port'
        return 'unknown'

    def destination(self, im, goal, used, position=None):
        origin = map_origin(self.atlas, im)
        if origin is None and position is not None:
            pointer = arrow(im, self.map_flag)
            if pointer is not None:
                x, y = atlas_point(self.key,position)
                origin = round(x+MAP_X-pointer[0]), round(y+MAP_Y-pointer[1])
        if origin is None:
            return None
        def screen(p):
            return p[0]-origin[0]+MAP_X, p[1]-origin[1]+MAP_Y
        def visible(p):
            x, y = screen(p)
            return 570 <= x <= 785 and 133 <= y <= 331 and (x<757 or y<261)
        if visible(goal):
            return Action('前往目标', screen(goal))
        options = [tuple(p) for p in self.path if visible(p) and tuple(p) not in used]
        if options:
            step = min(options, key=lambda p: np.linalg.norm(np.subtract(p, goal)))
            return Action('途经地图路点', screen(step)), step
        return None

    def panel_unfolded_button(self, im):
        # A right-facing arrow is positive evidence that the left panel is folded.
        return self.find(im, 'panel_unfold', (2,270,38,310), .89)

    def fold_button(self, im):
        return self.find(im, 'panel_fold', (2,270,38,310), .89)

    def npc(self, im, role=None, index=None, attempt=0):
        folded = self.panel_unfolded_button(im) is not None
        def clear(point):
            x, y = point
            if not (8 < x < 792 and 12 < y < 349):
                return False
            if (x < 172 and y < 106 or x > 675 and y < 131 or
                418 < x < 674 and y < 60 or x < 240 and y > 320):
                return False
            if 125 < y < 315 and (x < (35 if folded else 176) or 176 < x < 216 and y < 214):
                return False
            # The expanded quick menu occupies the right-hand side.
            if x > 535 and y > 184 and self.find(im, 'quick_menu_open'):
                return False
            return True

        # Quest marks float and change size with camera perspective. Compare the
        # yellow glyph and violet outline separately, excluding scenery colors.
        def masks(bgr):
            hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
            return (cv2.inRange(hsv,(17,85,175),(39,255,255)),
                    cv2.inRange(hsv,(129,62,72),(165,255,240)))
        gold, violet = masks(im)
        ref_gold, ref_violet = masks(self.patterns['quest'][1])
        candidates = []
        for contour in cv2.findContours(violet,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]:
            x,y,w,h = cv2.boundingRect(contour)
            if not (7 <= w <= 34 and 9 <= h <= 40):
                continue
            cx, cy = x+w//2, y+h//2
            if not clear((cx, cy)):
                continue
            # A small open contour may cover just the hook. Match the complete
            # question mark in a bounded search region around it.
            x0,y0=max(0,cx-24),max(0,cy-26)
            scores=[]
            for factor in (.72,.9,1.05,1.23,1.42):
                a,b=(cv2.resize(m,None,fx=factor,fy=factor,interpolation=cv2.INTER_NEAREST)
                     for m in (ref_gold,ref_violet))
                roi=(slice(y0,min(448,cy+30)),slice(x0,min(800,cx+27)))
                if min(gold[roi].shape[0]-a.shape[0],gold[roi].shape[1]-a.shape[1])<0:
                    continue
                maps=[cv2.matchTemplate(layer[roi],needle,cv2.TM_CCORR_NORMED)
                      for layer,needle in ((gold,a),(violet,b))]
                _,score,_,(u,v)=cv2.minMaxLoc(np.minimum(*maps))
                if score>.55:
                    scores.append((score,x0+u+a.shape[1]//2,y0+v+a.shape[0]//2,factor))
            if scores:
                score,mx,my,scale=max(scores)
                # Calibrate the body relative to the live marker. Retried clicks use
                # a different vertical band and are always computed from a fresh frame.
                band = (49, 56, 43)[min(attempt, 2)]
                point = (mx-round(2*scale), round(my+band*scale))
                if self.key == 'fruit':
                    roi = (max(0,mx-34), min(447,my+12), min(800,mx+35), min(448,my+100))
                    body = self.find(im, 'fruit_guard_body', roi, .83)
                    if body:
                        point = (body[0]-2, body[1]+(7,13,2)[min(attempt,2)])
                if clear(point):
                    candidates.append((score, point))
        if candidates:
            return max(candidates)[1]
        ref = f'{self.key}_npc_{role}_{index}'
        if ref in self.patterns:
            template = self.patterns[ref][1]
            best = (0., None)
            for scale in (.8,1.,1.2):
                needle = cv2.resize(template, None, fx=scale, fy=scale)
                score, (x,y) = peak(im[28:335,40:749], needle)
                point = (40+x+needle.shape[1]//2, 28+y+needle.shape[0]//2+min(attempt,2)*2)
                if clear(point) and score > best[0]:
                    best = (score,point)
            if best[0] >= .87:
                return best[1]
        if self.trail:
            for key,(box,needle) in self.patterns.items():
                if not key.startswith(self.key+'_sprite_'):continue
                score,(x,y)=peak(im[30:323,42:747],needle)
                pt=42+x+needle.shape[1]//2,30+y+needle.shape[0]//2
                if score>.84 and clear(pt):return pt
        return None


def matching_rosters(images, owner_frame=None):
    """Compare both nonempty names between the two clients, allowing a small UI shift."""
    main, guest = images
    offsets = []
    for top in (159, 205):
        # Compare the lower strokes. The toast overlays the cap line of the host
        # name, and its opacity changes while the guest control becomes active.
        source = owner_frame if top == 159 and owner_frame is not None else main
        ink = cv2.cvtColor(source[top:top+8,347:426], cv2.COLOR_BGR2GRAY)
        search = cv2.cvtColor(guest[top-7:top+15,335:438], cv2.COLOR_BGR2GRAY)
        if ink.std() < 14 or np.count_nonzero(ink > np.median(ink)+22) < 24:
            return False
        score, (x,y) = peak(search, ink)
        if score < .76:
            return False
        offsets.append((x,y))
    return dist_pixels(offsets[0], offsets[1]) <= 3


def dist_pixels(a, b):
    return max(abs(a[0]-b[0]), abs(a[1]-b[1]))
