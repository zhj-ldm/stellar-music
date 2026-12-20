#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
stellar_engine.py — 星海引擎 Stellar Engine（单文件版）
====================================================================
一套「只写曲子、不写代码」的史诗太空音乐渲染引擎。

    AI / 用户只需要写一份 .star 曲谱（纯文本，只描述音符、和弦、配器与段落），
    本文件负责其余全部工作：
        曲谱解析 → 乐理自动配和声 → 合成器演奏（零采样）→ 总线混音
        → 卷积混响 / 乒乓延迟 → 母带（EQ / 自动化 / 压缩 / 软限幅）
        → WAV 24-bit + MP3 320k + 标准 MIDI

用法：
    python stellar_engine.py scores/stellar_odyssey.star -o renders/
    python stellar_engine.py my_song.star -o out --no-mp3 --stems

依赖：Python 3.10+，numpy、scipy、soundfile；MP3 编码调用系统 ffmpeg（可选）。
曲谱语法与 AI 作曲说明见同目录《AI作曲手册.md》。
"""
from __future__ import annotations

import argparse
import copy
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from collections import defaultdict

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt, fftconvolve
from scipy.ndimage import gaussian_filter1d

SR = 44100
ENGINE_VERSION = '1.0'

# ============================================================================
# 第一部分：合成器内核（振荡器 / 乐器 / 鼓组 / 混响 / 延迟，纯数学合成）
# ============================================================================
SR = 44100

# ----------------------------------------------------------------------------
# 音高与基础工具
# ----------------------------------------------------------------------------
_PC = {'C': 0, 'C#': 1, 'Db': 1, 'D': 2, 'D#': 3, 'Eb': 3, 'E': 4, 'F': 5,
       'F#': 6, 'Gb': 6, 'G': 7, 'G#': 8, 'Ab': 8, 'A': 9, 'A#': 10,
       'Bb': 10, 'B': 11}


def note_to_midi(x) -> int:
    """'D5' / 'Bb3' / 'C#4' -> MIDI 编号；数字则原样返回。"""
    if isinstance(x, (int, float, np.integer, np.floating)):
        return int(round(float(x)))
    i = 1
    while i < len(x) and x[i] in '#b':
        i += 1
    return 12 * (int(x[i:]) + 1) + _PC[x[:i]]


def midi_to_hz(m) -> float:
    return 440.0 * 2.0 ** ((float(m) - 69.0) / 12.0)


def hz_of(x) -> float:
    return midi_to_hz(note_to_midi(x))


def trans(x, semitones: int) -> int:
    return note_to_midi(x) + semitones


def db(x: float) -> float:
    return 10.0 ** (x / 20.0)


def stereo(mono: np.ndarray, pan: float = 0.0) -> np.ndarray:
    """等功率声像：pan ∈ [-1, 1]。"""
    pan = float(np.clip(pan, -1.0, 1.0))
    th = (pan + 1.0) * np.pi / 4.0
    return np.stack([mono * np.cos(th), mono * np.sin(th)], axis=1)


def pan_signal(x: np.ndarray, pan: float) -> np.ndarray:
    """把单声道/立体声信号移到指定声像（平衡式）。"""
    if x.ndim == 1:
        return stereo(x, pan)
    pan = float(np.clip(pan, -1.0, 1.0))
    gl = min(1.0, 1.0 - pan)
    gr = min(1.0, 1.0 + pan)
    return np.stack([x[:, 0] * gl, x[:, 1] * gr], axis=1)


def normalize(x: np.ndarray, peak: float = 1.0) -> np.ndarray:
    m = np.max(np.abs(x))
    return x * (peak / m) if m > 1e-12 else x


def stereo_noise(n: int, rng: np.random.Generator, width: float = 0.6) -> np.ndarray:
    """左右相关但带展宽的白噪声。"""
    mid = rng.standard_normal(n)
    side_l = rng.standard_normal(n)
    side_r = rng.standard_normal(n)
    return np.stack([mid + width * side_l, mid + width * side_r], axis=1) / np.sqrt(1.0 + width * width)


def fade_edges(x: np.ndarray, fade_in: float = 0.002, fade_out: float = 0.01) -> np.ndarray:
    n = len(x)
    a = min(int(fade_in * SR), n // 2)
    b = min(int(fade_out * SR), n // 2)
    if a > 0:
        x[:a] *= np.linspace(0.0, 1.0, a)[:, None] if x.ndim == 2 else np.linspace(0.0, 1.0, a)
    if b > 0:
        w = np.linspace(1.0, 0.0, b) ** 2
        x[-b:] *= w[:, None] if x.ndim == 2 else w
    return x


# ----------------------------------------------------------------------------
# 滤波器
# ----------------------------------------------------------------------------
def lp(x, f: float, order: int = 2):
    sos = butter(order, min(f, SR * 0.48), 'lowpass', fs=SR, output='sos')
    return sosfilt(sos, x, axis=0)


def hp(x, f: float, order: int = 2):
    sos = butter(order, max(f, 10.0), 'highpass', fs=SR, output='sos')
    return sosfilt(sos, x, axis=0)


def bp(x, f_lo: float, f_hi: float, order: int = 2):
    f_lo = max(f_lo, 15.0)
    f_hi = min(f_hi, SR * 0.47)
    sos = butter(order, [f_lo, f_hi], 'bandpass', fs=SR, output='sos')
    return sosfilt(sos, x, axis=0)


def peak_eq(x, f: float, q: float, gain_db: float):
    """用一个窄带通叠加实现峰值提升（保持简单稳定）。"""
    g = db(gain_db) - 1.0
    if abs(g) < 1e-4:
        return x
    bw = f / max(q, 0.3)
    y = bp(x, max(30.0, f - bw * 0.5), min(SR * 0.47, f + bw * 0.5), order=2)
    return x + g * y


def tv_lowpass(x: np.ndarray, curve_hz: np.ndarray, order: int = 2) -> np.ndarray:
    """时变低通：对 min / 几何中值 / max 三个固定截止频率并行滤波后交叉淡化。"""
    n = len(x)
    if len(curve_hz) != n:
        curve_hz = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(curve_hz)), curve_hz)
    f1 = float(np.clip(curve_hz.min(), 60.0, 16000.0))
    f3 = float(np.clip(curve_hz.max(), f1 * 1.01, 17000.0))
    if f3 / f1 < 1.12:
        return lp(x, f3, order)
    f2 = float(np.sqrt(f1 * f3))
    y1, y2, y3 = lp(x, f1, order), lp(x, f2, order), lp(x, f3, order)
    lc = np.log(np.clip(curve_hz, f1, f3))
    l1, l2, l3 = np.log(f1), np.log(f2), np.log(f3)
    w12 = np.clip((lc - l1) / (l2 - l1), 0.0, 1.0)
    w23 = np.clip((lc - l2) / (l3 - l2), 0.0, 1.0)
    if x.ndim == 2:
        w12, w23 = w12[:, None], w23[:, None]
    return y1 * (1.0 - w12) + y2 * (w12 * (1.0 - w23)) + y3 * w23


# ----------------------------------------------------------------------------
# 振荡器与包络
# ----------------------------------------------------------------------------
def saw_osc(phase: np.ndarray, dt) -> np.ndarray:
    """PolyBLEP 抗混叠锯齿波，phase 单位为周期。"""
    p = phase - np.floor(phase)
    dt_arr = np.broadcast_to(np.asarray(dt, dtype=float), p.shape)
    y = 2.0 * p - 1.0
    m = p < dt_arr
    if np.any(m):
        u = p[m] / dt_arr[m]
        y[m] -= (2.0 * u - u * u - 1.0)
    m = p > 1.0 - dt_arr
    if np.any(m):
        u = (p[m] - 1.0) / dt_arr[m]
        y[m] -= (u * u + 2.0 * u + 1.0)
    return y


def env_ad(n: int, dur_s: float, a: float, d: float, s: float, r: float) -> np.ndarray:
    """攻击(升余弦) → 指数衰减到延音电平 → 释音(余弦) 包络。"""
    t = np.arange(n, dtype=float) / SR
    a = max(a, 1e-5)
    r = max(r, 1e-4)
    att = np.where(t < a, np.sin(0.5 * np.pi * np.clip(t / a, 0.0, 1.0)) ** 2, 1.0)
    if d > 0 and s < 1.0:
        dt_ = np.clip(t - a, 0.0, None)
        dec = s + (1.0 - s) * np.exp(-dt_ / max(d / 3.0, 1e-5))
    else:
        dec = np.ones(n)
    rel = np.where(t > dur_s,
                   np.cos(0.5 * np.pi * np.clip((t - dur_s) / r, 0.0, 1.0)) ** 2,
                   1.0)
    rel = np.where(t > dur_s + r, 0.0, rel)
    return att * dec * rel


def supersaw(freq: float, dur_s: float, *, voices: int = 7, detune_cents: float = 9.0,
             pan_spread: float = 0.75, a: float = 0.01, d: float = 0.15, s: float = 0.85,
             r: float = 0.25, vib_rate: float = 0.0, vib_cents: float = 0.0,
             vib_delay: float = 0.15, drift_cents: float = 0.0, seed: int = 0,
             phase_init: float | None = None) -> np.ndarray:
    """多声部失谐锯齿合奏（立体声）。"""
    rng = np.random.default_rng(seed)
    n = int(np.ceil((dur_s + r + 0.004) * SR))
    t = np.arange(n, dtype=float) / SR
    out = np.zeros((n, 2), dtype=float)
    denom = max(voices - 1, 1)
    for v in range(voices):
        pos = (2.0 * v / denom - 1.0) if voices > 1 else 0.0
        cents = detune_cents * pos + rng.uniform(-0.6, 0.6)
        f_v = freq * 2.0 ** (cents / 1200.0)
        f_t = np.full(n, f_v, dtype=float)
        if vib_cents > 0:
            vib_env = np.clip((t - vib_delay) / 0.28, 0.0, 1.0)
            f_t *= 1.0 + (vib_cents / 1200.0) * vib_env * np.sin(
                2.0 * np.pi * vib_rate * t + rng.uniform(0, 2 * np.pi))
        if drift_cents > 0:
            rate = rng.uniform(0.11, 0.33)
            f_t *= 1.0 + (drift_cents / 1200.0) * np.sin(
                2.0 * np.pi * rate * t + rng.uniform(0, 2 * np.pi))
        ph0 = phase_init if phase_init is not None else rng.uniform(0.0, 1.0)
        dt = f_t / SR
        sig = saw_osc(ph0 + np.cumsum(dt), dt)
        pan = pan_spread * pos
        th = (pan + 1.0) * np.pi / 4.0
        out[:, 0] += sig * np.cos(th)
        out[:, 1] += sig * np.sin(th)
    out /= np.sqrt(max(voices, 1))
    env = env_ad(n, dur_s, a, d, s, r)
    out *= env[:, None]
    return out


# ----------------------------------------------------------------------------
# 包络辅助
# ----------------------------------------------------------------------------
def _env_len(dur_s: float, r: float) -> int:
    return int(np.ceil((dur_s + r + 0.004) * SR))


# ----------------------------------------------------------------------------
# 乐器：铺底 Pad
# ----------------------------------------------------------------------------
def pad_note(x, dur_s: float, *, cutoff: float = 1400.0, gain: float = 1.0,
             curve: np.ndarray | None = None, a: float = 0.8, r: float = 1.8,
             voices: int = 5, detune_cents: float = 11.0, seed: int = 0) -> np.ndarray:
    """合成弦乐铺底：失谐锯齿合奏 → 高通去泥 → 低通（可时变）→ 慢起慢落。"""
    raw = supersaw(hz_of(x), dur_s, voices=voices, detune_cents=detune_cents,
                   pan_spread=0.85, a=a, d=0.0, s=1.0, r=r,
                   drift_cents=4.0, seed=seed)
    raw = hp(raw, 75.0, order=2)
    if curve is not None:
        y = tv_lowpass(raw, curve, order=2)
    else:
        y = lp(raw, cutoff, order=2)
    # 轻微空气感高频搁架
    y = peak_eq(y, 5200.0, 0.8, 1.5)
    return y * gain


# ----------------------------------------------------------------------------
# 乐器：弦乐（连奏主旋律）与弦乐跳弓（固定音型）
# ----------------------------------------------------------------------------
def string_legato(x, dur_s: float, *, gain: float = 1.0, cutoff: float = 3600.0,
                  vib_cents: float = 6.0, a: float = 0.055, r: float = 0.24,
                  voices: int = 7, seed: int = 0) -> np.ndarray:
    y = supersaw(hz_of(x), dur_s, voices=voices, detune_cents=8.5,
                 pan_spread=0.62, a=a, d=0.0, s=1.0, r=r,
                 vib_rate=5.4, vib_cents=vib_cents, vib_delay=0.14,
                 drift_cents=2.5, seed=seed)
    y = hp(y, 150.0, order=2)
    y = lp(y, cutoff, order=2)
    y = peak_eq(y, 2400.0, 0.7, 2.2)
    return y * gain


def string_spicc(x, *, gain: float = 1.0, cutoff: float = 3200.0,
                 dur_s: float = 0.10, seed: int = 0, voices: int = 3) -> np.ndarray:
    """跳弓/拨奏式短促弦乐：快速起音 + 指数衰减 + 低通。"""
    y = supersaw(hz_of(x), dur_s, voices=voices, detune_cents=7.0,
                 pan_spread=0.55, a=0.004, d=0.11, s=0.03, r=0.075, seed=seed)
    y = hp(y, 140.0, order=2)
    y = lp(y, cutoff, order=2)
    return y * gain


# ----------------------------------------------------------------------------
# 乐器：铜管（圆号/小号/长号近似）与 Braam
# ----------------------------------------------------------------------------
def brass_note(x, dur_s: float, *, gain: float = 1.0, bright: float = 0.6,
               a: float = 0.07, r: float = 0.30, voices: int = 5,
               seed: int = 0, swell: float = 0.0) -> np.ndarray:
    """
    模拟铜管：失谐锯齿 → 暗/亮两路低通，用起音后逐渐打开亮度的交叉淡化
    模拟“铜管吹亮”的过程；可叠加慢速渐强 swell。
    """
    rng = np.random.default_rng(seed)
    n = _env_len(dur_s, r)
    t = np.arange(n, dtype=float) / SR
    raw = supersaw(hz_of(x), dur_s, voices=voices, detune_cents=4.5,
                   pan_spread=0.42, a=a, d=0.10, s=0.92, r=r,
                   vib_rate=4.9, vib_cents=4.5, vib_delay=0.22, seed=seed)
    dark = lp(hp(raw, 85.0, order=2), 380.0 + 240.0 * bright, order=2)
    f_bright = 1700.0 + 1500.0 * bright
    brt = lp(hp(raw, 85.0, order=2), f_bright, order=2)
    brt = peak_eq(brt, 1100.0 + 350.0 * bright, 1.2, 2.0)
    tc = 0.055 + 0.085 * bright
    w = 1.0 - np.exp(-np.clip(t, 0, None) / tc)
    w2 = w[:, None]
    if swell > 0:
        env_s = 1.0 - swell * 0.55 * np.exp(-np.clip(t, 0, None) / (dur_s * 0.55))
        y = ((1.0 - w2) * dark + w2 * brt) * env_s[:, None]
    else:
        y = (1.0 - w2) * dark + w2 * brt
    y = np.tanh(1.25 * y) / np.tanh(1.25) * 0.9
    return y * gain


def brass_stab(x, dur_s: float, *, gain: float = 1.0, bright: float = 0.85, seed: int = 0):
    return brass_note(x, dur_s, gain=gain, bright=bright, a=0.035, r=0.22,
                      voices=6, seed=seed)


def braam(x, dur_s: float = 4.2, *, gain: float = 1.0, bright: float = 0.75, seed: int = 0):
    """史诗低频铜管轰鸣：低八度叠加 + 过载 + 慢起。"""
    rng = np.random.default_rng(seed)
    root = note_to_midi(x)
    layers = []
    for semi, g, v in [(-12, 0.8, 5), (0, 1.0, 6), (12, 0.45, 5), (7, 0.30, 4)]:
        layers.append(brass_note(root + semi, dur_s, gain=g, bright=bright,
                                 a=0.11, r=1.3, voices=v, seed=seed + semi + 17))
    y = sum(layers)
    y = lp(y, 1500.0 + 900.0 * bright, order=2)
    y = np.tanh(1.6 * y) / np.tanh(1.6)
    return y * gain


# ----------------------------------------------------------------------------
# 乐器：合唱（共振峰合成）
# ----------------------------------------------------------------------------
_VOWELS = {
    'ah': [(720.0, 1.0, 7.0), (1150.0, 0.55, 9.0), (2700.0, 0.32, 11.0), (3500.0, 0.16, 12.0)],
    'oh': [(450.0, 1.0, 7.0), (820.0, 0.50, 8.0), (2830.0, 0.24, 11.0), (3400.0, 0.10, 12.0)],
    'oo': [(350.0, 1.0, 7.0), (700.0, 0.35, 8.0), (2700.0, 0.16, 11.0)],
}


def _formant_filter(x: np.ndarray, vowel: str) -> np.ndarray:
    """x: (n,2)。并联带通模拟元音共振峰。"""
    y = 0.62 * lp(x, 1100.0, order=2)
    for f, amp, q in _VOWELS[vowel]:
        bw = f / q
        y = y + amp * bp(x, max(90.0, f - bw * 0.5), f + bw * 0.5, order=2)
    return hp(y, 120.0, order=2)


def choir_note(x, dur_s: float, *, gain: float = 1.0, vowel: str = 'ah',
               a: float = 0.35, r: float = 0.75, cutoff: float = 4200.0,
               voices: int = 7, seed: int = 0) -> np.ndarray:
    """合成人声合唱：多声部失谐锯齿（宽颤音）+ 共振峰滤波 + 气息噪声。"""
    rng = np.random.default_rng(seed)
    src = supersaw(hz_of(x), dur_s, voices=voices, detune_cents=14.0,
                   pan_spread=0.85, a=a, d=0.0, s=0.95, r=r,
                   vib_rate=5.1, vib_cents=11.0, vib_delay=0.16,
                   drift_cents=4.0, seed=seed)
    # 左右声道用略有差异的共振峰频率，获得更宽的合唱感
    yl = _formant_filter(src[:, 0], vowel)
    yr = _formant_filter(src[:, 1], vowel)
    y = np.stack([yl, yr], axis=1)
    # 气息噪声：带通 1.8–5.5 kHz，按包络起伏
    n = len(src)
    br = bp(stereo_noise(n, rng, width=0.8), 1800.0, 5500.0, order=2)
    env = env_ad(n, dur_s, a, 0.0, 1.0, r)
    y = y + 0.035 * br * env[:, None]
    y = lp(y, cutoff, order=2)
    y = peak_eq(y, 3000.0, 0.9, 2.0)
    return y * gain * 0.9


# ----------------------------------------------------------------------------
# 乐器：加性拨弦（竖琴/钢琴近似）与钟琴
# ----------------------------------------------------------------------------
def pluck_note(x, dur_s: float = 0.8, *, gain: float = 1.0, bright: float = 0.82,
               decay: float = 2.3, pan: float = 0.0, rolloff: float = 1.25,
               inharm: float = 0.00010, seed: int = 0, kind: str = 'harp') -> np.ndarray:
    rng = np.random.default_rng(seed)
    f0 = hz_of(x)
    n = int(np.ceil((dur_s + 0.30) * SR))
    t = np.arange(n, dtype=float) / SR
    y = np.zeros(n)
    kmax = min(24, int(0.45 * SR / f0))
    for k in range(1, kmax + 1):
        fk = f0 * k * np.sqrt(1.0 + inharm * k * k)
        if fk > 0.46 * SR:
            break
        amp = (bright ** (0.42 * (k - 1))) / (k ** rolloff)
        rate = decay * (1.0 + 0.20 * (k - 1)) if kind == 'harp' else decay * (1.0 + 0.11 * k)
        ph = rng.uniform(0, 2 * np.pi)
        y += amp * np.sin(2.0 * np.pi * fk * t + ph) * np.exp(-rate * t)
    # 起音：2ms 平滑 + 拨片噪声
    y *= 1.0 - np.exp(-t / 0.0018)
    click = bp(rng.standard_normal(n), 900.0, 6500.0, order=2) * np.exp(-t / 0.0035) * 0.055
    y += click
    # 收尾淡出
    rel = np.where(t > dur_s, np.cos(0.5 * np.pi * np.clip((t - dur_s) / 0.28, 0, 1)) ** 2, 1.0)
    y *= rel
    y = normalize(y, 1.0) * gain
    return stereo(y, pan)


def bell_note(x, dur_s: float = 2.6, *, gain: float = 1.0, decay: float = 0.95,
              bright: float = 0.8, pan: float = 0.0, seed: int = 0) -> np.ndarray:
    """钟琴/钢片琴：非谐分音叠加，长衰减，少量拍频展宽。"""
    rng = np.random.default_rng(seed)
    f0 = hz_of(x)
    n = int(np.ceil(dur_s * SR))
    t = np.arange(n, dtype=float) / SR
    ratios = [1.0, 2.005, 2.76, 4.07, 5.40, 6.82, 8.93]
    amps = [1.0, 0.42, 0.34, 0.18, 0.16, 0.08, 0.06]
    decs = [1.0, 0.72, 0.52, 0.42, 0.30, 0.23, 0.17]
    out = np.zeros((n, 2))
    for ch, det in enumerate((-0.7, 0.7)):
        y = np.zeros(n)
        for i, (rat, amp, dc) in enumerate(zip(ratios, amps, decs)):
            fk = f0 * rat + det * (i + 1) * 0.29
            if fk > 0.46 * SR:
                continue
            a = amp * (bright ** (0.5 * i))
            y += a * np.sin(2.0 * np.pi * fk * t + rng.uniform(0, 2 * np.pi)) * \
                np.exp(-decay * dc * 3.0 * t)
        out[:, ch] = y
    out *= (1.0 - np.exp(-t / 0.002))[:, None]
    out = fade_edges(out, 0.001, 0.25)
    out = normalize(out, 1.0) * gain
    return pan_signal(out, pan)


# ----------------------------------------------------------------------------
# 乐器：贝斯组
# ----------------------------------------------------------------------------
def sub_note(x, dur_s: float, *, gain: float = 1.0, a: float = 0.08, r: float = 0.35,
             sub_ratio: float = 0.55, seed: int = 0) -> np.ndarray:
    """低音持续音：基频 + 低八度超低 + 2 次谐波，轻微饱和。"""
    rng = np.random.default_rng(seed)
    f = hz_of(x)
    n = _env_len(dur_s, r)
    t = np.arange(n, dtype=float) / SR
    ph = rng.uniform(0, 2 * np.pi)
    y = (0.88 * np.sin(2 * np.pi * f * t + ph)
         + sub_ratio * np.sin(2 * np.pi * 0.5 * f * t + 0.3)
         + 0.12 * np.sin(2 * np.pi * 2.0 * f * t + 1.1))
    env = env_ad(n, dur_s, a, 0.0, 1.0, r)
    y = np.tanh(1.2 * y * env) / np.tanh(1.2) * gain
    return stereo(y, 0.0)


def pulse_bass(x, dur_s: float, *, gain: float = 1.0, accent: float = 1.0,
               cutoff: float = 280.0, decay: float = 2.6, seed: int = 0) -> np.ndarray:
    """有推动力的合成贝斯：锯齿滤波 + 正弦基频/低八度，短促起音。"""
    rng = np.random.default_rng(seed)
    f = hz_of(x)
    n = _env_len(dur_s, 0.075)
    t = np.arange(n, dtype=float) / SR
    dt = np.full(n, f / SR)
    saw = saw_osc(rng.uniform(0, 1) + np.cumsum(dt), dt)
    saw2 = saw_osc(rng.uniform(0, 1) + np.cumsum(dt * 1.003), dt * 1.003)
    raw = 0.55 * saw + 0.45 * saw2
    raw = lp(raw, cutoff * (0.8 + 0.5 * accent), order=2)
    raw = np.tanh(1.5 * raw) / np.tanh(1.5) * np.exp(-decay * 0.35 * t)
    osc = (0.85 * np.sin(2 * np.pi * f * t) + 0.42 * np.sin(2 * np.pi * 0.5 * f * t + 0.2)
           + 0.16 * np.sin(2 * np.pi * 2 * f * t + 0.7))
    env = env_ad(n, dur_s, 0.005, 0.12, 0.68, 0.075)
    y = (0.62 * raw + 0.72 * osc) * env
    y = np.tanh(1.25 * y) / np.tanh(1.25) * gain * (0.72 + 0.28 * accent)
    return stereo(y, 0.0)


# ----------------------------------------------------------------------------
# 鼓组：全部由数学函数合成
# ----------------------------------------------------------------------------
def make_kick(gain: float = 1.0, *, f_start: float = 150.0, f_end: float = 45.0,
              decay: float = 0.24, click: float = 0.22, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int((decay * 5.2 + 0.12) * SR)
    t = np.arange(n, dtype=float) / SR
    f_t = f_end + (f_start - f_end) * np.exp(-t / 0.034)
    ph = 2 * np.pi * np.cumsum(f_t) / SR
    body = np.sin(ph) * np.exp(-t / decay)
    knock = 0.22 * np.sin(2.0 * ph + 0.2) * np.exp(-t / (decay * 0.34))
    c_nz = rng.standard_normal(n)
    c = bp(c_nz, 1200.0, 5200.0, order=2) * np.exp(-t / 0.004) * click
    y = np.tanh(1.45 * (body + knock)) / np.tanh(1.45) + c
    y = fade_edges(y, 0.0005, 0.03) * gain
    return stereo(y, 0.0)


def make_taiko(gain: float = 1.0, *, base: float = 60.0, size: float = 1.0,
               seed: int = 0) -> np.ndarray:
    """太鼓：下滑音高正弦 + 非谐鼓腔泛音 + 鼓皮噪声。"""
    rng = np.random.default_rng(seed)
    n = int((0.95 * size + 0.25) * SR)
    t = np.arange(n, dtype=float) / SR
    f_t = base + base * 1.85 * np.exp(-t / 0.028)
    ph = 2 * np.pi * np.cumsum(f_t) / SR
    body = np.sin(ph) * np.exp(-t / (0.23 * size))
    body += 0.46 * np.sin(1.52 * ph + 0.35) * np.exp(-t / (0.115 * size))
    body += 0.22 * np.sin(2.31 * ph + 1.1) * np.exp(-t / (0.062 * size))
    body += 0.10 * np.sin(3.6 * ph + 0.2) * np.exp(-t / (0.035 * size))
    nz = rng.standard_normal(n)
    skin = bp(nz, 110.0, 1300.0, order=2) * np.exp(-t / 0.024) * 0.55
    skin += hp(nz, 2400.0, order=2) * np.exp(-t / 0.004) * 0.13
    y = np.tanh(1.7 * (body + skin)) / np.tanh(1.7)
    y = fade_edges(y, 0.0005, 0.05) * gain
    return stereo(y, 0.0)


def make_snare(gain: float = 1.0, *, size: float = 1.0, bright: float = 1.0,
               roll: bool = False, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    dec = (0.055 if roll else 0.095) * size
    n = int((dec * 5.5 + 0.05) * SR)
    t = np.arange(n, dtype=float) / SR
    nz = stereo_noise(n, rng, width=0.4)
    body = bp(nz, 170.0, 7200.0, order=2) * np.exp(-t / dec)[:, None]
    rattle = hp(nz, 3200.0, order=2) * np.exp(-t / (dec * 0.8))[:, None] * 0.68 * bright
    crack = bp(nz, 4200.0, 11000.0, order=2) * np.exp(-t / 0.010)[:, None] * 0.42 * bright
    tone = np.sin(2 * np.pi * (188.0 * t + 0.7 * np.exp(-t / 0.012) * -0.6)) * np.exp(-t / (dec * 0.5))
    y = 0.82 * body + 0.55 * rattle + 0.28 * crack + stereo(tone * 0.46, 0.0)
    y = np.tanh(1.35 * y) / np.tanh(1.35)
    y = fade_edges(y, 0.0004, 0.02) * gain
    return y


def make_clap(gain: float = 1.0, *, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(0.32 * SR)
    t = np.arange(n, dtype=float) / SR
    nz = bp(stereo_noise(n, rng, width=0.6), 900.0, 5200.0, order=2)
    env = np.zeros(n)
    for dly, amp in [(0.0, 0.7), (0.011, 0.85), (0.023, 1.0)]:
        k = int(dly * SR)
        env[k:] += amp * np.exp(-np.clip(t[:n - k], 0, None) / 0.011)
    tail = np.exp(-t / 0.085) * 0.45
    env = env + tail
    y = nz * env[:, None]
    y = fade_edges(y, 0.0003, 0.02) * gain
    return y


def make_hat(gain: float = 1.0, *, open_: bool = False, pan: float = 0.18,
             seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    dec = 0.11 if open_ else 0.022
    n = int((dec * 5.0 + 0.02) * SR)
    t = np.arange(n, dtype=float) / SR
    nz = stereo_noise(n, rng, width=0.5)
    y = hp(nz, 7200.0, order=2) * np.exp(-t / dec)[:, None]
    # 金属感：几个高频正弦拍频
    for f, a in [(8200.0, 0.14), (10450.0, 0.10), (12300.0, 0.07)]:
        y += a * np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28))[:, None] * np.exp(-t / (dec * 0.8))[:, None]
    y = fade_edges(y, 0.0003, 0.015) * gain
    return pan_signal(y, pan)


def make_crash(gain: float = 1.0, *, dur: float = 2.8, pan: float = 0.0, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n, dtype=float) / SR
    nz = stereo_noise(n, rng, width=0.85)
    y = hp(nz, 3200.0, order=2) * (np.exp(-t * 5.2 / dur))[:, None]
    y = y * (1.0 - np.exp(-t / 0.003))[:, None]
    # 高频金属泛音簇
    for f in [4100.0, 5230.0, 6710.0, 8120.0, 9800.0, 11300.0]:
        for ch in range(2):
            ff = f * (1.0 + 0.004 * (ch * 2 - 1))
            y[:, ch] += 0.045 * np.sin(2 * np.pi * ff * t + rng.uniform(0, 6.28)) * \
                np.exp(-t * (6.0 + rng.uniform(0, 2.0)) / dur)
    y = fade_edges(y, 0.001, 0.35)
    y = normalize(y, 1.0) * gain
    return pan_signal(y, pan)


def make_riser(dur_s: float, gain: float = 1.0, *, f0: float = 240.0, f1: float = 6500.0,
               tone_note=None, tone_octaves: float = 2.0, seed: int = 0) -> np.ndarray:
    """噪声扫频上升 + 可选音高上滑合成音簇。尾端保持能量，便于接冲击。"""
    rng = np.random.default_rng(seed)
    n = int(dur_s * SR)
    t = np.arange(n, dtype=float) / SR
    nz = stereo_noise(n, rng, width=0.8)
    M = 28
    hop = max(1, n // M)
    win_len = hop * 2
    win = np.hanning(win_len)
    out = np.zeros((n, 2))
    fcs = np.geomspace(f0, f1, M)
    for j, fc in enumerate(fcs):
        a = j * hop
        b = min(a + win_len, n)
        if b - a < 16:
            continue
        seg = bp(nz[a:b], max(80.0, fc / 1.75), min(17500.0, fc * 1.75), order=2)
        out[a:b] += seg * win[: b - a, None]
    env = (t / dur_s) ** 2.15
    # 末端 18ms 淡出避免爆音
    kf = min(n, int(0.018 * SR))
    env[-kf:] *= np.linspace(1.0, 0.0, kf) ** 2
    y = out * env[:, None]
    if tone_note is not None:
        fbase = hz_of(tone_note)
        gl = (t / dur_s) ** 1.35
        for semi, g in [(0.0, 0.20), (7.0, 0.12), (12.0, 0.10)]:
            f_t = fbase * 2.0 ** (semi / 12.0) * 2.0 ** (tone_octaves * gl)
            ph = 2 * np.pi * np.cumsum(f_t) / SR + rng.uniform(0, 6.28)
            trem = 0.72 + 0.28 * np.sin(2 * np.pi * (5.0 + 8.0 * gl) * t)
            y += (g * np.sin(ph) * trem * env)[:, None] * np.array([0.9, 0.7])[None, :]
    # 适当归一化
    y = y / (np.max(np.abs(y)) + 1e-9) * gain
    return y


def make_rev_cymbal(dur_s: float, gain: float = 1.0, *, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(dur_s * SR)
    t = np.arange(n, dtype=float) / SR
    nz = stereo_noise(n, rng, width=0.85)
    y = hp(nz, 3800.0, order=2)
    y = bp(y, 4500.0, 14000.0, order=2)
    env = (np.exp(t / dur_s * 4.2) - 1.0) / (np.exp(4.2) - 1.0)
    env *= 0.86 + 0.14 * np.sin(2 * np.pi * 13.0 * t) ** 2
    y = y * env[:, None]
    y[-int(0.015 * SR):] *= np.linspace(1.0, 0.0, int(0.015 * SR))[:, None] ** 2
    y = normalize(y, 1.0) * gain
    return y


def make_impact(gain: float = 1.0, *, sub_f: float = 44.0, dur: float = 3.4,
                crash: float = 0.5, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n, dtype=float) / SR
    f_t = sub_f + 95.0 * np.exp(-t / 0.045)
    ph = 2 * np.pi * np.cumsum(f_t) / SR
    boom = np.sin(ph) * np.exp(-t / 0.62)
    boom += 0.45 * np.sin(0.72 * ph + 0.4) * np.exp(-t / 1.1)
    boom = np.tanh(1.4 * boom) / np.tanh(1.4)
    nz = stereo_noise(n, rng, width=0.5)
    rumble = bp(nz, 32.0, 260.0, order=2) * np.exp(-t / 0.20)[:, None] * 0.6
    y = stereo(boom, 0.0) + rumble
    if crash > 0:
        c = make_crash(gain=crash, dur=min(dur, 3.0), seed=seed + 99)
        m = min(len(c), n)
        y[:m] += c[:m] * 0.75
    y = fade_edges(y, 0.001, 0.3)
    y = normalize(y, 1.0) * gain
    return y


def make_whoosh(dur_s: float = 1.4, gain: float = 1.0, *, pan_from: float = -0.8,
                pan_to: float = 0.8, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(dur_s * SR)
    t = np.arange(n, dtype=float) / SR
    env = np.sin(np.pi * t / dur_s) ** 2.5
    nz = rng.standard_normal(n)
    lo = bp(nz, 280.0, 1500.0, order=2) * (1.0 - t / dur_s) + bp(nz, 1200.0, 6000.0, order=2) * (t / dur_s)
    pans = np.linspace(pan_from, pan_to, n)
    th = (pans + 1.0) * np.pi / 4.0
    out = np.stack([lo * env * np.cos(th), lo * env * np.sin(th)], axis=1)
    return normalize(out, 1.0) * gain


# ----------------------------------------------------------------------------
# 空间混响与延迟
# ----------------------------------------------------------------------------
def make_hall_ir(decay: float = 4.2, *, predelay: float = 0.028, damp: float = 5200.0,
                 seed: int = 7) -> np.ndarray:
    """合成音乐厅脉冲响应：指数衰减的立体声噪声 + 几次早期反射。"""
    rng = np.random.default_rng(seed)
    n = int(decay * SR)
    t = np.arange(n, dtype=float) / SR
    env = 10.0 ** (-3.0 * t / decay)
    nzl = rng.standard_normal(n)
    nzr = rng.standard_normal(n)
    # 让左右声道有一定相关性但保留宽度
    mid = rng.standard_normal(n)
    nzl = 0.32 * mid + 0.80 * nzl
    nzr = 0.32 * mid + 0.80 * nzr
    ir = np.stack([nzl, nzr], axis=1) * env[:, None]
    ir = lp(ir, damp, order=2)
    ir = hp(ir, 150.0, order=2)
    # 早期反射
    pre = int(predelay * SR)
    out = np.zeros((n + pre, 2))
    out[pre:] = ir
    for d_ms, g, pan in [(11.0, 0.55, -0.6), (19.0, 0.45, 0.5), (31.0, 0.36, -0.2),
                         (43.0, 0.28, 0.7), (59.0, 0.20, -0.7)]:
        k = int(d_ms / 1000.0 * SR)
        if k < n:
            w = rng.standard_normal(2048) * np.exp(-np.arange(2048) / 380.0)
            sig = lp(w, 4500.0, order=2) * g
            gl = np.sqrt(0.5 * (1.0 - pan))
            gr = np.sqrt(0.5 * (1.0 + pan))
            m = min(len(sig), len(out) - k)
            out[k:k + m, 0] += sig[:m] * gl
            out[k:k + m, 1] += sig[:m] * gr
    # 能量归一化（单位 L2 能量）：卷积后湿声 RMS ≈ send × 干声 RMS
    e = np.sqrt(np.sum(out[:, 0] ** 2 + out[:, 1] ** 2) + 1e-12)
    out /= e
    return out


def convolve_reverb(x: np.ndarray, ir: np.ndarray) -> np.ndarray:
    n = len(x)
    yl = fftconvolve(x[:, 0], ir[:, 0], mode='full')[:n]
    yr = fftconvolve(x[:, 1], ir[:, 1], mode='full')[:n]
    return np.stack([yl, yr], axis=1)


def pingpong_delay(x: np.ndarray, delay_s: float, feedback: float = 0.38,
                   taps: int = 4, damp: float = 5200.0) -> np.ndarray:
    """返回纯湿声的乒乓延迟（原信号请另行保留）。"""
    n = len(x)
    k = int(round(delay_s * SR))
    out = np.zeros_like(x)
    cur = x.copy()
    for i in range(1, taps + 1):
        shift = k * i
        if shift >= n:
            break
        cur = lp(cur, damp, order=1) * feedback
        seg = cur[: n - shift]
        if i % 2 == 1:
            out[shift:, 0] += seg[:, 1] * 0.75 + seg[:, 0] * 0.25
            out[shift:, 1] += seg[:, 0] * 0.25 + seg[:, 1] * 0.15
        else:
            out[shift:, 1] += seg[:, 0] * 0.75 + seg[:, 1] * 0.25
            out[shift:, 0] += seg[:, 1] * 0.25 + seg[:, 0] * 0.15
    return out

# ============================================================================
# 乐理：和弦符号解析与自动声部配置（Voicing）
# ============================================================================
# 性质名 → 相对根音的半音音程（仅用于判断三音 / 七音 / 延伸音，配器声部由下方规则生成）
QUALITIES = {
    '': [0, 4, 7], 'm': [0, 3, 7], '5': [0, 7], 'dim': [0, 3, 6], 'aug': [0, 4, 8],
    'sus2': [0, 2, 7], 'sus4': [0, 5, 7], 'sus': [0, 5, 7],
    'add9': [0, 4, 7, 14], 'add2': [0, 4, 7, 14], 'madd9': [0, 3, 7, 14],
    '6': [0, 4, 7, 9], 'm6': [0, 3, 7, 9],
    '7': [0, 4, 7, 10], 'maj7': [0, 4, 7, 11], 'm7': [0, 3, 7, 10],
    'm7b5': [0, 3, 6, 10], 'dim7': [0, 3, 6, 9],
    '9': [0, 4, 7, 10, 14], 'maj9': [0, 4, 7, 11, 14], 'm9': [0, 3, 7, 10, 14],
    'add11': [0, 4, 7, 17], 'm11': [0, 3, 7, 10, 17], '7sus4': [0, 5, 7, 10],
    '9sus4': [0, 5, 7, 10, 14], 'maj7#11': [0, 4, 7, 11, 18], '13': [0, 4, 7, 10, 21],
}
_QUALITY_ALIASES = {
    'M': '', 'maj': '', 'min': 'm', 'minor': 'm', 'major': '', 'dom7': '7',
    'madd9': 'madd9', 'm(add9)': 'madd9', 'sus4': 'sus4', 'sus2': 'sus2', 'sus': 'sus',
}
_CHORD_RE = re.compile(r'^([A-G][#b]?)(.*?)(?:/([A-G][#b]?))?$')
_voicing_cache: dict = {}


def parse_chord(sym: str):
    """把和弦符号拆成 (root_pc, quality, bass_pc)。支持 Dm / Bb / F#m7 / Cmaj7 / Dsus2 / Am/G。"""
    m = _CHORD_RE.match(sym.strip())
    if not m:
        raise ValueError(f'无法解析的和弦符号: {sym!r}')
    root_s, q, bass_s = m.groups()
    q = q.strip()
    q = _QUALITY_ALIASES.get(q, q)
    if q not in QUALITIES:
        raise ValueError(f'无法解析的和弦性质: {sym!r}（“{q}”不在支持列表 {sorted(set(QUALITIES))} 中）')
    root_pc = _PC[root_s]
    bass_pc = _PC[bass_s] if bass_s else root_pc
    return root_pc, q, bass_pc


