# 终末地牌局助手（Endfield Card Bot）

自动玩《明日方舟：终末地》的三个活动小游戏：

- **环带斗牌**：三人斗地主。用蒙特卡洛推演选牌，约 1 秒出一手
- **巫数乱斗**：四人比点数。读取自己牌库里剩下的牌，精确计算抽牌还是停牌，并自动选购祝福
- **分拣礼盒**（活动“分拣吧！管礼员”）：识别礼盒的颜色、地区图案、形状和违禁品，自动按键。收货口换位、无尽模式切换规则都会跟着变

只看屏幕画面、模拟鼠标键盘。**不读游戏内存、不改游戏文件、不碰网络数据。** 文字识别在本地运行，不上传任何内容。

> ⚠️ **风险自负。** 正式匹配的对手是真人，自动操作很可能违反游戏用户协议，有封号的可能，也会影响其他玩家的体验。建议只在**训练模式**里使用。本项目与游戏官方无关，仅供学习研究。

## 使用

1. 在 [Releases](../../releases) 下载压缩包，解压后运行 `EndfieldCardBot.exe`。它会请求管理员权限，因为游戏以管理员身份运行，否则点击无效
2. 游戏用 16:9 画面，全屏或无边框
3. 在游戏里进入一局，在窗口里选好模式，点“开始”。分拣礼盒第一次进关要先自己点完新手提示

运行时会自动把游戏切到最前面并占用鼠标。**按 `End` 随时停止。** 录像功能需要自己安装 [ffmpeg](https://ffmpeg.org/)，录像存到“视频\终末地牌局”，没有声音。

## 从源码运行

需要 Windows 10/11、Python 3.12、Visual Studio 的 C++ 工具。

```
pip install -r requirements.txt
build_solver.bat
python main.py                          打开窗口
python main.py landlord --games 3       命令行：环带斗牌连打 3 局
python main.py darkjack --watch         只看不点
python main.py sorter --games 3         分拣礼盒连打 3 局
```

打包：`pip install pyinstaller` 后运行 `build_app.bat`。

## 原理

| 文件 | 作用 |
|---|---|
| `common.py` | 找窗口、截屏、点击、End 停止、录像 |
| `cards.py` | 环带斗牌识牌：切出牌角的点数字形，和模板比对 |
| `ddz.cpp` | 斗地主求解器：随机分配对手的牌，多线程推演，逐轮淘汰差的出法 |
| `landlord.py` | 环带斗牌流程：夺权、记牌、选牌核对、出牌 |
| `ocr.py` | 本地文字识别（RapidOCR） |
| `dj_solver.py` | 巫数乱斗：枚举自己牌库的抽牌顺序，求成为第一名的概率 |
| `darkjack.py` | 巫数乱斗流程：读牌桌和牌库、解析祝福说明并估值、购买 |
| `sorter.py` | 分拣礼盒：从空传送带里找出礼盒，和模板比对，进入黄色区域就按键 |

祝福的估值是经验公式，不是胜率统计；少数祝福的效果没有计入推演。

## 已知限制

- 在 2560×1440 简体中文画面上开发。其他 16:9 分辨率只用缩放后的截图测过环带斗牌的识牌，没有实机测过
- 分拣礼盒的联机模式没有测过
- 屏幕上盖着别的浮窗时可能读错

## 许可证

[AGPL-3.0](LICENSE)。规则参考了 [endfield.wiki.gg](https://endfield.wiki.gg/wiki/Band_Uprising) 和 [endfieldhub.org](https://endfieldhub.org/guides/lucky-carrots-games-of-wonder-guide-darkjack-boons)。《明日方舟：终末地》的版权归其权利人所有。
