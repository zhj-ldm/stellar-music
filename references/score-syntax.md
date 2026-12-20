# 星海引擎 AI 作曲手册（星谱 `.star` v1.0 参考）

> 你只需要写一份 `.star` 文本（乐谱），引擎负责：和弦解析与自动配声 → 合成所有乐器与鼓 → 编曲摆放 → 总线混音 → 卷积混响 → 母带 → 导出 WAV/MP3/MIDI。
> 参考实例：`scores/minimal_demo.star`（最小示例，16 小节）、`scores/stellar_odyssey.star`（完整示例，84 小节）。

---

## 1. 一条命令出成品

```bash
python stellar_engine.py scores/你的曲子.star -o renders/你的曲子
# 可选：--no-mp3  --no-midi  --stems（额外输出 11 条总线分轨）  -q（安静模式）
```

渲染完成会打印：总线 RMS 诊断表、各段 RMS（dBFS）、综合响度 LUFS / LRA / 真峰值。
**验收标准（史诗太空管弦风格）**：高潮段 RMS ≈ -14 ~ -13，开场 ≈ -24，全曲 -14 LUFS 左右，采样峰值 -2.3 dBFS。

---

## 2. 星谱骨架

```
@title 星海远征 Stellar Odyssey
@slug Stellar_Odyssey            # 输出文件名（默认取 title）
@bpm 96                          # 4/4 拍，1 拍 = 60/bpm 秒，1 小节 = 4 拍
@bars 84                         # 总小节数；section 必须无缝覆盖 0..bars
@tail 7.5                        # 尾音秒数（混响/淡出空间）
@key Dm → F                      # 仅注释用途
@reverb decay=4.4 predelay=0.030 damp=6500     # 混响大厅（秒 / 秒 / Hz）
@master drive=1.10 knee=0.72 ceiling=-2.3 fade=81   # 粘合压缩驱动 / 软限幅拐点 / 峰值上限dB / 从第几小节开始淡出

melody A { ... }                 # 命名旋律（见 §3）

section intro 0 8 { ... }        # section 名字 起始小节 长度小节 { ... }

automation { 0:-3.5 8.0:-4.4 ... }   # 全局推子曲线（小节:dB），线性插值
```

规则要点：
- 注释以 **行首 `#` 或空白后的 `#`** 开始（所以 `C#6`、`F#m7` 可以正常写）。
- 数值支持渐变写法 `a:b`（在层范围内线性插值），如 `gain=0.061:0.0715`、`bright=0.46:0.535`、`cutoff=3050:3225`；`pad` 的滤波扫频用 `sweep=低:高`（几何插值）。
- 逗号列表：`notes=A2,E3,A3`、`crash=0,4`、`pattern=0,1,2,3`、`pan=-0.7:0.5`。
- **`Dsus` 请写 `Dsus2`**（与自动 voicing 对应）；`Asus` = `Asus4`。

---

## 3. 旋律 `melody`

```
melody A {
  D5:1.5 F5:0.5 A5:2 | Bb5:1 A5:1 F5:2 | ... | A5:3.3
}
```
- 音名 `A–G` + 可选 `#`/`b` + 八度数字（科学音高，C4=中央C）；`音名:拍数`，`r:拍数` 为休止。
- `|` 只是可读分隔，引擎按 **累计拍数 ÷ 4** 自动换算成小节序号。
- 一段旋律小节数 = 最大小节序号 + 1。`theme` 指令用 `seg=起-止` 截取（小节从 0 数）。

---

## 4. 乐理：和弦与自动配声

- 和弦符号：`根音`（`A–G` + 可选 `#`/`b`）+ `性质` + 可选 `/贝斯音`。
- 可用性质：`'' m 5 dim aug sus sus2 sus4 add9 madd9 6 m6 7 maj7 m7 m7b5 dim7 9 maj9 m9 add11 m11 add9 7sus4 9sus4 maj7#11 13`（别名 `maj`=大、`min`/`-`=小、`M7`=maj7 等）。
- **不写 `voice` 时引擎按规则自动生成 4 个声部**：`bass`（1 音，低音区）、`pad`（6 音铺底，含延伸音）、`arp`（4 音琶音/固定音型）、`choir`（4 音合唱）；`top = choir[-1]`、`root = arp[0]`。
- 需要精确控制时用 `voice` 覆盖（可选）：
  ```
  voice F bass=F2 pad=F2,C3,F3,A3,C4,G4 arp=F4,A4,C5,F5 choir=F4,A4,C5,F5
  ```