def _third_of(q: str) -> int:
    if q.startswith('m') and not q.startswith('maj'):
        return 3
    if 'sus2' in q:
        return 2
    if 'sus' in q:
        return 5
    if 'dim' in q:
        return 3
    return 4


def auto_voicing(sym: str) -> dict:
    """
    由和弦符号自动生成 4 组声部（全部为 MIDI 编号）：
      bass  : 低音区根音（A1–G#2，符合史诗配器的低音位置）
      pad   : 6 音开放排列（根-五-八-三/挂-五-加九），铺底专用
      arp   : 4 音分解和弦（G2–F#3 起的根-五-八-三/挂），竖琴、固定音型专用
      choir : 4 音合唱排列（arp 高八度），合唱与和声专用
    这套规则能让同一和弦在所有音区保持统一的音色与厚度。
    """
    if sym in _voicing_cache:
        return _voicing_cache[sym]
    root_pc, q, bass_pc = parse_chord(sym)
    third = _third_of(q)
    bass = 33 + ((bass_pc - 9) % 12)
    top_extra = 0 if (q in ('sus', 'sus4') or (q == '' and root_pc == 9)) else 2
    pad = [bass, bass + 7, bass + 12, bass + 12 + third, bass + 19, bass + 24 + top_extra]
    arp_root = 43 + ((root_pc - 7) % 12)
    arp = [arp_root, arp_root + 7, arp_root + 12, arp_root + 12 + third]
    cr = arp_root + 12
    choir = [cr, cr + 7, cr + 12, cr + 12 + third]
    v = {'bass': bass, 'pad': pad, 'arp': arp, 'choir': choir}
    _voicing_cache[sym] = v
    return v


