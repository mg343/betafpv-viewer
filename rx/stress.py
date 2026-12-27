# stress test for rx/fmvideo.py before the dongle shows up. synthesizes fm ntsc the way
# snowcatcher `record` will hand it to us (40 MS/s, R1 5658 w/ the chip at 5650 -> +8 MHz,
# 12-bit << 4 cs16) and throws real-world junk at it: low snr, wrong/drifting offset, adc
# overload + starvation, lost usb banks, wifi bursts on ch132, multipath, dc spur, iq
# imbalance, spectrum flip, vtx deviation/pre-emphasis we didn't assume, no signal, short
# captures. prints a table + writes rx/STRESS.md.
#
#   python3 rx/stress.py           all cases (~a few min)
#   python3 rx/stress.py quick     a handful
#
# expect: work = should give a good picture (corr > 0.9), degrade = picture or a clean
# error is fine, only a crash counts as a fail, info = just recording the number

import sys, os, time, traceback, json, tempfile, argparse
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fmvideo as fv

HERE = os.path.dirname(os.path.abspath(__file__))
BANK = 8192                     # snowcatcher bank = 64 KiB / 8 B per sample
FS = 40e6
OFF = 8e6                       # R1 5658 - chip centre 5650

SRC = fv.test_pattern()
_ire = {}
def composite(fs):
    if fs not in _ire:
        _ire[fs] = fv.synth_composite(SRC, fs, nframes=3)
    return _ire[fs]

def preemph(ire, fs, g):
    # crude video pre-emphasis: boost everything above ~1 MHz by (1+g)
    return ire + g * (ire - fv.fir(ire, fv.lowpass(1e6, fs, 127)))

def modulate(ire, fs, f, dev=1.0):
    # unit-amplitude fm, vtx deviation scaled by `dev` vs what the decoder assumes
    fr = f + dev * (fv.F_BLANK + fv.HZ_PER_IRE * ire.astype(np.float64))
    return np.exp(2j * np.pi * np.mod(np.cumsum(fr / fs), 1.0)).astype(np.complex64)

def awgn(x, snr_db, rng):
    nv = 10 ** (-snr_db / 10) / 2
    return x + (np.sqrt(nv) * (rng.standard_normal(len(x)) + 1j * rng.standard_normal(len(x)))).astype(np.complex64)

def adc(x, dbfs):
    # 12-bit adc at a given rms level (dBFS), clip I/Q separately, back to the <<4 /32768 scale
    a = 2047 * 10 ** (dbfs / 20) / max(np.sqrt(np.mean(np.abs(x[:1 << 18]) ** 2)), 1e-12)
    i = np.round(x.real * a).clip(-2048, 2047); q = np.round(x.imag * a).clip(-2048, 2047)
    clip = float(np.mean((np.abs(i) >= 2047) | (np.abs(q) >= 2047)))
    return ((i + 1j * q) * 16 / 32768).astype(np.complex64), clip

def drop_banks(x, pct, rng, fill=False, bank=BANK):
    nb = len(x) // bank
    keep = rng.random(nb) >= pct / 100
    blocks = x[: nb * bank].reshape(nb, bank)
    if fill:                              # stand-ins: zeros where a bank was lost
        blocks = blocks.copy(); blocks[~keep] = 0
        return blocks.ravel()
    return blocks[keep].ravel()           # what record writes: lost banks just missing

def wifi_bursts(x, fs, f_c, rel_db, rng, on=200e-6, period=1e-3):
    # 20 MHz wide noise-like ofdm bursts centred f_c (ch132 = 5660 -> +10 MHz), duty on/period
    n = len(x)
    w = (rng.standard_normal(n) + 1j * rng.standard_normal(n)).astype(np.complex64)
    w = fv.fir(w, fv.lowpass(9e6, fs, 95)).astype(np.complex64)
    w *= np.exp(2j * np.pi * f_c / fs * np.arange(n)).astype(np.complex64)
    w /= np.sqrt(np.mean(np.abs(w) ** 2)); w *= 10 ** (rel_db / 20)
    t = np.arange(n) / fs
    return x + w * ((t % period) < on)

def multipath(x, delay_ns, a, fs, phi=1.3):
    d = delay_ns * 1e-9 * fs
    k = np.arange(len(x))
    late = np.interp(k - d, k, x.real) + 1j * np.interp(k - d, k, x.imag)
    return (x + a * np.exp(1j * phi) * late).astype(np.complex64)

