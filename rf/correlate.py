#!/usr/bin/env python3
# line up wifi sensor csv (vtxsense / wifisense poll) w/ the keyer event csv and compare states
#   python3 correlate.py SENSOR.csv EVENTS.csv [by_freq]
# events hold until the next one. by_freq -> group by state@freq (use for hop runs, eg HOP@5658 vs HOP@5745)
# Channel_CCA_* / Channel_Noise_* only update when a scan covers that channel, so only scan_ok==1 rows used for those
# block test = one mean per segment, more honest than per-sample bc samples are autocorrelated
import csv, math, sys
from types import SimpleNamespace
from datetime import datetime


def parse_ts(s):
    s = s.strip()
    try:
        return float(s)
    except ValueError:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def norm_state(s):
    s = s.strip().lower()
    if s in ("1", "on", "true", "yes", "tx", "enabled"): return "on"
    if s in ("0", "off", "false", "no", "disabled", "pit"): return "off"  # keyer logs PIT for off
    return s


def stats(v):
    n = len(v)
    if n == 0: return 0, float("nan"), float("nan")
    m = sum(v) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in v) / (n - 1)) if n > 1 else 0.0
    return n, m, sd


def welch(a, b):
    na, ma, sa = stats(a); nb, mb, sb = stats(b)
    if na < 2 or nb < 2: return float("nan"), float("nan"), float("nan")
    pooled = math.sqrt(((na - 1) * sa ** 2 + (nb - 1) * sb ** 2) / (na + nb - 2)) or float("nan")
    d = (ma - mb) / pooled if pooled == pooled and pooled > 0 else (float("inf") if ma != mb else 0.0)
    se = math.sqrt(sa ** 2 / na + sb ** 2 / nb)
    t = (ma - mb) / se if se > 0 else (float("inf") if ma != mb else 0.0)
    p = math.erfc(abs(t) / math.sqrt(2)) if math.isfinite(t) else 0.0  # normal approx, two-sided
    return d, t, p


GUARD = 1.0  # drop samples this long after each transition [s], use ~5 for the LQM cols (refresh ~5s)
LAG = 0.0    # shift sensor ts by -LAG [s]
COLS = ""    # comma list to only look at some cols, "" = all numeric


def main():
    a = SimpleNamespace()  # settings bag, was argparse before
    a.sensor, a.events = sys.argv[1], sys.argv[2]
    a.by_freq = len(sys.argv) > 3 and sys.argv[3] == "by_freq"
    a.guard, a.lag, a.cols = GUARD, LAG, COLS

    ev = []
    with open(a.events) as f:
        for r in csv.DictReader(f):
            r = {k.strip().lower(): (v or "") for k, v in r.items()}
            t = parse_ts(r.get("timestamp") or r.get("unix_ts") or r.get("ts") or r.get("time"))
            st = norm_state(r.get("state", ""))
            if a.by_freq and r.get("freq"): st = f"{st}@{r['freq'].strip()}"
            ev.append((t, st))
    ev.sort()
    if not ev: sys.exit("no events")

    rows = list(csv.DictReader(open(a.sensor)))
    if not rows: sys.exit("empty sensor csv")
    cols = [c for c in rows[0] if c != "ts"]
    if a.cols: cols = [c for c in cols if c in a.cols.split(",")]
    has_scan = "scan_ok" in rows[0]

    def numeric(c):
        for r in rows:
            try: float(r[c]); return True
            except (ValueError, TypeError): pass
        return False
    cols = [c for c in cols if c not in ("scan_ok", "scan_dur_s") and numeric(c)]

    # assign state + segment id to each sample
    groups, seg_vals = {}, {}
    ei = 0
    for r in rows:
        t = float(r["ts"]) - a.lag
        while ei + 1 < len(ev) and ev[ei + 1][0] <= t: ei += 1
        if t < ev[0][0]: continue
        t_ev, st = ev[ei]
        if t - t_ev < a.guard: continue
        for c in cols:
            if has_scan and c.startswith("Channel_") and r.get("scan_ok") != "1": continue
            try: x = float(r[c])
            except (ValueError, TypeError): continue
            groups.setdefault(st, {}).setdefault(c, []).append(x)
            seg_vals.setdefault((ei, st), {}).setdefault(c, []).append(x)

    states = sorted(groups)
    print(f"events={len(ev)} states={states} guard={a.guard}s lag={a.lag}s samples={len(rows)}\n")
    w = max(len(c) for c in cols) + 2
    print("metric".ljust(w) + "".join(f"{s:>28}" for s in states))
    for c in cols:
        line = c.ljust(w)
        for s in states:
            n, m, sd = stats(groups[s].get(c, []))
            line += f"{f'n={n} {m:.2f}±{sd:.2f}':>28}"
        print(line)

    on = [s for s in states if s.startswith("on")]
    off = [s for s in states if s.startswith("off")]
    if not on or not off:
        print("\n(need both on and off states for effect sizes)"); return
    print(f"\nON vs OFF (pooled {on} vs {off}); d = Cohen's d; block = test on per-segment means")
    print("metric".ljust(w) + f"{'mean_on':>10}{'mean_off':>10}{'diff':>9}{'d':>8}{'t':>8}{'p~':>9}{'nblk':>8}{'d_blk':>8}{'p_blk~':>9}")
    res = []
    for c in cols:
        A = [x for s in on for x in groups[s].get(c, [])]
        B = [x for s in off for x in groups[s].get(c, [])]
        if len(A) < 2 or len(B) < 2: continue
        d, t, p = welch(A, B)
        bA = [sum(v[c]) / len(v[c]) for (i, s), v in seg_vals.items() if s.startswith("on") and v.get(c)]
        bB = [sum(v[c]) / len(v[c]) for (i, s), v in seg_vals.items() if s.startswith("off") and v.get(c)]
        db, tb, pb = welch(bA, bB)
        ma, mb = stats(A)[1], stats(B)[1]
        res.append((abs(db) if db == db else abs(d) if d == d else 0, c))
        print(c.ljust(w) + f"{ma:10.2f}{mb:10.2f}{ma - mb:9.2f}{d:8.2f}{t:8.1f}{p:9.1e}{f'{len(bA)}/{len(bB)}':>8}{db:8.2f}{pb:9.1e}")
    res.sort(reverse=True)
    print("\nStrongest discriminators (|block d|, fall back to |d|):", ", ".join(f"{c}({v:.2f})" for v, c in res[:5]))


if __name__ == "__main__":
    main()