# ----------------------------------------------------------------------------
# 编曲预设：固定音型、重音、贝斯节奏型
# ----------------------------------------------------------------------------
P16 = [0, 1, 2, 3, 2, 1, 2, 3, 0, 1, 2, 3, 2, 1, 3, 2]
P16B = [0, 2, 1, 3, 2, 3, 1, 3, 0, 2, 1, 3, 2, 3, 2, 1]
P8 = [0, 1, 2, 3, 2, 1, 2, 3]
ACC16 = [1.0, 0.62, 0.72, 0.82, 0.65, 0.58, 0.80, 0.74,
         0.95, 0.62, 0.72, 0.82, 0.65, 0.60, 0.85, 0.76]
ACC8 = [1.0, 0.66, 0.80, 0.70, 0.92, 0.66, 0.82, 0.74]
ACC_CUSTOM = [1.0, 0.80, 0.90, 0.80]

BASS_PATTERNS = {
    'quarter': ([0.0, 1.0, 2.0, 3.0], [0, 0, 0, 0], [1.0, 0.8, 0.9, 0.8]),
    '8': ([0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5],
          [0, 0, 0, 12, 0, 0, 12, 0], [1.0, 0.72, 0.85, 0.74, 0.95, 0.72, 0.86, 0.78]),
    'drive': ([0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5],
              [0, 0, 12, 0, 0, 12, 0, 7], [1.0, 0.72, 0.86, 0.74, 0.95, 0.78, 0.88, 0.82]),
    'drive16': ([0.0, 0.5, 0.75, 1.0, 1.5, 1.75, 2.0, 2.5, 2.75, 3.0, 3.5, 3.75],
                [0, 0, 12, 0, 0, 12, 0, 0, 12, 0, 0, 7],
                [1.0, 0.74, 0.66, 0.9, 0.76, 0.68, 0.98, 0.74, 0.68, 0.9, 0.78, 0.7]),
}

BUS_NAMES = ['sub', 'bass', 'pads', 'choir', 'ost', 'lead', 'brass',
             'pluck', 'bells', 'drums', 'fx', 'piano']

# 总线混音预设（《星海远征》调校值）：静态电平 / 混响发送量 / 高通分频点
MIX_PRESET = {
    'gain': {'sub': 0.60, 'bass': 0.82, 'pads': 1.78, 'choir': 2.45, 'ost': 9.60,
             'lead': 0.88, 'brass': 0.87, 'pluck': 4.30, 'bells': 3.10,
             'drums': 0.76, 'fx': 0.86, 'piano': 1.0},
    'send': {'sub': 0.010, 'bass': 0.020, 'pads': 0.30, 'choir': 0.36, 'ost': 0.22,
             'lead': 0.28, 'brass': 0.24, 'pluck': 0.28, 'bells': 0.44,
             'drums': 0.100, 'fx': 0.30, 'piano': 0.26},
    'hpf': {'sub': 22.0, 'bass': 32.0, 'pads': 140.0, 'choir': 180.0, 'ost': 170.0,
            'lead': 130.0, 'brass': 80.0, 'pluck': 150.0, 'bells': 450.0,
            'drums': 30.0, 'fx': None, 'piano': 28.0},
    'delay': {'pluck': (0.30, 0.75, 0.42, 5), 'bells': (0.38, 0.75, 0.45, 5),
              'lead': (0.12, 1.50, 0.32, 3)},   # 总线: (湿声量, 延迟[拍], 反馈, 回声次数)
}

# 母带预设：倾斜均衡（频率 Hz → 增益 dB）、粘合压缩、限幅
MASTER_EQ = [
    (20.0, -3.5), (45.0, -2.8), (90.0, -1.6), (160.0, -0.4), (260.0, 0.2),
    (500.0, 0.4), (1000.0, 0.7), (2000.0, 2.0), (3200.0, 3.6), (5000.0, 4.8),
    (8000.0, 6.0), (12000.0, 6.6), (16000.0, 5.0), (19000.0, 0.0),
]
GLUE_THR = -12.5
GLUE_RATIO = 1.6


# ============================================================================
# 曲谱数据结构与解析器（.star 星谱）
# ============================================================================
from dataclasses import dataclass, field


class ScoreError(Exception):
    """曲谱语法 / 内容错误（携带出错行号）。"""
    pass


@dataclass
class Segment:
    start: float      # 绝对小节位置（0 起，可为半小节 .5）
    dur: float        # 持续小节数
    chord: str


@dataclass
class Layer:
    cmd: str
    frm: float        # 绝对起始小节（含）
    to: float         # 绝对结束小节（不含）
    p: dict           # 参数
    pos: list = field(default_factory=list)
    line: int = 0


@dataclass
class Section:
    name: str
    start: float
    length: float
    chords: list
    layers: list
    line: int = 0


@dataclass
class Score:
    meta: dict = field(default_factory=dict)
    voices: dict = field(default_factory=dict)      # 和弦名 → {'bass','pad','arp','choir'}
    melodies: dict = field(default_factory=dict)    # 名称 → [(bar, beat, dur_beats, note_name)]
    sections: list = field(default_factory=list)
    automation: list = field(default_factory=list)  # [(bar, dB)]
    reverb: dict = field(default_factory=dict)
    master: dict = field(default_factory=dict)
    src: str = '<score>'


# 层（跟随和弦时间线）与单次事件（cue）
LAYER_CMDS = {'pad', 'choir', 'sub', 'subpulse', 'brass', 'ost', 'oststack', 'harp',
              'bass', 'drums', 'heart', 'hats', 'chime', 'shimmer', 'highnote', 'theme', 'piano'}
CUE_CMDS = {'bell', 'hit', 'fill', 'roll', 'groove', 'impact', 'braam', 'riser',
            'rev', 'whoosh', 'wind', 'stab', 'subhit', 'subdrone', 'pnote'}


def _num(tok):
    try:
        v = float(tok)
    except ValueError:
        return None
    if re.fullmatch(r'[+-]?\d+', tok):
        return int(v)
    return v


def parse_value(s: str):
    """把参数值字符串转成：数字 / 数字列表 / 数字对(a:b) / 字符串 / 字符串列表。"""
    if ',' in s:
        return [parse_value(x) for x in s.split(',') if x != '']
    if ':' in s:
        parts = s.split(':')
        if len(parts) == 2:
            a, b = _num(parts[0]), _num(parts[1])
            if a is not None and b is not None:
                return (a, b)
        return s
    if s == 'on':
        return 1
    if s == 'off':
        return 0
    v = _num(s)
    return v if v is not None else s


