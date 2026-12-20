# =====================================================================
#  星海远征 Stellar Odyssey —— .star 星谱（星海引擎示例曲 / 完整配器版）
#  史诗太空管弦 / 合成乐 · 96 BPM · 4/4 · D 小调 → F 大调 · 84 小节 + 7.5s 尾音
#  只描述“音乐本身”：旋律、和弦、配器、段落与推子；所有声音由引擎合成。
# =====================================================================

@title 星海远征 Stellar Odyssey
@slug Stellar_Odyssey
@artist AI Composer (Python/SciPy)
@bpm 96
@bars 84
@tail 7.5
@key Dm → F
@reverb decay=4.4 predelay=0.030 damp=6500
@master drive=1.10 knee=0.72 ceiling=-2.3 fade=81

# ---------------------------------------------------------------------
# 主题旋律（每小节 4 拍；音名:拍数，r 为休止，| 仅为可读分隔）
# ---------------------------------------------------------------------
melody A {
  D5:1.5 F5:0.5 A5:2 | Bb5:1 A5:1 F5:2 | F5:1 A5:1 C6:2 | C6:0.5 Bb5:0.5 A5:1 G5:1 E5:1 |
  D5:1 F5:1 A5:2 | D6:1.5 C6:0.5 Bb5:2 | G5:1 Bb5:1 D6:1 C6:1 | A5:3.3
}

melody B {
  A5:2 C6:1 D6:1 | F6:1.5 E6:0.5 D6:2 | C6:1 A5:1 F5:2 | G5:1 A5:1 C6:1 E6:1 |
  D6:2 C6:1 Bb5:1 | C6:1 D6:1 E6:2 | F6:1 D6:1 Bb5:2 | A5:2 C#6:1 E6:1
}

melody F {
  F5:1.5 A5:0.5 C6:2 | D6:1 C6:1 A5:2 | A5:1 C6:1 E6:2 | E6:0.5 D6:0.5 C6:1 Bb5:1 G5:1 |
  F5:1 A5:1 C6:2 | F6:1.5 E6:0.5 D6:2 | Bb5:1 D6:1 E6:1 D6:1 | C6:3.5
}

# =====================================================================
# 0–7  深空序曲 Intro：D 持续音 + 铺底渐亮 + 钟琴预演主题
# =====================================================================
section intro 0 8 {
  chords Dm:2 Bb F C Gm:2 Asus
  subdrone bar=0 beats=30.72 note=D2 gain=0.155 attack=2.8 release=1.8
  pad from=0 to=2 gain=0.058 sweep=320:900 attack=1.2 release=1.8
  pad from=2 to=3 gain=0.056 sweep=500:1150 attack=0.85 release=1.7
  pad from=3 to=4 gain=0.055 sweep=650:1450 attack=0.75 release=1.7
  pad from=4 to=5 gain=0.055 sweep=800:1750 attack=0.70 release=1.6
  pad from=5 to=7 gain=0.055 sweep=700:1300 attack=1.0 release=1.8
  pad from=7 to=8 gain=0.056 sweep=900:2300 attack=0.8 release=1.5
  shimmer bar=0 beat=0 beats=16 notes=D6,A6,E7 gain=0.030 attack=2.5 release=3.0
  shimmer bar=5 beat=0 beats=8 notes=G5,D6,A6 gain=0.026 attack=1.6 release=2.5
  wind bar=0 beats=8 gain=0.055
  theme A start=1 seg=0-4 inst=bell gain=0.078 bell_dur=3.2 bell_decay=0.95 bell_bright=0.78
  harp from=3 to=8 div=8 gain=0.038 octave=12 bright=0.80 decay=2.3
  hit kick bar=7 beat=0 gain=0.26 f_end=46 decay=0.28
  hit kick bar=7 beat=2.5 gain=0.18 f_end=46 decay=0.28
  whoosh bar=6 beat=2.0 dur=1.25 gain=0.06
  rev at=8 beats=1.0 gain=0.09
  riser at=8 beats=2.0 gain=0.075 f0=300 f1=3200
}

