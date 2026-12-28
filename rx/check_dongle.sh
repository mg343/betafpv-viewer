#!/bin/zsh
# check_dongle.sh: is the usb wifi stick plugged in, is it an RTL8812BU, and is it on usb 3?
# read only. only asks macos (ioreg / system_profiler), never opens the device.
#
#   rx/check_dongle.sh            look at the real usb tree
#   IOREG_XML=file rx/check_dongle.sh   parse a saved `ioreg -p IOUSB -l -a` dump instead (for testing)
#
# exit codes: 0 = right chip on usb 3, 1 = no dongle, 2 = right chip but usb 2 (or unknown speed), 3 = wrong chip

if [[ -n "$IOREG_XML" ]]; then
  xml=$(cat "$IOREG_XML")
else
  xml=$(ioreg -p IOUSB -l -a 2>/dev/null)
fi

printf '%s\n' "$xml" | /usr/bin/python3 -I -c '
import sys, plistlib

# RTL8812BU / RTL8822B: the iq tap works. first five are in the snowcatcher/fpvdroid/kepyur id lists
GOOD = {
    "2357:0115": "TP-Link Archer T4U v3",
    "2357:012d": "TP-Link Archer T3U",
    "2357:0138": "TP-Link Archer T3U Plus",
    "2357:0116": "TP-Link Archer T5U Plus",
    "0bda:b812": "generic RTL8812BU (Realtek id)",
}
# also 8812BU/8822BU by the linux rtw88 id table, but not in every app list
GOOD_UNLISTED = {
    "0411:03d0": "Buffalo WI-U3-866DHP (kepyur lists it, fpvDROID/snowcatcher dont)",
    "0bda:b82c": "RTL8822BU (Realtek id)",
    "0b05:184c": "ASUS USB-AC53 Nano B1",
    "0b05:1841": "ASUS USB-AC55 B1",
    "0b05:1812": "ASUS USB-AC54 B1",
    "7392:b822": "Edimax EW-7822ULC",
    "2001:331c": "D-Link DWA-182 D1",
    "13b1:0043": "Linksys WUSB6400M",
}
# realtek wifi chips with no LA/iq tap (or too slow): wont work
BAD = {
    "0bda:8812": "RTL8812AU (no iq tap)", "0bda:881a": "RTL8812AU (no iq tap)",
    "0bda:881b": "RTL8812AU (no iq tap)", "0bda:881c": "RTL8812AU (no iq tap)",
    "2357:0101": "TP-Link Archer T4U v1/v2, RTL8812AU (no iq tap)",
    "2357:0103": "TP-Link Archer T4UH, RTL8812AU (no iq tap)",
    "2357:010d": "TP-Link Archer T4U v2, RTL8812AU (no iq tap)",
    "2357:010e": "TP-Link Archer T4UH v2, RTL8812AU (no iq tap)",
    "2357:010f": "TP-Link Archer T4UHP, RTL8812AU (no iq tap)",
    "2357:0122": "TP-Link Archer T4UHP v2, RTL8812AU (no iq tap)",
    "2357:0120": "TP-Link Archer T2U Plus, RTL8821AU (no iq tap)",
    "2357:011e": "TP-Link Archer T2U Nano, RTL8821AU (no iq tap)",
    "0bda:0811": "RTL8811AU (no iq tap)", "0bda:0821": "RTL8821AU (no iq tap)",
    "0bda:a811": "RTL8811AU (no iq tap)", "0bda:8822": "RTL8821AU (no iq tap)",
    "0bda:c811": "RTL8811CU (no iq tap)", "0bda:c820": "RTL8821CU (no iq tap)",
    "0bda:c812": "RTL8812CU (iq tap but usb 2 only: 5 MS/s, not enough for video)",
    "0bda:a81a": "RTL8812EU (iq tap but usb 2 only: 5 MS/s, not enough for video)",
    "0bda:8813": "RTL8814AU (no iq tap)",
}
SPEED = {0: "USB 1 low speed 1.5 Mb/s", 1: "USB 1 full speed 12 Mb/s", 2: "USB 2 high speed 480 Mb/s",
         3: "USB 3 SuperSpeed 5 Gb/s", 4: "USB 3 SuperSpeed+ 10 Gb/s"}

