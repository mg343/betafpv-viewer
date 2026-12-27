# tiny read-only msp v1/v2 client for betaflight. other scripts do `from msp import *`
import struct, time, glob, serial

PORT = (glob.glob("/dev/cu.usbmodem*") or ["/dev/cu.usbmodemXXXX"])[0]  # first usb serial port, hardcode if you have more than one
BAUD = 115200

rx_bytes = 0  # running count of bytes read, for throughput numbers

def crc8_dvb_s2(data, crc=0):
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = ((crc << 1) ^ 0xD5) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc

def open_fc(port=PORT, timeout=0.5):
    s = serial.Serial(port, BAUD, timeout=timeout)
    time.sleep(0.2); s.reset_input_buffer()
    return s

def send_v1(s, cmd, payload=b""):
    hdr = bytes([len(payload), cmd]) + payload
    ck = 0
    for b in hdr: ck ^= b
    s.write(b"$M<" + hdr + bytes([ck]))

def send_v2(s, cmd, payload=b"", flag=0):
    body = struct.pack("<BHH", flag, cmd, len(payload)) + payload
    s.write(b"$X<" + body + bytes([crc8_dvb_s2(body)]))

def _read(s, n):
    global rx_bytes
    d = s.read(n); rx_bytes += len(d)
    if len(d) != n: raise TimeoutError("short read")
    return d

def recv(s, timeout=1.0):
    # returns (version, cmd, ok, payload). ok=False means fc answered '!' (unsupported cmd)
    t0 = time.time()
    while time.time() - t0 < timeout:
        if _read(s, 1) != b"$": continue
        v = _read(s, 1); d = _read(s, 1)
        if d not in (b">", b"!"): continue
        ok = d == b">"
        if v == b"M":
            ln, cmd = _read(s, 2)
            payload = _read(s, ln); ck = _read(s, 1)[0]
            x = ln ^ cmd
            for b in payload: x ^= b
            if x != ck: raise ValueError("v1 checksum")
            return 1, cmd, ok, payload
        if v == b"X":
            hdr = _read(s, 5)
            flag, cmd, ln = struct.unpack("<BHH", hdr)
            payload = _read(s, ln); ck = _read(s, 1)[0]
            if crc8_dvb_s2(hdr + payload) != ck: raise ValueError("v2 crc")
            return 2, cmd, ok, payload
    raise TimeoutError("no frame")

def req(s, cmd, payload=b"", v2=None, timeout=1.0):
    if v2 is None: v2 = cmd > 254  # v1 only has a u8 cmd id
    (send_v2 if v2 else send_v1)(s, cmd, payload)
    while True:
        ver, rcmd, ok, data = recv(s, timeout)
        if rcmd == cmd: return ok, data  # skip stale replies