# =====================================================================
# 8–15  苏醒 Awakening：竖琴琶音 + 心跳低音 + 钟琴点音
# =====================================================================
section awakening 8 8 {
  chords (Dm Bb F C)*2
  pad from=0 to=1 gain=0.050 sweep=1050:1500 attack=0.28 release=1.15
  pad from=1 to=2 gain=0.050 sweep=1135:1610 attack=0.28 release=1.15
  pad from=2 to=3 gain=0.050 sweep=1220:1720 attack=0.28 release=1.15
  pad from=3 to=4 gain=0.050 sweep=1305:1830 attack=0.28 release=1.15
  pad from=4 to=5 gain=0.050 sweep=1390:1940 attack=0.28 release=1.15
  pad from=5 to=6 gain=0.050 sweep=1475:2050 attack=0.28 release=1.15
  pad from=6 to=7 gain=0.050 sweep=1560:2160 attack=0.28 release=1.15
  pad from=7 to=8 gain=0.050 sweep=1645:2270 attack=0.28 release=1.15
  sub gain=0.145
  choir gain=0.050 vowel=oo cutoff=2500 attack=0.5 release=1.0
  harp div=8 gain=0.066:0.0835 octave=12 bright=0.85 decay=2.6
  chime beat=0 note=top+12 gain=0.050 dur=3.2 decay=1.15 bright=0.75 pan=0.25
  shimmer beats=4 notes=top+12,top+24 gain=0.018 attack=0.8 release=1.6
  harp from=4 to=8 div=16 gain=0.032 octave=24 bright=0.75 decay=3.0 width=0.5
  heart a=0.27:0.326 b=0.19:0.232 f_end=47
  hats from=4 to=8 div=8 gain=0.050
  roll at=16 beats=2.0 gain=0.022:0.095 div=8 size=0.62
  rev at=16 beats=1.5 gain=0.10
  riser at=16 beats=2.0 gain=0.11 f0=260 f1=5200 tone=D4 oct=1.5
}

# =====================================================================
# 16–23  升空 Ascent：跳弓固定音型 + 驱动贝斯 + 太鼓 + 铜管长音
# =====================================================================
section ascent 16 8 {
  chords Dm Bb F C Dm Bb Gm A
  impact bar=16 beat=0 gain=0.28 crash=0.35
  pad from=0 to=1 gain=0.049 sweep=1650:2100 attack=0.22 release=1.0
  pad from=1 to=2 gain=0.049 sweep=1720:2210 attack=0.22 release=1.0
  pad from=2 to=3 gain=0.049 sweep=1790:2320 attack=0.22 release=1.0
  pad from=3 to=4 gain=0.049 sweep=1860:2430 attack=0.22 release=1.0
  sub from=0 to=4 gain=0.15
  choir from=0 to=4 gain=0.043 vowel=ah cutoff=3400 attack=0.3 release=0.9
  ost from=0 to=4 div=8 gain=0.056:0.065 cutoff=2500:2770
  bass from=0 to=4 pattern=8 gain=0.205:0.229 cutoff=245:275
  hit kick bar=16 beat=0 gain=0.36 f_end=45 decay=0.24
  hit kick bar=16 beat=2.5 gain=0.26 f_end=45 decay=0.23
  hit taiko bar=16 beat=1.5 gain=0.22 base=68 size=0.82
  hit taiko bar=16 beat=3.5 gain=0.20 base=76 size=0.78
  hit kick bar=17 beat=0 gain=0.38 f_end=45 decay=0.24
  hit kick bar=17 beat=2.5 gain=0.28 f_end=45 decay=0.23
  hit taiko bar=17 beat=1.5 gain=0.24 base=68 size=0.82
  hit taiko bar=17 beat=3.5 gain=0.22 base=76 size=0.78
  hit kick bar=18 beat=0 gain=0.40 f_end=45 decay=0.24
  hit kick bar=18 beat=2.5 gain=0.30 f_end=45 decay=0.23
  hit taiko bar=18 beat=1.5 gain=0.26 base=68 size=0.82
  hit taiko bar=18 beat=3.5 gain=0.24 base=76 size=0.78
  hit kick bar=19 beat=0 gain=0.42 f_end=45 decay=0.24
  hit kick bar=19 beat=2.5 gain=0.32 f_end=45 decay=0.23
  hit taiko bar=19 beat=1.5 gain=0.28 base=68 size=0.82
  hit taiko bar=19 beat=3.5 gain=0.26 base=76 size=0.78
  hats from=0 to=4 div=8 gain=0.058
  brass from=0 to=4 gain=0.058:0.064 bright=0.46:0.535 dur=3.75 swell=0.35
  # 后四小节：16 分固定音型 + 鼓组进入
  pad from=4 to=5 gain=0.049 sweep=1930:2540 attack=0.22 release=1.0
  pad from=5 to=6 gain=0.049 sweep=2000:2650 attack=0.22 release=1.0
  pad from=6 to=7 gain=0.049 sweep=2070:2760 attack=0.22 release=1.0
  pad from=7 to=8 gain=0.049 sweep=2140:2870 attack=0.22 release=1.0
  sub from=4 to=8 gain=0.15
  choir from=4 to=8 gain=0.043 vowel=ah cutoff=3400 attack=0.3 release=0.9
  ost from=4 to=8 div=16 gain=0.064:0.073 cutoff=2850:3180
  bass from=4 to=8 pattern=drive gain=0.235:0.249 cutoff=275:305
  hit crash bar=20 beat=0 gain=0.10 dur=2.6
  impact bar=20 beat=0 gain=0.30 crash=0.3
  drums from=4 to=8 groove=1
  brass from=4 to=8 gain=0.066:0.072 bright=0.56:0.635 dur=3.75 swell=0.35
  # 圆号 + 弦乐弱奏主题尾句，作为进入主旋律的引子
  theme A seg=6-8 inst=horn semis=-12 gain=0.155
  theme A seg=6-8 inst=strings gain=0.135 cutoff=3300
  fill bar=23 beats=1.0 gain=0.30
  roll at=24 beats=2.0 gain=0.03:0.135 div=8 size=0.68
  rev at=24 beats=1.5 gain=0.12
  riser at=24 beats=2.0 gain=0.17 f0=250 f1=6500 tone=D4 oct=1.8
}