- 可用的和弦进行（D 小调 / F 大调，史诗太空风）：
  - 常态循环：`Dm Bb F C`、`Dm Bb F C Dm Bb Gm A`、`F Bb C C F Bb Gm:0.5 C:0.5 C`
  - 悬置/蓄力：`Asus A`（4→3 级解决）、`Gm:0.5 C:0.5`（半小节换和声）
  - 尾声：`F Dm:4 Bb:2 Gm:2 Dm:2 Dsus2`

---

## 5. `section`：和弦时间线 + 层指令 + 事件指令

```
section 名字 起始小节 长度小节 {
  chords Dm:2 Bb F C (Dm Bb F C)*2 Gm:0.5 C:0.5
  ...层/事件指令...
}
```
- **`chords` 一行必填**：空格分隔，`和弦:小节数`（缺省 1），分组重复 `(...)*N`，`令牌*N`；**总时值必须等于 section 长度**（否则报错）。
- 层指令跟随和弦时间线：`from= to=` 是**相对 section 起点的偏移小节**（缺省整段）；范围内每个和弦段依次触发一次，段序号从 0 到 1 作为 `a:b` 渐变的进度。
- 事件指令的 `bar=` / `at=` / `start=` 全部是**绝对小节号**（从 0 数）。

### 5.1 层指令（随和弦时间线）

| 指令 | 作用 | 常用参数（默认值） |
|---|---|---|
| `pad` | 暖垫铺底（多声部失谐合成） | `gain=.05 sweep=lo:hi`（或 `cutoff=1600`）`attack=.35 release=1.2 voices=5 notes=` |
| `choir` | 元音合唱（ah/oh/oo 共振峰） | `gain=.045 vowel=ah cutoff=3600 attack=.35 release=.9 octave=0 voices=6 notes=` |
| `sub` | 超低音持续（根音） | `gain=.15 attack=.025 release=.2` |
| `subpulse` | 属持续音推子：每半拍短超低音 | `gain=.10`（可 `a:b` 渐强） |
| `brass` | 铜管长音（含渐强 swell） | `gain=.062 bright=.58 dur=拍数`（缺省=段长，自动×0.94）`swell=.25 beat=0 attack=.075 release=.26 octave_low=1 raw=0 notes=` |
| `ost` | 跳弓弦乐固定音型 | `div=16 gain=.06 cutoff=3200 upper=0 low_root=1 pattern=` |
| `oststack` | 三层音簇固定音型渐强（桥段蓄力） | `notes=A2,E3,A3 div=16 gain=.04 curve=1.4 cutoff=2800` |
| `harp` | 竖琴琶音 | `div=8 gain=.06 octave=12 bright=.84 decay=2.5 width=.38 pattern=` |
| `bass` | 低音合成器 | `pattern=8`（`quarter`/`8`/`drive`/`drive16`）`gain=.225 cutoff=280 octave=0` |
| `drums` | 逐小节鼓组律动 | `groove=1|2|3`（1 基础 / 2 加强 / 3 终段）`crash=0,4`（层内第 N 小节砸吊镲）`crash_gain=.12` |
| `heart` | 心跳低音（每小节 0 拍重、2.5 拍轻） | `a=.27 b=.19`（可渐变）`f_end=47` |
| `hats` | 逐小节踩镲 | `div=8 gain=.05 open=0` |
| `chime` | 逐小节钟琴点音（随和弦换音） | `note=top+12 beat=0 gain=.05 dur=3.2 decay=1.15 bright=.75 pan=0`（正负交替） |
| `shimmer` | 高音闪烁长音（逐和弦段；若写 `bar=` 则按单次事件） | `notes=top+12,top+24 gain=.02 attack=1.0 release=2.0` |
| `highnote` | 每和弦段最高音高八度弦乐 | `notes=`（缺省 choir 最高音 +12）`gain=.05 cutoff=4800 attack=.25 release=.4 vib=7 voices=6 dur=` |
| `theme 旋律名` | 用乐器演奏命名旋律 | `seg=a-b start=小节 inst=strings|horn|trumpet|choir|bell semis=半音 gain= cutoff= legato=.95 vowel=ah bell_dur=3.0 bell_decay=1.0 bell_bright=.8 decay_gain=1.0` |

