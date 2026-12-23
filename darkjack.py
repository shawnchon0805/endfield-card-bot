"""巫数乱斗：看牌桌和牌库 -> 算抽/停 -> 商店选购。坐标基于 2560x1440。"""
import re, time
import cv2, numpy as np
import ocr
from common import px
from dj_solver import RANKS, Rules, decide, is_num, pip

SEAT = {  # 点数框、上限文字、额外点数标签、停牌/爆牌标签（中心 x, y, 半宽, 半高）
    '我': ((1278, 854, 60, 38), (1278, 934, 125, 22), (1356, 806, 40, 20), (1280, 1101, 100, 28)),
    '左': ((1041, 674, 56, 36), (1040, 744, 120, 20), (1115, 633, 40, 18), (765, 686, 100, 28)),
    '右': ((1515, 674, 56, 36), (1521, 744, 120, 20), (1589, 633, 40, 18), (1790, 686, 100, 28)),
    '上': ((1278, 472, 54, 34), (1279, 535, 112, 18), (1344, 438, 40, 18), (1280, 333, 100, 28))}
SLOTX = [618, 1034, 1453, 1872, 2291]                                 # 商店五个货位的中心
SUITS = {'♠': 538, '♦': 684, '♣': 830, '♥': 976}                       # 牌库页四行点数字形的中心 y
GO = (2262, 1310)                                                     # 右下按钮：抽牌 / 购买 / 确认选择
def cut(i, b): return i[b[1] - b[3]:b[1] + b[3], b[0] - b[2]:b[0] + b[2]]


def deciding(i):
    r, g, b = px(i, 2300, 1378); R, G, B = px(i, 60, 1395)
    return r > 180 and g > 165 and b < 100 and B > 180 and R < 100


def table(i):
    """四家的点数、上限、额外点数、状态"""
    out = {}
    for k, (p, l, b, s) in SEAT.items():
        c = cut(i, s).reshape(-1, 3).astype(int); B, G, R = c[:, 0], c[:, 1], c[:, 2]
        pink = ((R > 200) & (G < 90) & (B > 80)).mean(); blue = ((B > 190) & (R < 90) & (G > 90) & (G < 190)).mean()
        tag = cut(i, b); hx = tag.max(2)
        bonus = ocr.num(tag) if (hx < 45).mean() > .3 and (tag.min(2) > 200).mean() > .04 else 0
        out[k] = dict(p=ocr.num(cut(i, p)), L=limit(cut(i, l)), b=bonus or 0, state='bust' if pink > .3 else 'stand' if blue > .3 else 'play')
    return out


def limit(c):
    """“点数上限21”：前四个字读全了，后面的数字才可信"""
    m = re.search(r'上限(-?\d+)$', ocr.line(c)[0].replace(' ', '')); return int(m[1]) if m else None


def norm(t):
    """识别结果 -> 点数"""
    t = t.strip().upper().replace('O', '0').replace('I', '1').replace('L', '1')
    t = {'1O': '10', '0': 'Q', '1': 'J', '】': 'J', ']': 'J', '」': 'J', '丁': 'J', '4A': 'A', '^': 'A', 'Λ': 'A', '入': 'A', '了': '7', '?': '7', 'S': '5', 'Z': '2', 'G': '6', 'B': '8', 'T': '7'}.get(t, t)
    return t if t in RANKS else None


def library(i):
    """牌库页：返回 (没抽的牌, 手里的牌, 读不出的格子)"""
    left, hand, bad = [], [], []
    for s, y in SUITS.items():
        x = 1032
        while x < 2380:
            face = float(np.percentile(i[y - 18:y + 18, x + 62:x + 90].max(2), 75))   # 点数右边的空白：没抽=白，抽走=灰，没有牌=深色
            if face < 95: break
            white = face > 205
            g = i[y - 26:y + 26, x - 4:x + 58]
            t, sc = ocr.line(cv2.resize(g, None, fx=1.5, fy=1.5, interpolation=cv2.INTER_CUBIC)); r = norm(t)
            if r: (left if white else hand).append((r, s))
            else: bad.append((s, x, t))
            x += 106.6; x = round(x)
    return left, hand, bad


