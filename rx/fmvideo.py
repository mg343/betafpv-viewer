# our own analog fpv decoder: raw IQ (from the rtl8812bu, or synthetic) -> NTSC PNG (gray, or --color).
# plain numpy, no scipy. not fast, not live: it's for checking a capture by eye and having
# something we understand end to end. the real-time apps (snowcatcher / fpvDROID / kepyur)
# do the same thing, live.
#
#   python3 rx/fmvideo.py test
#       synthesizes FM-modulated NTSC (noise + a frequency offset), round-trips it, prints
#       sync stats + correlation, writes rx/test_source.png and rx/test_decoded.png
#   python3 rx/fmvideo.py decode CAP.cs16 [--json CAP.json] [--freq 5658] [--fs 40e6]
#                         [--offset 8e6 | --offset auto] [--fmt cs16|cf32] [--skip 0.5]
#                         [--seconds 0.12] [--out frame.png] [--frames 1] [--flip] [--color]
#       decodes a capture. with a snowcatcher `record` .json beside it, fs and the chip centre
#       come from there and --freq (the vtx, MHz) gives the offset. --flip conjugates the IQ
#       (in case a capture is spectrum-inverted). --color recovers chroma (burst-locked) too.
#
# chain: mix to baseband -> channel low-pass (+ /2 decimate at 40 MS/s) -> FM discriminator
# angle(x[n] conj x[n-1]) -> video low-pass 4.2 MHz (+ 3.58 MHz notch, kills the colour dots)
# -> per-line sync-tip / blanking clamp -> h-sync + v-sync -> fields -> interlaced frame.

import sys, os, json, argparse, tempfile, time
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))

# --- ntsc timing -------------------------------------------------------------
LINE_HZ = 15734.264            # 4.5 MHz / 286
H = 1.0 / LINE_HZ              # 63.556 us
HSYNC, EQ = 4.7e-6, 2.3e-6     # h-sync and equalizing pulse widths
BROAD = H / 2 - 4.7e-6         # v-sync broad pulse, ~27.1 us
ACT_START, ACT_LEN = 9.4e-6, 52.6e-6   # sync edge -> active video, active length
FSC = 3.579545e6               # colour subcarrier
W, FIELD_LINES = 640, 240      # output: 640x480 frame = 2 x 240-line fields

# FM levels from a real vtx (snowcatcher's bench: sync tip -6, blanking -2.3, white +4 MHz).
# we use a straight line through blanking/white: 63 kHz per IRE
F_BLANK, HZ_PER_IRE = -2.3e6, 63e3

# colour decode (--color): chroma is a quadrature subcarrier at FSC, phase-referenced per line to
# the colour burst. HUE_DEG rotates the whole colour wheel, SAT scales it, VSIGN flips R<->B if the
# spectrum came through inverted. tuned by eye on a real capture.
CHROMA_BW, HUE_DEG, SAT, VSIGN = 0.6e6, 0.0, 0.35, 1


# --- small dsp helpers -------------------------------------------------------
def lowpass(cut, fs, ntaps=63):
    # windowed-sinc FIR, unity dc gain
    n = np.arange(ntaps) - (ntaps - 1) / 2
    h = np.sinc(2 * cut / fs * n) * np.kaiser(ntaps, 7.0)
    return h / h.sum()