def drift(x, fs, hz_per_s):
    t = np.arange(len(x)) / fs
    return x * np.exp(1j * np.pi * hz_per_s * t * t).astype(np.complex64)

def iq_imbalance(x, g_db, ph_deg):
    g = 10 ** (g_db / 20); p = np.deg2rad(ph_deg)
    return (x.real + 1j * g * (np.sin(p) * x.real + np.cos(p) * x.imag)).astype(np.complex64)


def make(c, rng):
    fs = c.get("fs", FS)
    ire = composite(fs)
    if c.get("preemph"):
        ire = preemph(ire, fs, c["preemph"])
    if c.get("kind") == "noise":
        x = np.zeros(len(ire), np.complex64)
    else:
        x = modulate(ire, fs, c.get("f", OFF), c.get("dev", 1.0))
    if c.get("drift"):    x = drift(x, fs, c["drift"])
    if c.get("multi"):    x = multipath(x, *c["multi"], fs)
    if c.get("tone"):     x = x + (10 ** (c["tone"][1] / 20) * np.exp(2j * np.pi * c["tone"][0] / fs * np.arange(len(x)))).astype(np.complex64)
    if c.get("wifi") is not None: x = wifi_bursts(x, fs, 10e6, c["wifi"], rng)
    if c.get("dc") is not None:   x = x + np.complex64(10 ** (c["dc"] / 20))
    x = awgn(x, c.get("snr", 20), rng) if c.get("kind") != "noise" else awgn(x, -60, rng) * np.float32(0.05)
    if c.get("iqimb"):    x = iq_imbalance(x, *c["iqimb"])
    if c.get("flip"):     x = np.conj(x)
    # start somewhere mid-frame like a real capture
    x = x[int(c.get("start", 0.37) * 525 * fv.H * fs):]
    if c.get("drop"):     x = drop_banks(x, c["drop"], rng, c.get("fill", False), BANK if fs == FS else BANK // 2)
    if c.get("short"):    x = x[: int(c["short"] * fs)]
    clip = 0.0
    if c.get("adc", -7) is not None:
        x, clip = adc(x, c.get("adc", -7))
    return x, fs, clip

def run_case(c, seed=7):
    rng = np.random.default_rng(seed)
    x, fs, clip = make(c, rng)
    told = c.get("told", c.get("f", OFF))
    if told == "auto":
        told = fv.auto_offset(x, fs)
    t0 = time.time()
    frames, st, err = fv.decode(x, fs, told, verbose=False)
    dt = time.time() - t0
    r = dict(name=c["name"], expect=c["expect"], secs=dt, sig_ms=len(x) / fs * 1e3, clip=clip,
             told=told, err=err, corr=None, reg=None, nvs=None, frames=0)
    if st:
        r.update(reg=st["regular"], nvs=st["n_vs"], frames=st["n_frames"], jit=st["jitter_ns"])
    if frames:
        r["corr"] = max(fv.corr(f, SRC) for f in frames)
    return r

def verdict(r):
    if r.get("crash"):
        return "FAIL (crash)"
    if r["expect"] == "work":
        return "PASS" if (r["corr"] or 0) > 0.9 else "FAIL"
    if r["expect"] == "fail_clean":
        return "PASS" if r["frames"] == 0 else "FAIL (fake picture)"
    return "ok"


def cases(quick=False):
    C = []
    add = lambda **k: C.append(k)
    # baseline + format paths
    add(name="baseline 40 MS/s +8 MHz 20 dB", expect="work")
    add(name="baseline 20 MS/s +1 MHz 20 dB", fs=20e6, f=1e6, expect="work")
    # snr sweep (band snr over the full sampled 40 MHz; in-channel cnr is ~3 dB higher)
    for s in ([12, 6] if quick else [15, 12, 10, 8, 6, 4, 2]):
        add(name="snr %d dB" % s, snr=s, expect="work" if s >= 10 else "info")
    # tuning errors: vtx off-frequency (hot vtx / cheap crystal) w/ the decoder told +8
    for e in ([1e6] if quick else [0.3e6, 1e6, 2e6, 3e6, -2e6]):
        add(name="vtx off by %+.1f MHz, told +8" % (e / 1e6), f=OFF + e, told=OFF, expect="work" if abs(e) <= 1e6 else "info")
    add(name="vtx off by +3 MHz, auto offset", f=OFF + 3e6, told="auto", expect="work")
    add(name="thermal drift 2 MHz/s during capture", drift=2e6, expect="work")
    # vtx not what we assumed
    for d in ([0.5, 1.5] if quick else [0.5, 0.7, 1.3, 1.6]):
        add(name="vtx deviation x%.1f" % d, dev=d, expect="work" if 0.7 <= d <= 1.3 else "info")
    add(name="vtx pre-emphasis +6 dB HF", preemph=1.0, expect="info")
    # adc level: overload / starvation
    for l in ([0, -40] if quick else [3, 0, -3, -20, -30, -40]):
        add(name="adc rms %+d dBFS" % l, adc=l, expect="work" if l >= -30 else "info")
    # usb: lost banks (record splices them out) and zero stand-ins
    for p in ([2] if quick else [0.5, 2, 5, 10]):
        add(name="lost banks %.1f%% (spliced)" % p, drop=p, expect="work" if p <= 2 else "info")
    add(name="lost banks 2% (zero fill)", drop=2, fill=True, expect="work")
    # rf environment
    for w in ([0] if quick else [-10, -3, 0]):
        add(name="wifi bursts ch132 %+d dB rel vtx" % w, wifi=w, expect="info")
    for dl, a in ([(100, 0.7)] if quick else [(25, 0.5), (100, 0.7), (300, 0.9)]):
        add(name="multipath %d ns a=%.1f" % (dl, a), multi=(dl, a), expect="info")
    add(name="cw tone +1 MHz -10 dBc", tone=(OFF + 1e6, -10), expect="work")
    add(name="dc spur at chip centre 0 dBc", dc=0, expect="work")
    add(name="iq imbalance 1 dB / 5 deg", iqimb=(1.0, 5.0), expect="work")
    add(name="spectrum flipped, auto offset", flip=True, told="auto", expect="work")
    # captures that must not produce a fake picture or crash
    add(name="no signal (noise only)", kind="noise", told=OFF, expect="fail_clean")
    add(name="capture 10 ms (< 1 field)", short=0.010, expect="fail_clean")
    add(name="capture 25 ms (~1.5 fields)", short=0.025, expect="info")
    for s in ([] if quick else [0.0, 0.5, 0.93]):
        add(name="start %.2f into frame" % s, start=s, expect="work")
    return C


def file_tests():
    # loader paths with snowcatcher's real json shape (record.rs) + path B naming
    out = []
    d = tempfile.mkdtemp()
    rng = np.random.default_rng(3)
    x, fs, _ = make(dict(name="f", expect="work"), rng)
    pk = np.empty(2 * len(x), np.int16)
    pk[0::2] = np.round(x.real * 32768).astype(np.int16); pk[1::2] = np.round(x.imag * 32768).astype(np.int16)
    meta = {"format": "cs16", "layout": "int16 I,Q interleaved, 12-bit LA value << 4", "sample_rate": FS,
            "chip": "RTL8822B", "path": "A", "channel": 128, "centre_hz": 5650e6, "igi": 0x32,
            "source": "fpv-snowcatcher record (Rust driver)",
            "result": {"banks": len(x) // BANK, "dropped": 3, "skipped": 0, "mended": 1, "rms": 512.0, "error": ""}}
    pa = os.path.join(d, "r1.cs16"); pb = os.path.join(d, "r1-b.cs16")
    pk.tofile(pa); pk.tofile(pb)
    json.dump(meta, open(os.path.join(d, "r1.json"), "w"))
    def ns(**k):
        b = dict(json=None, fs=None, fmt=None, freq=None, offset=None, skip=0.0, seconds=0.1, flip=False)
        b.update(k); return argparse.Namespace(**b)
    # tol: exact when the offset should come from the json, loose when it's the auto estimate
    tests = [("snowcatcher json + --freq 5658", pa, ns(freq=5658.0), 8e6, 1e3),
             ("snowcatcher json, no --freq (auto)", pa, ns(), 8e6, 1.5e6),
             ("path B file r1-b.cs16 + --freq (uses r1.json)", pb, ns(freq=5658.0), 8e6, 1e3),
             ("--skip past the end", pa, ns(skip=10.0), None, 0),
             ("--seconds longer than file", pa, ns(freq=5658.0, seconds=5.0), 8e6, 1e3)]
    for name, p, a, want, tol in tests:
        r = dict(name=name)
        try:
            iq, fs2, off = fv.load(p, a)
            frames, st, err = fv.decode(iq, fs2, off, verbose=False)
            r.update(fs=fs2, off=off, ok=(want is not None and abs(off - want) < tol and fs2 == FS and bool(frames)),
                     corr=max(fv.corr(f, SRC) for f in frames) if frames else None)
        except SystemExit as e:
            r.update(exit=str(e), ok=(want is None))
        except Exception as e:
            r.update(crash=repr(e), ok=False)
        out.append(r)
    for f in os.listdir(d): os.remove(os.path.join(d, f))
    os.rmdir(d)
    return out


def main():
    quick = len(sys.argv) > 1 and sys.argv[1] == "quick"
    res = []
    for c in cases(quick):
        try:
            r = run_case(c)
        except Exception:
            r = dict(name=c["name"], expect=c["expect"], crash=traceback.format_exc().strip().splitlines()[-1],
                     corr=None, reg=None, nvs=None, frames=0, secs=0, err=None)
        r["verdict"] = verdict(r)
        res.append(r)
        print("%-40s %-13s corr %-6s reg %-5s vs %-3s frames %-2s %5.1fs %s" % (
            r["name"], r["verdict"], "%.3f" % r["corr"] if r["corr"] is not None else "-",
            "%.0f%%" % (100 * r["reg"]) if r["reg"] is not None else "-",
            r["nvs"] if r["nvs"] is not None else "-", r["frames"], r["secs"],
            r.get("crash") or r.get("err") or ""), flush=True)
    print("\n-- file / loader --")
    ft = file_tests()
    for r in ft:
        print("%-40s %-5s %s" % (r["name"], "PASS" if r["ok"] else "FAIL",
              {k: v for k, v in r.items() if k not in ("name", "ok")}), flush=True)
    nfail = sum(r["verdict"].startswith("FAIL") for r in res) + sum(not r["ok"] for r in ft)
    # perf: real-time factor at 40 MS/s
    base = [r for r in res if r["name"].startswith("baseline 40")][0]
    rtf = base["sig_ms"] / 1e3 / base["secs"] if base["secs"] else float("nan")
    print("\nspeed: %.0f ms of 40 MS/s signal in %.2f s = %.3fx real time (offline tool, fine)" % (base["sig_ms"], base["secs"], rtf))
    print("STRESS", "PASS" if nfail == 0 else "FAIL (%d)" % nfail)
    if not quick:
        write_md(res, ft, rtf)
    return nfail == 0

def write_md(res, ft, rtf):
    L = ["# fmvideo.py stress test", "",
         "_`python3 rx/stress.py`, synthetic signal shaped like a snowcatcher `record` capture (40 MS/s, +8 MHz, cs16). generated by the script, numbers are from the last run._", "",
         "work = should give a good picture (corr > 0.9). degrade/info = just the number. fail_clean = must NOT make a picture", "",
         "| case | expect | verdict | corr | h-sync regular | v-syncs | frames | note |", "|---|---|---|---|---|---|---|---|"]
    for r in res:
        L.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
            r["name"], r["expect"], r["verdict"], "%.3f" % r["corr"] if r["corr"] is not None else "-",
            "%.0f%%" % (100 * r["reg"]) if r["reg"] is not None else "-",
            r["nvs"] if r["nvs"] is not None else "-", r["frames"],
            (r.get("crash") or r.get("err") or ("adc clip %.1f%%" % (100 * r["clip"]) if r.get("clip") else "")).replace("|", "/")))
    L += ["", "loader:", ""]
    for r in ft:
        L.append("- %s: %s" % (r["name"], "PASS" if r["ok"] else "FAIL %s" % {k: v for k, v in r.items() if k not in ("name", "ok")}))
    L += ["", "speed: %.3fx real time at 40 MS/s (offline tool, the live apps do the real-time part)" % rtf, ""]
    open(os.path.join(HERE, "STRESS.md"), "w").write("\n".join(L))
    print("wrote", os.path.join(HERE, "STRESS.md"))

if __name__ == "__main__":
    sys.exit(0 if main() else 1)
