# =====================================================================
#  星火初燃 First Spark —— 最小示例星谱（16 小节，约 40 秒）
#  演示：旋律、和弦分组、铺底、合唱、固定音型、贝斯、鼓组、铜管、
#        竖琴、主题配器（弦乐+圆号+小号+合唱）、冲击/上升音效、推子自动化
# =====================================================================

@title 星火初燃 First Spark (示例)
@slug First_Spark
@artist AI Composer (Stellar Engine Demo)
@bpm 100
@bars 16
@tail 4.0
@key Am → C
@master fade=13

melody M1 {
  A4:1 C5:1 E5:2 | A4:1 C5:1 F5:2 | E5:1 G5:1 E5:2 | D5:1 E5:1 D5:1 B4:1 |
  A4:1 C5:1 E5:1 A5:1 | A5:1.5 G5:0.5 C5:2 | E5:1 G5:1 C6:2 | B4:1 D5:1 G5:2
}

melody M2 {
  C5:1 F5:1 A5:2 | B4:1 D5:1 G5:2 | C6:1.5 B5:0.5 A5:2 | D5:1 B4:1 D5:1 G5:1
}

# 0–3  序：铺底渐亮 + 风 + 远程高音
section intro 0 4 {
  chords Am:2 F:2
  pad gain=0.055 sweep=400:1400 attack=1.2 release=1.8
  sub gain=0.14
  shimmer bar=0 beat=0 beats=8 notes=A5,E6,A6 gain=0.028 attack=1.5 release=2.0
  wind bar=0 beats=8 gain=0.05
  rev at=4 beats=1.0 gain=0.08
}

# 4–11  主歌：完整节奏组 + 主题（弦乐 + 低八度圆号）渐强
section verse 4 8 {
  chords (Am F C G)*2
  impact bar=4 beat=0 gain=0.40 crash=0.4
  pad gain=0.048 sweep=1500:2400 attack=0.3 release=1.0
  sub gain=0.15
  choir gain=0.045 vowel=ah cutoff=3200 attack=0.3 release=0.9
  ost div=16 gain=0.055:0.068 cutoff=2800:3400
  bass pattern=drive gain=0.22:0.24 cutoff=270
  drums groove=1 crash=0,4 crash_gain=0.12
  harp div=16 gain=0.04 octave=12 bright=0.85 decay=2.6
  brass gain=0.055:0.07 bright=0.5:0.65 dur=3.75 swell=0.25
  theme M1 seg=0-8 inst=strings gain=0.20 cutoff=3800
  theme M1 seg=0-8 inst=horn semis=-12 gain=0.14
  fill bar=11 beats=1.0 gain=0.32
  roll at=12 beats=2.0 gain=0.03:0.13 div=8 size=0.68
  rev at=12 beats=1.0 gain=0.12
  riser at=12 beats=2.0 gain=0.16 f0=250 f1=6000 tone=A3 oct=1.8
}

# 12–15  副歌：全奏高潮
section chorus 12 4 {
  chords F G Am G
  impact bar=12 beat=0 gain=0.60 crash=0.60
  braam bar=12 beat=0 pitch=A1 dur=4.0 gain=0.20 bright=0.75
  pad gain=0.050 sweep=2600:3200 attack=0.15 release=0.9
  sub gain=0.17
  choir gain=0.060 vowel=ah cutoff=3800 attack=0.2 release=0.8
  ost div=16 gain=0.070:0.078 cutoff=3400:3800
  bass pattern=drive16 gain=0.240:0.250 cutoff=300
  drums groove=2 crash=0 crash_gain=0.14
  brass gain=0.070:0.076 bright=0.70:0.80 dur=3.75 swell=0.2
  theme M2 start=12 seg=0-4 inst=strings gain=0.235 cutoff=4500
  theme M2 start=12 seg=0-4 inst=strings semis=12 gain=0.075 cutoff=5400
  theme M2 start=12 seg=0-4 inst=trumpet gain=0.120
  theme M2 start=12 seg=0-4 inst=choir gain=0.130 vowel=ah
  stab bar=13 beat=2.5 dur=1.2 gain=0.058 bright=0.84
  fill bar=15 beats=2.0 gain=0.42
  roll at=16 beats=2.0 gain=0.03:0.14 div=8 size=0.70
  rev at=16 beats=1.5 gain=0.12
}

automation {
  0:-6.0 2.0:-4.0 4.0:-2.0 8.0:-1.0 11.0:-0.5 12.0:0.0 15.0:0.0 16.0:-1.0
}