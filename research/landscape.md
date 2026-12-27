# Wi-Fi-chip-as-SDR landscape for analog FPV, and form factor for Air65 II to MacBook

_web/repo research from 12/26, nothing bought or tested yet. short version in the README section "receiving the vtx with commodity radios"._

Researched 2026-12-26 (web only). Target: NTSC FM analog VTX, 5658 MHz (R1), 25 mW, retunable 5362–5945 MHz. Receiver: MacBook (Apple Silicon, macOS 26).

## TL;DR
- **No phone (iPhone or Android) and no Mac can do this with only its built-in Wi-Fi today.** Every working phone or Mac path uses a USB **RTL8812BU** (RTL8822B) dongle. The only built-in-Wi-Fi path is **Linux PCs with a MediaTek MT7921/MT7922 card** (corki1337/wifi-fpv). Those cards are common in AMD laptops (AMD RZ608/RZ616).
- **Most mature path, best for the Mac:** a TP-Link Archer T3U / T3U Plus / T4U v3 (RTL8812BU, USB 3) plugged into the Mac, running **fpvDROID desktop (.dmg)**, **FPV_Snowcatcher** or **fpv-display**. All three show colour NTSC, record MP4, and have ~30 ms glass-to-glass latency measured on an M4 Pro (Snowcatcher). Cost is about $15–30, or $0 if one of these dongles is already in the house.
- **Zero-purchase path, only if the house has one of these:** (1) an AMD laptop with an MT7921/MT7922 card, running Linux (live USB) and wifi-fpv, then streaming to the Mac over LAN with its built-in QR "watch on phone" web view; (2) any RTL8812BU USB 3 dongle; (3) an MT7921AU USB dongle (BirriaSDR runs on macOS; SkyTune decodes analog on Windows). Otherwise zero purchase is not realistic. On-drone ADC digitization (option d) is not viable as a full video replacement (see note in (d) below).

## 1. Chip / device table (raw-IQ or analog-FPV-decode path known)