def _split_tokens(line: str):
    """拆一行：返回 (位置参数列表, 键值字典)。"""
    pos, kv = [], {}
    for t in line.split():
        if '=' in t and not t.startswith('='):
            k, v = t.split('=', 1)
            kv[k.strip()] = parse_value(v.strip())
        else:
            pos.append(t)
    return pos, kv


def _parse_chord_tokens(toklist, src, ln):
    joined = ' '.join(toklist)
    joined = re.sub(r'\)\s*\*\s*(\d+)', r') *\1', joined)   # 分组重复：(...)*2 → ) *2
    joined = re.sub(r'([()])', r' \1 ', joined)
    toks = joined.split()
    out = []
    i = 0
    while i < len(toks):
        t = toks[i]
        if t == '(':
            grp = []
            i += 1
            while i < len(toks) and toks[i] != ')':
                grp.append(toks[i])
                i += 1
            if i >= len(toks):
                raise ScoreError(f'{src}:{ln}: 和弦分组缺少右括号 )')
            i += 1
            mult = 1
            if i < len(toks) and toks[i].startswith('*'):
                try:
                    mult = int(toks[i][1:])
                except ValueError:
                    raise ScoreError(f'{src}:{ln}: 重复次数写法应为 *N: {toks[i]}')
                i += 1
            out += _parse_chord_tokens(grp, src, ln) * mult
            continue
        i += 1
        mult = 1
        m = re.match(r'^(.*?)\*(\d+)$', t)
        if m:
            t, mult = m.group(1), int(m.group(2))
        if ':' in t:
            nm, ds = t.rsplit(':', 1)
            try:
                dur = float(ds)
            except ValueError:
                raise ScoreError(f'{src}:{ln}: 和弦时值无效: {t}')
        else:
            nm, dur = t, 1.0
        if dur <= 0:
            raise ScoreError(f'{src}:{ln}: 和弦时值必须为正: {t}')
        nm = nm.strip()
        if not nm:
            raise ScoreError(f'{src}:{ln}: 空的 chords 片段')
        out += [(nm, float(dur))] * mult
    return out


def _parse_melody_body(body, src):
    notes = []
    cum = 0.0
    for ln, s in body:
        for t in s.replace('|', ' ').split():
            if ':' in t:
                name, ds = t.rsplit(':', 1)
                try:
                    dur = float(ds)
                except ValueError:
                    raise ScoreError(f'{src}:{ln}: 音符时值无效: {t}')
            else:
                if t in ('|',):
                    continue
                name, dur = t, 1.0
            if dur <= 0:
                raise ScoreError(f'{src}:{ln}: 音符时值必须为正: {t}')
            if name in ('r', 'R', '-'):
                cum = round(cum + dur, 6)
                continue
            try:
                note_to_midi(name)
            except Exception:
                raise ScoreError(f'{src}:{ln}: 无法识别的音名: {name!r}（示例：D5、Bb4、C#6）')
            bar = int(math.floor(cum / 4.0 + 1e-9))
            beat = cum - bar * 4.0
            if abs(beat - round(beat)) < 1e-6:
                beat = float(round(beat))
            notes.append((bar, round(beat, 4), dur, name))
            cum = round(cum + dur, 6)
    if not notes:
        raise ScoreError(f'{src}: 旋律块为空')
    return notes


def _check_voice_dict(d, src, what):
    need = {'bass': 1, 'pad': 6, 'arp': 4, 'choir': 4} if False else None
    out = {}
    for k in ('bass', 'pad', 'arp', 'choir'):
        if k not in d:
            raise ScoreError(f'{src}: {what} 缺少 {k}= 声部定义')
        v = d[k]
        vals = v if isinstance(v, list) else [v]
        try:
            midis = [note_to_midi(x) for x in vals]
        except Exception:
            raise ScoreError(f'{src}: {what} 的 {k}= 声部含有无法识别的音名: {v}')
        if k == 'bass':
            if len(midis) != 1:
                raise ScoreError(f'{src}: {what} 的 bass= 只能有一个音')
            out[k] = midis[0]
        else:
            want = 6 if k == 'pad' else 4
            if len(midis) != want:
                raise ScoreError(f'{src}: {what} 的 {k}= 需要 {want} 个音，当前 {len(midis)} 个')
            out[k] = midis
    return out


def _parse_section(score: Score, name: str, head_rest: str, body, ln0: int, src: str):
    parts = head_rest.split()
    if len(parts) != 3:
        raise ScoreError(f'{src}:{ln0}: section 声明格式应为：section 名称 起始小节 长度小节 {{')
    name = parts[0]
    try:
        start = float(parts[1])
        length = float(parts[2])
    except ValueError:
        raise ScoreError(f'{src}:{ln0}: section 的起始小节与长度必须是数字: {head_rest!r}')
    if length <= 0:
        raise ScoreError(f'{src}:{ln0}: section 长度必须大于 0')
    chords = None
    layers = []
    for ln, s in body:
        tok = s.split()
        cmd = tok[0]
        if cmd == 'chords':
            if chords is not None:
                raise ScoreError(f'{src}:{ln}: 一个 section 内只能写一行 chords')
            chords = _parse_chord_tokens(tok[1:], src, ln)
            total = sum(d for _, d in chords)
            if abs(total - length) > 1e-6:
                raise ScoreError(f'{src}:{ln}: chords 总时值 {total:g} 小节，与 section 长度 {length:g} 不一致')
            continue
        pos, kv = _split_tokens(' '.join(tok[1:]))
        pos = [cmd] + pos
        cmd = cmd
        if cmd == 'shimmer' and 'bar' in kv:      # 单次 shimmer 事件
            layers.append(Layer('shimmer_cue', start, start + length, kv, [], ln))
            continue
        if cmd in LAYER_CMDS:
            frm_rel = float(kv.pop('from', 0.0))
            to_rel = float(kv.pop('to', length))
            if not (0.0 <= frm_rel < to_rel <= length + 1e-9):
                raise ScoreError(f'{src}:{ln}: {cmd} 的 from/to（{frm_rel:g}/{to_rel:g}）超出 section 范围 0..{length:g}')
            layers.append(Layer(cmd, start + frm_rel, start + to_rel, kv, pos, ln))
        elif cmd in CUE_CMDS:
            layers.append(Layer(cmd, start, start + length, kv, pos, ln))
        else:
            raise ScoreError(f'{src}:{ln}: 未知指令 {cmd!r}（层指令：{sorted(LAYER_CMDS)}；事件指令：{sorted(CUE_CMDS)}…）')
    if chords is None:
        raise ScoreError(f'{src}:{ln0}: section {name} 缺少 chords 行')
    if not layers:
        raise ScoreError(f'{src}:{ln0}: section {name} 是空的（没有任何配器或事件）')
    return Section(name, start, length, chords, layers, ln0)


def parse_score_text(text: str, src: str = '<score>') -> Score:
    score = Score(src=src)
    raw = []
    for i, line in enumerate(text.splitlines(), 1):
        # 注释以“行首 #”或“空白后的 #”开始；这样 C#6、F#m7 等升号音名不会被误当注释
        s = re.split(r'(?:^|\s)#', line, maxsplit=1)[0].strip()
        if s:
            raw.append((i, s))
    idx, n = 0, len(raw)
    while idx < n:
        ln, s = raw[idx]
        if s.startswith('@'):
            m = re.match(r'^@(\w+)\s*(.*)$', s)
            if not m:
                raise ScoreError(f'{src}:{ln}: 无法解析的全局指令: {s}')
            key, val = m.group(1).lower(), m.group(2).strip()
            if key in ('title', 'artist', 'slug', 'key'):
                score.meta[key] = val
            elif key in ('bpm', 'bars', 'tail'):
                v = _num(val)
                if v is None or v <= 0:
                    raise ScoreError(f'{src}:{ln}: @{key} 需要一个正数，得到 {val!r}')
                score.meta[key] = float(v)
            elif key == 'reverb':
                _, kv = _split_tokens(val)
                score.reverb.update(kv)
            elif key == 'master':
                _, kv = _split_tokens(val)
                score.master.update(kv)
            else:
                raise ScoreError(f'{src}:{ln}: 未知全局指令 @{key}（可用：title artist slug key bpm bars tail reverb master）')
            idx += 1
            continue
        if s.startswith('voice '):
            pos, kv = _split_tokens(s[len('voice '):])
            if len(pos) != 1:
                raise ScoreError(f'{src}:{ln}: voice 语法：voice 和弦名 bass=.. pad=.. arp=.. choir=..')
            score.voices[pos[0]] = _check_voice_dict(kv, f'{src}:{ln}', f'voice {pos[0]}')
            idx += 1
            continue
        m = re.match(r'^(section|melody|automation)\b(.*?)\{\s*(.*?)\s*\}\s*$', s)
        if m:
            kind, head_rest, inline = m.group(1), m.group(2).strip(), m.group(3)
            body = [(ln, inline)] if inline else []
            idx += 1
        else:
            m = re.match(r'^(section|melody|automation)\b(.*)\{\s*$', s)
            if not m:
                raise ScoreError(f'{src}:{ln}: 无法识别的内容（应以 @ / voice / section / melody / automation 开头）: {s[:60]}')
            kind, head_rest = m.group(1), m.group(2).strip()
            body = []
            idx += 1
            while idx < n and raw[idx][1] != '}':
                body.append(raw[idx])
                idx += 1
            if idx >= n:
                raise ScoreError(f'{src}:{ln}: {kind} 块缺少结尾的 }}')
            idx += 1
        if kind == 'section':
            sec = _parse_section(score, None, head_rest, body, ln, src)
            score.sections.append(sec)
        elif kind == 'melody':
            nm = head_rest.split()
            if len(nm) != 1:
                raise ScoreError(f'{src}:{ln}: melody 语法：melody 名称 {{ 音符… }}')
            if nm[0] in score.melodies:
                raise ScoreError(f'{src}:{ln}: 旋律 {nm[0]} 重复定义')
            score.melodies[nm[0]] = _parse_melody_body(body, src)
        elif kind == 'automation':
            pts = []
            for bln, bs in body:
                for t in bs.split():
                    if ':' not in t:
                        raise ScoreError(f'{src}:{bln}: automation 写法为 小节:dB，例如 0:-3.5')
                    a, b = t.split(':', 1)
                    an, bn = _num(a), _num(b)
                    if an is None or bn is None:
                        raise ScoreError(f'{src}:{bln}: automation 数值无效: {t}')
                    pts.append((float(an), float(bn)))
            if not pts:
                raise ScoreError(f'{src}:{ln}: automation 块为空')
            score.automation += sorted(pts)

    # ---- 全局校验与默认值 ----
    if not score.sections:
        raise ScoreError(f'{src}: 曲谱没有任何 section')
    score.sections.sort(key=lambda x: x.start)
    for a, b in zip(score.sections, score.sections[1:]):
        if b.start < a.start + a.length - 1e-6:
            raise ScoreError(f'{src}: section {a.name}（{a.start:g}–{a.start + a.length:g}）与 {b.name}（{b.start:g}–{b.start + b.length:g}）重叠')
    end = max(sec.start + sec.length for sec in score.sections)
    bars = score.meta.get('bars')
    if bars is None:
        score.meta['bars'] = float(end)
    elif float(bars) < end - 1e-6:
        raise ScoreError(f'{src}: @bars={bars:g} 小于 section 结束位置 {end:g}')
    score.meta.setdefault('bpm', 96.0)
    score.meta.setdefault('tail', 5.0)
    score.meta.setdefault('title', 'Untitled')
    # 校验所有和弦能被解析（此处出错行号指向 section 声明）
    for sec in score.sections:
        for _, _, ch in [(0, 0, c) for c, _ in sec.chords]:
            if ch not in score.voices:
                try:
                    auto_voicing(ch)
                except ValueError as e:
                    raise ScoreError(f'{src}:{sec.line}: section {sec.name}: {e}')
    # 和弦时间线（全局）
    for sec in score.sections:
        cur = sec.start
        sec.timeline = []
        for ch, d in sec.chords:
            sec.timeline.append(Segment(cur, d, ch))
            cur += d
    return score

# ============================================================================
# 渲染器：把 Score 演奏成 11 条总线
# ============================================================================
def ramp(v, t, default=None):
    """数值或 (a,b) 渐变对，在 t∈[0,1] 上线性插值。"""
    if v is None:
        v = default
    if isinstance(v, (tuple, list)) and len(v) == 2 and all(isinstance(x, (int, float)) for x in v):
        return float(v[0]) + (float(v[1]) - float(v[0])) * t
    return float(v)


def _req(p, key, L):
    if key not in p:
        raise ScoreError(f'第 {L.line} 行：{L.cmd} 缺少必需参数 {key}=')
    return p[key]


# ============================================================================
# 钢琴音色：模态加性合成（非谐分音 + 双段衰减 + 击弦点梳状滤波 + 多弦拍频 + 击弦噪声）
# ============================================================================
def piano_note(x, dur_s: float = 1.2, *, gain: float = 1.0, bright: float = 0.74,
               decay: float = 1.0, pan: float = 0.0, seed: int = 0,
               ring: float = None) -> np.ndarray:
    """音乐会三角钢琴单音。x 为 MIDI 音高；dur_s 为按键时长（决定总长下限）；
    bright 控制击弦硬度/高频分音（0.4 暗 ~ 0.95 亮）；decay 缩放整琴延音。"""
    rng = np.random.default_rng(seed)
    midi = int(round(float(x)))
    f0 = hz_of(midi)
    # 低音弦长、延音久；高音短
    tau0 = decay * 3.1 * (261.63 / max(f0, 27.5)) ** 0.40
    tau0 = float(np.clip(tau0, 0.55, 5.5))
    total = dur_s + (tau0 * 1.6 if ring is None else ring)
    total = float(min(total, 9.0))
    n = int(np.ceil(total * SR))
    t = np.arange(n, dtype=float) / SR
    inharm = 1.5e-4 * (2.0 ** ((midi - 60) / 12.0 * 0.85))
    kmax = min(30, int(0.45 * SR / f0))
    x0 = 0.118                       # 击弦点 ≈ 1/8.5 弦长 → 该处节点分音被削弱
    out = np.zeros((n, 2))
    for ch, cents in enumerate((-0.55, 0.55)):   # 三弦组失谐 → 慢速拍频与立体展宽
        y = np.zeros(n)
        for k in range(1, kmax + 1):
            fk = f0 * k * np.sqrt(1.0 + inharm * k * k)
            if fk > 0.45 * SR:
                break
            comb = abs(math.sin(math.pi * k * x0)) * 0.82 + 0.18
            amp = (bright ** (0.42 * (k - 1))) * comb / (k ** 0.98)
            tau = tau0 / (1.0 + 0.16 * (k - 1) + 0.035 * (k - 1) ** 2)
            det = 2.0 ** (cents * (1.0 + 0.15 * k) / 1200.0)
            ph = rng.uniform(0, 2 * np.pi)
            env = 0.70 * np.exp(-t / (tau * 0.22)) + 0.30 * np.exp(-t / tau)
            y += amp * np.sin(2.0 * np.pi * fk * det * t + ph) * env
        out[:, ch] = y
    # 起音 2.2ms 平滑 + 击弦毛毡噪声 + 琴槌低频“咚”
    out *= (1.0 - np.exp(-t / 0.0022))[:, None]
    nz = rng.standard_normal(n)
    hammer = bp(nz, 1400.0, 5200.0, order=2) * np.exp(-t / 0.0045) * (0.06 + 0.13 * bright)
    thump = np.sin(2.0 * np.pi * min(f0 * 0.5, 160.0) * t) * np.exp(-t / 0.028) * 0.08
    out += (hammer + thump)[:, None]
    fo = min(n, int(0.5 * SR))
    out[-fo:] *= np.linspace(1.0, 0.0, fo)[:, None] ** 2
    lw = 0.56 + 0.44 * float(np.clip((midi - 28) / 40.0, 0.0, 1.0))   # 低音区等峰值→降权，平衡响度
    out = normalize(out, 1.0) * gain * lw
    return pan_signal(out, pan)


