"""窗口界面（tkinter）"""
import os, queue, threading, tkinter as tk
from tkinter import ttk, messagebox
import common, main

HELP = {'landlord': '先在游戏里进入「环带斗牌」的对局（训练或匹配），程序看到牌桌就会开始打。',
        'darkjack': '先在游戏里进入「巫数乱斗」的对局（训练或匹配），程序看到牌桌就会开始打。',
        'sorter': '先在游戏里打开活动「分拣吧！管礼员」并进入一关（第一次要先点完新手提示），程序会自动按键分拣。'}


class App:
    def __init__(s, root):
        s.root, s.q, s.game = root, queue.Queue(), None
        root.title('终末地牌局助手'); root.geometry('700x460'); root.minsize(520, 360)
        f = ttk.Frame(root, padding=12); f.pack(fill='both', expand=True)
        r = ttk.Frame(f); r.pack(fill='x')
        s.mode = tk.StringVar(value='landlord')
        for v, t in (('landlord', '环带斗牌'), ('darkjack', '巫数乱斗'), ('sorter', '分拣礼盒')): ttk.Radiobutton(r, text=t, value=v, variable=s.mode, command=s.tip).pack(side='left', padx=(0, 14))
        ttk.Label(r, text='连打局数').pack(side='left'); s.n = tk.IntVar(value=1); ttk.Spinbox(r, from_=1, to=50, width=4, textvariable=s.n).pack(side='left', padx=(4, 14))
        s.rec = tk.BooleanVar(); ttk.Checkbutton(r, text='录像（需要 ffmpeg）', variable=s.rec).pack(side='left')
        s.watch = tk.BooleanVar(); ttk.Checkbutton(r, text='只看不动', variable=s.watch).pack(side='left', padx=8)
        s.hint = ttk.Label(f, wraplength=600, foreground='#555'); s.hint.pack(fill='x', pady=8); s.tip()
        r = ttk.Frame(f); r.pack(fill='x')
        s.go = ttk.Button(r, text='开始', command=s.start); s.go.pack(side='left')
        s.no = ttk.Button(r, text='停止（End）', command=s.stop, state='disabled'); s.no.pack(side='left', padx=8)
        ttk.Button(r, text='打开日志文件夹', command=s.logs).pack(side='left')
        s.box = tk.Text(f, state='disabled', wrap='word', font=('Microsoft YaHei UI', 9)); s.box.pack(fill='both', expand=True, pady=(10, 0))
        s.put('自动操作可能违反游戏用户协议，有被处罚的风险，请自行决定是否使用。')
        if not common.is_admin(): s.put('提示：没有管理员权限，点击可能对游戏无效。请右键“以管理员身份运行”。')
        root.protocol('WM_DELETE_WINDOW', s.close); s.poll()

    def tip(s): s.hint.config(text=HELP[s.mode.get()])
    def logs(s): d = os.path.join(common.HOME, 'logs'); os.makedirs(d, exist_ok=True); os.startfile(d)
    def put(s, t):
        s.box.config(state='normal'); s.box.insert('end', t + '\n'); s.box.see('end'); s.box.config(state='disabled')

    def start(s):
        try: n = max(1, s.n.get())
        except tk.TclError: messagebox.showerror('局数不对', '连打局数要填数字'); return
        a = main.parser().parse_args([s.mode.get(), '--games', str(n)])
        s.game = common.Game(a.mode, s.q.put, s.watch.get(), s.rec.get())
        s.go.config(state='disabled'); s.no.config(state='normal')
        threading.Thread(target=main.work, args=(a.mode, s.game, a, lambda: s.q.put(None)), daemon=True).start()

    def stop(s):
        if s.game: s.game.stop_flag.set()

    def poll(s):
        try:
            while True:
                t = s.q.get_nowait()
                if t is None: s.go.config(state='normal'); s.no.config(state='disabled'); s.game = None
                else: s.put(t)
        except queue.Empty: pass
        s.root.after(100, s.poll)

    def close(s):
        if s.game: s.game.stop_flag.set(); s.game.rec_stop()
        s.root.destroy()


def run():
    root = tk.Tk()
    if not common.single_instance(): root.withdraw(); messagebox.showinfo('终末地牌局助手', '程序已经在运行了'); return
    App(root); root.mainloop()