# =====================================================================
# 24–31  主题 I · A 段：弦乐 + 圆号，四/五度跳进动机
# =====================================================================
section theme1a 24 8 {
  chords Dm Bb F C Dm Bb Gm A
  impact bar=24 beat=0 gain=0.52 crash=0.55
  braam bar=24 beat=0 pitch=D2 dur=4.0 gain=0.17 bright=0.62
  theme A seg=0-8 inst=strings gain=0.215 cutoff=3700
  theme A seg=0-8 inst=horn semis=-12 gain=0.155
  theme A seg=4-8 inst=strings semis=12 gain=0.060 cutoff=5000
  pad gain=0.047 sweep=2200:2500 attack=0.2 release=0.95
  sub gain=0.16
  choir gain=0.042 vowel=oh cutoff=3200 attack=0.25 release=0.85
  ost div=16 gain=0.061:0.0715 cutoff=3050:3225
  bass pattern=drive gain=0.235:0.256 cutoff=285
  drums groove=1 crash=0,4 crash_gain=0.125
  brass from=0 to=7 beat=0 dur=1.9 gain=0.058 bright=0.58 swell=0.15
  brass from=0 to=7 beat=2.0 dur=1.8 gain=0.043 bright=0.50 octave_low=0 swell=0.12
  brass from=7 to=8 dur=3.75 gain=0.062 bright=0.62 swell=0.2
  stab bar=26 beat=2.5 dur=1.2 gain=0.050 bright=0.72
  stab bar=30 beat=2.5 dur=1.2 gain=0.050 bright=0.72
  stab bar=31 beat=2.5 dur=1.2 gain=0.050 bright=0.72
  fill bar=31 beats=1.0 gain=0.32
  roll at=32 beats=1.0 gain=0.035:0.12 div=8 size=0.66
  rev at=32 beats=1.0 gain=0.13
}

# =====================================================================
# 32–39  主题 I · B 段（全奏）：弦乐 + 圆号 + 小号 + 合唱 + 钟琴
# =====================================================================
section theme1b 32 8 {
  chords Dm Bb F C Bb C Gm A
  impact bar=32 beat=0 gain=0.55 crash=0.55
  braam bar=32 beat=0 pitch=D2 dur=4.2 gain=0.155 bright=0.62
  theme B seg=0-8 inst=strings gain=0.225 cutoff=4100
  theme B seg=0-8 inst=strings semis=12 gain=0.078 cutoff=5200
  theme B seg=0-8 inst=horn semis=-12 gain=0.165
  theme B seg=0-8 inst=trumpet gain=0.095
  theme B seg=0-8 inst=choir gain=0.120 vowel=ah
  theme B seg=4-8 inst=bell semis=12 gain=0.048 bell_dur=2.4 bell_decay=1.35 bell_bright=0.82
  pad gain=0.045 sweep=2450:2700 attack=0.18 release=0.95
  sub gain=0.17
  choir gain=0.056 vowel=ah cutoff=3800 attack=0.22 release=0.85
  ost div=16 gain=0.068 cutoff=3350:3560
  ost from=4 to=8 div=16 gain=0.028 cutoff=4200 upper=1 low_root=0
  harp from=4 to=8 div=16 gain=0.040 octave=12 bright=0.86 decay=2.8
  bass from=0 to=2 pattern=drive gain=0.245:0.247 cutoff=295
  bass from=2 to=8 pattern=drive16 gain=0.249:0.259 cutoff=295
  drums groove=2 crash=0,4 crash_gain=0.135
  brass gain=0.064:0.0745 bright=0.60:0.684 dur=3.75 swell=0.22
  stab bar=32 beat=0 dur=1.4 gain=0.062 bright=0.82
  stab bar=36 beat=0 dur=1.4 gain=0.062 bright=0.82
  stab bar=33 beat=2.5 dur=1.2 gain=0.052 bright=0.78
  stab bar=37 beat=2.5 dur=1.2 gain=0.052 bright=0.78
  fill bar=35 beats=1.0 gain=0.32
  fill bar=39 beats=2.0 gain=0.42
  roll at=40 beats=2.0 gain=0.028:0.11 div=8 size=0.66
  rev at=40 beats=1.0 gain=0.11
}

