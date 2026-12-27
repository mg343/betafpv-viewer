# key the vtx on/off (or hop channels) on a timer and log every change to csv
# so wifi metrics can be lined up against when the vtx was actually transmitting.
#   python3 keyer.py onoff [A7|5745]        # tune there first, then ON_S on / OFF_S off, CYCLES times
#   python3 keyer.py hop R1,A7,A6,A5,A4,A3  # DWELL_S on each, HOP_CYCLES times
# every change is read back via VTX_CONFIG. on exit (incl ctrl+c) the settings from the start are restored
# runtime only, nothing saved.
# off methods: "pit"   -> smartaudio pit mode (pitmode byte in SET_VTX_CONFIG, needs SA 2.1 for on->pit)
#              "power" -> vtxtable power idx 5 ("PIT", value 0)
import csv, os, sys, time
from vtxctl import open_fc, vtx_config, vtxtable_band, set_vtx, fmt_status

ON_S, OFF_S = 10, 10   # on / off time [s]
CYCLES = 6
OFF_METHOD = "pit"     # "pit" or "power"
POWER = 1              # vtxtable power idx when on (1 = 25mW)
DWELL_S = 10           # hop mode, time per channel [s]
HOP_CYCLES = 2
LETTERS = "ABEFRL"     # vtxtable band order on this fc (BOSCAM_A, B, E, FATSHARK, RACEBAND, LOWRACE)

HERE = os.path.dirname(os.path.abspath(__file__))

def parse_target(t, table):
    # "A7" -> band/chan, "5745" -> raw MHz. returns (set_vtx kwargs, freq)
    t = t.strip().upper()
    if t[0].isalpha():
        b = LETTERS.index(t[0]) + 1; c = int(t[1:])
        return {"band": b, "channel": c}, table[b][c - 1]
    return {"freq": int(t)}, int(t)

def sleep_until(t):
    while time.time() < t: time.sleep(min(0.05, max(0, t - time.time())))

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "onoff"
    log = os.path.join(HERE, "keyer_%d.csv" % int(time.time()))
    f = open(log, "w", newline="")
    w = csv.writer(f)
    w.writerow(["unix_ts", "state", "freq", "power", "band", "channel", "pit_readback", "vtx_ready", "confirmed", "cmd_latency_s"])

    s = open_fc()
    orig = vtx_config(s)
    print("start:", fmt_status(orig))
    table = {b: vtxtable_band(s, b)["freqs"] for b in range(1, orig.get("table_bands", 0) + 1)}

    def apply(state, want, **kw):
        t0 = time.time()
        set_vtx(s, cur=vtx_config(s), **kw)
        d = vtx_config(s)
        ok = all(d.get(k) == v for k, v in want.items())
        for _ in range(15):  # up to ~3s, smartaudio round trip for the pit readback is slow
            if ok: break
            time.sleep(0.2); d = vtx_config(s)
            ok = all(d.get(k) == v for k, v in want.items())
        w.writerow(["%.3f" % t0, state, d["freq"], d["power"], d["band"], d["channel"], d["pitmode"],
                    d["ready"], int(ok), "%.2f" % (time.time() - t0)])
        f.flush()
        print("%.3f %s freq=%d pwr=%d pit=%d ready=%d ok=%s" % (t0, state, d["freq"], d["power"], d["pitmode"], d["ready"], ok))
        return t0

    try:
        if mode == "onoff":
            tune = parse_target(sys.argv[2], table)[0] if len(sys.argv) > 2 else {}
            ready = bool(orig["ready"])  # if vtx isnt answering we cant confirm pit, just log it
            for i in range(CYCLES):
                want_on = {"power": POWER}
                if OFF_METHOD == "pit" and ready: want_on["pitmode"] = 0
                t = apply("ON", want_on, power=POWER, pit=False, **(tune if i == 0 else {}))
                sleep_until(t + ON_S)
                if OFF_METHOD == "pit":
                    t = apply("PIT", {"pitmode": 1} if ready else {}, pit=True)
                else:
                    t = apply("OFF", {"power": 5}, power=5)
                sleep_until(t + OFF_S)
        elif mode == "hop":
            targets = [parse_target(x, table) for x in sys.argv[2].split(",")]
            for _ in range(HOP_CYCLES):
                for kw, fr in targets:
                    t = apply("HOP", {"freq": fr, "power": POWER}, power=POWER, pit=False, **kw)
                    sleep_until(t + DWELL_S)
        else:
            print("unknown mode", mode)
    except KeyboardInterrupt:
        print("interrupted")
    finally:
        kw = {"band": orig["band"], "channel": orig["channel"]} if orig["band"] else {"freq": orig["freq"]}
        apply("RESTORE", {"freq": orig["freq"], "power": orig["power"]}, power=orig["power"], pit=bool(orig["pitmode"]), **kw)
        s.close(); f.close()
        print("log:", log)
