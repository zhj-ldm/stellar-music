# =====================================================================
#  观星者 The Stargazer —— .star 星谱（钢琴独奏 · 原创）
#  D 小调（主题）/ F 大调（副题）· 72 BPM · 4/4 · 36 小节 ≈ 2:03
#  编配：右手旋律（A 主题 / B 副题 / C 高潮 / D 再现）+ 左手分解和弦层
#        + 低音八度与五度加厚 + 高潮柱式和弦（pnote）；全曲仅钢琴音色
# =====================================================================

@title 观星者 The Stargazer
@slug The_Stargazer
@artist AI Composer (Stellar Engine)
@bpm 72
@bars 36
@tail 3.2
@key D minor
@reverb decay=4.0 predelay=0.030 damp=5600
@master drive=1.0 knee=0.8 ceiling=-2.5 fade=34.0

# ---------------------------------------------------------------------
# 旋律
# ---------------------------------------------------------------------
# A：主题（Dm Bb F C | Dm Bb Gm A）
melody A {
  A4:1 D5:1 F5:2 | F5:1.5 E5:0.5 D5:2 | C5:1 F5:1 A5:2 | G5:1.5 E5:0.5 C5:2 |
  D5:1 F5:1 A5:1 F5:1 | D5:1.5 C5:0.5 Bb4:2 | Bb4:1 D5:1 G5:2 | A5:1.5 G5:0.5 E5:2
}

# B：副题，转入关系大调 F（F C Dm Bb | F C Gm A）
melody B {
  F5:1 A5:1 C6:2 | C6:1.5 B5:0.5 G5:2 | A5:1 F5:1 D5:2 | D5:1 F5:1 Bb5:2 |
  C6:1 A5:1 F5:2 | G5:2 E5:1 G5:1 | Bb5:1.5 A5:0.5 G5:2 | A5:1.5 G5:0.5 E5:2
}

# C：高潮（Bb C Dm Dm | Bb C F A）
melody C {
  D5:1 F5:1 Bb5:2 | C6:1.5 Bb5:0.5 G5:2 | A5:1 F5:1 D5:2 | E5:1 F5:1 G5:1 A5:1 |
  Bb5:2 A5:1 G5:1 | G5:1.5 A5:0.5 G5:2 | F5:1 A5:1 C6:2 | A5:1.5 G5:0.5 E5:2
}

# D：再现与收束（Dm Bb F C | Bb Gm A Dm）
melody D {
  A4:1 D5:1 F5:2 | F5:1.5 E5:0.5 D5:2 | C5:1 F5:1 A5:2 | G5:1.5 E5:0.5 C5:2 |
  D5:1 F5:1 Bb5:2 | Bb5:1.5 A5:0.5 G5:2 | A5:2 E5:1 C#5:1 | D5:3.5
}

# 左手低音线（写在高八度，演奏时 semis=-12）
melody P { D3:4 | Bb2:4 | F3:4 | C3:4 | D3:4 | Bb2:4 | G3:4 | A2:4 }
melody Q { F3:4 | C3:4 | D3:4 | Bb2:4 | F3:4 | C3:4 | G3:4 | A2:4 }
melody R { Bb2:4 | C3:4 | D3:4 | D3:4 | Bb2:4 | C3:4 | F3:4 | A2:4 }
melody S { D3:4 | Bb2:4 | F3:4 | C3:4 | Bb2:4 | G3:4 | A2:4 | D3:4 }

# =====================================================================
# 0–3  序：左手分解和弦渐亮，右手在高位轻轻进入主题后半句
# =====================================================================
section intro 0 4 {
  chords Dm Bb F C
  piano gain=0.15:0.17 bright=0.60 decay=1.0 width=0.30 pattern=0,2,1,2,3,2,1,2
  theme P inst=piano semis=-12 gain=0.24 bright=0.60 legato=0.98
  theme A start=2 seg=2-4 inst=piano gain=0.16 bright=0.62 legato=0.95
}

# =====================================================================
# 4–11  主题 A：D 小调叙事主题，左手八分分解和弦
# =====================================================================
section themeA 4 8 {
  chords Dm Bb F C Dm Bb Gm A
  piano gain=0.17:0.19 bright=0.65 decay=0.98 width=0.30 pattern=0,2,1,2,3,2,1,2
  theme P inst=piano semis=-12 gain=0.27 bright=0.64 legato=0.98
  theme A inst=piano gain=0.25 bright=0.68 legato=0.95
  theme A seg=4-8 inst=piano semis=-12 gain=0.11 bright=0.64 legato=0.95
}