# =====================================================================
# 40–47  悬置桥段 Bridge：钟琴主题 + 合唱长音 + 属持续音渐强
# =====================================================================
section bridge 40 8 {
  chords Dm:2 Bb:2 Gm:2 Asus A
  impact bar=40 beat=0 gain=0.34 crash=0.32 dur=3.8
  whoosh bar=40 beat=0.4 dur=1.8 gain=0.075 pan=0.7:-0.7
  pad from=0 to=2 gain=0.060 sweep=650:950 attack=0.9 release=2.2
  pad from=2 to=4 gain=0.057 sweep=780:1150 attack=0.9 release=2.2
  pad from=4 to=6 gain=0.056 sweep=950:1500 attack=0.9 release=2.2
  sub from=0 to=6 gain=0.15 release=0.6
  subhit bar=41 beat=0 gain=0.13 beats=4.0 attack=0.2 release=0.5
  subhit bar=43 beat=0 gain=0.13 beats=4.0 attack=0.2 release=0.5
  subhit bar=45 beat=0 gain=0.13 beats=4.0 attack=0.2 release=0.5
  choir from=0 to=6 gain=0.052 vowel=oo cutoff=2600 attack=0.8 release=1.8
  shimmer from=0 to=6 notes=top+12,top+24 gain=0.026 attack=1.5 release=2.5
  hit taiko bar=40 beat=0 gain=0.30 base=56 size=1.15
  hit taiko bar=42 beat=0 gain=0.30 base=56 size=1.15
  hit taiko bar=44 beat=0 gain=0.30 base=56 size=1.15
  hit kick bar=41 beat=2.0 gain=0.22 f_end=44 decay=0.32
  hit kick bar=43 beat=2.0 gain=0.22 f_end=44 decay=0.32
  hit kick bar=45 beat=2.0 gain=0.22 f_end=44 decay=0.32
  whoosh bar=40 beat=0 dur=1.4 gain=0.045 pan=-0.7:0.5
  whoosh bar=42 beat=0 dur=1.4 gain=0.045 pan=0.7:-0.5
  whoosh bar=44 beat=0 dur=1.4 gain=0.045 pan=-0.7:0.5
  # 46 Asus4 → 47 A：属功能和声的张力
  pad from=6 to=7 gain=0.055 sweep=750:1600 attack=0.4 release=1.4
  pad from=7 to=8 gain=0.056 sweep=1200:3000 attack=0.25 release=1.0
  choir from=6 to=7 gain=0.055 vowel=ah cutoff=3000 attack=0.5 release=1.0
  choir from=7 to=8 gain=0.062 vowel=ah cutoff=3600 attack=0.3 release=0.9
  shimmer bar=46 beat=0 beats=8 notes=A5,E6,C#7 gain=0.028 attack=1.0 release=2.0
  harp div=8 gain=0.062:0.083 octave=12 bright=0.86 decay=2.6
  harp from=4 to=8 div=16 gain=0.030:0.042 octave=24 bright=0.78 decay=3.0 width=0.5
  theme A start=40 seg=0-8 inst=bell gain=0.080 bell_dur=3.4 bell_decay=1.05 bell_bright=0.82
  theme A seg=2-8 inst=strings semis=12 gain=0.042 cutoff=2600 legato=0.98
  subpulse from=6 to=8 gain=0.10:0.125
  oststack from=6 to=8 notes=A2,E3,A3 div=16 gain=0.030:0.072 curve=1.4 cutoff=1900:3800
  brass from=6 to=7 dur=3.75 gain=0.045 bright=0.42 swell=0.55 attack=0.12
  brass from=7 to=8 dur=3.75 gain=0.060 bright=0.64 swell=0.55 attack=0.12
  hit taiko bar=46 beat=0.0 gain=0.18 base=62 size=0.9
  hit taiko bar=46 beat=1.0 gain=0.205 base=62 size=0.9
  hit taiko bar=46 beat=2.0 gain=0.23 base=62 size=0.9
  hit taiko bar=46 beat=3.0 gain=0.255 base=62 size=0.9
  hit taiko bar=47 beat=0.0 gain=0.22 base=62 size=0.9
  hit taiko bar=47 beat=1.0 gain=0.245 base=62 size=0.9
  hit taiko bar=47 beat=2.0 gain=0.27 base=62 size=0.9
  hit taiko bar=47 beat=3.0 gain=0.295 base=62 size=0.9
  fill bar=46 beats=0.5 gain=0.22
  fill bar=47 beats=1.0 gain=0.37
  roll at=48 beats=2.0 gain=0.03:0.125 div=8 size=0.68
  rev at=48 beats=2.0 gain=0.14
  riser at=48 beats=2.0 gain=0.20 f0=220 f1=7000 tone=A3 oct=2.0
}

