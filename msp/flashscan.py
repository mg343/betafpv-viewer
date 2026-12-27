# read the whole used part of the 16MB flash and look for anything image-like
# (spoiler: its just blackbox logs). writes flash_used.bin (14MB, gitignored) + flashscan_out.txt
import struct, time, collections, math
from msp import *

USED = 14282752  # bytes used, from DATAFLASH_SUMMARY
CH = 4096        # bytes per DATAFLASH_READ
K = 8            # requests in flight

s = open_fc()
buf = bytearray(); addr = 0; t0 = time.time()
while addr < USED:
    n = 0
    for k in range(K):
        a = addr + k * CH
        if a >= USED: break
        send_v2(s, 71, struct.pack("<IHB", a, min(CH, USED - a), 0)); n += 1
    for k in range(n):
        v, c, ok, d = recv(s, 3)
        ra = struct.unpack_from("<I", d)[0]; ln = struct.unpack_from("<H", d, 4)[0]
        assert ra == addr + k * CH, (ra, addr + k * CH)  # replies come back in order
        buf += d[7:7 + ln]
    addr += n * CH
dt = time.time() - t0
s.close()
open("flash_used.bin", "wb").write(buf)

heads = []; i = 0
while True:
    i = buf.find(b"H Product:Blackbox", i)
    if i < 0: break
    heads.append(i); i += 1
cnt = collections.Counter(buf)
H = -sum(c / len(buf) * math.log2(c / len(buf)) for c in cnt.values())
sigs = {"JPEG": b"\xff\xd8\xff", "PNG": b"\x89PNG", "H264 NAL": b"\x00\x00\x00\x01\x67", "AVI/RIFF": b"RIFF", "GIF": b"GIF8"}
magic = {k: buf.count(v) for k, v in sigs.items()}
lines = ["read %d bytes in %.1fs = %.0f B/s" % (len(buf), dt, len(buf) / dt),
         "blackbox log headers: %d at offsets %s" % (len(heads), heads[:20]),
         "byte entropy %.2f bits/byte; 0xFF fraction %.3f" % (H, cnt[255] / len(buf)),
         "image/video magic counts (random chance expected small): %s" % magic]
for h in heads[:3]:
    seg = buf[h:h + 6000].decode("latin1")
    for ln in seg.split("\n"):
        if ln.startswith("H ") and any(x in ln for x in ("Firmware revision", "Log start", "Board", "Craft", "looptime", "Field I name")):
            lines.append("   " + ln[:140])
print("\n".join(lines)); open("flashscan_out.txt", "w").write("\n".join(lines) + "\n")
