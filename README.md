# stellar-music 🎼

**星海引擎（Stellar Engine）** —— 把一套完整的「史诗太空风」音乐生产流程封装成一个 AI 技能 + 一个单文件引擎。
你只需要写一份纯文本的 **星谱（`.star`）**：旋律、和弦、配器层、鼓与推子；引擎自动完成和弦配声、纯数学合成、编曲、混音、卷积混响、母带，并导出 **WAV / MP3 / MIDI**。

- 引擎：Python 单文件 2424 行，仅依赖 `numpy` + `scipy` + `soundfile`（MP3 需要系统 `ffmpeg`，没有也能出 WAV/MIDI）
- 不采样、不联网、不调用任何模型：所有声音由数学合成实时生成
- 既可以当 **AI Agent 技能**用（`SKILL.md` 在仓库根目录，可直接被技能宿主加载/通过 URL 添加），也可以纯命令行使用

## 试听

| 曲目 | 时长 | 说明 |
|---|---|---|
| [Stellar_Odyssey.mp3](samples/Stellar_Odyssey.mp3) | 3:37 | 《星海远征》完整版（84 小节，10 段，D 小调 → F 大调），-14.1 LUFS |
| [First_Spark.mp3](samples/First_Spark.mp3) | 0:42 | 《星火初燃》最小示例（16 小节），7 秒渲染完 |

## 快速开始

```bash
pip install numpy scipy soundfile            # 可选：ffmpeg 用于导出 MP3
python scripts/stellar_engine.py assets/minimal_demo.star -o out   # 约 7 秒
python scripts/stellar_engine.py assets/stellar_odyssey.star -o out # 约 45 秒
# 选项：--no-mp3  --no-midi  --stems（额外输出 12 条总线（含钢琴）分轨）  -q
```

## 星谱长什么样

```
@bpm 96
@bars 84
melody A { D5:1.5 F5:0.5 A5:2 | Bb5:1 A5:1 F5:2 | ... }

section theme1a 24 8 {
  chords Dm Bb F C Dm Bb Gm A
  impact bar=24 beat=0 gain=0.52 crash=0.55
  braam bar=24 beat=0 pitch=D2 dur=4.0 gain=0.17 bright=0.62
  theme A seg=0-8 inst=strings gain=0.215 cutoff=3700
  theme A seg=0-8 inst=horn semis=-12 gain=0.155
  ost div=16 gain=0.061:0.0715 cutoff=3050:3225
  bass pattern=drive gain=0.235:0.256 cutoff=285
  drums groove=1 crash=0,4 crash_gain=0.125
  brass from=0 to=7 beat=0 dur=1.9 gain=0.058 bright=0.58 swell=0.15
}

automation { 0:-3.5 8.0:-4.4 ... 84:-2.5 }
```

- 15 种层指令（`pad choir sub subpulse brass ost oststack harp bass drums heart hats chime shimmer highnote theme`）+ 16 种事件指令（`bell hit fill roll groove impact braam riser rev whoosh wind shimmer stab subhit subdrone`）
- 和弦符号自动配声（bass / 6 音 pad / 4 音 arp / 4 音 choir），支持 25 种和弦性质与 `/低音`
- `a:b` 线性渐变、`sweep=` 滤波扫频、`automation` 全局推子曲线
- 引擎自带中文报错定位（`文件:行号: 原因`），渲染时打印总线 RMS 诊断、分段 RMS、LUFS / LRA / 真峰值

完整语法见 [references/score-syntax.md](references/score-syntax.md)。

## 作为技能使用

- **豆包客户端**：左下「插件 · 技能 · 伙伴」→「技能」→「添加技能」→ 上传技能（选择由本仓库打包的 `.zip` 技能包，内含根目录 `SKILL.md`），或选择「通过 URL 创建」直接填本仓库地址。
- **其他支持 SKILL.md 的 Agent**：把整个仓库复制到你的 skills 目录（目录名 `stellar-music`）即可。
- 触发语示例：「写一首太空史诗风的曲子」「帮我生成一段配乐」「用星海引擎作曲」。

## 仓库结构

```
stellar-music/
├── SKILL.md                    技能主文件：触发描述 + 6 步工作流 + 史诗太空风作曲配方
├── scripts/stellar_engine.py   单文件引擎（解析 → 乐理 → 合成 → 编曲 → 混音 → 母带 → 导出 + CLI）
├── references/score-syntax.md  星谱语法完整参考与参数默认值
├── assets/minimal_demo.star    16 小节最小模板
├── assets/stellar_odyssey.star 84 小节完整示范星谱
└── samples/                    两份渲染成品 MP3
```

## 引擎流程

| 步骤 | 做什么 |
|---|---|
| ① 解析 | `@` 全局指令、`melody`、`voice`、`section`（和弦时间线 + 层/事件）、`automation`；逐行校验 |
| ② 乐理 | 和弦符号 → 自动 voicing：bass 1 音、pad 6 音、arp 4 音、choir 4 音 |
| ③ 合成 | 失谐多声部振荡器、弦乐/圆号/小号/合唱共振峰/竖琴/钟琴/braam/铺底/贝斯/固定音型、整套鼓组、冲击/上升/反向吊镲/风/闪烁高音 |
| ④ 编曲 | 层随和弦时间线铺开，`a:b` 渐变；事件按绝对小节落位；时间偏移与声像随机化 |
| ⑤ 混音 | 12 条总线（含钢琴） → 乒乓延迟 → 静态增益 + 高通 → FFT 卷积混响 → 求和 |
| ⑥ 母带导出 | 倾斜 EQ → 推子自动化 → 粘合压缩 → 软限幅（-2.3 dBFS）→ 淡出 → 24-bit WAV / 320k MP3 / Type-1 MIDI |

## 回归对照

同一首 84 小节《星海远征》星谱，引擎渲染结果与手写编曲版对齐：

| 指标 | 手写编曲版 | 引擎（只读 `.star`） |
|---|---|---|
| 时长 / 综合响度 | 217.50 s / -14.1 LUFS | 217.50 s / -14.1 LUFS |
| LRA / 真峰值 | 10.7 LU / -1.0 dBTP | 10.5 LU / -1.2 dBTP |
| 采样峰值 | -2.30 dBFS | -2.30 dBFS |

## License

[MIT](LICENSE)