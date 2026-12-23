"""环带斗牌（三人斗地主）：看屏 -> 求解 -> 选牌核对 -> 出牌。"""
import os, subprocess, time
import cv2
import cards
from cards import HAND, LEFT, RIGHT, TOP, S
from common import NOWIN, RES, px as _px

ORD = 'RB2AKQJT9876543'
def px(img, x, y): return _px(img, x * S, y * S)
def st(q): return ''.join(sorted((c[0] for c in q), key=ORD.index))
def is_bomb(m): return m == 'BR' or len(m) == 4 and len(set(m)) == 1
def minus(a, b):
    a = list(a)
    for c in b:
        if c in a: a.remove(c)
    return ''.join(a)


def button(img):
    """右下按钮：coup（夺权）/ play（出牌）/ None"""
    P = [px(img, x, 768) for x in (1110, 1340, 1390, 1440)]
    if all(g > r + 25 and g > b + 40 and g > 120 for r, g, b in P): return 'coup'
    if all(abs(r - g) < 40 and r > b + 50 and g > 70 for r, g, b in P): return 'play'


def cannot(img): r, g, b = px(img, 100, 768); return r > 200 and g > 130 and r > b + 70   # 橙色“要不起”


def warlord(img):
    """绿色军阀徽章在谁那里：0 自己 1 左 2 右"""
    for seat, (x, y) in enumerate(((673, 652), (262, 458), (1158, 458))):
        r, g, b = px(img, x, y)
        if g > 150 and g > r + 25 and g > b + 40: return seat
    return -1


def solve(*a):
    r = subprocess.run([os.path.join(RES, 'ddz.exe'), *map(str, a)], capture_output=True, encoding='utf-8', creationflags=NOWIN, timeout=15)
    return r.stdout.strip()


def choose(r, bomb_margin):
    """求解器输出 -> 要出的牌；炸弹胜率差得不多时优先（有任务）"""
    L = r.split('\n'); mv = L[0].split()[1]
    opt = [(q[0], float(q[1].rstrip('%'))) for q in (l.split() for l in L[1:]) if len(q) > 1]
    for m, p in opt:
        if is_bomb(m) and p >= opt[0][1] - bomb_margin: return m
    return mv


