# mac-side viewer/decoder for the camcap wire hack (see DESIGN.md).
# the fc digitizes the camera's composite video on PA9/ADC5 and hands us a raw
# block of 8-bit samples over usb (msp2). here we find the h-sync pulses in that
# block and rebuild a grayscale image. no osd text (we tap before the max7456).
#
# usage:
#   python3 camcap/viewer.py test                 # synthetic round-trip, no hardware
#   python3 camcap/viewer.py once [out.png]       # grab one field off the fc, save
#   python3 camcap/viewer.py live                 # keep grabbing + save frame.png
#
# the msp ids below must match the firmware. nothing here is destructive; it only
# sends camcap read/start/stop, never arm/flash/erase.

import sys, os, time, struct
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "msp"))  # so it runs from any cwd
from msp import open_fc, send_v2, recv            # reuse the read-only msp client

# --- capture geometry -------------------------------------------------------
SRATE = 1_300_000            # adc sample rate [Hz], M1 = ~1.3 MSPS 8-bit
LINE_HZ = 15_734             # ntsc line rate
SPL = SRATE / LINE_HZ        # samples per line, ~82.6
ACTIVE_US, BACKPORCH_US = 52.6, 9.2     # ntsc active video + (sync+back porch)
ACT = int(ACTIVE_US * SRATE / 1e6)      # active samples per line, ~68
SKIP = int(BACKPORCH_US * SRATE / 1e6)  # samples from sync edge to active, ~12
FIELD_SAMPLES = 22000        # one 16.7 ms field a bit over, matches DESIGN M1

WIDTH, HEIGHT = 128, 96      # output image. M1 doc shows 64x48, 128x96 is fine too

# --- msp2 ids (MUST match firmware camcap module) ---------------------------
CAMCAP_STATUS = 0x3100       # -> {u16 buf_sz, u32 srate, u8 bits, u8 busy}
CAMCAP_START  = 0x3101       # start a one-shot field capture
CAMCAP_STOP   = 0x3102
CAMCAP_READ   = 0x3103       # {u32 offset, u16 len} -> raw bytes
READ_CHUNK = 4096            # DATAFLASH_READ already proves 4 KB payloads


def find_sync(sig):
    # h-sync is the lowest level (sync tip below black). threshold sits between
    # the sync tip and the blanking level. return the sample index of each
    # falling edge into sync.
    tip = np.percentile(sig, 2)
    blank = np.percentile(sig, 35)          # most of a line is near black/blanking
    thr = tip + 0.5 * (blank - tip)
    below = sig < thr
    edges = np.flatnonzero((~below[:-1]) & below[1:]) + 1
    # drop edges closer than ~0.7 line (noise / double triggers)
    keep, last = [], -SPL
    for e in edges:
        if e - last >= 0.7 * SPL:
            keep.append(e); last = e
    return np.array(keep)


def decode_field(sig):
    sig = sig.astype(np.float32)
    edges = find_sync(sig)
    rows = []
    for e in edges:
        a = e + SKIP
        b = a + ACT
        if b <= len(sig):
            line = sig[a:b]
            # resample the active window to WIDTH columns
            rows.append(np.interp(np.linspace(0, ACT - 1, WIDTH),
                                  np.arange(ACT), line))
    if len(rows) < 4:
        return None                         # no lock
    img = np.array(rows)
    # vertical resample however many lines we locked onto -> HEIGHT
    yi = np.linspace(0, img.shape[0] - 1, HEIGHT)
    img = np.array([img[int(round(y))] for y in yi])
    # stretch contrast per frame
    lo, hi = np.percentile(img, 2), np.percentile(img, 98)
    img = np.clip((img - lo) / max(hi - lo, 1e-3) * 255, 0, 255)
    return img.astype(np.uint8)


def synth_field(src_img, noise=4.0):
    # build a fake sample block from a source image, to test decode with no hw.
    # mimics composite: [sync tip][back porch][active=image row][front porch].
    src = np.asarray(Image.fromarray(src_img).resize((ACT, 240)), dtype=np.float32)
    tip, blank, white = 20.0, 70.0, 235.0
    out = []
    for row in src:
        line = np.full(int(round(SPL)), blank, np.float32)
        line[2:8] = tip                                  # ~4.5us sync tip
        active = blank + (row / 255.0) * (white - blank)  # map pixel -> video level
        line[SKIP:SKIP + ACT] = active
        out.append(line)
    sig = np.concatenate(out)[:FIELD_SAMPLES]
    sig = sig + np.random.randn(len(sig)) * noise         # sensor noise
    sig += 6.0 * np.sin(np.arange(len(sig)) * 2 * np.pi / 90000)  # slow dc drift
    return np.clip(sig, 0, 255).astype(np.uint8)


def capture_once(s):
    send_v2(s, CAMCAP_START); recv(s, 1.0)
    time.sleep(0.03)                         # one field is 16.7 ms
    buf = bytearray()
    while len(buf) < FIELD_SAMPLES:
        send_v2(s, CAMCAP_READ, struct.pack("<IH", len(buf), READ_CHUNK))
        v, cmd, ok, pl = recv(s, 1.0)
        if not ok or not pl:
            break
        buf += pl
    send_v2(s, CAMCAP_STOP); recv(s, 1.0)
    return np.frombuffer(bytes(buf), np.uint8)


def save(img, path):
    Image.fromarray(img).resize((WIDTH * 4, HEIGHT * 4), Image.NEAREST).save(path)
    print("wrote", path)


def test():
    # make a recognizable scene, round-trip it through synth+decode
    y, x = np.mgrid[0:240, 0:ACT]
    scene = (x / ACT * 180).astype(np.float32)            # left->right gradient
    cy, cx, r = 120, ACT // 2, 60
    scene[(y - cy) ** 2 + ((x - cx) * 240 / ACT) ** 2 < r * r] = 255   # bright disc
    scene[20:40, :] = 30                                   # dark bar near top
    scene = scene.astype(np.uint8)

    sig = synth_field(scene)
    print("synth field: %d samples, %d sync edges found" %
          (len(sig), len(find_sync(sig.astype(np.float32)))))
    img = decode_field(sig)
    if img is None:
        print("FAIL: no sync lock"); return
    save(np.asarray(Image.fromarray(scene).resize((WIDTH, HEIGHT))), os.path.join(HERE, "test_source.png"))
    save(img, os.path.join(HERE, "test_decoded.png"))
    # how close is the recovery (both normalized, resized)
    ref = np.asarray(Image.fromarray(scene).resize((WIDTH, HEIGHT)), np.float32)
    rec = img.astype(np.float32)
    cc = np.corrcoef(ref.ravel(), rec.ravel())[0, 1]
    print("recovered image correlation with source: %.3f" % cc)
    print("PASS" if cc > 0.8 else "WEAK (check decode)")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "test"
    if mode == "test":
        test(); return
    s = open_fc()
    if mode == "once":
        out = sys.argv[2] if len(sys.argv) > 2 else "frame.png"
        img = decode_field(capture_once(s))
        if img is None: print("no sync lock - check the wire / levels"); return
        save(img, out)
    elif mode == "live":
        print("ctrl-c to stop")
        while True:
            img = decode_field(capture_once(s))
            if img is not None: save(img, "frame.png")
            time.sleep(0.1)
    s.close()


if __name__ == "__main__":
    main()
