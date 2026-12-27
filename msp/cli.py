# dump betaflight cli output, eg  python3 cli.py version status "get vcd" "get vtx" serial feature diff
# NOTE sending exit at the end reboots the fc (thats how bf leaves cli mode), harmless
import serial, time, glob, sys

PORT = (glob.glob("/dev/cu.usbmodem*") or ["/dev/cu.usbmodemXXXX"])[0]  # first usb serial port, hardcode if you have more than one
BAUD = 115200

p = serial.Serial(PORT, BAUD, timeout=0.5)

def rd(t=2.0):
    # keep reading until it goes quiet for 0.8s
    end = time.time() + t; b = b""
    while time.time() < end:
        d = p.read(4096)
        if d: b += d; end = time.time() + 0.8
    return b

if __name__ == "__main__":
    p.write(b"#"); time.sleep(0.5)  # '#' drops into cli mode
    print(rd(1.5).decode(errors="replace"))
    for c in sys.argv[1:]:
        p.write((c + "\n").encode()); out = rd(6)
        print("=====", c); print(out.decode(errors="replace"))
    p.write(b"exit\n")