def notch(f0, bw, fs, ntaps=63):
    # band-stop = delta - band-pass (band-pass = lp(f0+bw) - lp(f0-bw))
    bp = lowpass(f0 + bw, fs, ntaps) - lowpass(f0 - bw, fs, ntaps)
    d = np.zeros(ntaps); d[(ntaps - 1) // 2] = 1
    return d - bp

def fir(x, h):
    # 'same'-length linear-phase filter via one big fft
    n = len(x) + len(h) - 1
    nf = 1 << (n - 1).bit_length()
    if np.iscomplexobj(x):
        y = np.fft.ifft(np.fft.fft(x, nf) * np.fft.fft(h, nf))[:n]
    else:
        y = np.fft.irfft(np.fft.rfft(x, nf) * np.fft.rfft(h, nf), nf)[:n]
    d = (len(h) - 1) // 2
    return y[d:d + len(x)]

def medfilt(a, k=7):
    # running median, edges padded
    p = k // 2
    ap = np.pad(a, p, mode="edge")
    return np.median(np.lib.stride_tricks.sliding_window_view(ap, k), axis=1)


# --- demod -------------------------------------------------------------------
def demod(iq, fs, offset, want_comp=False):
    # IQ at fs, signal centred at +offset Hz -> instantaneous frequency (Hz) at fs2
    n = np.arange(len(iq))
    if abs(offset) >= 2.5e6:
        # dc block: lo leakage / a dc spur at the chip centre sits inside our channel when we tune
        # beside it (R1: 8 MHz below the carrier) and pulls the discriminator. the fm signal never
        # gets within ~3 MHz of dc here, so take out everything within ~+-0.3 MHz of it
        iq = iq - fir(iq, lowpass(50e3, fs, 255)).astype(np.complex64)
    x = iq * np.exp(-2j * np.pi * offset / fs * n).astype(np.complex64)
    x = fir(x, lowpass(10e6, fs, 63 if fs < 30e6 else 95))   # ~20 MHz channel (Carson ~18-20)
    if fs >= 30e6:                                           # 40 MS/s -> 20 MS/s
        x, fs = x[::2], fs / 2
    d = np.angle(x[1:] * np.conj(x[:-1])) * fs / (2 * np.pi)
    comp = fir(d, lowpass(4.2e6, fs, 63))                    # composite video (luma + chroma)
    v = fir(comp, notch(FSC, 0.6e6, fs, 63))                 # luma only: drop the chroma subcarrier
    if want_comp:
        return v.astype(np.float32), comp.astype(np.float32), fs
    return v.astype(np.float32), fs

def auto_offset(iq, fs):
    # strongest 18 MHz-wide chunk of spectrum, its power centroid. rough (FM centroid moves
    # with picture brightness) but good to ~1-2 MHz, plenty for the channel filter
    n = 1 << 16
    segs = iq[: (len(iq) // n) * n].reshape(-1, n)[:32]
    p = np.fft.fftshift((np.abs(np.fft.fft(segs * np.hanning(n), axis=1)) ** 2).mean(0))
    f = np.fft.fftshift(np.fft.fftfreq(n, 1 / fs))
    k = int(18e6 / fs * n)
    win = np.convolve(p, np.ones(k), "same")
    c = np.argmax(win)
    sl = slice(max(c - k // 2, 0), c + k // 2)
    return float((p[sl] * f[sl]).sum() / p[sl].sum())


# --- sync --------------------------------------------------------------------
def pulses(v, thr, fs):
    # all below-threshold runs: (falling edge, sub-sample) and width in seconds
    b = v < thr
    fall = np.flatnonzero(~b[:-1] & b[1:])
    rise = np.flatnonzero(b[:-1] & ~b[1:])
    if len(fall) == 0 or len(rise) == 0:
        return np.zeros(0), np.zeros(0)
    rise = rise[np.searchsorted(rise, fall[0]):]
    m = min(len(fall), len(rise))
    fall, rise = fall[:m], rise[:m]
    # linear interp of the crossing for sub-sample edges
    a, c = v[fall], v[fall + 1]
    t = fall + (a - thr) / np.where(a != c, a - c, 1)
    w = (rise - fall) / fs
    keep = w > 1.0e-6                                      # noise spikes
    return t[keep], w[keep]

def levels_at(v, edges, fs):
    # sync tip and blanking (back porch) level per edge
    def mean_win(t0, t1):
        a = (edges + t0 * fs).astype(int); n = int((t1 - t0) * fs)
        idx = a[:, None] + np.arange(n)[None, :]
        idx = np.clip(idx, 0, len(v) - 1)
        return v[idx].mean(1)
    return mean_win(0.8e-6, 4.0e-6), mean_win(5.6e-6, 8.8e-6)

def find_sync(v, fs):
    # pass 1: rough threshold from the histogram, pass 2: midway between measured tip/blank
    tip0, mid0 = np.percentile(v, 1), np.percentile(v, 50)
    thr = tip0 + 0.5 * (mid0 - tip0)
    for _ in range(2):
        t, w = pulses(v, thr, fs)
        hs = t[(w > 3.5e-6) & (w < 7.0e-6)]
        if len(hs) < 10:
            return None
        tip, blank = levels_at(v, hs[:2000], fs)
        tip, blank = np.median(tip), np.median(blank)
        thr = 0.5 * (tip + blank)
    t, w = pulses(v, thr, fs)
    hs = t[(w > 3.5e-6) & (w < 7.0e-6)]
    eq = t[(w > 1.5e-6) & (w <= 3.5e-6)]
    br = t[w > 15e-6]
    # v-sync = a run of >=3 broad pulses about half a line apart
    vs, i = [], 0
    while i < len(br):
        j = i
        while j + 1 < len(br) and br[j + 1] - br[j] < 0.7 * H * fs:
            j += 1
        if j - i + 1 >= 3:
            vs.append(br[i])
        i = j + 1
    return dict(thr=thr, tip=tip, blank=blank, hs=hs, eq=eq, br=br, vs=np.array(vs))

def pick_polarity(v, fs):
    # sync tips are the most negative frequency normally; try both, keep the one with lines
    best = None
    for sgn in (1, -1):
        s = find_sync(sgn * v[: int(0.04 * fs)], fs)
        n = 0 if s is None else len(s["hs"])
        if best is None or n > best[1]:
            best = (sgn, n)
    return best[0]


# --- picture -----------------------------------------------------------------
def build_fields(v, fs, s):
    # one 240x640 field per v-sync. field parity from where the v-sync falls in the line:
    # field 1 starts on a line boundary, field 2 half a line in
    Hs = H * fs
    hs, out = s["hs"], []
    tipl, blankl = levels_at(v, hs, fs)
    for k, tv in enumerate(s["vs"]):
        prev = hs[(hs < tv - 1.5 * Hs) & (hs > tv - 12 * Hs)]
        if len(prev) == 0:
            continue
        ph = ((tv - prev[-1]) / Hs) % 1.0
        parity = 1 if (ph < 0.25 or ph > 0.75) else 2
        tend = s["vs"][k + 1] if k + 1 < len(s["vs"]) else tv + 263 * Hs
        sel = np.flatnonzero((hs > tv) & (hs < tend))
        if len(sel) < 200:
            continue
        d = (hs[sel] - tv) / Hs
        m = np.round(d - (18.0 if parity == 1 else 18.5)).astype(int)   # row within field
        # clamp levels: smoothed over neighbouring lines
        tip, blank = medfilt(tipl[sel]), medfilt(blankl[sel])
        img = np.full((FIELD_LINES, W), np.nan, np.float32)
        xs = np.linspace(0, ACT_LEN * fs, W, endpoint=False)
        for e, row, tp, bl in zip(hs[sel], m, tip, blank):
            if 0 <= row < FIELD_LINES:
                pos = e + ACT_START * fs + xs
                if pos[-1] + 1 >= len(v):
                    break
                line = np.interp(pos, np.arange(len(v)), v)
                ire = (line - bl) / max(bl - tp, 1.0) * 40.0          # sync tip = -40 IRE
                img[row] = np.clip((ire - 7.5) / 92.5 * 255, 0, 255)  # 7.5 IRE setup = black
        # rows with no h-sync (noise): copy the row above
        for r in range(FIELD_LINES):
            if np.isnan(img[r, 0]):
                img[r] = img[r - 1] if r > 0 and not np.isnan(img[r - 1, 0]) else 0
        out.append(dict(t=tv, parity=parity, phase=ph, img=img, rows=int(((m >= 0) & (m < FIELD_LINES)).sum())))
    return out

def build_color_fields(v, comp, fs, s):
    # same geometry as build_fields, but each line also recovers colour. chroma = comp mixed down
    # by a local FSC oscillator, low-passed; the colour burst on each back porch gives the phase to
    # derotate it to (then it's U=B-Y / V=R-Y). YUV + luma -> RGB.
    Hs = H * fs
    hs, out = s["hs"], []
    tipl, blankl = levels_at(v, hs, fs)
    ar = np.arange(len(comp))
    cb = fir(comp * np.exp(-2j * np.pi * FSC / fs * ar).astype(np.complex64),
             lowpass(CHROMA_BW, fs, 63)).astype(np.complex64)
    cb -= cb.mean()                                         # drop the uniform colour cast (lo leakage in the chroma band)
    bw0, bw1 = int(5.3e-6 * fs), int(7.8e-6 * fs)            # colour burst sits on the back porch
    bidx = np.clip(hs[:, None].astype(int) + np.arange(bw0, bw1)[None, :], 0, len(cb) - 1)
    burst_hs = cb[bidx].mean(1)                              # one phasor per h-sync
    hue = np.exp(1j * np.deg2rad(HUE_DEG))
    xs = np.linspace(0, ACT_LEN * fs, W, endpoint=False)
    for k, tv in enumerate(s["vs"]):
        prev = hs[(hs < tv - 1.5 * Hs) & (hs > tv - 12 * Hs)]
        if len(prev) == 0:
            continue
        ph = ((tv - prev[-1]) / Hs) % 1.0
        parity = 1 if (ph < 0.25 or ph > 0.75) else 2
        tend = s["vs"][k + 1] if k + 1 < len(s["vs"]) else tv + 263 * Hs
        sel = np.flatnonzero((hs > tv) & (hs < tend))
        if len(sel) < 200:
            continue
        d = (hs[sel] - tv) / Hs
        m = np.round(d - (18.0 if parity == 1 else 18.5)).astype(int)
        tip, blank = medfilt(tipl[sel]), medfilt(blankl[sel])
        img = np.full((FIELD_LINES, W, 3), np.nan, np.float32)
        for e, row, tp, bl, B in zip(hs[sel], m, tip, blank, burst_hs[sel]):
            if 0 <= row < FIELD_LINES:
                pos = e + ACT_START * fs + xs
                if pos[-1] + 1 >= len(v):
                    break
                line = np.interp(pos, ar, v)
                Y = np.clip(((line - bl) / max(bl - tp, 1.0) * 40.0 - 7.5) / 92.5, 0, 1)
                cl = np.interp(pos, ar, cb.real) + 1j * np.interp(pos, ar, cb.imag)
                z = cl / B * hue if abs(B) > 1e-9 else np.zeros_like(cl)   # /B: derotate AND scale to burst=1
                U = SAT * (-z.real)
                Vv = SAT * (-z.imag) * VSIGN
                rgb = np.stack([Y + 1.13983 * Vv,
                                Y - 0.39465 * U - 0.58060 * Vv,
                                Y + 2.03211 * U], axis=-1)
                img[row] = np.clip(rgb, 0, 1) * 255
        for r in range(FIELD_LINES):
            if np.isnan(img[r, 0, 0]):
                img[r] = img[r - 1] if r > 0 and not np.isnan(img[r - 1, 0, 0]) else 0
        out.append(dict(t=tv, parity=parity, phase=ph, img=img,
                        rows=int(((m >= 0) & (m < FIELD_LINES)).sum())))
    return out

def frames_from(fields):
    # pair field 1 + the following field 2 into a frame. progressive cameras (one parity
    # only): line-double each field
    frames, i = [], 0
    pars = {f["parity"] for f in fields}
    while i < len(fields):
        f = fields[i]
        if len(pars) == 1:
            frames.append(np.repeat(f["img"], 2, axis=0)); i += 1; continue
        if f["parity"] == 1 and i + 1 < len(fields) and fields[i + 1]["parity"] == 2:
            fr = np.empty((2 * FIELD_LINES,) + f["img"].shape[1:], np.float32)
            fr[0::2], fr[1::2] = f["img"], fields[i + 1]["img"]
            frames.append(fr); i += 2
        else:
            i += 1
    return frames

def decode(iq, fs, offset, verbose=True, color=False):
    t0 = time.time()
    if color:
        v, comp, fs2 = demod(iq, fs, offset, want_comp=True)
    else:
        v, fs2 = demod(iq, fs, offset)
    sgn = pick_polarity(v, fs2)
    v = sgn * v
    s = find_sync(v, fs2)
    if s is None:
        return None, None, "no h-sync found (no signal / wrong offset / too weak)"
    fields = build_color_fields(v, sgn * comp, fs2, s) if color else build_fields(v, fs2, s)
    frames = frames_from(fields)
    hs = s["hs"]
    dh = np.diff(hs) / (H * fs2)
    reg = np.abs(dh - 1) < 0.05
    jit = np.std((np.diff(hs)[reg] - H * fs2) / fs2) * 1e9 if reg.sum() > 2 else float("nan")
    st = dict(fs_video=fs2, polarity=sgn, thr_hz=s["thr"], tip_hz=s["tip"], blank_hz=s["blank"],
              n_hs=len(hs), n_eq=len(s["eq"]), n_broad=len(s["br"]), n_vs=len(s["vs"]),
              expect_hs=len(v) / (H * fs2), regular=float(reg.mean()) if len(reg) else 0,
              jitter_ns=jit, fields=[(f["parity"], round(float(f["phase"]), 3), f["rows"]) for f in fields],
              n_frames=len(frames), secs=time.time() - t0)
    if verbose:
        print("  video rate %.0f MS/s, polarity %+d, sync tip %.2f MHz, blanking %.2f MHz, thr %.2f MHz"
              % (fs2 / 1e6, sgn, s["tip"] / 1e6, s["blank"] / 1e6, s["thr"] / 1e6))
        print("  h-sync %d (expect ~%.0f incl. v-blank), %.1f%% at 1 line spacing, timing jitter %.1f ns rms"
              % (st["n_hs"], st["expect_hs"], 100 * st["regular"], jit))
        print("  equalizing %d, broad %d, v-sync %d, fields %s (parity, phase, rows), frames %d, %.1f s"
              % (st["n_eq"], st["n_broad"], st["n_vs"], st["fields"], st["n_frames"], st["secs"]))
    return frames, st, None


# --- synthetic ntsc ------------------------------------------------------------
def test_pattern():
    # 480x640: gray bars, a gradient, a white disc, a checkerboard, black/white boxes
    y, x = np.mgrid[0:480, 0:W].astype(np.float32)
    img = np.zeros((480, W), np.float32)
    img[:240] = (np.floor(x[:240] / (W / 8)) / 7.0) * 235 + 10           # 8 gray bars
    img[240:330] = x[240:330] / W * 255                                    # ramp
    img[330:] = 60
    chk = ((np.floor(x / 40) + np.floor(y / 30)) % 2) * 200 + 30
    img[350:470, 40:280] = chk[350:470, 40:280]                            # checkerboard
    img[(y - 400) ** 2 + (x - 470) ** 2 < 55 ** 2] = 255                   # disc
    img[365:435, 560:620] = 0; img[380:420, 575:605] = 255                 # box in box
    return np.clip(img, 0, 255)

def synth_composite(img, fs, nframes=2):
    # composite video in IRE at fs: 525-line interlaced NTSC, proper equalizing/broad pulses,
    # a colour burst, the image in the active lines (7.5 IRE setup)
    n = int(nframes * 525 * H * fs)
    t = np.arange(n) / fs
    lf = np.floor(t / H)
    tau = t - lf * H                       # time within the line
    L = (lf % 525).astype(int) + 1         # line number 1..525
    half2 = tau >= H / 2
    th = np.where(half2, tau - H / 2, tau)  # time within the half line
    v = np.zeros(n, np.float32)            # blanking = 0 IRE
    eq = lambda: th < EQ
    br = lambda: th < BROAD
    # which half-lines are what (standard ntsc field 1 / field 2 v-blanking)
    eq_both = np.isin(L, [1, 2, 3, 7, 8, 9, 264, 265, 270, 271])
    br_both = np.isin(L, [4, 5, 6, 267, 268])
    kind = np.zeros(n, np.int8)            # 0 = normal line, 1 = eq, 2 = broad, 3 = blank half
    kind[eq_both] = 1
    kind[br_both] = 2
    kind[(L == 263) & half2] = 1
    kind[(L == 266) & ~half2] = 1; kind[(L == 266) & half2] = 2
    kind[(L == 269) & ~half2] = 2; kind[(L == 269) & half2] = 1
    kind[(L == 272) & ~half2] = 1; kind[(L == 272) & half2] = 3
    v[(kind == 1) & eq()] = -40
    v[(kind == 2) & br()] = -40
    normal = kind == 0
    v[normal & (tau < HSYNC)] = -40
    # burst on every normal line, 20 IRE p-p, 5.3-7.8 us
    bm = normal & (tau > 5.3e-6) & (tau < 7.8e-6) & ((L >= 10) & (L <= 263) | (L >= 273))
    v[bm] += 10 * np.sin(2 * np.pi * FSC * t[bm])
    # active video: field 1 rows L 22..261 -> frame rows 0,2,..; field 2 L 285..524 -> 1,3,..
    row = np.where(L <= 262, 2 * (L - 22), 2 * (L - 285) + 1)
    act = normal & (tau >= ACT_START) & (tau < ACT_START + ACT_LEN) & (row >= 0) & (row < 480)
    col = ((tau[act] - ACT_START) / ACT_LEN * W).astype(int).clip(0, W - 1)
    v[act] = 7.5 + img[row[act], col] / 255.0 * 92.5
    # the camera / vtx is band-limited too
    return fir(v, lowpass(4.2e6, fs, 63)).astype(np.float32)

def fm_modulate(ire, fs, offset, snr_db, seed=1):
    f = offset + F_BLANK + HZ_PER_IRE * ire.astype(np.float64)   # float64: float32 cumsum drifts
    ph = 2 * np.pi * np.mod(np.cumsum(f / fs), 1.0)
    rng = np.random.default_rng(seed)
    sig = np.exp(1j * ph)
    nv = 10 ** (-snr_db / 10) / 2           # snr over the whole sampled band
    sig = sig + np.sqrt(nv) * (rng.standard_normal(len(sig)) + 1j * rng.standard_normal(len(sig)))
    return sig.astype(np.complex64)

def corr(a, b):
    return float(np.corrcoef(a.ravel(), b.ravel())[0, 1])

def test():
    src = test_pattern()
    Image.fromarray(src.astype(np.uint8)).save(os.path.join(HERE, "test_source.png"))
    print("wrote", os.path.join(HERE, "test_source.png"))
    ok = True
    # case A (the spec): 20 MS/s, carrier +1 MHz but the decoder is told +1.000 while it's really
    # +1.060 (60 kHz crystal error), 15 dB snr. in memory, cf32.
    # case B (what snowcatcher `record` gives): 40 MS/s, R1 tuned 8 MHz below, written to a
    # real cs16 file (12-bit << 4) and read back through the decode CLI path, 15 dB snr.
    cases = [("A 20 MS/s cf32, +1.06 MHz (told 1.00), 15 dB", 20e6, 1.06e6, 1.00e6, 15, None),
             ("B 40 MS/s cs16 file, +8 MHz, 15 dB", 40e6, 8.0e6, None, 15, "cs16"),
             ("C 20 MS/s cf32, +1 MHz, 9 dB (near FM threshold)", 20e6, 1.0e6, 1.0e6, 9, None)]
    for name, fs, f_true, f_told, snr, fmt in cases:
        print("\n== case %s" % name)
        ire = synth_composite(src, fs, nframes=3)
        iq = fm_modulate(ire, fs, f_true, snr)
        # start mid-frame so the decoder has to find its way in
        iq = iq[int(0.37 * 525 * H * fs):]
        if fmt == "cs16":
            d = tempfile.mkdtemp()
            p = os.path.join(d, "synth.cs16")
            pk = np.empty(2 * len(iq), np.int16)
            a = 0.45 * 2047                             # ~ -7 dBFS on a 12-bit adc
            pk[0::2] = (np.round(iq.real * a).clip(-2048, 2047).astype(np.int16) << 4)
            pk[1::2] = (np.round(iq.imag * a).clip(-2048, 2047).astype(np.int16) << 4)
            pk.tofile(p)
            json.dump({"format": "cs16", "sample_rate": fs, "centre_hz": 5650e6}, open(p[:-5] + ".json", "w"))
            print("  wrote %s (%.0f MB), decoding it as 'decode %s --freq 5658'" % (p, os.path.getsize(p) / 1e6, p))
            iq2, fs2, off = load(p, argparse.Namespace(json=None, fs=None, fmt=None, freq=5658.0, offset=None,
                                                       skip=0.0, seconds=None, flip=False))
            frames, st, err = decode(iq2, fs2, off)
            os.remove(p); os.remove(p[:-5] + ".json"); os.rmdir(d)
        else:
            frames, st, err = decode(iq, fs, f_told)
        if err or not frames:
            print("  FAIL:", err or "no complete frame"); ok = False; continue
        fr = frames[0]
        c = corr(fr, src)
        c_line = np.median([corr(fr[r], src[r]) for r in range(0, 480, 7) if src[r].std() > 1])
        mae = float(np.abs(fr - src).mean())
        print("  frame corr %.4f, median per-line corr %.4f, mean abs err %.1f / 255" % (c, c_line, mae))
        if fs == 20e6 and snr == 15:
            Image.fromarray(fr.astype(np.uint8)).save(os.path.join(HERE, "test_decoded.png"))
            print("  wrote", os.path.join(HERE, "test_decoded.png"))
        need = 0.95 if snr >= 15 else 0.80
        good = c > need and st["n_vs"] >= 3 and st["regular"] > 0.9
        print("  %s (need corr > %.2f, >=3 v-syncs, >90%% regular h-sync)" % ("PASS" if good else "FAIL", need))
        ok &= good
    print("\nTEST", "PASS" if ok else "FAIL")
    return ok


# --- files ---------------------------------------------------------------------
def load(path, a):
    meta = {}
    stem = os.path.splitext(path)[0]
    js = a.json or (stem + ".json")
    if not os.path.exists(js) and stem.endswith(("-b", "_b")):
        js = stem[:-2] + ".json"            # path B (snowcatcher `record --path-b` -> NAME-b.cs16) uses path A's json
    if os.path.exists(js):
        meta = json.load(open(js))
        res = meta.get("result") or {}
        bad = {k: res[k] for k in ("dropped", "skipped", "mended", "strays", "stale") if res.get(k)}
        if bad:
            print("  recorder reported %s: expect a few torn lines" % bad)
        if res.get("error"):
            print("  recorder error: %s" % res["error"])
    fs = float(a.fs or meta.get("sample_rate") or 40e6)
    fmt = a.fmt or ("cf32" if path.endswith((".cf32", ".fc32", ".cfile")) else meta.get("format", "cs16"))
    if fmt not in ("cs16", "cf32"):
        sys.exit("only cs16 / cf32 (got %s; record with --format cs16)" % fmt)
    bps = 4 if fmt == "cs16" else 8
    n_total = os.path.getsize(path) // bps
    start = int(a.skip * fs)
    n = min(int((a.seconds or 0.12) * fs), n_total - start)
    if n <= 0:
        sys.exit("file too short for --skip")
    if fmt == "cs16":
        raw = np.memmap(path, np.int16, "r", offset=start * 4, shape=(2 * n,))
        iq = (raw[0::2].astype(np.float32) + 1j * raw[1::2].astype(np.float32)) / 32768.0
    else:
        iq = np.array(np.memmap(path, np.complex64, "r", offset=start * 8, shape=(n,)))
    iq = iq.astype(np.complex64)
    if a.flip:
        iq = np.conj(iq)
    if a.offset == "auto":
        off = auto_offset(iq, fs)
        print("  auto offset: %+.2f MHz" % (off / 1e6))
    elif a.offset is not None:
        off = float(a.offset)
    elif a.freq and meta.get("centre_hz"):
        off = a.freq * 1e6 - float(meta["centre_hz"])
    elif meta.get("shift_hz") is not None:
        off = float(meta["shift_hz"])       # fpvDROID captures say where the carrier sat
        print("  offset from the capture's shift_hz: %+.2f MHz" % (off / 1e6))
    else:
        off = auto_offset(iq, fs)
        print("  no --offset/--freq+json: auto offset %+.2f MHz" % (off / 1e6))
    print("%s: %s, %.0f MS/s, %d samples (%.1f ms) from %.3f s, offset %+.3f MHz%s"
          % (path, fmt, fs / 1e6, n, n / fs * 1e3, start / fs, off / 1e6, " (conj)" if a.flip else ""))
    if fmt == "cs16":
        s = iq[:1 << 20]
        rms = np.sqrt(np.mean(np.abs(s) ** 2))
        clip = np.mean((np.abs(s.real) >= 2047 / 2048) | (np.abs(s.imag) >= 2047 / 2048))
        print("  adc rms %.1f%% of full scale, %.2f%% of samples clipped" % (100 * rms, 100 * clip))
        if clip > 0.01:
            print("  WARNING: adc overloaded, lower --gain-db (or move the drone back)")
        elif rms < 0.01:
            print("  WARNING: very low adc level (%.0f dBFS), raise --gain-db" % (20 * np.log10(max(rms, 1e-9))))
    return iq, fs, off

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode", choices=["test", "decode"])
    ap.add_argument("file", nargs="?")
    ap.add_argument("--json"); ap.add_argument("--fs", type=float); ap.add_argument("--fmt")
    ap.add_argument("--freq", type=float, help="vtx frequency MHz (with the capture's json)")
    ap.add_argument("--offset", help="signal offset from capture centre, Hz, or 'auto'")
    ap.add_argument("--skip", type=float, default=0.0); ap.add_argument("--seconds", type=float)
    ap.add_argument("--out", default=os.path.join(HERE, "frame.png"))
    ap.add_argument("--frames", type=int, default=1); ap.add_argument("--flip", action="store_true"); ap.add_argument("--color", action="store_true")
    a = ap.parse_args()
    if a.mode == "test":
        sys.exit(0 if test() else 1)
    if not a.file:
        sys.exit("decode needs a capture file")
    if a.seconds is None:
        a.seconds = 0.04 * a.frames + 0.08
    iq, fs, off = load(a.file, a)
    frames, st, err = decode(iq, fs, off, color=a.color)
    if err or not frames:
        sys.exit("no picture: %s. try --offset auto, --flip, or another --skip" % (err or "no full frame"))
    base, ext = os.path.splitext(a.out)
    for i, fr in enumerate(frames[: a.frames]):
        p = a.out if a.frames == 1 else "%s_%03d%s" % (base, i, ext)
        Image.fromarray(fr.astype(np.uint8)).save(p)
        print("wrote", p)

if __name__ == "__main__":
    main()