# =====================================================================
# 48–55  再推进 Ascent B：为终段蓄力
# =====================================================================
section ascentb 48 8 {
  chords Dm Bb F C Dm Bb Gm A
  impact bar=48 beat=0 gain=0.52 crash=0.55
  braam bar=48 beat=0 pitch=D2 dur=4.0 gain=0.16 bright=0.65
  pad from=0 to=1 gain=0.048 sweep=1650:2100 attack=0.22 release=1.0
  pad from=1 to=2 gain=0.048 sweep=1730:2225 attack=0.22 release=1.0
  pad from=2 to=3 gain=0.048 sweep=1810:2350 attack=0.22 release=1.0
  pad from=3 to=4 gain=0.048 sweep=1890:2475 attack=0.22 release=1.0
  pad from=4 to=5 gain=0.048 sweep=1970:2600 attack=0.22 release=1.0
  pad from=5 to=6 gain=0.048 sweep=2050:2725 attack=0.22 release=1.0
  pad from=6 to=7 gain=0.048 sweep=2130:2850 attack=0.22 release=1.0
  pad from=7 to=8 gain=0.048 sweep=2210:2975 attack=0.22 release=1.0
  sub gain=0.16
  choir gain=0.047:0.0575 vowel=ah cutoff=3500 attack=0.28 release=0.9
  ost div=16 gain=0.060:0.0754 cutoff=2700:3365
  harp div=16 gain=0.044:0.058 octave=12 bright=0.86 decay=2.7
  bass from=0 to=4 pattern=drive gain=0.240:0.249 cutoff=280:304
  bass from=4 to=8 pattern=drive16 gain=0.252:0.261 cutoff=312:336
  drums from=0 to=4 groove=1 crash=0 crash_gain=0.13
  drums from=4 to=8 groove=2 crash=0 crash_gain=0.13
  brass gain=0.061:0.075 bright=0.54:0.715 dur=3.75 swell=0.3
  stab bar=52 beat=0 dur=1.3 gain=0.056 bright=0.80
  stab bar=53 beat=0 dur=1.3 gain=0.056 bright=0.80
  stab bar=54 beat=0 dur=1.3 gain=0.056 bright=0.80
  stab bar=55 beat=0 dur=1.3 gain=0.056 bright=0.80
  highnote from=4 to=8 gain=0.052:0.067
  shimmer beats=4 notes=top+12 gain=0.018 attack=0.8 release=1.5
  fill bar=51 beats=1.0 gain=0.33
  # 第 55 小节：8 个太鼓渐强推进
  hit taiko bar=55 beat=0.0 gain=0.200 base=66.0 size=0.8
  hit taiko bar=55 beat=0.5 gain=0.2286 base=65.14 size=0.8
  hit taiko bar=55 beat=1.0 gain=0.2571 base=64.29 size=0.8
  hit taiko bar=55 beat=1.5 gain=0.2857 base=63.43 size=0.8
  hit taiko bar=55 beat=2.0 gain=0.3143 base=62.57 size=0.8
  hit taiko bar=55 beat=2.5 gain=0.3429 base=61.71 size=0.8
  hit taiko bar=55 beat=3.0 gain=0.3714 base=60.86 size=0.8
  hit taiko bar=55 beat=3.5 gain=0.400 base=60.0 size=0.8
  fill bar=55 beats=2.0 gain=0.46
  roll at=56 beats=4.0 gain=0.026:0.165 div=8 size=0.70
  rev at=56 beats=2.0 gain=0.15
  riser at=56 beats=4.0 gain=0.25 f0=200 f1=8000 tone=D4 oct=2.0
}

