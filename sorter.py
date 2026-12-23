"""「分拣吧！管礼员」：礼盒进入黄色区域时按对应的键（J/K/L=三个收货口，空格=违禁品）"""
import os, time
import cv2, numpy as np
from common import Game, Stop, RES, u

X0, X1, Y0, Y1 = 130, 915, 335, 435                                      # 传送带范围（1280x720 坐标）
ZONE = 700                                                               # 礼盒中心过了这里才能投
VK = {'J': 0x4A, 'K': 0x4B, 'L': 0x4C, ' ': 0x20}
BELT = cv2.imdecode(np.fromfile(os.path.join(RES, 'sorter_belt.png'), np.uint8), 1).astype(np.int16)

_t = np.load(os.path.join(RES, 'sorter_tpl.npz'))
TPL = {n: _t[f't{k}'] for k, n in enumerate(_t['names'].tolist())}        # X=违禁品 B=礼盒上的图案 G=礼盒形状 S=收货口牌子


def best(img, kind):
    """和某一类模板比，返回 (名字, 相似度)"""
    return max(((n[1:].rstrip('0123456789'), float(cv2.matchTemplate(img, t, cv2.TM_CCOEFF_NORMED).max())) for n, t in TPL.items() if n[0] == kind), key=lambda q: q[1])


def boxes(i):
    """传送带上的礼盒：[(中心x, 宽, HSV中位数, 图)]，从右到左"""
    b = i[Y0:Y1, X0:X1]; d = (np.abs(b.astype(np.int16) - BELT).max(2) > 45).astype(np.uint8)
    d = cv2.morphologyEx(cv2.morphologyEx(d, cv2.MORPH_OPEN, np.ones((3, 3))), cv2.MORPH_CLOSE, np.ones((9, 9)))
    n, _, st, c = cv2.connectedComponentsWithStats(d); h = cv2.cvtColor(b, cv2.COLOR_BGR2HSV); o = []
    for k in range(1, n):
        x, y, w, hh, a = st[k]
        if a < 900 or y + hh < 52: continue                                  # 后者是换规则时飞过的图标
        m = d[y:y + hh, x:x + w] > 0; cx = int(c[k][0])
        o.append((X0 + cx, w, np.median(h[y:y + hh, x:x + w][m], 0).astype(int).tolist(), b[:, max(0, cx - 50):cx + 50].copy()))
    return sorted(o, key=lambda t: -t[0])


def by_color(img):
    """只看礼盒上半部分（下半部分会贴图案）：红盒身、绿盒子的盒身和橙丝带、白盒子的蓝丝带，哪个多算哪个"""
    h = cv2.cvtColor(img[22:56, 24:76], cv2.COLOR_BGR2HSV).reshape(-1, 3).astype(int); H, S, V = h.T
    n = {'红': ((H > 168) | (H < 5)) & (S > 110) & (V > 170), '绿': ((H > 31) & (H < 48) & (S > 140) | (H > 9) & (H < 23) & (S > 160)) & (V > 150), '白': (H > 88) & (H < 105) & (S > 70) & (V > 150)}
    c, v = max(((k, float(m.mean())) for k, m in n.items()), key=lambda q: q[1]); return (c if v > .06 else None), v


SIGN = ((980, 258), (992, 361), (1002, 458))                              # 三个收货口的图标，从上到下是 J K L，中途会换位置


def signs_color(i):
    h = cv2.cvtColor(i[230:490, 950:1030], cv2.COLOR_BGR2HSV); o = []
    for x, y in SIGN:
        p = h[y - 242:y - 218, x - 962:x - 938].reshape(-1, 3).astype(int)
        g = ((p[:, 0] > 28) & (p[:, 0] < 50) & (p[:, 1] > 120) & (p[:, 2] > 120)).mean(); r = (((p[:, 0] > 170) | (p[:, 0] < 6)) & (p[:, 1] > 100) & (p[:, 2] > 150)).mean()
        o.append('绿' if g > .3 else '红' if r > .2 else '白')
    return o if len(set(o)) == 3 else None


def signs(i):
    """三个收货口现在各收什么；看不清（被动画挡住、正在换位）返回 None"""
    r = [best(i[y - 20:y + 24, x - 20:x + 52], 'S') for x, y in SIGN]
    if len({n for n, v in r}) == 3 and min(v for n, v in r) > .7: return [n for n, v in r]
    if max(v for n, v in r) < .7: return signs_color(i)


def classify(img, w, hsv, sg):
    if w > 80 or ( 20 <= hsv[0] <= 29 and 60 <= hsv[1] <= 90 and hsv[2] > 210): return '炫彩', 1.   # 周围有金光
    if min(img.shape[:2]) < 60: return None, 0.
    n, v = best(img, 'X')
    if v > .6: return '违禁品', v
    if sg[0] in ('红', '绿', '白'): c, v = by_color(img); return c or '违禁品', v
    if sg[0] in ('圆', '方', '星'): return best(img, 'G')
    n, v = best(img[30:88, 25:75], 'B'); return (n, v) if v > .5 else ('违禁品', v)


class Bot:
    def __init__(s, g, level='1'): s.g, s.level = g, level

    def press(s, k):
        if s.g.watch: return
        sc = u.MapVirtualKeyW(VK[k], 0); u.keybd_event(VK[k], sc, 0, 0); time.sleep(.04); u.keybd_event(VK[k], sc, 2, 0)

    def small(s): return cv2.resize(s.g.grab(), (1280, 720), interpolation=cv2.INTER_AREA)

    def ended(s, i):
        """0=没结束 1=普通关卡的结算弹窗 2=无尽模式的结算页"""
        if i[300:420, 420:560].mean() > 225 and i[640:700, 200:1000].mean() < 110: return 1
        return 2 if i[260:420, 740:860].mean() > 225 and i[260:420, 1060:1170].mean() > 225 else 0

    def run(s, games):
        g = s.g; g.log('等待开局…（按 End 停止）')
        for n in range(games):
            while s.ended(i := s.small()) or not signs(i): g.sleep(.2)
            e = s.play()
            if n + 1 < games: g.click(*((1513, 1167) if e == 1 else (1666, 1163))); g.sleep(2)               # 重新开始 / 下一关

    def play(s):
        g = s.g; g.rec_start(); k = 0; last = 0; sg = None; snap = 0
        while True:
            i = s.small()
            if e := s.ended(i): break
            if time.time() - snap > 1: g.save(i, 'f'); snap = time.time()
            now = signs(i)
            if now and now != sg: g.log('收货口', now); sg = now
            z = [b for b in boxes(i) if b[0] >= ZONE]
            if z and time.time() > last and sg and (now or z[0][0] > 840):
                x, w, hsv, img = z[0]; name, v = classify(img, w, hsv, sg)
                if name is None: continue
                key = {'炫彩': 'J', '违禁品': ' '}.get(name) or 'JKL'[sg.index(name)]
                s.press(key); k += 1; last = time.time() + (.18 if name == '炫彩' else .3)
                g.log(f'#{k} x={x} 宽{w} hsv{hsv} 相似{v:.2f} -> {name} {key}'); g.save(img, f'{k:03d}_{name}')
        g.sleep(2); big = g.grab(); g.save(cv2.resize(big, (1280, 720)), '结算')
        import ocr; g.log('一局结束，得分', ocr.line(big[640:800, 1000:1560] if e == 1 else big[620:760, 1740:2060])[0]); g.rec_stop(); return e