class Bot:
    def __init__(s, g, coup=43, ms=1000, bomb_margin=2):
        s.g, s.coup, s.ms, s.margin = g, coup, ms, bomb_margin; s.reset()

    def reset(s):
        s.seen = ''; s.n = [17, 17, 17]; s.w = -1; s.known = ''; s.turn = 0
        s.mine = None; s.prev = None; s.acted = False; s.bad = 0; s.bombed = False

    def stable(s, tmax=2.5):
        """连续两帧识别一致才采用"""
        p = None; t = time.time()
        while True:
            i = s.g.grab(); H, L, R, T = (cards.read(i, q) for q in (HAND, LEFT, RIGHT, TOP)); k = [st(H), st(L), st(R), st(T)]
            bad = max([c[3] for c in H + L + R], default=0) > .16
            if k == p and not bad and (k[0] or cannot(i)) or time.time() - t > tmax: return i, H, k
            p = k; s.g.sleep(.12)

    def play(s, H, mv, img):
        g = s.g; want = list(mv); pts = []
        for r, x, y, _ in H:
            if r in want: want.remove(r); pts.append((x, y))
        if want: raise RuntimeError(f'手牌里找不到 {want}')
        def raised(i):
            """选中的牌会抬起约 30 像素：用原字形上下匹配，看它移到了哪里"""
            up = set()
            for _, x, y, _ in H:
                x0, y0 = int(x) - 14, int(y)
                r = cv2.matchTemplate(i[y0 - 45:y0 + 60, x0:x0 + 29], img[y0:y0 + 50, x0:x0 + 29], cv2.TM_CCOEFF_NORMED)[:, 0]
                if 45 - int(r.argmax()) > 15: up.add(round(x))
            return up
        for x, y in pts: g.click(x + 6, 612 * S)
        target = {round(x) for x, _ in pts}
        for _ in range(4):
            g.sleep(.45); up = raised(g.grab()); t = time.time()
            while time.time() - t < 2:                          # 等抬牌动画结束
                g.sleep(.15); q = raised(g.grab())
                if q == up: break
                up = q
            if up == target or g.watch: break
            g.log('  选牌修正', sorted(up ^ target))
            for x in up ^ target: g.click(x + 6, 612 * S)
        g.click(1270 * S, 749 * S)

    def passturn(s):
        for _ in range(4):
            s.g.click(228 * S, 749 * S); t = time.time()
            while time.time() - t < 1.2:
                if not button(s.g.grab()): return
                s.g.sleep(.08)

    def result(s, i):
        """结算页：自己的卡片固定在最左边，黄色=胜；不是结算页返回 None"""
        r, g, b = px(i, 1400, 768)
        if not (r > 200 and g > 190 and b < 150): return None
        if cards.read(i, HAND): return None
        c = i[int(184 * S):int(212 * S), int(300 * S):int(336 * S)].astype(int)     # “自己”的黄色标记
        return bool(((c[:, :, 2] > 200) & (c[:, :, 1] > 180) & (c[:, :, 0] < 90)).mean() > .25)

    def game(s):
        """打完一局，返回是否获胜；超时返回 None"""
        g = s.g; s.reset(); last = time.time(); g.log('等待对局…（按 End 停止）')
        while True:
            img = g.grab(); b = button(img)
            if s.turn and (w := s.result(img)) is not None:
                w = None
                for _ in range(6):                                 # 等结算动画放完
                    g.sleep(1.5); img = g.grab(); q = s.result(img)
                    if q is not None and q == w: break
                    w = q
                g.save(img, 'result')
                g.log('对局结束', '胜' if w else '负', '军阀' if s.w == 0 else '拓荒者'); return bool(w)
            if not b:
                if time.time() - last > 300: g.save(img, 'idle'); g.log('5 分钟没有轮到我，停止'); return None
                g.sleep(.1); continue
            img, H, (hand, L, R, T) = s.stable(); b = button(img)
            if not b: continue
            if b == 'coup':
                if len(hand) != 17: g.sleep(.3); continue
                g.rec_start(); r = solve(0, -1, hand, '17,17,17', '-', -1, '-', '-', 400); g.log('手牌', hand, r); g.save(img, 'coup')
                p = float(r.split('当军阀胜率')[1].split('%')[0]); yes = p >= s.coup
                g.log('夺权' if yes else '放弃夺权'); g.click((1270 if yes else 228) * S, 749 * S); g.sleep(1.5); last = time.time(); continue
            if len(T) != 3: g.sleep(.3); continue                  # 大厅、结算页也有黄色按钮：必须看到三张底牌
            if s.w < 0:
                g.rec_start()
                for _ in range(20):
                    if warlord(img) >= 0: break
                    g.sleep(.1); img = g.grab()
                s.w = warlord(img)
                if s.w < 0: continue
                s.n[s.w] = 20; s.known = T if s.w else ''; g.log('军阀座位', s.w, '底牌', T)
            if hand and s.mine and minus(hand, s.mine) and s.bad < 5:   # 手牌只会变少，多出来说明读错了
                g.log('  手牌读数异常，重读', hand); s.bad += 1; g.save(img, 'badhand'); g.sleep(.4); continue
            s.bad = 0; again = False
            if hand:                                               # 自己出过的牌按手牌差值对账，超时托管也不会漏
                if s.mine: s.seen += minus(s.mine, hand)
                again = hand == s.mine and s.acted and (L, R) == s.prev; s.mine = hand
            if not again:
                for seat, c in ((1, L), (2, R)):
                    s.seen += c; s.n[seat] -= len(c)
                    if seat == s.w: s.known = minus(s.known, c)
                s.turn += 1
            else: g.log('  同一回合重试')
            s.prev = (L, R); s.acted = False; own, lm = (2, R) if R else (1, L) if L else (-1, '')
            if cannot(img): g.log(f'#{s.turn} 左[{L}] 右[{R}] 要不起'); s.passturn(); last = time.time(); continue
            s.n[0] = len(hand); r = solve(0, s.w, hand, ','.join(map(str, s.n)), s.seen or '-', own, lm or '-', s.known or '-', s.ms)
            g.log(f'#{s.turn} 剩{s.n} 左[{L}] 右[{R}] 手[{hand}] ->', r.replace('\n', ' |')); g.save(img, f't{s.turn}')
            if not r.startswith('BEST'):
                g.log('求解失败，改用游戏自带的提示'); g.click(1014 * S, 749 * S); g.sleep(.5); g.click(1270 * S, 749 * S); s.acted = True; g.sleep(1); continue
            mv = choose(r, s.margin)
            if mv == 'PASS': s.passturn(); last = time.time(); continue
            s.play(H, mv, img); s.acted = True; g.sleep(.6)
            if button(g.grab()) == 'play': g.log('出牌似乎没成功，重试')
            elif is_bomb(mv): s.bombed = True
            g.sleep(.3); last = time.time()

    def run(s, games):
        res = []
        for k in range(games):
            try: w = s.game()
            finally: s.g.rec_stop()
            if w is None: break
            res.append(w); s.g.log(f'战绩 {sum(res)} 胜 {len(res) - sum(res)} 负')
            if k + 1 < games: s.g.sleep(1.5); s.g.click(1280 * S, 747 * S); s.g.sleep(3)
        return res
