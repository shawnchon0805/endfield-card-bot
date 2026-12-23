"""两个模式共用：找游戏窗口、截屏、点击、热键、日志、录像。
所有坐标都以 2560x1440 为基准，截图和点击会按实际窗口大小换算（只支持 16:9）。"""
import ctypes, ctypes.wintypes as wt, datetime, os, shutil, socket, subprocess, sys, threading, time
import cv2, mss, numpy as np

u = ctypes.windll.user32
k32 = ctypes.windll.kernel32
try: ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception: pass
u.GetForegroundWindow.restype = wt.HWND
k32.OpenProcess.restype = wt.HANDLE
k32.CloseHandle.argtypes = [wt.HANDLE]
k32.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
for f in (u.GetWindowThreadProcessId, u.GetClientRect, u.ClientToScreen): f.argtypes = None
W, H = 2560, 1440
NOWIN = 0x08000000
RES = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))                       # 只读资源
HOME = os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) else os.path.dirname(os.path.abspath(__file__))   # 日志写在程序旁边


class Stop(Exception): pass


def exe_of(hwnd):
    p = wt.DWORD(); u.GetWindowThreadProcessId(wt.HWND(hwnd), ctypes.byref(p))
    q = k32.OpenProcess(0x1000, False, p.value)
    if not q: return ''
    n = wt.DWORD(512); b = ctypes.create_unicode_buffer(512)
    k32.QueryFullProcessImageNameW(q, 0, b, ctypes.byref(n)); k32.CloseHandle(q); return b.value


def game_window():
    out = []
    def f(h, _):
        if u.IsWindowVisible(wt.HWND(h)) and exe_of(h).lower().endswith('endfield.exe'): out.append(h)
        return True
    P = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM); u.EnumWindows(P(f), 0); return out[0] if out else None


def focus_game():
    """把游戏切到最前面。Windows 只允许前台程序切窗口，所以先临时接到前台线程上"""
    h = game_window()
    if not h: return False
    H = wt.HWND(h)
    if u.IsIconic(H): u.ShowWindow(H, 9)
    me = k32.GetCurrentThreadId(); fg = u.GetWindowThreadProcessId(wt.HWND(u.GetForegroundWindow()), None)
    u.AttachThreadInput(me, fg, True); u.BringWindowToTop(H); u.SetForegroundWindow(H); u.AttachThreadInput(me, fg, False)
    return True


def is_admin():
    try: return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception: return False


