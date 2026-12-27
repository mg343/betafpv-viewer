# does the fc send anything on its own? just listen for 15s
import serial, time, glob

PORT = (glob.glob("/dev/cu.usbmodem*") or ["/dev/cu.usbmodemXXXX"])[0]  # first usb serial port, hardcode if you have more than one
T = 15  # listen time [s]

s = serial.Serial(PORT, 115200, timeout=0.1)
time.sleep(0.3); s.reset_input_buffer()
t0 = time.time(); buf = b""
while time.time() - t0 < T: buf += s.read(4096)
s.close()
print("idle bytes in %ds: %d (%.2f B/s)" % (T, len(buf), len(buf) / T)); print(buf[:200])