# =====================================================================
# 56–63  终段 I（D 小调）：B 段主题全奏再临
# =====================================================================
section finale_dm 56 8 {
  chords Dm Bb F C Bb C Gm A
  impact bar=56 beat=0 gain=0.62 crash=0.62
  braam bar=56 beat=0 pitch=D2 dur=4.3 gain=0.215 bright=0.72
  theme B seg=0-8 inst=strings gain=0.235 cutoff=4300
  theme B seg=0-8 inst=strings semis=12 gain=0.086 cutoff=5400
  theme B seg=0-8 inst=horn semis=-12 gain=0.175
  theme B seg=0-8 inst=trumpet gain=0.112
  theme B seg=0-8 inst=choir gain=0.135 vowel=ah
  theme B seg=0-8 inst=choir semis=-12 gain=0.070 vowel=ah
  theme B seg=4-8 inst=bell semis=12 gain=0.052 bell_dur=2.5 bell_decay=1.45 bell_bright=0.84
  pad gain=0.048 sweep=2550:2900 attack=0.18 release=0.95
  sub gain=0.172
  choir gain=0.060 vowel=ah cutoff=3900 attack=0.2 release=0.85
  ost div=16 gain=0.073 cutoff=3450:3695
  ost from=4 to=8 div=16 gain=0.032 cutoff=4300 upper=1 low_root=0
  harp div=16 gain=0.050 octave=12 bright=0.88 decay=2.8
  bass pattern=drive16 gain=0.258:0.2685 cutoff=300
  drums groove=2 crash=0,4 crash_gain=0.14
  brass gain=0.070:0.0805 bright=0.68:0.764 dur=3.75 swell=0.2
  stab bar=56 beat=0 dur=1.4 gain=0.068 bright=0.86
  stab bar=60 beat=0 dur=1.4 gain=0.068 bright=0.86
  stab bar=58 beat=2.5 dur=1.15 gain=0.055 bright=0.82
  stab bar=62 beat=2.5 dur=1.15 gain=0.055 bright=0.82
  fill bar=59 beats=1.0 gain=0.36
  fill bar=63 beats=1.0 gain=0.36
  roll at=64 beats=2.0 gain=0.04:0.165 div=8 size=0.70
  rev at=64 beats=1.5 gain=0.16
}

# =====================================================================
# 64–71  终段 II（升入关系大调 F）：F 大调主题 → 第 70 小节 Gm→C 蓄力
# =====================================================================
section finale_f 64 8 {
  chords F Bb C C F Bb Gm:0.5 C:0.5 C
  impact bar=64 beat=0 gain=0.66 sub=43.65 crash=0.65
  braam bar=64 beat=0 pitch=F2 dur=4.5 gain=0.235 bright=0.82
  theme F seg=0-8 inst=strings gain=0.250 cutoff=4700
  theme F seg=0-8 inst=strings semis=12 gain=0.105 cutoff=5600
  theme F seg=0-8 inst=horn semis=-12 gain=0.185
  theme F seg=0-8 inst=trumpet gain=0.128
  theme F seg=0-8 inst=choir gain=0.150 vowel=ah
  theme F seg=0-8 inst=choir semis=-12 gain=0.082 vowel=ah
  theme F seg=0-8 inst=bell semis=12 gain=0.060 bell_dur=2.6 bell_decay=1.55 bell_bright=0.88
  # 64–69 小节
  pad from=0 to=6 gain=0.050 sweep=2800:3200 attack=0.16 release=0.95
  sub from=0 to=6 gain=0.180
  choir from=0 to=6 gain=0.062 vowel=ah cutoff=4000 attack=0.18 release=0.85
  ost from=0 to=6 div=16 gain=0.078 cutoff=3750:3925
  ost from=0 to=6 div=16 gain=0.034 cutoff=4500 upper=1 low_root=0
  harp from=0 to=6 div=16 gain=0.054 octave=12 bright=0.90 decay=2.8
  bass from=0 to=6 pattern=drive16 gain=0.268:0.273 cutoff=310
  drums from=0 to=6 groove=3 crash=0,4 crash_gain=0.15
  brass from=0 to=6 dur=3.75 gain=0.078:0.0855 bright=0.78:0.84 swell=0.18
  # 第 70 小节：Gm（前两拍）→ C（后两拍），半小节换和声，groove_half 推进
  pad from=6 to=7 gain=0.050 sweep=2900:3200 attack=0.16 release=0.72
  sub from=6 to=7 gain=0.175
  choir from=6 to=7 gain=0.060 vowel=ah cutoff=4000 attack=0.16 release=0.65
  ost from=6 to=7 div=16 gain=0.078 cutoff=3800
  harp from=6 to=7 div=8 gain=0.052 octave=12 bright=0.90 decay=2.8 pattern=0,1,2,3
  bass from=6 to=7 pattern=drive16 gain=0.262 cutoff=310
  groove bar=70 beat=0.0 beats=2.0 level=3
  groove bar=70 beat=2.0 beats=2.0 level=3
  brass from=6 to=7 beat=0 dur=1.9 gain=0.080 bright=0.85 swell=0.15
  # 第 71 小节
  pad from=7 to=8 gain=0.050 sweep=2800:3200 attack=0.16 release=0.95
  sub from=7 to=8 gain=0.180
  choir from=7 to=8 gain=0.062 vowel=ah cutoff=4000 attack=0.18 release=0.85
  ost from=7 to=8 div=16 gain=0.078 cutoff=3995
  ost from=7 to=8 div=16 gain=0.034 cutoff=4500 upper=1 low_root=0
  harp from=7 to=8 div=16 gain=0.054 octave=12 bright=0.90 decay=2.8
  bass from=7 to=8 pattern=drive16 gain=0.275 cutoff=310
  drums from=7 to=8 groove=3 crash_gain=0.15
  brass from=7 to=8 dur=3.75 gain=0.085 bright=0.86 swell=0.18
  stab bar=64 beat=0 dur=1.4 gain=0.074 bright=0.90
  stab bar=66 beat=0 dur=1.4 gain=0.074 bright=0.90
  stab bar=68 beat=0 dur=1.4 gain=0.074 bright=0.90
  stab bar=65 beat=2.5 dur=1.15 gain=0.060 bright=0.86
  stab bar=67 beat=2.5 dur=1.15 gain=0.060 bright=0.86
  stab bar=69 beat=2.5 dur=1.15 gain=0.060 bright=0.86
  fill bar=67 beats=1.0 gain=0.38
  fill bar=69 beats=1.0 gain=0.38
  fill bar=70 beats=1.0 gain=0.40
  fill bar=71 beats=2.0 gain=0.48
  roll at=72 beats=4.0 gain=0.032:0.185 div=8 size=0.72
  rev at=72 beats=2.0 gain=0.17
  riser at=72 beats=4.0 gain=0.28 f0=200 f1=8500 tone=F4 oct=2.0
}

