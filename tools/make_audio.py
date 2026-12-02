"""Synthesised sound design for The Great Carrot Heist.

Everything is generated from scratch with numpy: countryside air, birds, clay
footsteps on grass, a wooden table creak, a comedy freeze sting, the yank, the
landing thud and the carrot's little tick. No samples, no library music.

    python tools/make_audio.py out/score.wav
"""

import sys
import wave
import numpy as np

SR = 44100
DUR = 10.0
N = int(SR * DUR)
rng = np.random.default_rng(1977)
buf = np.zeros(N + SR)


def add(t0, sig, gain=1.0):
    i = int(t0 * SR)
    if i >= N or i < 0:
        return
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[:j - i] * gain


def env(n, attack=0.004, decay=0.1):
    t = np.arange(n) / SR
    a = np.clip(t / max(attack, 1e-5), 0.0, 1.0)
    return a * np.exp(-t / max(decay, 1e-5))


def shaped_noise(n, lo, hi, seed=0):
    r = np.random.default_rng(seed)
    w = r.standard_normal(n)
    W = np.fft.rfft(w)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    m = np.zeros_like(f)
    band = (f >= lo) & (f <= hi)
    m[band] = 1.0
    if band.any():
        edge = max(1, int(len(f) * 0.02))
        m = np.convolve(m, np.ones(edge) / edge, mode="same")
    return np.fft.irfft(W * m, n)


def glide(f0, f1, dur, decay, shape=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    u = (t / dur) ** shape
    f = f0 + (f1 - f0) * u
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-t / decay)


# ---------------------------------------------------------------- air / wind
wind = shaped_noise(N, 60, 520, seed=3)
tN = np.arange(N) / SR
mod = 0.55 + 0.45 * np.sin(2 * np.pi * 0.11 * tN) * np.sin(2 * np.pi * 0.043 * tN + 1.0)
buf[:N] += wind * mod * 0.055

leaves = shaped_noise(N, 1600, 5200, seed=9)
buf[:N] += leaves * (0.25 + 0.75 * np.abs(np.sin(2 * np.pi * 0.07 * tN))) * 0.010


# ------------------------------------------------------------------- birds
def bird(t0, base, gain=1.0):
    for k, (dt, f0, f1, d) in enumerate(((0.0, base, base * 1.5, 0.05),
                                         (0.075, base * 1.1, base * 1.7, 0.045),
                                         (0.145, base * 0.9, base * 1.35, 0.06))):
        add(t0 + dt, glide(f0, f1, d, d * 0.45), gain * (0.9 - 0.15 * k))
        add(t0 + dt, glide(f0 * 2, f1 * 2, d, d * 0.3), gain * 0.25)


bird(0.95, 2350, 0.055)
bird(1.65, 2900, 0.035)
bird(5.30, 2100, 0.050)
bird(7.95, 2650, 0.040)


# --------------------------------------------------------------- footsteps
def step(t0, gain=1.0, tone=118.0):
    n = int(0.19 * SR)
    th = glide(tone, tone * 0.52, 0.19, 0.045)
    nz = shaped_noise(n, 320, 2600, seed=int(t0 * 1000)) * env(n, 0.002, 0.035)
    add(t0, th * 0.9 + nz * 0.55, gain)


for s in (0.62, 0.94, 1.26, 1.58):
    step(s, 0.30, 128.0)
for s in (3.14, 3.62):
    step(s, 0.20, 140.0)          # tip-toe: lighter, higher
for s in (6.36, 6.76, 7.14):
    step(s, 0.26, 96.0)           # the brown one is heavier


# ------------------------------------------------- table creak and the bite
n = int(0.55 * SR)
cr = shaped_noise(n, 700, 2400, seed=21)
t = np.arange(n) / SR
wob = 0.5 + 0.5 * np.sin(2 * np.pi * 7.0 * t + 2.0) * np.sin(2 * np.pi * 1.3 * t)
add(3.50, cr * wob * env(n, 0.09, 0.28), 0.030)
add(3.90, glide(520, 300, 0.10, 0.03), 0.05)      # carrot lifting off the wood
add(3.96, shaped_noise(int(0.09 * SR), 900, 4200, seed=5) * env(int(0.09 * SR), 0.001, 0.018), 0.09)


# ------------------------------------------------ the comedy freeze sting
def sting(t0):
    for f, g, d in ((1568.0, 1.0, 0.10), (2349.0, 0.55, 0.075), (3136.0, 0.35, 0.05)):
        add(t0, glide(f, f * 0.995, 0.28, d), 0.085 * g)
    add(t0, glide(880, 220, 0.22, 0.06), 0.075)


sting(4.24)
add(4.26, glide(300, 90, 0.35, 0.10), 0.05)


# ------------------------------------------------- the brown sheep arrives
add(4.44, glide(150, 60, 0.25, 0.06), 0.10)
add(4.46, shaped_noise(int(0.25 * SR), 200, 1800, seed=31) * env(int(0.25 * SR), 0.004, 0.05), 0.07)


# ----------------------------------------------------- the grab and the yank
n = int(0.30 * SR)
add(8.12, shaped_noise(n, 700, 5000, seed=41) * env(n, 0.005, 0.05), 0.10)
add(8.14, glide(900, 320, 0.16, 0.035), 0.13)
add(8.22, glide(240, 900, 0.16, 0.06, shape=0.7), 0.10)     # the yank upward
add(8.34, glide(600, 2400, 0.18, 0.07, shape=0.6), 0.05)    # the carrot flies

# the fall
add(8.46, shaped_noise(int(0.30 * SR), 260, 3200, seed=51) * env(int(0.30 * SR), 0.004, 0.06), 0.06)
add(8.56, glide(96, 44, 0.42, 0.085), 0.34)
add(8.57, shaped_noise(int(0.30 * SR), 90, 1200, seed=53) * env(int(0.30 * SR), 0.002, 0.05), 0.16)
add(8.72, glide(120, 62, 0.22, 0.04), 0.10)

# the carrot lands on the table and settles
add(9.12, glide(760, 420, 0.10, 0.018), 0.13)
add(9.13, shaped_noise(int(0.06 * SR), 1200, 5200, seed=61) * env(int(0.06 * SR), 0.001, 0.012), 0.09)
add(9.30, glide(620, 380, 0.08, 0.012), 0.06)
add(9.46, glide(540, 360, 0.07, 0.010), 0.035)

# ------------------------------------------------------------------ master
out = buf[:N].copy()
out *= np.linspace(1.0, 1.0, N)
fade = int(0.06 * SR)
out[:fade] *= np.linspace(0.0, 1.0, fade)
out[-fade:] *= np.linspace(1.0, 0.0, fade)

peak = np.max(np.abs(out))
if peak > 0:
    out *= 0.72 / peak

stereo = np.stack([out, out * 0.985], axis=1)
pcm = np.clip(stereo * 32767.0, -32768, 32767).astype("<i2")

path = sys.argv[1] if len(sys.argv) > 1 else "score.wav"
with wave.open(path, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("wrote", path, pcm.shape[0] / SR, "s")