class Game:
    """一次运行：窗口、日志目录、停止标志"""
    def __init__(s, mode, emit=print, watch=False, record=False):
        s.mode, s.emit, s.watch, s.want_rec = mode, emit, watch, record
        s.stop_flag = threading.Event(); s.t0 = time.time(); s.sct = None; s.rec = None
        s.dir = os.path.join(HOME, 'logs', f'{datetime.datetime.now():%m%d_%H%M%S}_{mode}'); os.makedirs(s.dir, exist_ok=True)
        u.GetAsyncKeyState(0x23)                                      # 清掉之前按过的 End

    def log(s, *a):
        t = f'{time.time() - s.t0:7.1f} ' + ' '.join(map(str, a)); s.emit(t)
        with open(os.path.join(s.dir, 'log.txt'), 'a', encoding='utf-8') as f: f.write(t + '\n')

    def save(s, img, name):                                           # imwrite 不支持中文路径
        ok, b = cv2.imencode('.jpg', img)
        if ok: b.tofile(os.path.join(s.dir, f'{int(time.time() - s.t0):04d}_{name}.jpg'))

    def check(s):
        if s.stop_flag.is_set(): raise Stop
        if u.GetAsyncKeyState(0x23) & 0x8001: s.log('按下 End，停止'); raise Stop

    def sleep(s, t):
        e = time.time() + t
        while (r := e - time.time()) > 0: s.check(); time.sleep(min(r, .05))

    def front(s): return exe_of(u.GetForegroundWindow()).lower().endswith(('endfield.exe', 'arknights endfield\\platformprocess.exe'))   # 后者是活动网页窗口

    def rect(s):
        """游戏窗口在屏幕上的位置；游戏不在最前面就切回去（按 End 可停）"""
        t = time.time(); told = False
        while not s.front():
            if not told: s.log('游戏不在最前面，切回去'); told = True
            if not focus_game() and time.time() - t > 60: raise RuntimeError('找不到游戏窗口')
            s.sleep(.6)
        h = u.GetForegroundWindow(); r = wt.RECT(); p = wt.POINT(0, 0)
        u.GetClientRect(wt.HWND(h), ctypes.byref(r)); u.ClientToScreen(wt.HWND(h), ctypes.byref(p))
        if r.right < 640 or abs(r.right / max(r.bottom, 1) - 16 / 9) > .02: raise RuntimeError(f'游戏画面是 {r.right}x{r.bottom}，需要 16:9')
        return p.x, p.y, r.right, r.bottom

    def grab(s):
        s.check(); x, y, w, h = s.rect()
        if s.sct is None: s.sct = mss.MSS()                            # mss 只能在创建它的线程里用
        i = np.array(s.sct.grab({'left': x, 'top': y, 'width': w, 'height': h}))[:, :, :3]
        return i if (w, h) == (W, H) else cv2.resize(i, (W, H), interpolation=cv2.INTER_AREA if w > W else cv2.INTER_CUBIC)

    def click(s, x, y):
        s.check()
        if s.watch: s.log('  （只看不动）点击', int(x), int(y)); return
        X, Y, w, h = s.rect()
        u.SetCursorPos(int(X + x * w / W), int(Y + y * h / H)); time.sleep(.05)
        u.mouse_event(2, 0, 0, 0, 0); time.sleep(.06); u.mouse_event(4, 0, 0, 0, 0); time.sleep(.05)

    # ---- 录像：需要电脑上有 ffmpeg，只录游戏画面 ----
    def rec_start(s):
        if not s.want_rec or s.rec: return
        ff = shutil.which('ffmpeg')
        if not ff: s.log('没找到 ffmpeg，这局不录像'); s.want_rec = False; return
        d = os.path.join(os.environ['USERPROFILE'], 'Videos', '终末地牌局'); os.makedirs(d, exist_ok=True)
        x, y, w, h = s.rect(); w, h = w & ~1, h & ~1
        src = f'ddagrab=output_idx=0:framerate=30:offset_x={x}:offset_y={y}:video_size={w}x{h}'
        out = os.path.join(d, f'{datetime.datetime.now():%Y%m%d_%H%M%S}_{s.mode}.mkv')
        for vf, enc in ((src, ['-c:v', 'h264_nvenc', '-cq', '27']),
                        (src + ',hwdownload,format=bgra', ['-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '26', '-pix_fmt', 'yuv420p'])):
            p = subprocess.Popen([ff, '-hide_banner', '-loglevel', 'quiet', '-y', '-f', 'lavfi', '-i', vf, *enc, out], stdin=subprocess.PIPE, creationflags=NOWIN)
            time.sleep(1.2)
            if p.poll() is None: s.rec = p; s.log('录像', out); return
        s.log('录像启动失败，继续打牌'); s.want_rec = False

    def rec_stop(s):
        if not s.rec: return
        try: s.rec.communicate(b'q', timeout=8)
        except Exception: s.rec.kill()
        s.rec = None


def px(img, x, y):
    """(x,y) 附近 5x5 的平均 RGB"""
    x, y = int(x), int(y); return [int(v) for v in img[y - 2:y + 3, x - 2:x + 3].reshape(-1, 3).mean(0)][::-1]


_lk = None
def single_instance():
    global _lk
    _lk = socket.socket()
    try: _lk.bind(('127.0.0.1', 47113)); return True
    except OSError: return False