class Renderer:
    def __init__(self, score: Score, verbose: bool = True):
        self.sc = score
        self.verbose = verbose
        self.bpm = float(score.meta['bpm'])
        self.beat_s = 60.0 / self.bpm
        self.bar_s = 4.0 * self.beat_s
        self.bars = float(score.meta['bars'])
        self.tail = float(score.meta['tail'])
        self.total_s = self.bars * self.bar_s + self.tail
        self.N = int(round(self.total_s * SR))
        self.bus = {k: np.zeros((self.N, 2), dtype=np.float64) for k in BUS_NAMES}
        self._seed = [1000]
        self.midi = defaultdict(list)       # 轨名 → [(bar, beat, dur_beats, midi, vel)]
        self.chord_segs = []
        for sec in score.sections:
            self.chord_segs += sec.timeline
        self.chord_segs.sort(key=lambda s: s.start)
        # 鼓组合成缓存（每个样本只合成一次，反复调用）
        self.hat_bank = [make_hat(1.0, seed=500 + i, pan=0.16 if i % 2 == 0 else -0.12) for i in range(8)]
        self.hat_open_bank = [make_hat(1.0, open_=True, seed=600 + i, pan=-0.18 if i % 2 == 0 else 0.2) for i in range(4)]
        self.snare_bank = [make_snare(1.0, seed=700 + i, size=1.04) for i in range(6)]
        self.clap_bank = [make_clap(1.0, seed=800 + i) for i in range(4)]

    # ---------------- 基础工具 ----------------
    def sd(self) -> int:
        self._seed[0] += 1
        return (self._seed[0] * 7919) % 999983

    def _m(self, track, bar, beat, dur, midi, vel=96):
        self.midi[track].append((float(bar), float(beat), float(dur), int(midi), int(vel)))

    def voicing(self, ch: str) -> dict:
        if ch in self.sc.voices:
            return self.sc.voices[ch]
        return auto_voicing(ch)

    def chord_at(self, bar: float) -> str:
        for seg in self.chord_segs:
            if seg.start - 1e-9 <= bar < seg.start + seg.dur - 1e-9:
                return seg.chord
        raise ScoreError(f'小节 {bar:g} 处没有和弦（section 未覆盖该小节，请补全 section）')

    def pitch(self, expr, chord: str) -> int:
        """音高表达式：D5 / Bb3 / top / top+12 / bass-12 / arp0..3 / choir3 / pad5。"""
        if isinstance(expr, (int, float, np.integer, np.floating)):
            return int(round(float(expr)))
        e = str(expr).strip()
        try:
            return note_to_midi(e[0].upper() + e[1:])
        except Exception:
            pass
        m = re.match(r'^([a-z]+)(\d*)([+-]\d+)?$', e)
        if not m:
            raise ScoreError(f'无法解析的音高表达式: {expr!r}')
        base, idx, off = m.group(1), m.group(2), int(m.group(3) or 0)
        v = self.voicing(chord)
        if base == 'bass':
            val = v['bass']
        elif base == 'top':
            val = v['choir'][-1]
        elif base == 'root':
            val = v['arp'][0]
        elif base in ('arp', 'pad', 'choir'):
            i = int(idx or 0)
            if i >= len(v[base]):
                raise ScoreError(f'音高表达式 {expr!r} 越界：{base} 只有 {len(v[base])} 个音')
            val = v[base][i]
        else:
            raise ScoreError(f'无法解析的音高表达式: {expr!r}（可用：音名、bass、top、root、arp0-3、choir0-3、pad0-5，可加 +12/-12）')
        return int(val) + off

    def _notes(self, val, chord: str):
        vals = val if isinstance(val, list) else [val]
        return [self.pitch(x, chord) for x in vals]

    def place(self, bus, sig, bar, beat=0.0, gain=1.0, offset=0.0):
        if sig.ndim == 1:
            sig = np.stack([sig, sig], axis=1)
        i = int(round((bar * 4.0 + beat) * self.beat_s * SR + offset * SR))
        if i < 0:
            sig = sig[-i:]
            i = 0
        j = min(self.N, i + len(sig))
        if j > i:
            self.bus[bus][i:j] += gain * sig[: j - i]

    def _place_time(self, bus, sig, t_sec, gain=1.0):
        i = int(round(t_sec * SR))
        if i < 0:
            sig = sig[-i:]
            i = 0
        j = min(self.N, i + len(sig))
        if j > i:
            self.bus[bus][i:j] += gain * sig[: j - i]

    def iter_seg(self, L):
        """把层范围 [L.frm, L.to) 与和弦时间线求交，返回 (bar0, beat0, beats, chord, t)。"""
        items = []
        for seg in self.chord_segs:
            s0, s1 = seg.start, seg.start + seg.dur
            a, b = max(s0, L.frm), min(s1, L.to)
            if b - a > 1e-6:
                items.append((a, b, seg.chord))
        n = len(items)
        out = []
        for i, (a, b, ch) in enumerate(items):
            bar0 = int(math.floor(a + 1e-9))
            beat0 = round((a - bar0) * 4.0, 6)
            beats = round((b - a) * 4.0, 6)
            t = i / (n - 1) if n > 1 else 0.0
            out.append((bar0, beat0, beats, ch, t))
        return out

    # ========================================================================
    # 和弦驱动层（跟随每小节的和弦自动演奏）
    # ========================================================================
    def L_pad(self, L):
        p = L.p
        att, rel = float(p.get('attack', 0.35)), float(p.get('release', 1.2))
        voices = int(p.get('voices', 5))
        for bar0, beat0, beats, ch, t in self.iter_seg(L):
            g = ramp(p.get('gain', 0.05), t)
            if 'sweep' in p:
                c0, c1 = p['sweep']
            else:
                c = ramp(p.get('cutoff', 1600.0), t)
                c0 = c1 = c
            dur_s = beats * self.beat_s
            n_est = int((dur_s + rel + 0.02) * SR)
            curve = np.geomspace(max(float(c0), 25.0), max(float(c1), 25.0), max(n_est, 2))
            notes = self._notes(p['notes'], ch) if 'notes' in p else list(self.voicing(ch)['pad'])
            t0 = (bar0 * 4.0 + beat0) * self.beat_s
            for nt in notes:
                sig = pad_note(nt, dur_s, gain=g, curve=curve, a=att, r=rel, voices=voices, seed=self.sd())
                self._place_time('pads', sig, t0)

    def L_choir(self, L):
        p = L.p
        att, rel = float(p.get('attack', 0.35)), float(p.get('release', 0.9))
        vowel = str(p.get('vowel', 'ah'))
        octv = int(p.get('octave', 0)) * 12
        voices = int(p.get('voices', 6))
        for bar0, beat0, beats, ch, t in self.iter_seg(L):
            g = ramp(p.get('gain', 0.045), t)
            cut = ramp(p.get('cutoff', 3600.0), t)
            dur_s = beats * self.beat_s
            base = self._notes(p['notes'], ch) if 'notes' in p else list(self.voicing(ch)['choir'])
            t0 = (bar0 * 4.0 + beat0) * self.beat_s - 0.05
            for nt in base:
                sig = choir_note(nt + octv, dur_s, gain=g, vowel=vowel, a=att, r=rel,
                                 cutoff=cut, voices=voices, seed=self.sd())
                self._place_time('choir', sig, t0)

    def L_sub(self, L):
        p = L.p
        a, r = float(p.get('attack', 0.025)), float(p.get('release', 0.2))
        for bar0, beat0, beats, ch, t in self.iter_seg(L):
            g = ramp(p.get('gain', 0.15), t)
            sig = sub_note(self.voicing(ch)['bass'], beats * self.beat_s * 0.985, gain=g, a=a, r=r, seed=self.sd())
            self.place('sub', sig, bar0, beat0)

    def L_subpulse(self, L):
        """属持续音推子：每半拍一次的短促超低音，带全层渐强。"""
        p = L.p
        segs = self.iter_seg(L)
        total = sum(int(round(b / 0.5)) for _, _, b, _, _ in segs)
        idx = 0
        for bar0, beat0, beats, ch, t in segs:
            root = self.voicing(ch)['bass']
            n = int(round(beats / 0.5))
            for j in range(n):
                u = idx / (total - 1) if total > 1 else 0.0
                g = ramp(p.get('gain', 0.10), u)
                sig = sub_note(root, self.beat_s * 0.46, gain=g, a=0.008, r=0.08, seed=self.sd())
                self.place('sub', sig, bar0, beat0 + j * 0.5)
                idx += 1

    def L_brass(self, L):
        p = L.p
        att, rel = float(p.get('attack', 0.075)), float(p.get('release', 0.26))
        sw = float(p.get('swell', 0.25))
        oct_lo = int(p.get('octave_low', 1))
        beat_off = float(p.get('beat', 0.0))
        raw = int(p.get('raw', 0))
        voices = int(p.get('voices', 4))
        for bar0, beat0, beats, ch, t in self.iter_seg(L):
            avail = beats - beat_off
            if avail <= 1e-6:
                continue
            g = ramp(p.get('gain', 0.062), t)
            br = ramp(p.get('bright', 0.58), t)
            if 'dur' in p:
                dur_b = float(p['dur']) if raw else min(float(p['dur']), avail)
            else:
                dur_b = avail
            dur_s = dur_b * self.beat_s * (1.0 if raw else 0.94)
            notes = self._notes(p['notes'], ch) if 'notes' in p else list(self.voicing(ch)['arp'])
            t0 = (bar0 * 4.0 + beat0 + beat_off) * self.beat_s
            for nt in notes:
                sig = brass_note(nt, dur_s, gain=g, bright=br, a=att, r=rel, voices=voices,
                                 seed=self.sd(), swell=sw)
                self._place_time('brass', sig, t0 - 0.025)
            if oct_lo:
                sig = brass_note(notes[0] - 12, dur_s, gain=g * 1.12, bright=br * 0.82, a=att, r=rel,
                                 voices=voices, seed=self.sd(), swell=sw)
                self._place_time('brass', sig, t0 - 0.025)

    def L_ost(self, L):
        """跳弓弦乐固定音型：div=8（八分）或 16（十六分）。"""
        p = L.p
        div = int(p.get('div', 16))
        eighth = div == 8
        step = 0.5 if eighth else 0.25
        upper = int(p.get('upper', 0))
        low_root = int(p.get('low_root', 1))
        custom = isinstance(p.get('pattern'), list)
        for bar0, beat0, beats, ch, t in self.iter_seg(L):
            g = ramp(p.get('gain', 0.06), t)
            cut = ramp(p.get('cutoff', 3200.0), t)
            arp = list(self.voicing(ch)['arp'])
            rng = np.random.default_rng(self.sd() + 31)
            pat = p['pattern'] if custom else (P8 if eighth else P16)
            acc = ACC8 if eighth else ACC16
            nsteps = int(round(beats / step))
            for s in range(nsteps):
                idx = int(pat[s % len(pat)]) % len(arp)
                note = arp[idx]
                if (not eighth) and (s % 16) in (7, 15):
                    note += 12
                if upper:
                    note += 12
                gg = g * acc[s % len(acc)] * rng.uniform(0.94, 1.04)
                c = cut * (1.0 + 0.06 * rng.uniform(-1, 1))
                sig = string_spicc(note, gain=gg, cutoff=c, dur_s=0.15 if eighth else 0.10,
                                   seed=self.sd(), voices=3)
                self.place('ost', sig, bar0, beat0 + s * step, offset=float(rng.uniform(-0.003, 0.003)))
                if not upper:
                    self._m('Ostinato', bar0, beat0 + s * step, step * 0.72, note,
                            78 if acc[s % len(acc)] < 0.8 else 92)
            if low_root and not upper:
                roots = (0.0, 2.0) if (abs(beat0) < 1e-6 and beats > 3.99) else (0.0, 1.0)
                for b in roots:
                    if b >= beats - 1e-6:
                        continue
                    root = arp[0] - 12 if arp[0] - 12 >= 24 else arp[0]
                    sig = string_spicc(root, gain=g * 0.55, cutoff=cut * 0.8, dur_s=0.11,
                                       seed=self.sd(), voices=3)
                    self.place('ost', sig, bar0, beat0 + b)

    def L_oststack(self, L):
        """三层音簇固定音型渐强（桥段蓄力）：notes 同时奏响，gain/cutoff 随进程变化。"""
        p = L.p
        div = int(p.get('div', 16))
        step = 0.5 if div == 8 else 0.25
        segs = self.iter_seg(L)
        total = sum(int(round(b / step)) for _, _, b, _, _ in segs)
        curve = float(p.get('curve', 1.4))
        gi = 0
        for bar0, beat0, beats, ch, t in segs:
            notes = self._notes(p['notes'], ch) if 'notes' in p else list(self.voicing(ch)['arp'])[:3]
            n = int(round(beats / step))
            for j in range(n):
                u = gi / (total - 1) if total > 1 else 0.0
                g = ramp(p.get('gain', 0.04), u ** curve)
                cut = ramp(p.get('cutoff', 2800.0), u)
                for nt in notes:
                    sig = string_spicc(nt, gain=g, cutoff=cut, dur_s=0.10, seed=self.sd(), voices=3)
                    self.place('ost', sig, bar0, beat0 + j * step)
                gi += 1

    def L_harp(self, L):
        p = L.p
        div = int(p.get('div', 8))
        eighth = div == 8
        step = 0.5 if eighth else 0.25
        octv = int(p.get('octave', 12))
        bright = float(p.get('bright', 0.84))
        decay = float(p.get('decay', 2.5))
        width = float(p.get('width', 0.38))
        custom = isinstance(p.get('pattern'), list)
        for bar0, beat0, beats, ch, t in self.iter_seg(L):
            g = ramp(p.get('gain', 0.06), t)
            arp = [m + octv for m in self.voicing(ch)['arp']]
            rng = np.random.default_rng(self.sd() + 77)
            pat = p['pattern'] if custom else (P8 if eighth else P16)
            acc = ACC_CUSTOM if custom else (ACC8 if eighth else ACC16)
            nsteps = int(round(beats / step))
            for s in range(nsteps):
                idx = int(pat[s % len(pat)]) % len(arp)
                note = arp[idx]
                gg = g * acc[s % len(acc)] * rng.uniform(0.92, 1.05)
                pan = width * (1 if s % 2 == 0 else -1) * rng.uniform(0.6, 1.0)
                dur_s = 0.62 if eighth else 0.40
                sig = pluck_note(note, dur_s, gain=gg, bright=bright, decay=decay, pan=pan,
                                 kind='harp', seed=self.sd())
                self.place('pluck', sig, bar0, beat0 + s * step, offset=float(rng.uniform(-0.004, 0.004)))

    def L_bass(self, L):
        p = L.p
        pat = str(p.get('pattern', '8'))
        if pat not in BASS_PATTERNS:
            raise ScoreError(f'第 {L.line} 行：未知贝斯节奏型 {pat!r}（可用：{list(BASS_PATTERNS)}）')
        octv = int(p.get('octave', 0))
        beats_arr, offs, accs = BASS_PATTERNS[pat]
        for bar0, beat0, beats, ch, t in self.iter_seg(L):
            g = ramp(p.get('gain', 0.225), t)
            cut = ramp(p.get('cutoff', 280.0), t)
            root = self.voicing(ch)['bass'] + 12 * octv
            rng = np.random.default_rng(self.sd() + 55)
            sel = [(b, o, a) for b, o, a in zip(beats_arr, offs, accs) if beat0 - 1e-6 <= b < beat0 + beats - 1e-6]
            end = beat0 + beats
            for i, (b, off, ac) in enumerate(sel):
                nxt = sel[i + 1][0] if i + 1 < len(sel) else end
                dur_s = max(0.06, (nxt - b) * self.beat_s * 0.90)
                sig = pulse_bass(root + off, dur_s, gain=g, accent=ac,
                                 cutoff=cut * rng.uniform(0.95, 1.05), seed=self.sd())
                self.place('bass', sig, bar0, b, offset=float(rng.uniform(-0.002, 0.002)))
                self._m('Bass', bar0, b, (nxt - b) * 0.82, root + off, 100)

    def L_drums(self, L):
        """逐小节鼓组律动：groove=1/2/3；crash=0,4 表示在层内第 0、4 小节砸吊镲。"""
        p = L.p
        frm, to = int(round(L.frm)), int(round(L.to))
        crash = p.get('crash', [])
        if not isinstance(crash, list):
            crash = [crash]
        crash = [int(round(float(c))) for c in crash]
        lv = p.get('groove', 1)
        for bar in range(frm, to):
            t = (bar - frm) / max(to - frm - 1, 1) if to - frm > 1 else 0.0
            level = int(round(ramp(lv, t)))
            self.groove_bar(bar, level=level, seed=self.sd(), crash=((bar - frm) in crash),
                            crash_gain=ramp(p.get('crash_gain', 0.12), t))

    def L_heart(self, L):
        """心跳低音：每小节第 1 拍重、第 3 拍后半轻。"""
        p = L.p
        frm, to = int(round(L.frm)), int(round(L.to))
        f_end = float(p.get('f_end', 47.0))
        for bar in range(frm, to):
            t = (bar - frm) / max(to - frm - 1, 1) if to - frm > 1 else 0.0
            self.place('drums', make_kick(ramp(p.get('a', 0.27), t), f_end=f_end,
                                          decay=float(p.get('decay0', 0.27)), seed=self.sd()), bar, 0.0)
            self.place('drums', make_kick(ramp(p.get('b', 0.19), t), f_end=f_end,
                                          decay=float(p.get('decay1', 0.25)), seed=self.sd()), bar, 2.5)

    def L_hats(self, L):
        p = L.p
        frm, to = int(round(L.frm)), int(round(L.to))
        div = int(p.get('div', 8))
        step = 0.5 if div == 8 else 0.25
        nsteps = int(round(4.0 / step))
        for bar in range(frm, to):
            t = (bar - frm) / max(to - frm - 1, 1) if to - frm > 1 else 0.0
            g = ramp(p.get('gain', 0.05), t)
            for s in range(nsteps):
                if div == 8:
                    gg = g * (1.2 if s % 2 == 0 else 0.8)
                else:
                    gg = g * (1.28 if s % 4 == 0 else (0.98 if s % 2 == 0 else 0.72))
                self.hit_hat(bar, s * step, gg, open_=bool(p.get('open', 0)))

    def L_chime(self, L):
        """逐小节钟琴点音：note=top+12 会跟随每小节和弦自动换音。"""
        p = L.p
        frm, to = int(round(L.frm)), int(round(L.to))
        beat = float(p.get('beat', 0.0))
        for bar in range(frm, to):
            t = (bar - frm) / max(to - frm - 1, 1) if to - frm > 1 else 0.0
            ch = self.chord_at(bar)
            nt = self.pitch(p.get('note', 'top+12'), ch)
            pan = float(p.get('pan', 0.0)) * (1 if bar % 2 == 0 else -1)
            sig = bell_note(nt, float(p.get('dur', 3.2)), gain=ramp(p.get('gain', 0.05), t),
                            decay=float(p.get('decay', 1.15)), bright=float(p.get('bright', 0.75)),
                            pan=pan, seed=self.sd())
            self.place('bells', sig, bar, beat)

    def L_shimmer(self, L):
        p = L.p
        for bar0, beat0, beats, ch, t in self.iter_seg(L):
            notes = self._notes(p.get('notes', ['top+12']), ch)
            self.add_shimmer(bar0, beat0, beats, notes, gain=ramp(p.get('gain', 0.02), t),
                             a=float(p.get('attack', 1.0)), r=float(p.get('release', 2.0)), seed=self.sd())

    def L_highnote(self, L):
        p = L.p
        att, rel = float(p.get('attack', 0.25)), float(p.get('release', 0.4))
        cut = float(p.get('cutoff', 4800.0))
        vib = float(p.get('vib', 7.0))
        voices = int(p.get('voices', 6))
        for bar0, beat0, beats, ch, t in self.iter_seg(L):
            g = ramp(p.get('gain', 0.05), t)
            notes = self._notes(p['notes'], ch) if 'notes' in p else [self.voicing(ch)['choir'][-1] + 12]
            dur_b = float(p['dur']) if 'dur' in p else beats * 0.96
            t0 = (bar0 * 4.0 + beat0) * self.beat_s - 0.02
            for nt in notes:
                sig = string_legato(nt, dur_b * self.beat_s, gain=g, cutoff=cut, vib_cents=vib,
                                    a=att, r=rel, voices=voices, seed=self.sd())
                self._place_time('lead', sig, t0)

    def L_piano(self, L):
        """钢琴分解和弦层：按和弦 voicing 弹奏分解/柱式和弦。
        voice=pad|arp|choir（取哪一组 voicing 音） 或 notes=音高列表；pattern=下标序列。"""
        p = L.p
        div = int(p.get('div', 8))
        eighth = div == 8
        step = 0.5 if eighth else 0.25
        octv = int(p.get('octave', 0))
        bright = float(p.get('bright', 0.70))
        decay = float(p.get('decay', 0.95))
        width = float(p.get('width', 0.28))
        use = str(p.get('voice', 'pad'))
        custom = isinstance(p.get('pattern'), list)
        for bar0, beat0, beats, ch, t in self.iter_seg(L):
            g = ramp(p.get('gain', 0.20), t)
            v = self.voicing(ch)
            if 'notes' in p:
                arp = self._notes(p['notes'], ch)
            else:
                arp = [m + octv for m in v.get(use, v['arp'])]
            rng = np.random.default_rng(self.sd() + 77)
            pat = p['pattern'] if custom else (P8 if eighth else P16)
            acc = ACC_CUSTOM if custom else (ACC8 if eighth else ACC16)
            nsteps = int(round(beats / step))
            for s in range(nsteps):
                idx = int(pat[s % len(pat)]) % len(arp)
                note = arp[idx]
                gg = g * acc[s % len(acc)] * rng.uniform(0.92, 1.05)
                pan = width * (1 if s % 2 == 0 else -1) * rng.uniform(0.6, 1.0)
                sig = piano_note(note, 0.25, gain=gg, bright=bright, decay=decay, pan=pan,
                                 seed=self.sd())
                self.place('piano', sig, bar0, beat0 + s * step, offset=float(rng.uniform(-0.005, 0.004)))
                self._m('Piano', bar0, beat0 + s * step, 0.9, note,
                        int(np.clip(round(42 + gg * 170 * acc[s % len(acc)]), 30, 118)))

    def C_pnote(self, L):
        """钢琴单音/和弦事件：pnote bar= beat= notes=C4,E4,G4 [dur= gain= bright= decay= pan= strum=]"""
        p = L.p
        bar = float(_req(p, 'bar', L))
        beat = float(p.get('beat', 0.0))
        ch = str(p.get('chord', self.chord_at(bar)))
        notes = self._notes(_req(p, 'notes', L), ch)
        dur = float(p.get('dur', 1.6))
        g = float(p.get('gain', 0.22))
        bright = float(p.get('bright', 0.74))
        decay = float(p.get('decay', 1.0))
        pan = float(p.get('pan', 0.0))
        strum = float(p.get('strum', 0.010))
        for i, nt in enumerate(notes):
            sig = piano_note(nt, dur, gain=g * (0.92 + 0.08 * (i % 2)), bright=bright,
                             decay=decay, pan=pan, seed=self.sd())
            self.place('piano', sig, bar, beat + i * strum / self.beat_s,
                       offset=float(np.random.default_rng(self.sd()).uniform(-0.004, 0.004)))
            self._m('Piano', bar, beat, dur, nt, int(np.clip(round(46 + g * 150), 34, 120)))

    def L_theme(self, L):
        """演奏命名旋律：theme 名称 [seg=a-b] [start=小节] inst=strings|horn|trumpet|choir|bell ..."""
        p = L.p
        if len(L.pos) < 2:
            raise ScoreError(f'第 {L.line} 行：theme 缺少旋律名，例如：theme A inst=strings')
        name = L.pos[1]
        if name not in self.sc.melodies:
            raise ScoreError(f'第 {L.line} 行：theme 引用了未定义的旋律 {name!r}（已定义：{list(self.sc.melodies)}）')
        mel = self.sc.melodies[name]
        inst = str(p.get('inst', 'strings'))
        if inst not in ('strings', 'horn', 'trumpet', 'choir', 'bell', 'piano'):
            raise ScoreError(f'第 {L.line} 行：theme 的 inst 只能是 strings/horn/trumpet/choir/bell/piano，得到 {inst!r}')
        seg = p.get('seg')
        if seg is not None:
            m = re.match(r'^(\d+)-(\d+)$', str(seg))
            if not m:
                raise ScoreError(f'第 {L.line} 行：seg 写法为 起始小节-结束小节，例如 seg=0-4')
            a, b = int(m.group(1)), int(m.group(2))
            if a >= b:
                raise ScoreError(f'第 {L.line} 行：seg 的起始必须小于结束')
        else:
            a, b = 0, 1 + max(n[0] for n in mel)
        sub = [n for n in mel if a <= n[0] < b]
        if not sub:
            raise ScoreError(f'第 {L.line} 行：旋律 {name} 在 seg={a}-{b} 范围内没有音符')
        start = float(p['start']) if 'start' in p else (L.frm + a)
        semis = int(p.get('semis', 0))
        defaults = {'strings': 0.22, 'horn': 0.16, 'trumpet': 0.10, 'choir': 0.12, 'bell': 0.08, 'piano': 0.24}
        gain = float(p.get('gain', defaults[inst]))
        cuts = {'strings': 3800.0, 'horn': 2500.0, 'trumpet': 3000.0, 'choir': 4200.0, 'bell': 3000.0, 'piano': 3800.0}
        self.play_theme(sub, start - a, inst, semitones=semis, gain=gain,
                        cutoff=float(p.get('cutoff', cuts[inst])),
                        legato=float(p.get('legato', 0.95)), vowel=str(p.get('vowel', 'ah')),
                        bell_dur=float(p.get('bell_dur', 3.0)), bell_decay=float(p.get('bell_decay', 1.0)),
                        bell_bright=float(p.get('bell_bright', 0.8)), decay_gain=float(p.get('decay_gain', 1.0)),
                        bright=float(p.get('bright', 0.72)), decay=float(p.get('decay', 1.0)))

    def play_theme(self, theme, start_bar, kind, *, semitones=0, gain=1.0, cutoff=3800.0,
                   legato=0.95, vowel='ah', bell_dur=3.0, bell_decay=1.0, bell_bright=0.8,
                   decay_gain=1.0, bright=0.72, decay=1.0):
        rng = np.random.default_rng(self.sd() + 4242)
        for idx, (rb, b, db_, nt) in enumerate(theme):
            midi = note_to_midi(nt) + semitones
            dur_s = db_ * self.beat_s
            accent = 1.0 if abs(b) < 1e-6 else (0.90 if abs(b - round(b)) < 1e-6 else 0.82)
            vel = accent * rng.uniform(0.95, 1.035)
            bar = start_bar + rb
            gg = gain * (decay_gain ** idx)
            if kind == 'strings':
                ln = max(0.10, dur_s * legato)
                sig = string_legato(midi, ln, gain=gg * vel, cutoff=cutoff,
                                    a=0.06 if dur_s > 0.2 else 0.03, r=0.22, seed=self.sd())
                self.place('lead', sig, bar, b, offset=-0.012)
            elif kind == 'horn':
                ln = max(0.10, dur_s * legato - 0.03)
                sig = brass_note(midi, ln, gain=gg * vel, bright=0.62, a=0.06, r=0.28,
                                 voices=5, seed=self.sd())
                self.place('lead', sig, bar, b, offset=-0.03)
            elif kind == 'trumpet':
                ln = max(0.10, dur_s * legato - 0.02)
                sig = brass_note(midi, ln, gain=gg * vel, bright=0.96, a=0.038, r=0.22,
                                 voices=6, seed=self.sd())
                self.place('lead', sig, bar, b, offset=-0.018)
            elif kind == 'choir':
                ln = max(0.15, dur_s * 0.97 + 0.03)
                sig = choir_note(midi, ln, gain=gg * vel, vowel=vowel, a=0.15, r=0.5,
                                 cutoff=4200.0, voices=6, seed=self.sd())
                self.place('choir', sig, bar, b, offset=-0.06)
            elif kind == 'bell':
                ln = max(bell_dur, dur_s * 2.1)
                sig = bell_note(midi, min(ln, 6.0), gain=gg * vel, decay=bell_decay,
                                bright=bell_bright, pan=float(rng.uniform(-0.3, 0.3)), seed=self.sd())
                self.place('bells', sig, bar, b)
            elif kind == 'piano':
                ln = max(0.12, dur_s * legato)
                b_eff = float(np.clip(bright * (0.80 + 0.24 * vel), 0.25, 0.98))
                sig = piano_note(midi, ln, gain=gg * vel, bright=b_eff, decay=decay,
                                 pan=float(rng.uniform(-0.05, 0.05)), seed=self.sd())
                self.place('piano', sig, bar, b, offset=float(rng.uniform(-0.006, 0.004)))
            if kind in ('strings', 'horn', 'trumpet'):
                self._m('Lead Melody', bar, b, db_, midi, int(np.clip(96 + round(gg * 80), 40, 127)))
            elif kind == 'piano':
                self._m('Piano', bar, b, db_, midi, int(np.clip(round(38 + gg * 190 * vel), 30, 122)))

    # ========================================================================
    # 空间氛围与效果
    # ========================================================================
    def add_shimmer(self, start_bar, start_beat, beats, notes, *, gain=0.04, a=1.2, r=2.4, seed=0):
        dur_s = beats * self.beat_s
        n = int((dur_s + r + 0.02) * SR)
        t = np.arange(n, dtype=float) / SR
        out = np.zeros((n, 2))
        rng = np.random.default_rng(seed + 808)
        for nt in notes:
            f = hz_of(nt)
            env = env_ad(n, dur_s, a, 0.0, 1.0, r)
            lfo = 0.55 + 0.45 * np.sin(2 * np.pi * rng.uniform(0.11, 0.31) * t + rng.uniform(0, 6.28))
            for ch, det in enumerate((-0.0013, 0.0013)):
                ff = f * (1.0 + det)
                ph = rng.uniform(0, 6.28)
                sig = (np.sin(2 * np.pi * ff * t + ph)
                       + 0.25 * np.sin(2 * np.pi * 2.0 * ff * t + rng.uniform(0, 6.28)))
                out[:, ch] += sig * env * lfo * 0.5
        out = hp(out, 700.0, order=2)
        out = normalize(out, 1.0) * gain
        self._place_time('fx', out, (start_bar * 4.0 + start_beat) * self.beat_s)

    def add_wind(self, start_bar, beats, *, gain=0.05, seed=0):
        dur_s = beats * self.beat_s
        n = int(dur_s * SR)
        t = np.arange(n, dtype=float) / SR
        rng = np.random.default_rng(seed + 606)
        nz = stereo_noise(n, rng, width=0.8)
        y = lp(nz, 440.0, order=2) + 0.32 * bp(nz, 650.0, 1500.0, order=2)
        lfo = 0.55 + 0.45 * np.sin(2 * np.pi * 0.07 * t + 0.4) * np.sin(2 * np.pi * 0.023 * t + 1.2)
        y *= lfo[:, None]
        env = np.ones(n)
        fi, fo = min(n // 2, int(2.5 * SR)), min(n // 2, int(3.0 * SR))
        env[:fi] = np.linspace(0, 1, fi) ** 2
        env[-fo:] = np.linspace(1, 0, fo) ** 2
        y *= env[:, None]
        y = normalize(y, 1.0) * gain
        self._place_time('fx', y, start_bar * 4.0 * self.beat_s)

    # ========================================================================
    # 鼓组与律动
    # ========================================================================
    def hit_hat(self, bar, beat, gain, open_=False, offset=0.0):
        bank = self.hat_open_bank if open_ else self.hat_bank
        sig = bank[self.sd() % len(bank)]
        self.place('drums', sig, bar, beat, gain=gain, offset=offset + (0.0 if open_ else 0.002))

    def groove_bar(self, bar, *, level=1, seed=0, crash=False, crash_gain=0.12):
        rng = np.random.default_rng(seed + 9100)
        k_gain = 0.55 * (0.94 if level == 1 else 1.04)
        self.place('drums', make_kick(k_gain, seed=self.sd()), bar, 0.0)
        self.place('drums', make_kick(k_gain * 0.70, seed=self.sd()), bar, 2.5)
        if level >= 2:
            self.place('drums', make_kick(0.30, seed=self.sd()), bar, 3.5)
        # 太鼓群
        self.place('drums', make_taiko(0.42, base=58.0, size=1.05, seed=self.sd()), bar, 0.0)
        self.place('drums', make_taiko(0.28, base=70.0, size=0.90, seed=self.sd()), bar, 1.5)
        self.place('drums', make_taiko(0.25, base=79.0, size=0.80, seed=self.sd()), bar, 3.0)
        self.place('drums', make_taiko(0.27, base=74.0, size=0.80, seed=self.sd()), bar, 3.5)
        self.place('drums', make_taiko(0.23, base=83.0, size=0.74, seed=self.sd()), bar, 3.75)
        # 军鼓在第三拍（半拍感）
        self.place('drums', self.snare_bank[self.sd() % len(self.snare_bank)], bar, 2.0,
                   gain=0.29 if level < 3 else 0.32, offset=float(rng.uniform(-0.002, 0.002)))
        self.place('drums', self.clap_bank[self.sd() % len(self.clap_bank)], bar, 2.0,
                   gain=0.075 if level == 1 else 0.11)
        if level >= 2:
            self.place('drums', self.snare_bank[self.sd() % len(self.snare_bank)], bar, 2.75, gain=0.10)
        if level >= 3:
            self.place('drums', make_taiko(0.17, base=90.0, size=0.65, seed=self.sd()), bar, 1.75)
            self.place('drums', make_taiko(0.18, base=86.0, size=0.65, seed=self.sd()), bar, 2.25)
            self.place('drums', make_taiko(0.17, base=92.0, size=0.62, seed=self.sd()), bar, 1.25)
        # 16 分踩镲
        base_h = 0.092 if level == 1 else 0.108
        for s in range(16):
            b = s * 0.25
            g = base_h * (1.28 if s % 4 == 0 else (0.98 if s % 2 == 0 else 0.72))
            g *= rng.uniform(0.9, 1.08)
            if level == 1 and s in (4, 12):
                g *= 0.55
            self.hit_hat(bar, b, g, open_=False)
        self.hit_hat(bar, 1.5, 0.11 if level == 1 else 0.14, open_=True)
        if level >= 2:
            self.hit_hat(bar, 3.5, 0.125, open_=True)
            for b, g, base in [(0.75, 0.13, 64.0), (1.25, 0.14, 64.0),
                               (2.75, 0.14, 66.0), (3.25, 0.12, 72.0)]:
                self.place('drums', make_taiko(g, base=base, size=0.68, seed=self.sd()), bar, b)
        if crash:
            cg = crash_gain * 1.32 * (1.0 if level < 3 else 1.15)
            self.place('drums', make_crash(cg, dur=2.9, seed=self.sd(),
                                           pan=float(rng.uniform(-0.12, 0.12))), bar, 0.0)
        # MIDI 记录（GM 鼓）
        for b, n, v in [(0.0, 36, 118), (2.5, 36, 92), (0.0, 41, 104), (1.5, 45, 82),
                        (3.0, 47, 80), (3.5, 43, 86), (2.0, 38, 108)]:
            self._m('Drums', bar, b, 0.2, n, v)
        for s in range(16):
            self._m('Drums', bar, s * 0.25, 0.1, 42, 64 if s % 4 else 82)
        if level >= 2:
            for b in (0.75, 1.25, 2.75, 3.25):
                self._m('Drums', bar, b, 0.15, 64, 70)

    def groove_half(self, bar, start_beat, *, level=3, seed=0):
        """半小节（2 拍）鼓组律动：用于小节内换和弦的推进处。"""
        rng = np.random.default_rng(seed + 9100)
        self.place('drums', make_kick(0.55, seed=self.sd()), bar, start_beat)
        self.place('drums', make_taiko(0.42, base=60.0, size=1.0, seed=self.sd()), bar, start_beat)
        self.place('drums', make_taiko(0.27, base=74.0, size=0.8, seed=self.sd()), bar, start_beat + 0.5)
        self.place('drums', make_taiko(0.30, base=70.0, size=0.82, seed=self.sd()), bar, start_beat + 1.0)
        self.place('drums', make_taiko(0.26, base=78.0, size=0.78, seed=self.sd()), bar, start_beat + 1.5)
        self.place('drums', self.snare_bank[self.sd() % len(self.snare_bank)], bar, start_beat + 1.0, gain=0.31)
        self.place('drums', self.clap_bank[self.sd() % len(self.clap_bank)], bar, start_beat + 1.0, gain=0.11)
        for s in range(8):
            g = 0.108 * (1.25 if s % 2 == 0 else 0.8) * rng.uniform(0.9, 1.08)
            self.hit_hat(bar, start_beat + s * 0.25, g, open_=False)
        self.place('drums', make_kick(0.30, seed=self.sd()), bar, start_beat + 1.5)
        for b, n, v in [(0.0, 36, 118), (0.0, 41, 104), (1.0, 38, 104), (1.0, 41, 86)]:
            self._m('Drums', bar, start_beat + b, 0.2, n, v)

    def add_fill(self, bar, *, beats=1.0, gain=0.38, seed=0):
        """结束前的太鼓过门：音高下行 + 加密 + 渐强，末尾 32 分军鼓。"""
        rng = np.random.default_rng(seed + 3300)
        nsteps = int(round(beats / 0.25))
        for i in range(nsteps):
            b = 4.0 - beats + i * 0.25
            u = (i + 1) / nsteps
            g = gain * (0.42 + 0.58 * u ** 1.25)
            base = 88.0 - 26.0 * (i / max(nsteps - 1, 1))
            self.place('drums', make_taiko(g, base=base, size=0.66, seed=self.sd()), bar, b,
                       offset=float(rng.uniform(-0.002, 0.002)))
            if u > 0.62:
                self.place('drums', self.snare_bank[self.sd() % len(self.snare_bank)], bar, b + 0.125,
                           gain=g * 0.32, offset=0.0)
        for k in range(4):
            b = 4.0 - 0.5 + k * 0.125
            u = (k + 1) / 4.0
            self.place('drums', self.snare_bank[self.sd() % len(self.snare_bank)], bar, b,
                       gain=gain * 0.28 * (0.6 + 0.4 * u))

    def add_roll(self, end_bar, beats, *, g0=0.03, g1=0.14, division=8, size=0.7, seed=0):
        """进入下一段前的军鼓滚奏，指数渐强，结束在 end_bar 的正拍前。"""
        num = int(round(beats * division))
        start_b = end_bar * 4.0 - beats
        for k in range(num):
            u = k / max(num - 1, 1)
            g = g0 + (g1 - g0) * (u ** 1.7)
            sig = make_snare(g, size=size, roll=True, seed=self.sd())
            b_abs = start_b + k / division
            i = int(round(b_abs * self.beat_s * SR))
            j = min(self.N, i + len(sig))
            if j > i and i >= 0:
                self.bus['drums'][i:j] += sig[: j - i]

    # ========================================================================
    # 单次事件（cue）
    # ========================================================================
    def C_bell(self, L):
        p = L.p
        bar = float(_req(p, 'bar', L))
        beat = float(p.get('beat', 0.0))
        ch = self.chord_at(bar)
        nt = self.pitch(_req(p, 'note', L), ch)
        sig = bell_note(nt, float(p.get('dur', 3.0)), gain=float(p.get('gain', 0.06)),
                        decay=float(p.get('decay', 1.0)), bright=float(p.get('bright', 0.82)),
                        pan=float(p.get('pan', 0.0)), seed=self.sd())
        self.place('bells', sig, bar, beat)

    def C_hit(self, L):
        p = L.p
        if len(L.pos) < 2:
            raise ScoreError(f'第 {L.line} 行：hit 缺少打击乐类型（kick taiko snare clap hat ohat crash）')
        typ = L.pos[1].lower()
        bar = float(_req(p, 'bar', L))
        beat = float(p.get('beat', 0.0))
        g = float(p.get('gain', 0.3))
        if typ == 'kick':
            sig = make_kick(g, f_end=float(p.get('f_end', 45.0)), decay=float(p.get('decay', 0.24)),
                            click=float(p.get('click', 0.22)), seed=self.sd())
        elif typ == 'taiko':
            sig = make_taiko(g, base=float(p.get('base', 60.0)), size=float(p.get('size', 1.0)), seed=self.sd())
        elif typ == 'snare':
            sig = make_snare(g, size=float(p.get('size', 1.0)), roll=bool(p.get('roll', 0)), seed=self.sd())
        elif typ == 'clap':
            sig = make_clap(g, seed=self.sd())
        elif typ in ('hat', 'ohat'):
            sig = make_hat(g, open_=(typ == 'ohat'), pan=float(p.get('pan', 0.16 if typ == 'hat' else -0.15)),
                           seed=self.sd())
        elif typ == 'crash':
            sig = make_crash(g, dur=float(p.get('dur', 2.8)), pan=float(p.get('pan', 0.0)), seed=self.sd())
        else:
            raise ScoreError(f'第 {L.line} 行：未知打击乐类型 {typ!r}（可用：kick taiko snare clap hat ohat crash）')
        self.place('drums', sig, bar, beat, offset=float(p.get('offset', 0.0)))

    def C_fill(self, L):
        p = L.p
        self.add_fill(float(_req(p, 'bar', L)), beats=float(p.get('beats', 1.0)),
                      gain=float(p.get('gain', 0.38)), seed=self.sd())

    def C_roll(self, L):
        p = L.p
        g = p.get('gain', (0.03, 0.14))
        g0, g1 = (float(g[0]), float(g[1])) if isinstance(g, (tuple, list)) else (float(g), float(g))
        self.add_roll(float(_req(p, 'at', L)), float(p.get('beats', 2.0)), g0=g0, g1=g1,
                      division=int(p.get('div', 8)), size=float(p.get('size', 0.7)), seed=self.sd())

    def C_groove(self, L):
        p = L.p
        bar = float(_req(p, 'bar', L))
        beat = float(p.get('beat', 0.0))
        beats = float(p.get('beats', 4.0))
        level = int(p.get('level', 2))
        if beats >= 3.99 and abs(beat) < 1e-6:
            self.groove_bar(bar, level=level, seed=self.sd(), crash=bool(p.get('crash', 0)),
                            crash_gain=float(p.get('crash_gain', 0.12)))
        else:
            self.groove_half(bar, beat, level=level, seed=self.sd())

    def C_impact(self, L):
        p = L.p
        sig = make_impact(gain=float(p.get('gain', 0.5)), sub_f=float(p.get('sub', 44.0)),
                          dur=float(p.get('dur', 3.4)), crash=float(p.get('crash', 0.5)), seed=self.sd())
        self.place('fx', sig, float(_req(p, 'bar', L)), float(p.get('beat', 0.0)))

    def C_braam(self, L):
        p = L.p
        bar = float(_req(p, 'bar', L))
        ch = self.chord_at(bar)
        sig = braam(self.pitch(_req(p, 'pitch', L), ch), float(p.get('dur', 4.2)),
                    gain=float(p.get('gain', 0.17)), bright=float(p.get('bright', 0.75)), seed=self.sd())
        self.place('brass', sig, bar, float(p.get('beat', 0.0)), offset=-0.02)

    def C_riser(self, L):
        p = L.p
        at = float(_req(p, 'at', L))
        beats = float(p.get('beats', 2.0))
        sig = make_riser(beats * self.beat_s, gain=float(p.get('gain', 0.18)),
                         f0=float(p.get('f0', 240.0)), f1=float(p.get('f1', 6500.0)),
                         tone_note=p.get('tone'), tone_octaves=float(p.get('oct', 2.0)), seed=self.sd())
        self._place_time('fx', sig, (at * 4.0 - beats) * self.beat_s)

    def C_rev(self, L):
        p = L.p
        at = float(_req(p, 'at', L))
        beats = float(p.get('beats', 1.5))
        sig = make_rev_cymbal(beats * self.beat_s, gain=float(p.get('gain', 0.12)), seed=self.sd())
        self._place_time('fx', sig, (at * 4.0 - beats) * self.beat_s)

    def C_whoosh(self, L):
        p = L.p
        pan = p.get('pan', (-0.8, 0.8))
        if isinstance(pan, (tuple, list)):
            pf, pt = float(pan[0]), float(pan[1])
        else:
            pf, pt = -float(pan), float(pan)
        sig = make_whoosh(dur_s=float(p.get('dur', 1.4)), gain=float(p.get('gain', 0.09)),
                          pan_from=pf, pan_to=pt, seed=self.sd())
        self.place('fx', sig, float(_req(p, 'bar', L)), float(p.get('beat', 0.0)))

    def C_wind(self, L):
        p = L.p
        self.add_wind(float(_req(p, 'bar', L)), float(p.get('beats', 8.0)),
                      gain=float(p.get('gain', 0.05)), seed=self.sd())

    def C_shimmer(self, L):
        p = L.p
        bar = float(_req(p, 'bar', L))
        ch = self.chord_at(bar)
        notes = self._notes(_req(p, 'notes', L), ch)
        self.add_shimmer(bar, float(p.get('beat', 0.0)), float(p.get('beats', 4.0)), notes,
                         gain=float(p.get('gain', 0.03)), a=float(p.get('attack', 1.0)),
                         r=float(p.get('release', 2.0)), seed=self.sd())

    def C_stab(self, L):
        p = L.p
        bar = float(_req(p, 'bar', L))
        beat = float(p.get('beat', 0.0))
        ch = str(p.get('chord', self.chord_at(bar)))
        dur = float(p.get('dur', 1.5))
        g = float(p.get('gain', 0.06))
        br = float(p.get('bright', 0.8))
        root = self.voicing(ch)['bass'] + 12 + 12 * int(p.get('oct', 0))
        for semi, gmul in [(0, 1.0), (7, 0.8), (12, 0.9), (19, 0.55)]:
            sig = brass_stab(root + semi, dur * self.beat_s * 0.9, gain=g * gmul, bright=br, seed=self.sd())
            self.place('brass', sig, bar, beat, offset=-0.015)

    def C_subhit(self, L):
        p = L.p
        bar = float(_req(p, 'bar', L))
        ch = str(p.get('chord', self.chord_at(bar)))
        nt = self.voicing(ch)['bass'] + 12 * int(p.get('oct', 0))
        sig = sub_note(nt, float(p.get('beats', 4.0)) * self.beat_s * 0.985, gain=float(p.get('gain', 0.13)),
                       a=float(p.get('attack', 0.2)), r=float(p.get('release', 0.5)), seed=self.sd())
        self.place('sub', sig, bar, float(p.get('beat', 0.0)))

    def C_subdrone(self, L):
        p = L.p
        bar = float(_req(p, 'bar', L))
        ch = self.chord_at(bar)
        nt = self.pitch(p['note'], ch) if 'note' in p else self.voicing(ch)['bass']
        sig = sub_note(nt, float(_req(p, 'beats', L)) * self.beat_s, gain=float(p.get('gain', 0.15)),
                       a=float(p.get('attack', 1.0)), r=float(p.get('release', 1.5)), seed=self.sd())
        self._place_time('sub', sig, bar * self.bar_s + float(p.get('offset', 0.0)))

    # ========================================================================
    # 总执行
    # ========================================================================
    def run(self):
        for sec in self.sc.sections:
            ts = time.time()
            for L in sec.layers:
                if L.cmd in LAYER_CMDS:
                    name = 'L_' + L.cmd
                elif L.cmd == 'shimmer_cue':
                    name = 'C_shimmer'
                else:
                    name = 'C_' + L.cmd
                fn = getattr(self, name, None)
                if fn is None:
                    raise ScoreError(f'第 {L.line} 行：未实现的指令 {L.cmd!r}')
                fn(L)
            if self.verbose:
                print(f'    {sec.name:<14} bars {sec.start:>4g}–{sec.start + sec.length:<4g}  {time.time() - ts:5.1f}s', flush=True)
        return self

# ============================================================================
# 混音 / 母带
# ============================================================================
def apply_fft_eq(x: np.ndarray, points) -> np.ndarray:
    """零相位倾斜均衡：在频域按 log 频率插值增益曲线。"""
    n = len(x)
    X = np.fft.rfft(x, axis=0)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    lf = np.log10(np.clip(f, 15.0, 20000.0))
    px = np.log10(np.array([p[0] for p in points], dtype=float))
    gx = np.array([p[1] for p in points], dtype=float)
    g = np.interp(lf, px, gx)
    X *= (10.0 ** (g / 20.0))[:, None]
    return np.fft.irfft(X, n=n, axis=0)


def automation_gain(points, bar_s: float, n: int) -> np.ndarray:
    """按小节位置对推子增益 (dB) 做平滑插值（20 ms 网格 + 高斯平滑）。"""
    hop = int(0.02 * SR)
    nf = (n + hop - 1) // hop
    bar_pos = (np.arange(nf, dtype=np.float64) + 0.5) * hop / (bar_s * SR)
    xs = np.array([p[0] for p in points], dtype=float)
    ys = np.array([p[1] for p in points], dtype=float)
    g = np.interp(bar_pos, xs, ys)
    g = gaussian_filter1d(g, sigma=5.0, mode='nearest')  # 0.10 s
    centers = (np.arange(nf) + 0.5) * hop
    g_all = np.interp(np.arange(n), centers, g)
    return 10.0 ** (g_all / 20.0)


def master_mix(premix: np.ndarray, score: Score, bar_s: float, verbose: bool = False) -> np.ndarray:
    """母带链：倾斜均衡 → 段落自动化 → 粘合压缩 → 淡出 → 软限幅。"""
    mix = premix.astype(np.float64, copy=True)
    # 1) 倾斜均衡 + 超低频清理
    mix = apply_fft_eq(mix, MASTER_EQ)
    mix = hp(mix, 24.0, order=2)
    # 2) 段落推子自动化
    pts = score.automation if score.automation else [(0.0, 0.0)]
    mix *= automation_gain(pts, bar_s, len(mix))[:, None]
    if verbose:
        pk = np.max(np.abs(mix))
        print(f'  EQ+自动化后峰值: {20 * np.log10(pk + 1e-12):.2f} dBFS')
    # 3) 块级 RMS 压缩（glue）
    hop = int(0.02 * SR)
    nf = (len(mix) + hop - 1) // hop
    mono_sq = np.mean(mix ** 2, axis=1)
    padlen = nf * hop - len(mix)
    msq = np.concatenate([mono_sq, np.zeros(padlen)])
    rms_frames = np.sqrt(np.mean(msq.reshape(nf, hop), axis=1) + 1e-15)
    rms_db = 20 * np.log10(rms_frames + 1e-12)
    gr_db = np.where(rms_db > GLUE_THR, (GLUE_THR - rms_db) * (1.0 - 1.0 / GLUE_RATIO), 0.0)
    gr_smooth = gaussian_filter1d(gr_db, sigma=4.5, mode='nearest')
    centers = (np.arange(nf) + 0.5) * hop
    gr_all = np.interp(np.arange(len(mix)), centers, gr_smooth)
    mix *= (10.0 ** (gr_all / 20.0))[:, None]
    if verbose:
        print(f'  粘合压缩最大压缩量: {gr_smooth.min():.2f} dB')
    # 4) 尾部整体淡出
    m = score.master
    fade_bar = float(m.get('fade', max(0.0, float(score.meta['bars']) - 3.0)))
    fade_start = int(fade_bar * bar_s * SR)
    if 0 <= fade_start < len(mix):
        nfade = len(mix) - fade_start
        curve = 0.5 * (1.0 + np.cos(np.linspace(0.0, 1.0, nfade))) ** 1.15
        mix[fade_start:] *= curve[:, None]
    k = int(0.02 * SR)
    mix[-k:] *= np.linspace(1.0, 0.0, k)[:, None]
    # 5) 驱动进入软限幅（只压缩超过门限的瞬态峰值），归一化到目标上限
    drive = float(m.get('drive', 1.10))
    knee = float(m.get('knee', 0.72))
    ceil_db = float(m.get('ceiling', -2.3))
    mix *= drive
    a = np.abs(mix)
    over = a > knee
    mix[over] = np.sign(mix[over]) * (
        knee + (1.0 - knee) * np.tanh((a[over] - knee) / (1.0 - knee)))
    mix = normalize(mix, 10.0 ** (ceil_db / 20.0))
    return mix


def build_mix(rend: Renderer, score: Score, verbose: bool = True):
    """总线延迟 → 静态电平 / 高通 → 卷积混响 → 汇总为 pre-master 立体声混音。"""
    bus = rend.bus
    beat_s, bar_s, N = rend.beat_s, rend.bar_s, rend.N
    # 总线前处理：乒乓延迟（竖琴、钟琴、主旋律）
    for bname, (wet, dbeats, fb, taps) in MIX_PRESET['delay'].items():
        dly = dbeats * beat_s
        if taps * int(round(dly * SR)) < N:
            bus[bname] = bus[bname] + wet * pingpong_delay(bus[bname], dly, feedback=fb, taps=taps)
    # 总线静态电平与分频处理
    proc = {}
    for b in BUS_NAMES:
        sig = bus[b] * MIX_PRESET['gain'][b]
        f = MIX_PRESET['hpf'][b]
        if f:
            sig = hp(sig, f, order=2)
        proc[b] = sig
    if verbose:
        # 按 section 打印总线 RMS 诊断，便于查看配器平衡
        print('\n  总线 RMS 诊断 (dBFS，含分频后):')
        spans = [(sec.name, sec.start, sec.start + sec.length) for sec in score.sections]
        head = '    bus      ' + ' '.join(f'{n[:8]:>8}' for n, _, _ in spans[:10])
        print(head)
        for b in BUS_NAMES:
            vals = []
            for _, a0, c0 in spans[:10]:
                seg = proc[b][int(a0 * bar_s * SR):int(c0 * bar_s * SR)]
                if len(seg) == 0:
                    vals.append(-120.0)
                    continue
                rms = np.sqrt(np.mean(seg ** 2) + 1e-15)
                vals.append(20 * np.log10(rms + 1e-12))
            print(f'    {b:<8} ' + ' '.join(f'{v:8.1f}' for v in vals))
    # 卷积混响（合成大厅脉冲响应，L2 能量归一化）
    ir = make_hall_ir(decay=float(score.reverb.get('decay', 4.4)),
                      predelay=float(score.reverb.get('predelay', 0.030)),
                      damp=float(score.reverb.get('damp', 6500.0)), seed=7)
    dry = np.zeros((N, 2), dtype=np.float64)
    wet_in = np.zeros((N, 2), dtype=np.float64)
    for b in BUS_NAMES:
        dry += proc[b]
        wet_in += proc[b] * MIX_PRESET['send'][b]
    wet = convolve_reverb(wet_in, ir)
    mix = dry + wet
    if verbose:
        print(f'  混音峰值（母带前）: {20 * np.log10(np.max(np.abs(mix)) + 1e-12):.2f} dBFS')
    return mix, proc


# ============================================================================
# 标准 MIDI 文件导出（Type-1，480 PPQ）
# ============================================================================
def _vlq(n: int) -> bytes:
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    return bytes(reversed(out))


def write_midi(path: str, rend: Renderer, score: Score):
    """把主旋律、和声、贝斯、固定音型、鼓写入 Type-1 MIDI，便于导入 DAW 核对或再编曲。"""
    PPQ = 480
    bpm = rend.bpm
    logs = rend.midi

    def ev(bar, beat, dur, midi, vel=96):
        t = int(round((bar * 4.0 + beat) * PPQ))
        d = int(round(max(dur, 0.05) * PPQ))
        m = int(midi)
        return [(t, 1, m, vel), (t + d, 0, m, 0)]

    # 和声轨：由和弦时间线生成（合唱声部下方三音，低八度）
    chord_ev = []
    for seg in rend.chord_segs if not logs.get('Piano') else []:
        v = rend.voicing(seg.chord)['choir']
        for nt in v[:3]:
            chord_ev.append((seg.start, 0.0, seg.dur * 4.0 - 0.15, nt - 12, 70))

    track_specs = [
        ('Piano (Grand)', 0, 4, logs.get('Piano', [])),
        ('Lead Melody (Strings/Horn)', 48, 0, logs.get('Lead Melody', [])),
        ('Choir/Horn Harmony', 52, 1, chord_ev),
        ('Bass Synth', 38, 2, logs.get('Bass', [])),
        ('Spiccato Ostinato', 44, 3, logs.get('Ostinato', [])),
        ('Drums (GM)', 0, 9, logs.get('Drums', [])),
    ]
    chunks = []
    # 速度轨
    tempo_us = int(round(60_000_000 / bpm))
    t0 = bytearray()
    t0 += _vlq(0) + b'\xFF\x51\x03' + struct.pack('>I', tempo_us)[1:]
    t0 += _vlq(0) + b'\xFF\x58\x04\x04\x02\x18\x08'
    t0 += _vlq(0) + b'\xFF\x2F\x00'
    chunks.append(bytes(t0))
    for name, program, channel, events in track_specs:
        if not events:
            continue
        msgs = []
        for bar, beat, dur, midi, vel in events:
            for tick, on, m, v in ev(bar, beat, dur, midi, vel):
                if on:
                    msgs.append((tick, 1, bytes([0x90 | channel, m, max(1, min(127, v))])))
                else:
                    msgs.append((tick, 0, bytes([0x80 | channel, m, 0])))
        msgs.sort(key=lambda z: (z[0], z[1]))
        data = bytearray()
        nb = name.encode('utf-8')
        data += _vlq(0) + b'\xFF\x03' + _vlq(len(nb)) + nb
        if channel != 9:
            data += _vlq(0) + bytes([0xC0 | channel, program])
        last = 0
        for tick, _, msg in msgs:
            data += _vlq(max(0, tick - last)) + msg
            last = tick
        data += _vlq(0) + b'\xFF\x2F\x00'
        chunks.append(bytes(data))
    header = b'MThd' + struct.pack('>IHHH', 6, 1, len(chunks), PPQ)
    with open(path, 'wb') as f:
        f.write(header)
        for c in chunks:
            f.write(b'MTrk' + struct.pack('>I', len(c)) + c)


# ============================================================================
# 输出、响度测量与命令行入口
# ============================================================================
def _slugify(s: str) -> str:
    s = re.sub(r'[^A-Za-z0-9]+', '_', s).strip('_')
    return s or 'stellar_track'


def measure_loudness(path: str):
    """调用 ffmpeg ebur128 测量综合响度 / 响度范围 / 真峰值；没有 ffmpeg 时返回 None。"""
    if not shutil.which('ffmpeg'):
        return None
    cmd = ['ffmpeg', '-hide_banner', '-nostats', '-i', path,
           '-filter_complex', 'ebur128=peak=true', '-f', 'null', '-']
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=180).stderr
    except Exception:
        return None
    res = {}
    m = re.search(r'Integrated loudness:\s*\n\s*I:\s*([-\d.]+)\s*LUFS', out)
    if m:
        res['I'] = float(m.group(1))
    m = re.search(r'Loudness range:\s*\n\s*LRA:\s*([-\d.]+)\s*LU', out)
    if m:
        res['LRA'] = float(m.group(1))
    m = re.search(r'True peak:\s*\n\s*Peak:\s*([-\d.]+)\s*dBFS', out)
    if m:
        res['TP'] = float(m.group(1))
    return res or None


