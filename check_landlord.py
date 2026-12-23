"""离线回归：用自己录下的对局截图核对识牌。python check_landlord.py <logs 目录>"""
import glob, os, re, sys
import cv2, numpy as np
import cards, landlord as l
def rd(f): return cv2.imdecode(np.fromfile(f, np.uint8), 1)
for h in (1440, 1080, 900, 720):
    ok = bad = 0; res = []
    for d in glob.glob(os.path.join(sys.argv[1], '*')):
        try: log = open(d + '/log.txt', encoding='utf-8').read()
        except OSError: continue
        hands = [(int(float(t)), n, L, R, H) for t, n, L, R, H in re.findall(r'(?m)^\s*([\d.]+) #(\d+) 剩.*? 左\[(.*?)\] 右\[(.*?)\] 手\[(.*?)\]', log)]
        for t, n, L, R, H in hands:
            for f in [q for q in glob.glob(f'{d}/*_t{n}.jpg') if abs(int(os.path.basename(q)[:4]) - t) <= 2]:
                i = rd(f)
                if h != 1440: i = cv2.resize(cv2.resize(i, (h * 16 // 9, h), interpolation=cv2.INTER_AREA), (2560, 1440), interpolation=cv2.INTER_CUBIC)
                k = [l.st(cards.read(i, q)) for q in (cards.HAND, cards.LEFT, cards.RIGHT)]
                if k == [H, L, R] and l.button(i) == 'play' and l.warlord(i) >= 0: ok += 1
                else: bad += 1; print(h, f[-22:], k, [H, L, R], l.button(i)) if bad < 4 else 0
        for f in glob.glob(f'{d}/*_result.jpg'):
            w = l.Bot.result(None, rd(f)); res.append((w, re.findall('对局结束 (.)', log)))
    print(h, 'ok', ok, 'bad', bad)
print(res)