# ---------- 祝福：直接解析说明文字 ----------
def parse_boon(name, d, deck=()):
    """返回 (估值, 对抽牌的影响)。估值大致是“每轮相当于多几点”。"""
    d = re.sub(r'\s', '', d).replace('＋', '+').replace('－', '-'); v = 0.; fx = {}
    pickit = re.search(r'选择(一|1)[种个]花色', d)
    n = max(len(deck), 1); suit = {q: sum(s == q for _, s in deck) / n if deck else .25 for q in '♠♦♣♥'}
    names = {'黑桃': '♠', '方片': '♦', '方块': '♦', '梅花': '♣', '红桃': '♥'}
    big = sum(is_num(r) and pip(r) >= 8 for r, _ in deck) / n if deck else .23
    for seg in re.split(r'。|；|;|(?=抽牌时|抽牌导致|结算时|每轮开始时|进入巫术商店|获得该祝福时)', d):
        up = sum(int(x) for x in re.findall(r'点数上限\+(\d+)', seg)) - sum(int(x) for x in re.findall(r'点数上限-(\d+)', seg))
        bo = sum(int(x) for x in re.findall(r'额外点数\+(\d+)', seg)); ge = sum(int(x or y) for x, y in re.findall(r'金块\+(\d+)|获得(\d+)巫术金块', seg)) - sum(int(x) for x in re.findall(r'金块-(\d+)', seg))
        su = [q for w, q in names.items() if w in seg]; k = 1.
        if '只有肖像' in seg: k = .1
        elif pickit and '该花色' in seg:
            k = (3. if '抽到' in seg else max(n, 10) / 2) * max(suit.values())
        elif '抽牌时' in seg:
            k = 3.
            if su: k *= sum(suit[q] for q in su); [fx.setdefault('suit_L', {}).__setitem__(q, up) for q in su if up]; [fx.setdefault('suit_B', {}).__setitem__(q, bo) for q in su if bo]
            elif '爆牌' in seg: k = .35
            elif re.search(r'(≥|大于等于|不小于)8|8点', seg): k *= big; fx['big_L'] = up
            elif '数字牌' in seg and (m := re.search(r'你的点数\+(\d+)', seg)): fx['num_pts'] = int(m[1])
            elif re.search(r'若|如果|连续|相同|仅', seg): k *= .3
            elif up: fx['dL'] = up
        elif re.search(r'每有1种花色', seg): k = 2.5
        elif re.search(r'每有|每(\d)张', seg):
            m = re.search(r'每有?(\d+)张', seg); k = (max(n, 10) - (3 if '未抽' in seg else 0)) / int(m[1]) if m else 2
            if '手牌' in seg: k = .7
            if su: k *= sum(suit[q] for q in su)
        elif '结算时' in seg and re.search(r'若|如果', seg): k = .25
        v += k * (up + bo) + .12 * k * ge
    if '爆牌' in d and (m := re.search(r'超出\D*≥?(\d+)点?.*上限\+(\d+)', d)): fx['tyrant'] = True; v = 2.5
    elif '爆牌' in d and '超出' in d: fx['knot'] = True; v += 6
    elif '爆牌' in d and '24' in d: fx['elegy'] = True; v += 5
    elif '爆牌' in d and '恢复' in d: fx['revive'] = True; v += 1.5
    elif '爆牌' in d: v += 1.5
    if fx.get('num_pts'): v += 1
    if '手牌' in d and '弃' in d: v = min(v, 0)                                  # 只能留 3 张牌：打法变了，不买
    if '无法获得' in d or '不再获得' in d: v *= .8
    return v, fx


def item_value(name, d, deck):
    """非祝福商品（牌包、变化）的估值"""
    if '点数上限' in d or '额外点数' in d: return None
    if '随机查看' not in d and '查看' not in d: return None
    if '花色' in d or '♠' in d: return .2
    if re.search(r'2.{0,3}6|小', d + name): return 1.2
    return .5