# =====================================================================
# 72–83  终曲落地与尾声 Outro：F 大三和弦大落地 → 回到 D 持续音淡出
# =====================================================================
section outro 72 12 {
  chords F Dm:4 Bb:2 Gm:2 Dm:2 Dsus2
  # ---- 第 72 小节：F 大三和弦的最终落地 ----
  impact bar=72 beat=0 gain=0.72 sub=43.65 dur=4.5 crash=0.75
  braam bar=72 beat=0 pitch=F2 dur=5.0 gain=0.26 bright=0.86
  hit kick bar=72 beat=0 gain=0.62
  hit taiko bar=72 beat=0 gain=0.50 base=58 size=1.12
  hit snare bar=72 beat=0 gain=0.20
  pad from=0 to=1 gain=0.062 sweep=3400:1500 attack=0.03 release=3.2 notes=F2,C3,F3,A3,C4,G4,C5
  subhit bar=72 beat=0 gain=0.185 beats=4.0 attack=0.025 release=1.5
  brass from=0 to=1 beat=0 dur=6.72 raw=1 gain=0.085 bright=0.78 swell=0 attack=0.04 release=1.6 octave_low=0 notes=F3,C4,F4,A4
  choir from=0 to=1 gain=0.064 vowel=ah cutoff=4200 attack=0.06 release=2.4 voices=7 notes=F4,A4,C5,F5,A5,C6
  highnote from=0 to=1 gain=0.105 cutoff=5000 attack=0.06 release=1.8 dur=6.72 notes=F5,A5,C6,F6
  bell bar=72 beat=0 note=F6 gain=0.085 dur=5.0 decay=0.85 bright=0.86 pan=0.15
  bell bar=72 beat=0.5 note=C6 gain=0.060 dur=4.5 decay=1.0 bright=0.82 pan=-0.25
  bell bar=72 beat=1.0 note=A5 gain=0.054 dur=4.5 decay=1.0 bright=0.82 pan=0.30
  bell bar=72 beat=1.5 note=C6 gain=0.048 dur=4.5 decay=1.0 bright=0.82 pan=-0.25
  bell bar=72 beat=2.0 note=G6 gain=0.042 dur=4.5 decay=1.0 bright=0.82 pan=0.30
  # ---- 73–83 小节：尾声 ----
  impact bar=73 beat=0 gain=0.24 sub=36.7 dur=4.2 crash=0.25
  subdrone bar=73 beats=42.0 note=D2 gain=0.105 attack=2.0 release=4.0
  pad from=1 to=5 gain=0.058 sweep=900:650 attack=0.8 release=2.6
  pad from=5 to=7 gain=0.056 sweep=800:700 attack=0.8 release=2.6
  pad from=7 to=9 gain=0.055 sweep=800:650 attack=0.8 release=2.6
  pad from=9 to=11 gain=0.058 sweep=750:620 attack=0.8 release=2.6
  pad from=11 to=12 gain=0.060 sweep=700:560 attack=0.8 release=2.6
  choir from=1 to=12 gain=0.050 vowel=oo cutoff=2400 attack=0.8 release=2.0
  shimmer from=1 to=12 notes=top+12,top+24 gain=0.024 attack=1.5 release=2.5
  subdrone bar=83 beats=9.6 note=D2 gain=0.090 attack=1.2 release=3.5
  # 钟琴再现 A 段主题，逐音减弱
  theme A start=73 seg=0-8 inst=bell gain=0.074 bell_dur=5.0 bell_decay=1.0 bell_bright=0.80 decay_gain=0.955
  harp from=1 to=5 div=8 gain=0.040:0.028 octave=12 bright=0.80 decay=2.5
  # 渐隐的心跳
  hit taiko bar=73 beat=0 gain=0.26 base=52 size=1.2
  hit kick bar=74 beat=2.0 gain=0.143 f_end=42 decay=0.4
  hit taiko bar=75 beat=0 gain=0.20 base=52 size=1.2
  hit kick bar=76 beat=2.0 gain=0.110 f_end=42 decay=0.4
  hit taiko bar=77 beat=0 gain=0.17 base=52 size=1.2
  hit kick bar=78 beat=2.0 gain=0.0935 f_end=42 decay=0.4
  hit taiko bar=79 beat=0 gain=0.14 base=52 size=1.2
  hit kick bar=80 beat=2.0 gain=0.077 f_end=42 decay=0.4
  hit taiko bar=81 beat=0 gain=0.10 base=52 size=1.2
  hit kick bar=82 beat=2.0 gain=0.055 f_end=42 decay=0.4
  # 结尾钟琴回响 D–A–E–D
  bell bar=83 beat=0 note=D6 gain=0.048 dur=6.0 decay=0.9 bright=0.72 pan=-0.20
  bell bar=83 beat=1 note=A5 gain=0.048 dur=6.0 decay=0.9 bright=0.72 pan=0.22
  bell bar=83 beat=2 note=E6 gain=0.048 dur=6.0 decay=0.9 bright=0.72 pan=-0.15
  bell bar=83 beat=3 note=D6 gain=0.048 dur=6.0 decay=0.9 bright=0.72 pan=0.25
  wind bar=73 beats=10.0 gain=0.060
  whoosh bar=72 beat=1.8 dur=2.2 gain=0.06 pan=-0.6:0.6
  whoosh bar=82 beat=0.0 dur=2.2 gain=0.04 pan=0.5:-0.5
}

