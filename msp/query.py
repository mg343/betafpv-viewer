# poke a bunch of msp commands (read only) and see what the fc supports + what it reports
# also times RAW_IMU to get the req/resp rate. writes query_out.txt
import struct, time, statistics as st
from msp import *

N_IMU = 200  # RAW_IMU samples for the rate test

s = open_fc()
out = []
def log(*a):
    l = " ".join(str(x) for x in a); print(l); out.append(l)

def q(name, cmd, payload=b"", v2=None):
    try:
        ok, d = req(s, cmd, payload, v2=v2)
        log("[%5d] %-22s ok=%s len=%d hex=%s%s" % (cmd, name, ok, len(d), d[:64].hex(), "..." if len(d) > 64 else ""))
        return ok, d
    except Exception as e:
        log("[%5d] %-22s EXC %s" % (cmd, name, e)); s.reset_input_buffer(); return None, b""

ok, d = q("API_VERSION", 1); log("   proto", d[0], "api %d.%d" % (d[1], d[2]))
ok, d = q("FC_VARIANT", 2); log("  ", d)
ok, d = q("FC_VERSION", 3); log("   %d.%d.%d" % tuple(d[:3]), d[3:])
ok, d = q("BOARD_INFO", 4); log("  ", d[:4], d)
ok, d = q("BUILD_INFO", 5); log("  ", d)
ok, d = q("NAME", 10); log("  ", d)
# skipping UID (160), its just the mcu serial number
ok, d = q("STATUS", 101)
ok, d = q("STATUS_EX", 150)
if d:
    ct, i2c, sens, mode = struct.unpack_from("<HHHI", d)
    log("   cycletime=%dus i2cerr=%d sensors=0x%x pid_profile=%d cpuload=%d" % (ct, i2c, sens, d[10], struct.unpack_from("<H", d, 11)[0]))
ok, d = q("ANALOG", 110)
if d: log("   vbat=%sV mah=%d rssi=%d amps=%s" % (d[0] / 10, struct.unpack_from("<H", d, 1)[0], struct.unpack_from("<H", d, 3)[0], struct.unpack_from("<h", d, 5)[0] / 100))
ok, d = q("BATTERY_STATE", 130)
ok, d = q("ATTITUDE", 108)
if d: r, p, y = struct.unpack("<hhh", d[:6]); log("   roll=%s pitch=%s yaw=%d" % (r / 10, p / 10, y))
ok, d = q("FEATURE_CONFIG", 36)
if d: log("   mask=0x%08x" % struct.unpack("<I", d[:4]))
ok, d = q("SENSOR_CONFIG", 96)
ok, d = q("OSD_CONFIG", 84)
if d: log("   flags=0x%02x video_system=%d units=%d ..." % (d[0], d[1], d[2]))
ok, d = q("VTX_CONFIG", 88)
if d: log("   devtype=%d band=%d ch=%d power=%d pit=%d freq=%d ready=%d lowpwrdisarm=%d" % (d[0], d[1], d[2], d[3], d[4], struct.unpack_from("<H", d, 5)[0], d[7], d[8]))
for b in range(1, 7): q("VTXTABLE_BAND %d" % b, 137, bytes([b]))
for p in range(1, 6): q("VTXTABLE_POWER %d" % p, 138, bytes([p]))
ok, d = q("DATAFLASH_SUMMARY", 70)
if d:
    fl, sec, tot, used = struct.unpack("<BIII", d[:13]); log("   flags=0x%x sectors=%d total=%d used=%d" % (fl, sec, tot, used))
ok, d = q("BLACKBOX_CONFIG", 80)
# the interesting ones: can we read anything back from the osd chip / camera?
ok, d = q("OSD_CHAR_READ 'A'(65) u8", 86, bytes([65]))
ok, d = q("OSD_CHAR_READ 65 u16", 86, struct.pack("<H", 65))
ok, d = q("OSD_CANVAS (189)", 189)
ok, d = q("DISPLAYPORT (182)", 182)
ok, d = q("CAMERA_CONTROL (98) none", 98)
ok, d = q("RC (105)", 105)
ok, d = q("RX_CONFIG (44)", 44)
ok, d = q("CF_SERIAL_CONFIG(54)", 54)
ok, d = q("MSP2 SERIAL_CONFIG", 0x1009)
ok, d = q("MSP2 GET_TEXT pilot", 0x3006, bytes([1]))
ok, d = q("MSP2 GET_TEXT craft", 0x3006, bytes([3]))
ok, d = q("MSP2 GET_OSD_WARNINGS", 0x3007)
ok, d = q("MSP2 SENSOR_CONFIG_ACTIVE", 0x3005)
ok, d = q("VOLTAGE_METER_CONFIG", 56)
ok, d = q("VOLTAGE_METERS", 128)
ok, d = q("ADVANCED_CONFIG", 90)
ok, d = q("MOTOR (104)", 104)
ok, d = q("DEBUG (254)", 254)
ok, d = q("RCDEVICE? (unknown 99)", 99)

# RAW_IMU rate, one req at a time
ts, acc, gyr = [], [], []
t0 = time.time()
for i in range(N_IMU):
    ok, d = req(s, 102); ts.append(time.time())
    v = struct.unpack("<9h", d[:18]); acc.append(v[0:3]); gyr.append(v[3:6])
dt = ts[-1] - t0
log("RAW_IMU %d samples in %.3fs => %.1f Hz req/resp rate" % (N_IMU, dt, N_IMU / dt))
for nm, arr in (("acc", acc), ("gyro", gyr)):
    for ax in range(3):
        col = [a[ax] for a in arr]
        log("   %s[%d] mean=%.2f std=%.3f uniq=%d" % (nm, ax, st.mean(col), st.pstdev(col), len(set(col))))
s.close()
open("query_out.txt", "w").write("\n".join(out) + "\n")