典型用法：
```
theme A seg=0-8 inst=strings gain=0.215 cutoff=3700        # 主旋律：中提琴式弦乐
theme A seg=0-8 inst=horn semis=-12 gain=0.155             # 圆号低八度加厚
theme A seg=4-8 inst=strings semis=12 gain=0.060 cutoff=5000   # 后半段高八度
brass from=0 to=7 beat=0 dur=1.9 gain=0.058 bright=0.58 swell=0.15     # 第 1、3 拍切分和弦
brass from=0 to=7 beat=2.0 dur=1.8 gain=0.043 bright=0.50 octave_low=0 swell=0.12
```

### 5.2 事件指令（绝对小节）

| 指令 | 作用 | 参数（默认） |
|---|---|---|
| `bell` | 单音钟琴 | `bar= beat= note= gain=.06 dur=3.0 decay=1.0 bright=.82 pan=0` |
| `hit` | 单次打击：`kick taiko snare clap hat ohat crash` | `bar= beat= gain=.3`；kick：`f_end=45 decay=.24 click=.22`；taiko：`base=60 size=1.0`；snare：`size=1.0 roll=0`；hat：`pan`；crash：`dur=2.8 pan` |
| `fill` | 鼓过门 | `bar= beats=1.0 gain=.38` |
| `roll` | 军鼓滚奏渐强 | `at= beats=2.0 gain=.03:.14 div=8 size=.7` |
| `groove` | 单小节或半小节鼓律动 | `bar= beat=0 beats=4 level=2` |
| `impact` | 落地重击（超低+吊镲爆） | `bar= beat=0 gain=.5 sub=44 dur=3.4 crash=.5` |
| `braam` | 低音铜管“布拉姆”巨响 | `bar= beat=0 pitch=D2 dur=4.2 gain=.17 bright=.75` |
| `riser` | 噪声+音调上升 | `at= beats=2.0 gain=.18 f0=240 f1=6500 tone=音名 oct=2.0` |
| `rev` | 反向吊镲 | `at= beats=1.5 gain=.12` |
| `whoosh` | 立体声掠过 | `bar= beat=0 dur=1.5 gain=.06 pan=-0.8:0.8` |
| `wind` | 太空风噪 | `bar= beats=8.0 gain=.05` |
| `shimmer`（写 `bar=` 时） | 单次高音闪烁 | `bar= beat= beats=4 notes= gain=.03 attack=1.0 release=2.0` |
| `stab` | 铜管+木管短促重音 | `bar= beat= dur=1.5 gain=.06 bright=.82 oct=` |
| `subhit` | 单次超低音下沉 | `bar= beat= chord=（缺省当前和弦） gain=.13 beats=4.0 attack=.2 release=.5 oct=` |
| `subdrone` | 长超低持续音 | `bar= beats= note=（缺省当前和弦根音） gain=.15 attack=1.0 release=1.5` |

### 5.3 音高表达式（`notes=` / `note=` / `pitch=`）

- 直接音名：`D5`、`Bb3`、`C#6`。
- 和弦相关：`bass`、`root`（=arp 最低音）、`top`（=choir 最高音）、`arp0..arp3`、`choir0..choir3`、`pad0..pad5`，均可 `+12` / `-12`，如 `note=top+12`、`notes=top+12,top+24`。

---

## 6. 作曲方法论（怎么写出“史诗太空感”）