class Bot:
    def __init__(s, g): s.g = g; s.reset(); ocr.warmup()

    def reset(s):
        s.rules = {}; s.deck = []; s.bought = []; s.turns = 0; s.tried = set(); s.shop_done = False; s.refreshed = 0; s.lim = {}; s.known = {}; s.noslot = set(); s.used = False; s.lastp = 0

    def rule(s):
        R = Rules()
        for fx in s.rules.values():
            R.dL += fx.get('dL', 0); R.num_pts += fx.get('num_pts', 0); R.big_L += fx.get('big_L', 0); R.knot |= fx.get('knot', False); R.elegy |= fx.get('elegy', False); R.tyrant |= fx.get('tyrant', False)
            for k in ('suit_L', 'suit_B'):
                for q, n in fx.get(k, {}).items(): getattr(R, k)[q] = getattr(R, k).get(q, 0) + n
        return R

    def on_library(s, i): return '玩家信' in ocr.line(i[36:80, 60:220])[0]

    def read_library(s):
        g = s.g
        for _ in range(2):
            g.click(1885, 1250); t = time.time()
            while time.time() - t < 1.6:
                g.sleep(.15); i = g.grab()
                if s.on_library(i):
                    g.sleep(.25); i = g.grab(); q = library(i); s.back(); return i, q
        return None, None

    def back(s):
        """关掉牌库页：确认还在这一页才按 Esc，避免误开“离场”"""
        import ctypes; u = ctypes.windll.user32
        for _ in range(3):
            if not s.on_library(s.g.grab()): return
            if s.g.watch or not s.g.front(): return
            u.keybd_event(0x1B, 1, 0, 0); time.sleep(.05); u.keybd_event(0x1B, 1, 2, 0); s.g.sleep(.7)

    def turn(s, i):
        g = s.g; T = table(i); me = T['我']; s.turns += 1; s.shop_done = False
        for k, v in T.items():                                           # 倒计时提示条会挡住上限，用上一次的
            if v['L'] is None: v['L'] = s.lim.get(k)
            else: s.lim[k] = v['L']
        s.tried.clear(); s.refreshed = 0
        if me['p'] is None or me['L'] is None: g.log('点数读不出，重试', T); g.save(i, 'badtable'); g.sleep(.4); return
        li, q = s.read_library()
        if q: left, hand, bad = q; s.deck = left + hand
        else: left, hand, bad = [(r, '♠') for r in RANKS], [], ['没打开牌库']
        if bad: g.log('  牌库有读不出的牌', bad); (g.save(li, 'badlib') if li is not None else None)
        riv = [dict(p=v['p'] + v['b'], L=v['L'] + v['b'], state=v['state']) for k, v in T.items() if k != '我' and v['p'] is not None and v['L'] is not None]
        if len(hand) < 2: s.used = False
        elif me['p'] < s.lastp - 11: s.used = True                       # 点数突然变小：命结这轮已经用掉
        s.lastp = me['p']; R = s.rule(); R.knot &= not s.used
        t = time.time(); d, st, bust = decide(left, me['p'], me['L'], me['b'], [r for r, _ in hand], riv, R)
        yes = d > st + .005 or (st < .05 and d >= st - .01 and any(f.get('revive') for f in s.rules.values())) or (not riv and me['p'] < me['L'] - 5)
        g.log(f"我 {me['p']}+{me['b']}/{me['L']} 手{[r for r, _ in hand]} 牌库剩{len(left)}", '对手', ' '.join(f"{o['p']}/{o['L']}{ {'stand': '停', 'bust': '爆', 'play': ''}[o['state']]}" for o in riv), f'抽 {d:.0%} 停 {st:.0%} 爆牌率 {bust:.0%} -> {"抽牌" if yes else "停牌"} ({time.time() - t:.2f}s)')
        g.save(i, 'turn')
        for _ in range(3):
            g.click(*(GO if yes else (290, 1362))); g.sleep(.9)
            if not deciding(g.grab()): break

    def shop(s, i):
        """买一件就返回，由主循环重新读商店"""
        g = s.g; W = ocr.page(i[700:1040, 420:2500], 420, 700, .6); best = None; items = []
        gold = ocr.num(i[30:82, 2250:2405]); gold = 0 if gold is None else gold; slots = ocr.line(i[1250:1310, 372:470])[0]; m = re.match(r'(\d)\s*/', slots + '/'); full = bool(m) and int(m[1]) >= 4
        for n, cx in enumerate(SLOTX):
            w = sorted((q for q in W if abs((q[1] + q[3]) / 2 - cx) < 200 and q[1] > cx - 200 and q[3] < cx + 205), key=lambda q: (round(q[2] / 14), q[1]))
            name = next((q[0] for q in w if 715 < (q[2] + q[4]) / 2 < 775), '')
            if not name: continue
            d = ''.join(q[0] for q in w if (q[2] + q[4]) / 2 >= 775 and q[4] < 968)
            price = ocr.num(i[952:1012, cx + 92:cx + 170]); tag = i[428:468, cx + 105:cx + 203].astype(int)
            half = ((tag[:, :, 2] > 190) & (tag[:, :, 1] > 160) & (tag[:, :, 0] < 90)).mean() > .3                             # 首件半价：原价划掉后跟在后面，只取第一位
            if price is None: price = 6
            elif half and price > 9: price = int(str(price)[0])
            red = price > gold
            v, fx = item_value(name, d, s.deck), None
            boon = v is None
            if boon: v, fx = parse_boon(name, d, s.deck)
            if boon and full and name in s.noslot: v = 0            # 满 4 个后只有“不占位”的还能买，点一下看按钮就知道
            if name not in s.known: s.known[name] = d; g.log('  新商品', name, '|', d)
            items.append(f'{name}={v:.1f}/{price}')
            if red or (n, name) in s.tried: continue
            if v >= (1.5 if boon else 1.) and (best is None or v > best[0]): best = (v, n, name, d, fx)
        g.log('商店 金块', gold, '祝福', slots, ' '.join(items)); g.save(i, 'shop')
        cost = ocr.num(i[180:228, 1915:1968])
        if cost is not None and s.refreshed < 3 and (cost == 0 and (not best or best[0] < 3.5) or not best and gold >= cost + 6):
            s.refreshed += 1; s.tried.clear(); g.log('  刷新', cost); g.click(1895, 205); g.sleep(2); return
        if best:
            v, n, name, d, fx = best; s.tried.add((n, name)); g.click(SLOTX[n], 940); g.sleep(.6)
            w = ocr.line(g.grab()[1275:1345, 2230:2490])[0]
            if '购买' not in w or '无法' in w: g.log('  买不了', name, w); s.noslot.add(name); return
            g.click(*GO); g.sleep(1.8); g.log('  买了', name, '|', d); s.bought.append(name)
            if fx: s.rules[name] = fx
            return
        s.shop_done = True; g.log('  结束购买'); g.click(2300, 205)

    def pick(s, i):
        """牌包 / 变化：选一张牌再确认"""
        g = s.g; W = ocr.page(i[230:1000, 560:2360], 560, 230, .5); g.save(i, 'pick')
        if '花色' in ''.join(q[0] for q in ocr.page(i[70:140, 640:920], 640, 70)):        # 祝福要求选一种花色：选牌库里最多的
            n = {q: sum(z == q for _, z in s.deck) for q in '♠♥♣♦'}; q = max(n, key=n.get); g.log('选花色', q, n)
            g.click(dict(zip('♠♥♣♦', (604, 1055, 1503, 1954)))[q], 860); g.sleep(.6); g.click(*GO); g.sleep(1.8); return
        change = any('变' in q[0] for q in ocr.page(i[180:420, 0:760], 0, 180, .6))
        c = [(norm(q[0]), (q[1] + q[3]) / 2, (q[2] + q[4]) / 2) for q in W if norm(q[0]) and q[4] - q[2] > 40]
        order = ['K', 'Q', 'J', '10', '9', '8', '7', '6', '5', '4', '3', '2', 'A'] if change else ['A', '2', '3', '4', '5', '6', '7', '8', '9', '10', 'K', 'Q', 'J']
        if c: r, x, y = min(c, key=lambda q: order.index(q[0])); x += 30; y += 90
        else: r, x, y = '?', 1278, 740
        g.log('选牌', [q[0] for q in c], '->', r); g.click(x, y); g.sleep(.6); g.click(*GO); g.sleep(1.8)

    def game(s):
        g = s.g; s.reset(); last = time.time(); g.log('等待对局…（按 End 停止）'); seen = 0
        while True:
            i = g.grab()
            if deciding(i): g.rec_start(); s.turn(i); last = time.time(); continue
            word = ocr.line(i[1275:1345, 2230:2490])[0]
            if '再来' in word and s.turns:
                g.sleep(2.5); i = g.grab(); g.save(i, 'result'); w = s.result(i); g.log('对局结束，第', w or '?', '名'); return w or 0
            if '商品' in word or '购买' in word:
                if not s.shop_done: g.sleep(.5); s.shop(g.grab())
                last = time.time()
            elif '确认' in word: g.sleep(.4); s.pick(g.grab()); last = time.time()
            elif time.time() - last > 240: g.save(i, 'idle'); g.log('4 分钟没有轮到我，停止'); return None
            g.sleep(.35)

    def result(s, i):
        m = re.search(r'[1-4]', ocr.line(i[460:570, 560:720])[0]); return int(m[0]) if m else None

    def run(s, games):
        res = []
        for k in range(games):
            try: w = s.game()
            finally: s.g.rec_stop()
            if w is None: break
            res.append(w); s.g.log('已打', len(res), '局，名次', res)
            if k + 1 < games: s.g.sleep(1.5); s.g.click(2250, 1313); s.g.sleep(3)
        return res
