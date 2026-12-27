# runtime-only vtx control over msp v1. never saves (no EEPROM_WRITE), a power cycle undoes everything
#   python3 vtxctl.py status
#   python3 vtxctl.py table
#   python3 vtxctl.py band 5 1 [power]     # R1, power idx optional
#   python3 vtxctl.py freq 5745 [power]
#   python3 vtxctl.py power 1
#   python3 vtxctl.py pit on|off
#   python3 vtxctl.py restore              # back to R1 / 5658 / power 1 / pit off
#
# MSP_SET_VTX_CONFIG payload from betaflight src/main/msp/msp.c (api >= 1.42):
#   u16 freq_or_bandchan, u8 power, u8 pitmode, u8 lowPowerDisarm, u16 pitModeFreq, u8 band, u8 channel, u16 freq
# stop at 11 bytes on purpose. the optional 4 byte vtxtable extension after it would overwrite/clear the vtxtable
import struct, sys, time, glob
import serial

PORT = (glob.glob("/dev/cu.usbmodem*") or ["/dev/cu.usbmodemXXXX"])[0]  # first usb serial port
BAUD = 115200

MSP_VTX_CONFIG = 88
MSP_SET_VTX_CONFIG = 89
MSP_VTXTABLE_BAND = 137
MSP_VTXTABLE_POWERLEVEL = 138
MSP_EEPROM_WRITE = 250  # never sent, guarded in send()

DEVTYPES = {0: "UNSUPPORTED", 1: "RTC6705", 3: "SMARTAUDIO", 4: "TRAMP", 5: "MSP", 0xFF: "UNKNOWN"}
LPD = {0: "OFF", 1: "ON", 2: "UNTIL_FIRST_ARM"}

def open_fc(port=PORT):
    s = serial.Serial(port, BAUD, timeout=1.0)
    time.sleep(0.1); s.reset_input_buffer()
    return s

def send(s, cmd, payload=b""):
    if cmd == MSP_EEPROM_WRITE: raise RuntimeError("not sending EEPROM_WRITE, runtime only")
    hdr = bytes([len(payload), cmd])
    crc = 0
    for b in hdr + payload: crc ^= b
    s.write(b"$M<" + hdr + payload + bytes([crc])); s.flush()

def read_n(s, n):
    buf = s.read(n)
    if len(buf) != n: raise RuntimeError("timeout")
    return buf

def request(s, cmd, payload=b""):
    send(s, cmd, payload)
    deadline = time.time() + 2.0
    while time.time() < deadline:
        if s.read(1) != b"$": continue
        if s.read(1) != b"M": continue
        d = read_n(s, 1)
        ln, c = read_n(s, 2)
        p = read_n(s, ln); crc_rx = read_n(s, 1)[0]
        crc = ln ^ c
        for x in p: crc ^= x
        if crc != crc_rx: raise RuntimeError("bad crc on cmd %d" % c)
        if c != cmd: continue  # stale reply
        if d == b"!": raise RuntimeError("fc returned error for cmd %d" % cmd)
        return p
    raise RuntimeError("no reply for cmd %d" % cmd)

def vtx_config(s):
    p = request(s, MSP_VTX_CONFIG)
    d = {}
    d["dev_type"], d["band"], d["channel"], d["power"], d["pitmode"] = struct.unpack_from("<BBBBB", p, 0)
    d["freq"], = struct.unpack_from("<H", p, 5)
    d["ready"], d["low_power_disarm"] = struct.unpack_from("<BB", p, 7)
    if len(p) >= 11: d["pit_mode_freq"], = struct.unpack_from("<H", p, 9)
    if len(p) >= 15:
        d["table_avail"], d["table_bands"], d["table_channels"], d["table_powerlevels"] = struct.unpack_from("<BBBB", p, 11)
    d["dev_name"] = DEVTYPES.get(d["dev_type"], "?%d" % d["dev_type"])
    return d

def vtxtable_band(s, band):
    p = request(s, MSP_VTXTABLE_BAND, bytes([band]))
    b, nlen = p[0], p[1]
    name = p[2:2 + nlen].decode(errors="replace").strip("\x00 ")
    i = 2 + nlen
    letter = chr(p[i]); factory = p[i + 1]; nch = p[i + 2]
    freqs = list(struct.unpack_from("<%dH" % nch, p, i + 3))
    return {"band": b, "name": name, "letter": letter, "factory": bool(factory), "freqs": freqs}

def vtxtable_powerlevel(s, lvl):
    p = request(s, MSP_VTXTABLE_POWERLEVEL, bytes([lvl]))
    val, = struct.unpack_from("<H", p, 1)
    label = p[4:4 + p[3]].decode(errors="replace").strip("\x00 ")
    return {"level": p[0], "value": val, "label": label}