raw = sys.stdin.buffer.read().strip()
devs = []
def walk(n):
    if isinstance(n, dict):
        if "idVendor" in n and "idProduct" in n:
            devs.append(n)
        for c in n.get("IORegistryEntryChildren", []):
            walk(c)
    elif isinstance(n, list):
        for c in n: walk(c)
try:
    walk(plistlib.loads(raw) if raw else [])
except Exception as e:
    print("could not parse ioreg output:", e); sys.exit(1)

def speed_of(d):
    # UsbLinkSpeed (bits/s) is the negotiated link on newer macos; Device Speed is the enum
    bps = d.get("UsbLinkSpeed")
    if isinstance(bps, int) and bps > 0:
        if bps >= 10_000_000_000: return 4, "USB 3 SuperSpeed+ 10 Gb/s"
        if bps >= 5_000_000_000: return 3, "USB 3 SuperSpeed 5 Gb/s"
        if bps >= 480_000_000: return 2, "USB 2 high speed 480 Mb/s"
        return 1, "USB 1 (%d b/s)" % bps
    s = d.get("Device Speed")
    if isinstance(s, int): return s, SPEED.get(s, "speed code %d" % s)
    return None, "unknown"

hits, others = [], []
for d in devs:
    vp = "%04x:%04x" % (d["idVendor"] & 0xffff, d["idProduct"] & 0xffff)
    name = d.get("USB Product Name") or d.get("kUSBProductString") or "?"
    vend = d.get("USB Vendor Name") or d.get("kUSBVendorString") or "?"
    loc = d.get("locationID")
    row = (vp, name, vend, loc, *speed_of(d))
    wifiish = any(k in name.lower() for k in ("wlan", "wifi", "wi-fi", "802.11", "wireless", "nic", "archer"))
    if vp in GOOD or vp in GOOD_UNLISTED or vp in BAD or (vp.startswith(("0bda:", "2357:")) and wifiish):
        hits.append(row)
    else:
        others.append(row)

print("usb devices seen: %d" % len(devs))
for vp, name, vend, loc, sc, sp in others:
    print("  (not wifi)  %s  %s / %s  %s" % (vp, vend, name, sp))

if not hits:
    print("\nno dongle found. no Realtek/TP-Link wifi device on the usb bus.")
    print("plug the T4U v3 straight into the mac (usb-c -> usb-a usb 3 adapter, no hub) and run again.")
    sys.exit(1)

rc = 3
for vp, name, vend, loc, sc, sp in hits:
    print("\nDONGLE  %s  \"%s\" (%s)" % (vp, name, vend))
    if loc is not None: print("  location  0x%08x" % (loc & 0xffffffff))
    print("  link      %s" % sp)
    if vp in GOOD:
        print("  chip      RIGHT: RTL8812BU, %s. supported out of the box by snowcatcher, fpvDROID, kepyur" % GOOD[vp])
        ok = True
    elif vp in GOOD_UNLISTED:
        print("  chip      RIGHT chip family (RTL8822B): %s. may need the id added to the app (see BRINGUP.md)" % GOOD_UNLISTED[vp])
        ok = True
    elif vp in BAD:
        print("  chip      WRONG: %s. this one cant receive video, swap it" % BAD[vp]); ok = False
    else:
        print("  chip      UNKNOWN Realtek/TP-Link id. check the label/box says RTL8812BU / AC1300"); ok = False
    if ok:
        if sc is not None and sc >= 3:
            print("  verdict   GOOD TO GO: right chip on USB 3 (20-40 MS/s, colour)"); rc = min(rc, 0)
        else:
            print("  verdict   right chip, on %s. normal right after plugging in: the dongle cold-plugs at usb 2" % sp)
            print("            and the app (snowcatcher / fpvDROID / kepyur) kicks it to usb 3 at start.")
            print("            run this again after the app has started it. still usb 2 then -> other port/adapter/cable, no hub.")
            rc = min(rc, 2)
sys.exit(rc)
'
