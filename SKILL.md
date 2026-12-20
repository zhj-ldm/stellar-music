---
name: stellar-music
description: 星海引擎（Stellar Engine）——用纯文本星谱（.star）写曲子并渲染成史诗太空风格音乐（WAV/MP3/MIDI）。你只需写旋律、和弦、配器层、鼓与推子自动化，引擎自动完成和弦自动配声、纯数学合成、编曲、混音、卷积混响、母带与导出。当用户要“写一首歌 / 写曲子 / 生成音乐 / 配乐 / BGM / 主题曲 / 片头曲”、要求太空、科幻、史诗（epic）、管弦或合成器风格音乐、要把一首曲子的流程做成可复用方式、提到“星海引擎 / 星谱 / .star / stellar_engine”时使用。
---

# 星海引擎作曲（stellar-music）

只写一份 `.star` 星谱文本，用 `scripts/stellar_engine.py` 渲染成音频。不要另写合成/混音代码。

- 语法详解与全部默认值：`references/score-syntax.md`（写谱前读 §2–6；不确定参数时查 §5 表格）
- 模板：`assets/minimal_demo.star`（16 小节最小可运行示例）；完整 84 小节示范：`assets/stellar_odyssey.star`
- 引擎：`scripts/stellar_engine.py`（单文件，依赖 Python ≥3.10 + numpy + scipy + soundfile；MP3 需要系统 ffmpeg，缺失时自动只出 WAV/MIDI）

## 工作流程

1. **拿需求**：曲名、风格（默认史诗太空管弦）、时长或小节数、BPM（太空史诗常用 90–100）、调性（默认 Dm→F 或 Am→C）。用户没说清也可先给合理默认直接做，做完说明参数。
2. **写星谱**（存到用户工作目录，如 `<项目>/<曲名>/scores/<slug>.star`）：
   - 顶部写 `@title @slug @bpm @bars @tail`，需要时加 `@reverb`、`@master`（默认已调好）。
   - `melody 名称 { 音名:拍数 ... }` 写旋律；`section 名称 起始小节 长度小节 { chords ...; 层/事件指令 }` 写段落，各 section 必须从 0 起无缝铺满 `@bars`。
   - 层指令（`pad choir sub subpulse brass ost oststack harp bass drums heart hats chime shimmer highnote theme`）随和弦时间线走，`from=/to=` 为相对本 section 的偏移小节，支持 `a:b` 渐变；事件指令（`bell hit fill roll groove impact braam riser rev whoosh wind shimmer stab subhit subdrone`）用绝对小节。
   - 末尾可加 `automation { 小节:dB ... }` 画全局动态弧线。
   - 写前对照 `assets/minimal_demo.star` 的写法，不要发明语法；`Dsus` 写成 `Dsus2`。
3. **准备环境并渲染**：
   ```bash
   PY=python3
   $PY -c "import numpy, scipy, soundfile" 2>/dev/null || { python3 -m venv .venv-music && .venv-music/bin/pip -q install numpy scipy soundfile && PY=.venv-music/bin/python; }
   $PY "<skill目录>/scripts/stellar_engine.py" <score.star> -o <输出目录>
   ```
   可选：`--no-mp3`、`--no-midi`、`--stems`（额外输出 11 条总线分轨）、`-q`。84 小节约 45 秒，16 小节约 7 秒。
4. **自检**：引擎对非法星谱给出 `曲谱错误：文件:行号: 原因`，按提示改后重跑。看输出里的「分段 RMS」是否呈预设动态阶梯、「综合响度」是否 ≈ -14 LUFS、「采样峰值」≈ -2.3 dBFS。若某段 RMS 偏离目标 ±2 dB 以上，调该段层增益或 `automation` 推子。
5. **交付**：用 `present_files` 交付 `<slug>.mp3`（首选试听）、`<slug>.wav`、`<slug>.mid`，以及星谱 `.star` 文件本身；回复里写清时长、BPM、调性、响度与试听建议，不贴冗长代码。
6. **迭代**：用户要改长度/速度/亮度/情绪时，直接改 `.star`（改 `@bpm`、段长、层增益/`bright`/`cutoff`、`automation`），重跑渲染即可。

