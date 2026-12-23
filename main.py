"""入口。不带参数打开窗口；带参数走命令行：
python main.py landlord --games 3 [--watch] [--record]"""
import argparse, sys, threading
import common


def make(mode, g, a):
    if mode == 'landlord':
        import landlord; return landlord.Bot(g, a.coup, a.ms, a.bomb)
    if mode == 'sorter':
        import sorter; return sorter.Bot(g)
    import darkjack; return darkjack.Bot(g)


def work(mode, g, a, done=lambda: None):
    try: make(mode, g, a).run(a.games)
    except common.Stop: g.log('已停止')
    except Exception as e:
        import traceback; g.log('出错了：', e); g.log(traceback.format_exc())
    finally: g.rec_stop(); done()


def parser():
    p = argparse.ArgumentParser()
    p.add_argument('mode', nargs='?', choices=['landlord', 'darkjack', 'sorter']); p.add_argument('--games', type=int, default=1)
    p.add_argument('--coup', type=float, default=43, help='预计胜率达到多少就夺权'); p.add_argument('--ms', type=int, default=1000, help='每手思考毫秒数')
    p.add_argument('--bomb', type=float, default=2, help='炸弹胜率低多少个百分点以内仍优先出'); p.add_argument('--watch', action='store_true'); p.add_argument('--record', action='store_true')
    return p


if __name__ == '__main__':
    a = parser().parse_args()
    if not a.mode:
        import gui; gui.run(); sys.exit()
    try: sys.stdout.reconfigure(encoding='utf-8')
    except Exception: pass
    if not common.single_instance(): sys.exit('已经有一个在运行')
    g = common.Game(a.mode, lambda s: print(s, flush=True), a.watch, a.record); work(a.mode, g, a)
