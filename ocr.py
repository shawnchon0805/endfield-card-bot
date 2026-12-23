"""文字识别（RapidOCR，本地运行）。line() 读一小块单行文字，page() 读整块区域。"""
import logging, re
import cv2, numpy as np
_o = None
def _eng():
    global _o
    if _o is None:
        from rapidocr import RapidOCR
        _o = RapidOCR(params={'Global.log_level': 'critical'})
    return _o
def warmup(): line(np.full((40, 120, 3), 255, np.uint8))
def line(img):
    r = _eng()(img, use_det=False, use_cls=False, use_rec=True)
    return (r.txts[0], float(r.scores[0])) if r.txts else ('', 0.)
def num(img):
    """读一个整数，读不出返回 None"""
    t, s = line(img); t = t.translate(str.maketrans('OoIlSB', '001158')); m = re.search(r'-?\d+', t)
    return int(m.group()) if m and s > .5 else None
def page(img, x=0, y=0, scale=1.):
    """返回 [(文字, 左, 上, 右, 下)]，坐标加上偏移 (x, y)"""
    q = img if scale == 1 else cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    r = _eng()(q, use_det=True, use_cls=False, use_rec=True)
    if getattr(r, 'boxes', None) is None: return []
    return [(t, *(b[:, 0].min() / scale + x, b[:, 1].min() / scale + y, b[:, 0].max() / scale + x, b[:, 1].max() / scale + y)) for t, b in zip(r.txts, r.boxes)]
