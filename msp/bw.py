# how fast can we pull bytes over msp? (upper bound for any "video over usb" idea)
# writes bw_out.txt + flash_head.bin
import struct, time
import msp
from msp import *

s = open_fc()
out = []
def log(*a):
    l = " ".join(str(x) for x in a); print(l); out.append(l)

ok, d = req(s, 150)
log("STATUS_EX tail hex", d[15:].hex())  # arming disable flags

# 1. plain req/resp loop, small vs big reply
for name, cmd in (("ATTITUDE", 108), ("OSD_CONFIG", 84)):
    N = 100; t0 = time.time(); b0 = msp.rx_bytes
    for _ in range(N): req(s, cmd)
    dt = time.time() - t0
    log("%s: %.1f req/s, %.0f B/s" % (name, N / dt, (msp.rx_bytes - b0) / dt))

# 2. pipelined, send K requests then read K replies. doesnt help, fc caps at ~100/s
for K in (5, 20):
    N = 50; t0 = time.time(); b0 = msp.rx_bytes
    for _ in range(N):
        for _ in range(K): send_v1(s, 84)
        for _ in range(K): recv(s)
    dt = time.time() - t0
    log("OSD_CONFIG pipelined x%d: %.0f resp/s, %.0f B/s" % (K, N * K / dt, (msp.rx_bytes - b0) / dt))

# 3. DATAFLASH_READ (71) over v2 since v1 caps payload at 255
# payload: u32 addr, u16 size, u8 compression(0). reply = u32 addr, u16 len, u8 comp, data
for sz in (128, 256, 512, 1024, 2048, 4096):
    ok, d = req(s, 71, struct.pack("<IHB", 0, sz, 0), v2=True)
    log("DATAFLASH_READ req %d: ok=%s got payload %d (addr+data=%d)" % (sz, ok, len(d), len(d) - 4 if len(d) >= 4 else 0))

N = 100; t0 = time.time(); b0 = msp.rx_bytes; addr = 0
for i in range(N):
    ok, d = req(s, 71, struct.pack("<IHB", addr, 4096, 0), v2=True)
    addr += max(1, len(d) - 6)
dt = time.time() - t0
log("DATAFLASH_READ serial loop: %.1f req/s, %.0f B/s" % (N / dt, (msp.rx_bytes - b0) / dt))

K = 10; N = 20; t0 = time.time(); b0 = msp.rx_bytes; addr = 0
for _ in range(N):
    for k in range(K): send_v2(s, 71, struct.pack("<IHB", addr + k * 4096, 4096, 0))
    for k in range(K): recv(s, 2)
    addr += K * 4096
dt = time.time() - t0
log("DATAFLASH_READ pipelined x%d: %.0f B/s (%.0f kbit/s)" % (K, (msp.rx_bytes - b0) / dt, (msp.rx_bytes - b0) * 8 / dt / 1e3))

ok, d = req(s, 71, struct.pack("<IHB", 0, 512, 0), v2=True)
open("flash_head.bin", "wb").write(d)
log("flash head:", d[:300])
s.close(); open("bw_out.txt", "w").write("\n".join(out) + "\n")