# =====================================================================
# 段落推子自动化（小节:dB）：静默 → 升空 → 高潮 → 回响 的动态弧线
# =====================================================================
automation {
  0:-3.5 0.8:-4.3 1.5:-4.2 3.0:-4.0 4.0:-4.2 5.0:-2.3 6.0:-1.9 7.0:-0.8
  8.0:-4.4 11.0:-4.2 15.2:-4.2 16.0:-3.2 17.0:-2.3 18.0:-2.1 19.0:-1.5 20.0:-2.2 21.0:-1.4 22.0:-0.6 23.0:-0.4
  24.0:-2.1 25.0:-2.0 26.0:-1.5 27.0:-1.5 28.0:-1.0 29.0:-0.8 31.0:-0.7 32.0:-0.8 35.0:-0.8 36.0:-0.4 39.0:-0.4
  40.0:-5.5 41.0:-4.8 42.0:-4.5 43.0:-4.8 44.0:-4.5 45.0:-4.0 46.0:-3.4 47.0:-2.6
  48.0:-3.3 49.0:-2.8 50.0:-2.2 51.0:-2.3 52.0:-1.8 53.0:-0.9 54.0:-0.9 55.0:-2.8
  56.0:-0.9 57.0:-1.2 58.0:-1.3 59.0:-1.0 60.0:-1.2 61.0:-0.9 62.0:-0.8 63.0:-1.0
  64.0:-1.6 65.0:-0.9 66.0:-0.5 67.0:-0.6 68.0:-0.9 69.0:-0.5 70.0:-0.6 71.0:-0.9 72.0:-0.9
  73.0:-4.5 74.0:-0.5 76.0:0.0 78.0:0.0 80.0:-0.5 82.0:-1.5 84.0:-2.5
}