def encode_mp3(wav_path: str, mp3_path: str, score: Score) -> bool:
    if not shutil.which('ffmpeg'):
        return False
    meta = score.meta
    cmd = ['ffmpeg', '-y', '-v', 'error', '-i', wav_path, '-codec:a', 'libmp3lame', '-b:a', '320k',
           '-id3v2_version', '3',
           '-metadata', f"title={meta.get('title', 'Untitled')}",
           '-metadata', f"artist={meta.get('artist', 'Stellar Engine')}",
           '-metadata', 'album=Procedurally Synthesized Space Epic',
           '-metadata', 'genre=Epic / Space / Cinematic',
           '-metadata', f"comment=Synthesized from a .star score by Stellar Engine v{ENGINE_VERSION}"]
    try:
        subprocess.run(cmd + [mp3_path], check=True, capture_output=True, text=True)
        return True
    except Exception:
        return False


def render_score(score_path: str, outdir: str, *, make_mp3=True, make_midi=True,
                 stems=False, verbose=True) -> dict:
    """完整流水线：解析 .star → 合成 → 混音 → 母带 → WAV/MIDI/MP3。"""
    t_all = time.time()
    with open(score_path, 'r', encoding='utf-8') as f:
        text = f.read()
    score = parse_score_text(text, src=os.path.basename(score_path))
    meta = score.meta
    slug = str(meta.get('slug') or _slugify(str(meta.get('title', 'stellar_track'))))
    os.makedirs(outdir, exist_ok=True)
    beat_s = 60.0 / rend_bpm(score)
    bar_s = 4.0 * beat_s
    total_s = float(meta['bars']) * bar_s + float(meta['tail'])
    if verbose:
        print(f'《{meta["title"]}》 — 星海引擎 v{ENGINE_VERSION}')
        print(f'  {meta["bpm"]:g} BPM · 4/4 · {meta["bars"]:g} 小节 ({float(meta["bars"]) * bar_s:.1f}s) '
              f'+ 尾音 {meta["tail"]:g}s = {total_s:.2f}s · {len(score.sections)} 段 · {len(score.melodies)} 条旋律')
        print('  • 合成编排中 …', flush=True)
    t0 = time.time()
    rend = Renderer(score, verbose=verbose)
    rend.run()
    if verbose:
        print(f'  合成完成 {time.time() - t0:.1f}s\n  • 混音中 …', flush=True)
    t1 = time.time()
    mix, proc = build_mix(rend, score, verbose=verbose)
    mix = master_mix(mix, score, bar_s, verbose=verbose)
    if verbose:
        print(f'  混音+母带完成 {time.time() - t1:.1f}s')

    # ---- 写出文件 ----
    wav_path = os.path.join(outdir, slug + '.wav')
    sf.write(wav_path, mix.astype(np.float32), SR, subtype='PCM_24')
    outputs = {'wav': wav_path}
    if stems:
        stem_dir = os.path.join(outdir, 'stems')
        os.makedirs(stem_dir, exist_ok=True)
        for b in BUS_NAMES:
            sf.write(os.path.join(stem_dir, f'{slug}_{b}.wav'), proc[b].astype(np.float32), SR, subtype='PCM_16')
        outputs['stems'] = stem_dir
    midi_path = None
    if make_midi:
        midi_path = os.path.join(outdir, slug + '.mid')
        write_midi(midi_path, rend, score)
        outputs['mid'] = midi_path
    mp3_path = None
    if make_mp3 and encode_mp3(wav_path, os.path.join(outdir, slug + '.mp3'), score):
        mp3_path = os.path.join(outdir, slug + '.mp3')
        outputs['mp3'] = mp3_path

    # ---- 校验报告 ----
    peak_db = 20 * np.log10(np.max(np.abs(mix)) + 1e-12)
    dur = len(mix) / SR
    loud = measure_loudness(wav_path)
    # 逐段 RMS
    sec_rms = []
    for sec in score.sections:
        a0, b0 = int(sec.start * bar_s * SR), int(min(sec.start + sec.length, len(mix) / SR / bar_s) * bar_s * SR)
        seg = mix[a0:b0]
        rms = np.sqrt(np.mean(seg ** 2)) if len(seg) else 0.0
        sec_rms.append((sec.name, 20 * np.log10(rms + 1e-12)))
    if verbose:
        print('\n  分段 RMS (dBFS): ' + '  '.join(f'{n} {v:.1f}' for n, v in sec_rms))
        print('\n  ✅ 输出文件：')
        print(f'    WAV : {wav_path}')
        if mp3_path:
            print(f'    MP3 : {mp3_path}')
        if midi_path:
            print(f'    MIDI: {midi_path}')
        if stems:
            print(f'    分轨: {outputs["stems"]}/')
        info = f'  时长 {int(dur // 60)}:{dur % 60:05.2f} · 采样峰值 {peak_db:.2f} dBFS'
        if loud:
            info += f' · 综合响度 {loud.get("I", float("nan")):.1f} LUFS · LRA {loud.get("LRA", float("nan")):.1f} LU · 真峰值 {loud.get("TP", float("nan")):.1f} dBTP'
        print(info)
        print(f'  总耗时 {time.time() - t_all:.1f}s')
    return {'slug': slug, 'duration': dur, 'peak_db': peak_db, 'loudness': loud,
            'section_rms': sec_rms, 'outputs': outputs, 'elapsed': time.time() - t_all}


