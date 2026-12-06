import numpy as np, wave
SR = 48000; DUR = 40.0; BPM = 120; B = 60 / BPM
N = int(SR * DUR); t = np.arange(N) / SR
rng = np.random.default_rng(7)
mix = np.zeros((N, 2))

def add(sig, at, gain=1.0, pan=0.0):
    i = int(at * SR); j = min(N, i + len(sig))
    if i >= N: return
    s = sig[: j - i] * gain
    mix[i:j, 0] += s * (1 - max(0, pan)); mix[i:j, 1] += s * (1 + min(0, pan))

def env(n, a, d):
    e = np.exp(-np.arange(n) / SR / d); k = int(a * SR)
    if k: e[:k] *= np.linspace(0, 1, k)
    return e

def kick():
    n = int(0.35 * SR); tt = np.arange(n) / SR
    f = 50 + 90 * np.exp(-tt / 0.04)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.001, 0.12)

def hat():
    n = int(0.06 * SR); x = rng.standard_normal(n); x = np.diff(x, prepend=0)
    return x * env(n, 0.0005, 0.015) * 0.5

def clap():
    n = int(0.2 * SR); x = rng.standard_normal(n)
    x = np.convolve(x, np.ones(8) / 8, "same") - np.convolve(x, np.ones(64) / 64, "same")
    return x * env(n, 0.001, 0.06)

def tone(freq, dur, a=0.01, d=None, kind="saw"):
    n = int(dur * SR); tt = np.arange(n) / SR
    if kind == "sine": x = np.sin(2 * np.pi * freq * tt)
    else:
        x = sum(np.sin(2 * np.pi * freq * k * tt) / k for k in range(1, 8))
    e = np.ones(n); ka = int(a * SR); e[:ka] = np.linspace(0, 1, ka)
    r = int(0.05 * SR); e[-r:] *= np.linspace(1, 0, r)
    if d: e *= np.exp(-tt / d)
    return x * e

def lowpass(x, cut):
    a = np.exp(-2 * np.pi * cut / SR); y = np.zeros_like(x); acc = 0.0
    for i in range(len(x)): acc = (1 - a) * x[i] + a * acc; y[i] = acc
    return y

chords = [(57, [57, 60, 64]), (53, [53, 57, 60]), (48, [48, 52, 55]), (55, [55, 59, 62])]  # Am F C G
hz = lambda m: 440 * 2 ** ((m - 69) / 12)
bars = int(DUR / (4 * B)) + 1
for bar in range(bars):
    t0 = bar * 4 * B
    root, notes = chords[bar % 4]
    # pad
    pad = sum(tone(hz(m), 4 * B, a=0.25) for m in notes) / 3
    add(lowpass(pad, 1400), t0, 0.10, 0.0)
    # bass: eighths on the root, from bar 1
    if t0 >= 2.0:
        for e in range(8):
            add(tone(hz(root - 24), B / 2 * 0.9, a=0.004, d=0.18, kind="sine"), t0 + e * B / 2, 0.30)
    # arp: 16ths from the title slide on
    if t0 >= 6.5 and t0 < 36.5:
        seq = notes + [notes[1] + 12]
        for k in range(16):
            add(lowpass(tone(hz(seq[k % 4] + 12), B / 4, a=0.002, d=0.07), 3000), t0 + k * B / 4, 0.05, 0.3 if k % 2 else -0.3)

for k in range(int(DUR / B)):
    tb = k * B
    if tb >= 39.0: break
    if tb < 3.0 and k % 2: pass
    add(kick(), tb, 0.55)
    add(hat(), tb + B / 2, 0.22, 0.25)
    if tb >= 6.5 and k % 2 == 1: add(clap(), tb, 0.22)

# riser into the title slide (5.0 -> 6.5)
n = int(1.5 * SR); x = rng.standard_normal(n)
riser = np.zeros(n); a = 0.0; cuts = np.linspace(300, 6000, n)
for i in range(n):
    c = np.exp(-2 * np.pi * cuts[i] / SR); a = (1 - c) * x[i] + c * a; riser[i] = a
add(riser * np.linspace(0, 1, n) ** 2, 5.0, 0.35)
# low hit on the title
hit_n = int(1.2 * SR); tt = np.arange(hit_n) / SR
hit = np.sin(2 * np.pi * (45 + 40 * np.exp(-tt / 0.08)) * tt) * np.exp(-tt / 0.45)
add(hit, 6.5, 0.7)
# swooshes on each swipe throw (card flies at 11.0 / 12.5 / 14.0, lean starts 0.3 s before)
def swoosh():
    n = int(0.45 * SR); x = rng.standard_normal(n); y = np.zeros(n); a = 0.0
    cuts = 800 + 4500 * np.sin(np.linspace(0, np.pi, n))
    for i in range(n):
        c = np.exp(-2 * np.pi * cuts[i] / SR); a = (1 - c) * x[i] + c * a; y[i] = a
    return y * np.sin(np.linspace(0, np.pi, n)) ** 2
for at in (10.5, 12.0, 13.5):
    add(swoosh(), at - 0.15, 0.55, 0.5)
# soft ticks for the map pins (26.75 + i * 0.25)
for i in range(4):
    add(tone(1760, 0.06, a=0.001, d=0.02, kind="sine"), 25.8 + i * 0.25, 0.10)

# soft chime when the sponsored star appears (31.75): A major triad, bell-like partials
for k, m in enumerate((81, 85, 88, 93)):
    f = 440 * 2 ** ((m - 69) / 12)
    n = int(1.4 * SR); tt = np.arange(n) / SR
    bell = (np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(2 * np.pi * f * 2.76 * tt) * np.exp(-tt / 0.15)) * np.exp(-tt / 0.5)
    add(bell, 31.75 + k * 0.045, 0.07, 0.2 if k % 2 else -0.2)
# soft click on "Payer 490 €" (35.3)
add(tone(2200, 0.08, a=0.0005, d=0.008, kind="sine"), 35.3, 0.12)

# master: fade in 0.05 s, fade out over the last 1.5 s, normalise
fade = np.ones(N); fade[: int(0.05 * SR)] = np.linspace(0, 1, int(0.05 * SR))
fo = int(1.5 * SR); fade[-fo:] = np.linspace(1, 0, fo)
mix *= fade[:, None]
mix = np.tanh(mix * 1.3)
mix *= 0.89 / np.max(np.abs(mix))
with wave.open("audio.wav", "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mix * 32767).astype("<i2").tobytes())
print("ok", mix.shape[0] / SR)
