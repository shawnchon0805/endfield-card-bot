"""环带斗牌识牌：把每张牌左上角的点数字形切出来，归一化后和模板比对。坐标基于 2560x1440。"""
import cv2, numpy as np, os, sys
HERE = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
S = 2560 / 1456
HAND = (330, 495, 1130, 660); LEFT = (440, 262, 725, 365); RIGHT = (735, 262, 1015, 365); TOP = (650, 45, 890, 155)
W, H = 24, 32

def crop(img, r):
    x0, y0, x1, y1 = [int(v * S) for v in r]
    return img[y0:y1, x0:x1], x0, y0

def glyphs(img, region):
    """返回 [(x中心, y顶, 归一化字形, 宽高比, 是否红, 是否小字形)]（全屏像素坐标）"""
    c, ox, oy = crop(img, region)
    white = (c.min(2) > 185).astype(np.uint8)
    white = cv2.morphologyEx(white, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
    n, _, st, _ = cv2.connectedComponentsWithStats(white)
    out = []
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if w < 75 or h < 85 or w < 100 and region is HAND: continue
        ch = 215 if region is HAND else 165 if region is TOP else 118       # 单张牌高
        gh = ch * .27                                                        # 字形约占牌高的 27%
        cov = (white[y:y + h, x:x + w].mean(1) > .5).argmax(); y += int(cov)      # 桌沿反光可能粘在牌的上方，取真正的牌顶
        if region is HAND: y = 915 - oy                                             # 手牌牌顶位置固定
        cx = np.flatnonzero(white[y:y + int(ch * .9), x:x + w].mean(0) > .55)           # 同理收紧左右边界
        if not len(cx): continue
        x, w = x + int(cx[0]), int(cx[-1] - cx[0]) + 1
        if w < 75: continue
        if white[y:y + int(ch * .9), x:x + w].mean() < .7 or white[y:, x:x + w].shape[0] < ch * .6: continue
        band = c[y:y + (70 if region is HAND else 39 if region is not TOP else int(ch * .42)), x:x + w]
        ink = (band[:, :, 1] < 135).astype(np.uint8)
        m, lab, gs, _ = cv2.connectedComponentsWithStats(ink)
        L = []
        for j in range(1, m):
            gx, gy, gw, g_h, ga = gs[j]
            if gy > ch * .13 or g_h < gh * .45 or (gx < 2 and gw < 8) or g_h > gh * 1.35 or gw > gh * 1.5 or gw < g_h * .2: continue
            if region is HAND and (gy > 16 or (g_h < 50 and gx > 40)): continue   # 手牌是正视图，字形顶边和高度固定
            if region in (LEFT, RIGHT) and gy > 10: continue                              # 牌间阴影从更低处开始
            col = band[lab == j].mean(0)
            L.append([gx, gy, gx + gw, gy + g_h, col[2] - col[1] > 50])
        L.sort(); k = 0; full = [g for g in L if g[3] - g[1] > gh * .75]
        while k < len(L):
            g = L[k]; small = g[3] - g[1] <= gh * .75
            if not small and k + 1 < len(L) and g[2] - g[0] < gh * .5 and L[k + 1][0] - g[2] < gh * .16 and L[k + 1][3] - L[k + 1][1] > gh * .75 and abs(L[k+1][1]-g[1]) < gh*.12:
                q = L[k + 1]                                                  # “1”+“0”
                g = [g[0], min(g[1], q[1]), q[2], max(g[3], q[3]), g[4]]; k += 1
            k += 1
            p = ink[g[1]:g[3], g[0]:g[2]].astype(np.float32)
            out.append((ox + x + (g[0] + g[2]) / 2, oy + y + g[1], cv2.resize(p, (W, H), interpolation=cv2.INTER_AREA), (g[2] - g[0]) / (g[3] - g[1]), g[4], small))
    out.sort(key=lambda g: g[0]); return out

_T = None
def templates():
    global _T
    if _T is None:
        d = np.load(os.path.join(HERE, 'landlord_tpl.npz')); _T = (d['g'], d['a'], [str(v) for v in d['r']])
    return _T

def read(img, region):
    """返回 [(点数, x, y, 匹配误差)]"""
    G, A, R = templates(); res = []
    for x, y, g, a, red, small in glyphs(img, region):
        if small: res.append(('R' if red else 'B', x, y, 0.)); continue
        e = ((G - g) ** 2).mean((1, 2)) + .25 * (A - a) ** 2
        i = int(e.argmin()); res.append((R[i], x, y, float(e[i])))
    # 牌间阴影偶尔会被切成假字形：误差大且紧贴另一张牌的丢掉
    return [c for c in res if not (c[3] > .2 and any(o is not c and o[3] < c[3] and abs(o[1] - c[1]) < 32 for o in res))]