# =====================================================================
# 12–19  副题 B：转入 F 大调，音区抬高，十六分高位琶音铺底
# =====================================================================
section themeB 12 8 {
  chords F C Dm Bb F C Gm A
  piano gain=0.19:0.21 bright=0.68 decay=0.96 width=0.30 pattern=0,2,1,2,3,2,4,2
  piano from=4 to=8 div=16 gain=0.06 octave=12 voice=arp bright=0.78 decay=0.85 width=0.42 pattern=0,1,2,3,2,1
  theme Q inst=piano semis=-12 gain=0.28 bright=0.66 legato=0.98
  theme B inst=piano gain=0.26 bright=0.72 legato=0.95
  theme B seg=4-8 inst=piano semis=-12 gain=0.12 bright=0.66 legato=0.95
}

# =====================================================================
# 20–27  高潮 C：八度齐奏 + 低音五度加厚 + 柱式和弦重音
# =====================================================================
section climax 20 8 {
  chords Bb C Dm Dm Bb C F A
  piano gain=0.20:0.22 bright=0.72 decay=0.95 width=0.32 pattern=0,2,1,2,3,2,4,2
  piano from=2 to=8 div=16 gain=0.07 octave=12 voice=arp bright=0.80 decay=0.85 width=0.44 pattern=0,1,2,3,2,1
  theme R inst=piano semis=-12 gain=0.31 bright=0.68 legato=0.98
  theme R inst=piano semis=-5 gain=0.21 bright=0.66 legato=0.98
  theme C inst=piano gain=0.29 bright=0.78 legato=0.95
  theme C inst=piano semis=-12 gain=0.17 bright=0.72 legato=0.95
  pnote bar=20 beat=0 notes=Bb2,F3,Bb3,D4,F4,Bb4 gain=0.20 bright=0.74 dur=2.6 strum=0.014
  pnote bar=24 beat=0 notes=Bb2,F3,Bb3,D4,F4,Bb4 gain=0.20 bright=0.76 dur=2.6 strum=0.014
  pnote bar=26 beat=0 notes=F2,C3,F3,A3,C4,F4 gain=0.20 bright=0.76 dur=2.6 strum=0.014
  pnote bar=27 beat=0 notes=A2,E3,A3,C#4,E4 gain=0.17 bright=0.74 dur=1.8 strum=0.012
}

# =====================================================================
# 28–31  再现：回到 D 小调主题前半句
# =====================================================================
section reprise 28 4 {
  chords Dm Bb F C
  piano gain=0.19 bright=0.66 decay=0.98 width=0.30 pattern=0,2,1,2,3,2,1,2
  theme S seg=0-4 inst=piano semis=-12 gain=0.27 bright=0.64 legato=0.98
  theme D seg=0-4 inst=piano gain=0.25 bright=0.69 legato=0.95
}

# =====================================================================
# 32–35  尾声：渐弱收束于 D 小调主和弦（分解滚奏）
# =====================================================================
section coda 32 4 {
  chords Bb Gm A Dm
  piano gain=0.16:0.12 bright=0.60 decay=1.02 width=0.30 pattern=0,2,1,2,3,2,1,2
  theme S seg=4-8 inst=piano semis=-12 gain=0.23 bright=0.62 legato=0.98
  theme D seg=4-8 inst=piano gain=0.21 bright=0.63 legato=0.95
  theme D seg=6-8 inst=piano semis=-12 gain=0.09 bright=0.60 legato=0.95
  pnote bar=35 beat=0 notes=D2,A2,D3,F3,A3,D4 gain=0.16 bright=0.62 dur=3.0 strum=0.040
}

automation {
  0:-0.2 2:0.8 3.5:1.3
  4.0:2.6 8.0:3.2 11.5:3.6
  12.0:4.0 16.0:4.5 19.0:4.8
  20.0:5.5 21.0:5.8 24.0:5.5 27.0:5.2
  28.0:4.2 30.0:3.6 32.0:2.8
  34.0:1.6 35.0:0.6 36.0:-1.2
}