## 史诗太空风作曲配方（默认方案）

1. **曲式模板**：`intro`（D 持续音 `subdrone` + `pad` 滤波渐亮 + `wind` + `shimmer` + 钟琴 `theme inst=bell` 预告）→ `awakening`（`harp` 琶音 + `heart` 心跳 kick + `choir oo` + `chime` 点音 + 小鼓滚奏）→ `ascent`（`ost div=8→16` 跳弓固定音型 + `bass pattern=8→drive` + 太鼓 + `brass` 长音 + 主题尾句预告）→ `theme1a`（主题首现：弦乐 + 圆号低八度）→ `theme1b`（全奏：弦乐叠八度 + 小号 + 合唱 + 钟琴）→ `bridge`（骤降留白：钟琴独奏主题 + `choir oo` + 两小节 `Asus→A` 属持续音蓄力：`subpulse` + `oststack` curve=1.4 + 逐拍太鼓渐强）→ `ascent B`（再推进）→ `finale` Dm（B 段全奏）→ `finale` F（关系大调高潮，`groove=3`、`drive16`、铜管/合唱/钟琴全开，第 7 小节 `Gm:0.5 C:0.5` 半小节换和声蓄力）→ `outro`（大三和弦大落地：`impact`+`braam`+`pad notes=…`+`brass raw=1`+`choir`+`highnote`+钟琴上行；随后回 D 持续音，钟琴主题 `decay_gain=0.955` 渐弱，心跳渐隐，`automation` 收尾）。
2. **动态阶梯（分段 RMS dBFS 目标）**：intro -24 → awake -22.5 → ascent -19 → theme1a -16.5 → theme1b -14.8 → bridge -21 → ascentB -17.5 → finaleDm -14.3 → finaleF -13.4 → outro -20 淡出。全曲 -14 LUFS、峰值 -2.3 dBFS。
3. **和声进行**：`Dm Bb F C`（常态循环）/ `Dm Bb F C Dm Bb Gm A`（推进）/ `F Bb C C F Bb Gm:0.5 C:0.5 C`（大调高潮）/ `Asus A`（属蓄力）；尾段 `F Dm:4 Bb:2 Gm:2 Dm:2 Dsus2`。
4. **配器从下到上**：sub → bass → pad → choir → ost → brass → lead(theme) → harp/bells → drums → fx。高能量段再加 `ost upper=1`、`harp div=16`、`highnote`、`stab`。
5. **重音公式**：段首 `impact bar= beat=0` + `braam pitch=根音`；段末 `fill`；新段前 2–4 拍 `roll` + `rev` + `riser`；弱拍 `stab beat=2.5`；桥段尾 8 连 `hit taiko` 渐强。
6. **推子**：`automation` 写 30–80 个点（高潮 0 附近，intro/outro -4~-6，bridge 骤降 -5.5）。

## 常见错误速查

| 报错/现象 | 解决 |
|---|---|
| `chords 总时值 X 小节，与 section 长度 Y 不一致` | 核对 `和弦:小节数`、`(...)*N`、`令牌*N` 的总和 |
| `无法识别的音名` | 必须写音名+八度（`D5`、`Bb4`、`C#6`），冒号用半角；旋律不支持 `音符*N` |
| `未知和弦性质` | 只用 `'' m 5 dim aug sus sus2 sus4 add9 madd9 6 m6 7 maj7 m7 m7b5 dim7 9 maj9 m9 add11 m11 7sus4 9sus4 maj7#11 13` |
| `小节 X 处没有和弦` | section 之间有缝；`chords` 必须覆盖 0..`@bars` |
| `theme 引用了未定义的旋律` | `theme` 后写 melody 块名（区分大小写） |
| 整段太亮/太暗 | 调层 `bright=`（铜管/竖琴/钟琴）或 `cutoff=`/`sweep=`（弦乐/铺底/ost）；推子 dB 只做整体音量 |
| 某段 RMS 偏离目标 | 改该段层 `gain` 或 `automation` 对应点；高潮不够响先加 `theme` 八度层与 `choir`/`brass` 增益 |