def set_vtx(s, band=None, channel=None, freq=None, power=None, pit=None, cur=None):
    # anything not given keeps its current value. read back w/ vtx_config()
    cur = cur or vtx_config(s)
    power = cur["power"] if power is None else power
    pit = cur["pitmode"] if pit is None else int(bool(pit))
    if band is not None or channel is not None:
        band = cur["band"] if band is None else band
        channel = cur["channel"] if channel is None else channel
        if not (1 <= band <= 8 and 1 <= channel <= 8): raise RuntimeError("band/channel out of range")
        first = (band - 1) * 8 + (channel - 1)  # legacy band/chan encoding
        ext_freq = 0  # fc looks it up in the vtxtable when band != 0
    elif freq is not None:
        if not (5000 <= freq <= 5999): raise RuntimeError("freq out of range")
        band, channel, first, ext_freq = 0, 0, freq, freq
    else:  # only power/pit, keep band/chan/freq
        band, channel = cur["band"], cur["channel"]
        ext_freq = cur["freq"]
        first = (band - 1) * 8 + (channel - 1) if band else cur["freq"]
    payload = struct.pack("<HBBBHBBH", first, power, pit, cur["low_power_disarm"],
                          cur.get("pit_mode_freq", 0), band, channel, ext_freq)
    assert len(payload) == 11
    request(s, MSP_SET_VTX_CONFIG, payload)

def fmt_status(d):
    l = "dev_type=%d(%s) ready=%d band=%d ch=%d freq=%d power_idx=%d pit=%d low_power_disarm=%s" % (
        d["dev_type"], d["dev_name"], d["ready"], d["band"], d["channel"], d["freq"], d["power"], d["pitmode"],
        LPD.get(d["low_power_disarm"], d["low_power_disarm"]))
    if "pit_mode_freq" in d: l += " pit_mode_freq=%d" % d["pit_mode_freq"]
    if "table_avail" in d:
        l += " table(avail=%d bands=%d ch=%d pwr=%d)" % (d["table_avail"], d["table_bands"], d["table_channels"], d["table_powerlevels"])
    if d["dev_type"] == 0xFF: l += "\n  NOTE: no vtx device registered on fc"
    elif not d["ready"]: l += "\n  NOTE: vtx not answering (ready=0), settings only stored on fc"
    return l

def wait_applied(s, want, timeout=3.0):
    # poll until fc reports what we asked for (pit readback comes from the real vtx over smartaudio)
    t0 = time.time(); d = vtx_config(s)
    while time.time() - t0 < timeout:
        if all(d.get(k) == v for k, v in want.items()): return d, True
        time.sleep(0.2); d = vtx_config(s)
    return d, False

if __name__ == "__main__":
    a = sys.argv[1:] or ["status"]
    s = open_fc()
    if a[0] == "status":
        print(fmt_status(vtx_config(s)))
    elif a[0] == "table":
        d = vtx_config(s)
        for b in range(1, d.get("table_bands", 0) + 1):
            t = vtxtable_band(s, b)
            print("band", b, t["letter"], t["name"], "FACTORY" if t["factory"] else "CUSTOM", t["freqs"])
        for lv in range(1, d.get("table_powerlevels", 0) + 1):
            p = vtxtable_powerlevel(s, lv)
            print("power %d: value=%d label=%s" % (lv, p["value"], p["label"]))
    else:
        cur = vtx_config(s)
        print("before:", fmt_status(cur))
        if a[0] == "band":
            b, c = int(a[1]), int(a[2]); pw = int(a[3]) if len(a) > 3 else None
            set_vtx(s, band=b, channel=c, power=pw, cur=cur)
            want = {"band": b, "channel": c}
            if pw is not None: want["power"] = pw
        elif a[0] == "freq":
            f = int(a[1]); pw = int(a[2]) if len(a) > 2 else None
            set_vtx(s, freq=f, power=pw, cur=cur)
            want = {"freq": f, "band": 0}
            if pw is not None: want["power"] = pw
        elif a[0] == "power":
            set_vtx(s, power=int(a[1]), cur=cur); want = {"power": int(a[1])}
        elif a[0] == "pit":
            on = a[1] == "on"
            set_vtx(s, pit=on, cur=cur)
            want = {"pitmode": int(on)} if cur["ready"] else {}  # cant confirm pit if vtx isnt answering
        elif a[0] == "restore":
            set_vtx(s, band=5, channel=1, power=1, pit=False, cur=cur)
            want = {"band": 5, "channel": 1, "freq": 5658, "power": 1}
        else:
            sys.exit("unknown cmd " + a[0])
        d, ok = wait_applied(s, want)
        print("after: ", fmt_status(d))
        print("confirmed" if ok else "NOT confirmed (wanted %s)" % want)
    s.close()
