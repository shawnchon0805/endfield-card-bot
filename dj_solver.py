"""巫数乱斗的计算：抽还是停。只有第一名不扣萝卜，爆牌和垫底一样扣，所以目标是“成为第一”的概率最大。
牌值：2-10 按点数，J/Q/K=10，A=1 或 11。自己的牌库内容是公开的，可以逐张精确推演。"""
from collections import Counter
from functools import lru_cache
RANKS = ['A', '2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K']
def pip(r): return 1 if r == 'A' else 10 if r in 'JQK' else int(r)
def is_num(r): return r not in ('A', 'J', 'Q', 'K')
def best(h, a, L):
    """h：A 全按 1 算的点数；a：A 的张数；L：上限"""
    while a and h + 10 <= L: h += 10; a -= 1
    return h


@lru_cache(None)
def chase(h, soft, L, x):
    """对手（牌库未知，按标准牌估计）从 h 点抽到超过 x 且不爆的概率"""
    p = h + 10 if soft and h + 10 <= L else h
    if p > L: return 0.
    if p > x: return 1.
    return sum(chase(h + pip(r), soft or r == 'A', L, x) for r in RANKS) / 13


def rival(o, x):
    """对手最终点数严格高于 x 的概率。o = dict(p, L, state)；state: 'stand' / 'bust' / 'play'"""
    if o['state'] == 'bust' or o['p'] > o['L']: return 0.
    if o['state'] == 'stand': return float(o['p'] > x)
    if o['p'] > x: return .93                                        # 已经领先，偶尔会继续抽爆
    if x >= o['L']: return .03                                       # 只能靠祝福翻盘
    return .85 * chase(o['p'], False, o['L'], x)                      # 不是每个人都会追到底


class Rules:
    """已买祝福对每次抽牌的影响，由说明文字解析（见 darkjack.parse_boon）"""
    def __init__(s, dL=0, num_pts=0, big_L=0, suit_L=None, suit_B=None, knot=False, elegy=False, tyrant=False):
        s.dL, s.num_pts, s.big_L, s.suit_L, s.suit_B, s.knot, s.elegy, s.tyrant = dL, num_pts, big_L, suit_L or {}, suit_B or {}, knot, elegy, tyrant


def decide(deck, P, L, bonus, hand, rivals, R=None, depth=5):
    """deck: [(点数, 花色)] 没抽的牌；hand: 手里的点数；P/L/bonus 是屏幕读数。返回 (抽的胜率, 停的胜率, 抽一张的爆牌率)"""
    R = R or Rules(); a = sum(r == 'A' for r in hand); h0 = sum(pip(r) for r in hand)
    off = P - best(h0, a, L)                                          # 祝福带来的、牌面看不出的点数
    if off % 10 == 0 and off < 0: off = 0; h = P; a = 0
    else: h = h0 + off
    cards = [(pip(r), r == 'A', (R.big_L if is_num(r) and pip(r) >= 8 else 0) + R.suit_L.get(q, 0) + R.dL, R.num_pts if is_num(r) else 0, R.suit_B.get(q, 0)) for r, q in deck]
    kinds = sorted(set(cards)); cnt = tuple(Counter(cards)[k] for k in kinds)

    @lru_cache(None)
    def win(x):
        w = 1.
        for o in rivals: w *= 1 - rival(o, x)
        return w

    def stand(h, a, L, b): return win(best(h, a, L) + b)

    @lru_cache(None)
    def draw(cnt, h, a, L, b, ins, d):
        n = sum(cnt)
        if not n: return 0.
        t = 0.
        for i, c in enumerate(cnt):
            if not c: continue
            v, ace, dl, extra, db = kinds[i]; h2, a2, L2, b2, in2 = h + v + extra, a + ace, L + dl, b + db, ins
            if h2 > L2:
                if ins & 4 and h2 - L2 >= 9: L2 += 10; in2 ^= 4                             # 暴君：超出 9 点以上时上限 +10
            if h2 > L2:
                if ins & 1: h2, a2, in2 = h2 - L2, 0, in2 ^ 1                                # 命结：点数变成超出上限的部分，接着抽
                elif ins & 2 and h2 <= 24: h2, a2, in2 = 21, 0, in2 ^ 2
                else: continue
            s = stand(h2, a2, L2, b2)
            if d > 1 and s < .999:
                s = max(s, draw(cnt[:i] + (c - 1,) + cnt[i + 1:], h2, a2, L2, b2, in2, d - 1))
            t += c * s
        return t / n

    ins = (1 if R.knot else 0) | (2 if R.elegy else 0) | (4 if R.tyrant else 0)
    n = len(cards); bust = sum(h + v + e > L + dl for v, _, dl, e, _ in cards) / n if n else 1.
    return draw(cnt, h, a, L, bonus, ins, depth if len(kinds) > 9 else 7), stand(h, a, L, bonus), bust


if __name__ == '__main__':                                            # 自检
    import time
    d = [(r, 's') for r in ('A', '7', 'J', '9', 'J', 'K', '7', 'A')]
    st = lambda p: dict(p=p, L=21, state='stand'); pl = lambda p: dict(p=p, L=21, state='play')
    t = time.time(); r = decide(d, 18, 21, 0, ['A', '7'], [pl(15), pl(15), pl(14)]); print('软18', r, round(time.time() - t, 2)); assert r[2] == 0
    r = decide(d[:3] + d[4:], 17, 21, 0, ['A', '7', '9'], [st(15), st(18), st(14)]); print('17 落后 18', r); assert r[0] > r[1] == 0
    r = decide(d, 20, 21, 0, ['K', 'Q'], [st(15), st(18), pl(12)]); print('20', r); assert r[1] > r[0]
    r = decide(d, 11, 25, 3, ['A'], [dict(p=24, L=21, state='bust'), dict(p=20, L=17, state='bust'), pl(13)]); print('11', r); assert r[0] > r[1]
    t = time.time(); r = decide([(q, 's') for q in RANKS + ['2', '3']], 20, 46, 0, ['K', 'Q'], [pl(15)] * 3, Rules(dL=-5, num_pts=10, knot=True)); print('大上限', r, round(time.time() - t, 2))