| Chip | Ships in (household relevance) | Interface | Rate (continuous) | Covers 5658 MHz? | OS | Analog FPV decode? | Maturity |
|---|---|---|---|---|---|---|---|
| **RTL8812BU / RTL8822B** (0bda:b812; TP-Link 2357:0138/012d/0115/0116) | **USB AC1200/AC1300 dongles: TP-Link Archer T3U, T3U Plus, T4U v3, T5U Plus, BUFFALO WI-U3-866DHP, ASUS USB-AC54 B1.** Very common "add Wi-Fi to a desktop" stick | USB 3 (USB 2 drops to 5 MS/s, black-and-white only) | 2.5–40 MS/s continuous on USB 3; gapped to 80 | Yes (5 GHz ch 16–233; ASUS AC54 measured 5160–5885) | Android, **macOS**, Windows, Linux, Chrome WebUSB, Quest | **Yes, colour NTSC/PAL, also HDZero.** kepyur, fpvDROID, Snowcatcher, fpv-display, wifi-vrx, b2fpv-fpvdesk, aerorush-demod | **Most mature.** Many apps, measured latency, MP4 recording |
| RTL8812CU / RTL8822C (0bda:c812) | USB AC dongles | USB 2 only on tested boards | 2.5/5 continuous; 40 gapped | Yes | Linux (wifi-sdr), fpv-display "experimental" | Marginal, 5 MS/s is too narrow for good video | Experimental |
| **RTL8822CE** (PCIe 8822C) | **Steam Deck (LCD)** and many budget laptops | PCIe | 20 MS/s shown in a separate bring-up | Yes | Linux (out-of-tree bring-up, not public) | Line lock on weak analog video shown in a test (wifi-sdr PR #94) | Research-only, not released |
| RTL8812EU / RTL8822E (0bda:a81a) | USB dongles (5 GHz-only front end) | USB 2 | 2.5/5 continuous; 40 gapped | Yes | Linux | Marginal | Experimental |
| RTL8922AE | Wi-Fi 7 PCIe cards and laptops | PCIe | 160 (diagnostic, 8-bit, post-DSP) | Yes (4900–7115) | Linux | No | Research |
| RTL8812AU/8821AU/8814AU, RTL8811CU | Older or cheap dongles | USB | none (no LA block) | — | — | **Does not work** | — |
| **MT7921 / MT7922 (PCIe, AMD RZ608 / RZ616)**; MT7925 (RZ717) experimental | **Many AMD laptops and mini-PCs (Lenovo, ASUS, HP, Framework AMD, and others)** | PCIe M.2 | 2.5–40 continuous both chains, 80 on one chain (MT7922); gapped 160 | Yes (MT7921 up to 5945) | **Linux only** (modified mt76 + firmware) | **Yes: corki1337/wifi-fpv decodes colour NTSC with the laptop's own card**, ~22 ms latency, records H.264, QR web viewer for phones on the LAN | Early (18 commits; 2 user reports of success) |
| MT7921AU / MT7961 USB (0e8d:7961, COMFAST 3574:6211) | USB AX1800 dongles (COMFAST, etc.), **Flipper One** | USB 3 | 10/20/40/80 MS/s | Yes (BirriaSDR 4500–6615; checked 5250–5815) | **macOS + Linux** (BirriaSDR), Linux (Mtk79ICAP), Windows (SkyTune-FPV) | Yes: SkyTune-FPV (kepyur decoder, PAL colour live on Windows and RK3576), and the Flipper One demo | Experimental |
| MT7986A + MT7976 | **AX6000 routers (JIDU6x01 units), GL.iNet GL-MT6000, BPI-R3, OpenWrt One (MT7981B)** | Ethernet | **205 µs ICAP snapshots only** (MT7976-SDR); OpenWrt One 40 MS/s but only 5170–5260 | OpenWrt One: **no**; AX6000: 5 GHz phy, ~40 MHz | OpenWrt (reflash) | **No.** Spectrum and waterfall only | Early, brick risk |
| MT7996 + MT7976/MT7977 (Gemtek W1700K) | Rare, expensive Wi-Fi 7 router | 10 GbE | up to 320 MS/s | Yes (4647–7576) | OpenWrt | Not shown | Research |
| MT6769 (Helio G70/G80/G85 phone combo chip) | **Budget Android phones (Realme 6i tested)** | on-SoC | ICAP spectrum via MtkICAPtool (rate not stated); needs **root (Magisk)** + testmode | Unknown | Android (rooted) | **No.** Spectrum only | PoC (14 commits) |
| ESP32-C5 | XIAO ESP32-C5 boards | GPIO DAC | diag IQ, about 40–80 internal | Yes (5150–5895) | Bare firmware | **Yes: C5VRX outputs composite CVBS** to goggles or a monitor. Not a network stream | 673★, experimental |
| Other ESP32 (S2/S3/S31/C2/C3/C6) | Many gadgets | SPI / USB / GbE | ≤40 | No (2.4 GHz only) | — | No | — |
| Broadcom/Cypress (nexmon); BCM43455 (pi5-wifi-sdr) | Raspberry Pi 3/4/5, old Nexus phones | SDIO | fixed-frequency, experimental | Not shown at 5.8 for video | Linux | No | Research |
| Apple Wi-Fi (Mac, iPhone) | MacBook, iPhone | — | **No known raw-IQ path** | — | — | No | — |
| Qualcomm, Intel | Most phones and Intel laptops | — | **No known path** (wifi-fpv lists them as not working) | — | — | No | — |

## 2. Specific checks
- **iPhone built-in Wi-Fi:** no project. An iPhone with a dongle also isn't possible: iOS has no libusb, and DriverKit is iPad M-series only. No RTL8812BU DriverKit port exists (one RTL-SDR iPad port exists, which shows the route is possible on iPad only).
- **Android built-in Wi-Fi:** no video project. The only on-phone raw path is **MediaTek MT6769 ICAP (rooted Realme 6i, spectrum plot over ADB/TCP)** from the Nullcon 2026 talk / MtkICAPtool. No continuous stream and no video. Dimensity phones aren't shown. Qualcomm phones: nothing.
- **Mac's own Wi-Fi:** no project, and no evidence of a raw path on Apple or Broadcom Mac chips.
- **Laptop built-in Wi-Fi:** yes, but only **MediaTek MT7921/MT7922 under Linux** (wifi-fpv). Steam Deck LCD RTL8822CE shows video line lock in a non-public bring-up.
- **Routers:** raw IQ exists on MediaTek Filogic routers, but only as snapshots, or with no 5.8 GHz coverage (OpenWrt One). None decodes video. Not viable now.
- **TVs / chargers:** nothing found. Android TV boxes often carry RTL8822CS (SDIO 8822C), and the 8822C has the LA tap, but nobody has published an SDIO bring-up. That's a speculative lead only.

## 3. Form-factor comparison

| | (a) Dongle on Mac + fpvDROID/Snowcatcher/fpv-display | (b) Android phone + dongle (kepyur/fpvDROID) → Mac | (c) Laptop/router as receiver → Mac over LAN | (d) On-drone ADC tap + Wi-Fi/ELRS downlink |
|---|---|---|---|---|
| Hardware | RTL8812BU USB 3 dongle (+ USB-C→A adapter or a dongle with a cable) | Same dongle + USB 3 OTG adapter + USB 3 phone | **MT7921/7922 AMD laptop (Linux)** or MT7921AU dongle on any PC; routers can't | Bodge wire on camera CVBS → STM32G473 ADC; downlink via ESP8285 (ELRS) or added Wi-Fi |
| Latency | **~27–30 ms measured (M4 Pro, Snowcatcher)**; fpvDROID PR: 5–8 ms line-to-screen in full screen on M1 Pro | 12 ms avg on the phone; adds 50–300 ms when re-streamed to the Mac (screen mirror / RTSP) | ~22 ms on the laptop; the LAN web view ("Spectate") adds ~21–30 ms → ~45–60 ms on the Mac | Hundreds of ms at best |
| Colour | Yes NTSC (needs USB 3) | Yes if the phone has USB 3, B/W on USB 2 | Yes NTSC | No realistically. The G4 ADC is ~4 MS/s per unit (~8 interleaved); colour needs ≥14.3 MS/s |
| Resolution | Full 60 fields/s | Full | Full | Tiny (e.g. 80×60 grey) because the downlink is ≤ a few Mbit/s |
| Range | Dongle sensitivity; two-antenna diversity; T3U Plus/T4U have upgradable antennas. A backyard with 25 mW should work (no published range figures) | Same | wifi-fpv: "clean colour from next room", max untested. Laptop internal antennas are weaker | ELRS link ~km, but bandwidth is the limit |
| Recording | MP4 built in (fpvDROID, Snowcatcher, fpv-display) | MP4 on the phone | H.264 on the laptop | Custom |
| Setup effort | **Lowest:** install the .dmg, approve the unsigned app, plug into a USB 3 port (no hub) | Medium; phone USB freezes on some models | High: Linux install, kernel module, Secure Boot MOK; Linux-only | Very high: soldering on a 1S whoop, custom Betaflight/ELRS firmware, breaks the control link if the ESP8285 does Wi-Fi |
| Risk | Unsigned app, USB 3 port quirks | Phone-dependent | Card hangs occasionally (fix: power off 30 s) | Crash/brick drone, flight-safety |

Verdict: **(a) dominates.** (c) is the only credible zero-purchase route, and only with the right laptop. (b) works but adds a re-streaming hop. (d) should be dropped: its bandwidth falls short by orders of magnitude (full video needs ~64–115 Mbit/s raw; ELRS telemetry gives kbit/s). _(repo note: the on-drone plan in `camcap/DESIGN.md` was never meant as full video. its grayscale low-res thumbnails (128x96, 8-60 fps over usb) by design, so it still stands as its own thing.)_

## 4. Recommendations
**Minimal purchase (confidence: high, ~85%):** buy a **TP-Link Archer T3U Plus or T4U v3** (RTL8812BU, ~$15–30; check the box says RTL8812BU / "AC1300", not AU/CU/EU/8811CU) and a USB-C→USB-A adapter if needed. On the Mac run **fpvDROID desktop .dmg** (merged 2026-12-26) or **FPV_Snowcatcher** (Apple Silicon tested, NTSC colour, MP4 + 30 s pre-record buffer, ~30 ms). Tune to R1 5658 MHz or use the scan. Plug directly into a MacBook port with both antennas fitted. Fallback in Chrome: kepyur's WebUSB build.

**Zero purchase (confidence: medium if the hardware exists, otherwise none):**
1. Inventory every USB Wi-Fi stick in the house: on the Mac, `ioreg -p IOUSB -l | grep -i -E "idVendor|idProduct|USB Product"`; look for 0bda:b812, 2357:0138/012d/0115/0116 (→ path a), or 0e8d:7961 / 3574:6211 (→ BirriaSDR on macOS; decode via SkyTune/kepyur decoder, more dev work).
2. Check any Windows/AMD laptop or mini-PC for a MediaTek MT7921/MT7922 (Device Manager → "MediaTek Wi-Fi 6 MT7921/MT7922", or `lspci` showing 14c3:0616/7961). If present: boot Ubuntu 24.04 from USB, install corki1337/wifi-fpv, and watch on the Mac via its LAN web view (laptop needs Ethernet) or record on the laptop.
3. A Steam Deck LCD (RTL8822CE) is a research lead only.
4. If none of these exist, there is no zero-purchase path. Phones, the Mac, routers and TVs have no usable raw path today.

## Sources
- https://github.com/djObsidian/wifi-sdr (chip list)
- https://github.com/snokvist/wifi-sdr (rates, VID/PIDs, MT7921/7922, dated 2026-12-14/20/24), PR #94 (Steam Deck 8822CE)
- https://github.com/gilankpam/kepyur
- https://github.com/Auburn/fpvDROID and PR #202 (macOS/Windows/Linux desktop, merged 2026-12-26)
- https://github.com/Astro-Pete/fpv-snowcatcher
- https://github.com/nkozawa/fpv-display, https://github.com/zerowidth/wifi-vrx, https://github.com/beginnertofpv/b2fpv-fpvdesk, https://github.com/devilcg/aerorush-demod
- https://github.com/corki1337/wifi-fpv (built-in MT7921/7922 laptop card, Linux)
- https://github.com/luigifcruz/BirriaSDR, https://github.com/m8n6/SkyTune-FPV, https://www.rtl-sdr.com/category/wifi-sdr/ (Flipper One, Mtk79ICAP, W1700K)
- https://github.com/AKoo7/MT7976-SDR (router snapshots)
- https://github.com/MtkWifiRev/MtkICAPtool, https://nullcon.net/talk/unlock-hidden-superpowers-in-mediatek-wi-fi-chips/ (MT6769 phone ICAP)
- https://github.com/Twotoz/C5VRX
- https://www.rtl-sdr.com/rtl-sdr-now-runs-on-ipad-m-series-devices-directly-via-usb-without-jailbreak/ (iPad DriverKit precedent)
- Air65 II FC (STM32G473, ESP8285 ELRS): https://blog.unmanned.tech/betafpv-air65-ii-99-elrs-whoop/