1. **曲式**：`intro`（持续低音+铺底渐亮+风+钟琴预告）→ `awakening`（竖琴琶音+心跳 kick+合唱 oo）→ `ascent`（跳弓固定音型+驱动贝斯+太鼓+铜管长音，前 4 小节 8 分、后 4 小节 16 分并进鼓组）→ `theme1a`（主题首现：弦乐+圆号）→ `theme1b`（全奏：弦乐叠八度+小号+合唱+钟琴）→ `bridge`（降级留白：钟琴独奏主题+oo 合唱+2 小节属持续音蓄力 `Asus→A`）→ `ascent B`（再推进）→ `finale`（关系大调 F 高潮，最强奏）→ `outro`（大三和弦落地 → 回到 D 持续音 + 钟琴主题渐弱淡出）。
2. **动态阶梯（RMS 目标）**：-24 → -22.5 → -19 → -16.5 → -14.8 → -21（骤降留白）→ -17.5 → -14.3 → -13.4 → -20 → 淡出。
3. **配器分层（从下到上）**：sub（根音 60–90Hz）→ bass（驱动节奏）→ pad（和声暖垫）→ choir（元音长音）→ ost（8/16 分颗粒）→ brass（切分长音 swell）→ lead（主题）→ bells/harp（高频闪光）→ drums（kick/taiko/snare/hat/crash）→ fx（impact/riser/rev/whoosh/wind）。
4. **节奏密度控制**：低能量段 `ost div=8`、`bass pattern=8`、`drums groove=1`；高潮 `ost div=16`、`bass pattern=drive16`、`drums groove=2/3`、加 `ost` 高八度层 `upper=1` 与 `harp` 16 分。
5. **重音公式**：`impact` + `braam` 放在段落起点；`fill` 在每 4 小节末；`roll` + `rev` + `riser` 放在大段落前 2–4 拍；`stab` 放在小节末的弱拍（如 beat=2.5）。
6. **桥段蓄力的“三件套”**：`subpulse` 每半拍超低音 + `oststack` 三音簇 16 分渐强（`curve=1.4`）+ 每拍一个渐强 `hit taiko`，随后全奏 `impact + braam + riser` 砸下。
7. **自动化推子**：用 `automation` 写 30–80 个点把“静默→渐起→骤降→再冲高→淡出”的弧线画出来（高潮 0 dB 附近，intro/outro -4 ~ -6 dB，bridge 骤降 -5.5 dB）。
8. **母带**默认值即调好的：11 总线增益/高通/混响 send、倾斜 EQ（80Hz–300Hz 略减、2k–12k 提亮）、粘合压缩（阈值 -12.5 dB、比率 1.6）、软限幅 ceiling -2.3 dBFS、末段淡出。

---

## 7. 常见错误与自检

| 报错 | 原因 / 解决 |
|---|---|
| `chords 总时值 X 小节，与 section 长度 Y 不一致` | 数清每段和弦小节数（`和弦:2` 或 `(...)*2`） |
| `未知和弦性质` | 用第 4 节列出的性质拼写；`sus` 写作 `sus2` 或 `sus4` |
| `无法识别的音名` | 写成 `D5`/`Bb4`/`C#6`，不要漏八度数字；不要用全角冒号 |
| `melody 引用未定义` | `theme` 里写 `melody` 块的名字（区分大小写） |
| `小节 X 处没有和弦` | 相邻 section 之间有空隙；section 需从 0 起无缝铺满 `@bars` |
| `from/to 超出 section 范围` | `from= to=` 是相对本 section 的偏移小节 |

自检流程：先用小谱（如 `minimal_demo.star`）验证语法 → 再铺全曲 → 看“分段 RMS”是否呈阶梯上升 → 看 LUFS 是否 ≈ -14、采样峰值是否 -2.3 dBFS。

---

## 8. 给 AI 的提示词模板

> 写一首 .star 星谱（只用第 2–6 节语法），参数：BPM=96，小节=84，调性 Dm→F，曲式=序曲/苏醒/升空/主题A/主题B/桥段/再推进/终段(Dm)/终段(F)/尾声，要求分段 RMS 从 -24 逐级升到 -13.5，高潮段全奏（弦乐+圆号+小号+合唱+铜管+固定音型+驱动贝斯+鼓组），桥段留白并做属持续音蓄力，尾声以大三和弦落地后钟琴渐弱。写完只输出星谱文本。

引擎会拒绝不合法星谱并给出中文错误定位（文件名:行号），按提示修改即可。