def rend_bpm(score: Score) -> float:
    return float(score.meta.get('bpm', 96.0))


def main(argv=None):
    ap = argparse.ArgumentParser(prog='stellar_engine.py',
                                 description='星海引擎 —— 把 .star 星谱渲染成史诗太空音乐（WAV / MP3 / MIDI）')
    ap.add_argument('score', help='曲谱文件（.star）')
    ap.add_argument('-o', '--out', default='out', help='输出目录（默认 ./out）')
    ap.add_argument('--no-mp3', action='store_true', help='不编码 MP3')
    ap.add_argument('--no-midi', action='store_true', help='不导出 MIDI')
    ap.add_argument('--stems', action='store_true', help='额外输出 11 条总线分轨（stems/）')
    ap.add_argument('-q', '--quiet', action='store_true', help='安静模式')
    args = ap.parse_args(argv)
    try:
        render_score(args.score, args.out, make_mp3=not args.no_mp3, make_midi=not args.no_midi,
                     stems=args.stems, verbose=not args.quiet)
    except ScoreError as e:
        print(f'\n❌ 曲谱错误：{e}', file=sys.stderr)
        sys.exit(2)
    except FileNotFoundError as e:
        print(f'\n❌ 找不到文件：{e}', file=sys.stderr)
        sys.exit(2)


if __name__ == '__main__':
    main()