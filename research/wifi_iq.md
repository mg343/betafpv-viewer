# Commodity Wi-Fi chips as raw-IQ receivers for 5.8 GHz analog FM video

_web/repo research from 12/26, nothing bought or tested yet. see the README section "receiving the vtx with commodity radios" for the short version._


Research date: 2026-12-26. Web and repo research only. Nothing was bought or run, and the drone was not touched.

## Bottom line

Getting live analog FPV video onto a Mac from a commodity Wi-Fi dongle has already been done.
Three working open-source stacks exist, and two of them run on macOS:

1. **RTL8812BU USB 3 dongle (TP-Link Archer T3U / T3U Plus / T4U v3, Buffalo WI-U3-866DHP, generic AC1200 `0bda:b812`)**
   - The stack is snokvist/waybeam-sdr (formerly wifi-sdr) with OpenIPC/devourer for raw IQ, and kepyur or fpvDROID for FM demod and NTSC/PAL decode.
   - fpvDROID ships a **macOS 13+ universal .dmg** ("A Mac needs no set-up", tried on one MacBook).
   - kepyur has a **WebUSB web app** (https://gilankpam.github.io/kepyur/, Chrome/Edge, "macOS: nothing to set up"). It runs at 20 MS/s, with 40 MS/s as an option.
   - Rates: 40 MS/s continuous on USB 3, 12-bit, 2 antennas. It decodes analog NTSC/PAL in colour at 720x484.
   - Scan range: main band 5652–5932 MHz and low band 5370–5630 MHz.
   - **This is the best candidate.**
2. **MediaTek MT7921AU USB 3 dongle (COMFAST CF-952AX `3574:6211`, EDUP AX3000M / EP-AX1672 `0e8d:7961`, other generic-ID boards)**
   - The stack is luigifcruz/BirriaSDR: libusb only, **tested on Apple Silicon macOS**.
   - Rates: 10/20/40/80 MS/s, 14-bit (the low 2 bits are effectively zero).
   - Tuning: 4500–6615 MHz.
   - SkyTune-FPV (m8n6) shows **live PAL colour analog FPV video and HDZero** decoded from this dongle. It runs on Windows (MT7921AU USB), and on Linux over MT7921 PCIe.
   - No ready macOS video app exists for this chip. To get one, feed BirriaSDR IQ into kepyur's portable C++ decoder, or into a small custom FM demod.
3. **ESP32-C5 (C5VRX)** demodulates 5.8 GHz FPV on the chip itself and outputs composite video through a resistor DAC.
   - It is impressive, but it is a purchased dev board, not a household device.
   - Its output is analog CVBS, not a stream to the Mac.
   - Rank it below the other two.

if the rule is "only stuff already in the house, no buying specialized gear":
- These are **ordinary consumer Wi-Fi dongles**, sold for $15–30 at Amazon or Best Buy.
- If a USB 3 AC1200 dongle is already in a drawer, check `lsusb` / System Information for `0bda:b812`, `2357:0115/012d/0138`, `0411:03d0`, `3574:6211` or `0e8d:7961`.
- If none is in the house, the realistic path is buying one ordinary consumer dongle. That is not specialized gear, but it is a purchase.
- A household laptop with an **AMD RZ608 (MT7921K) or RZ616 (MT7922)** M.2 card can do it under Linux with the waybeam-sdr `mediatek/` kernel module. It can then relay over the network.

---

## 1. BirriaSDR (MT7921AU)

Sources: repo https://github.com/luigifcruz/BirriaSDR, write-up https://www.rtl-sdr.com/birriasdr-2-4-5-ghz-sdr-discovery-on-a-mass-produced-usb3-0-wi-fi-dongle/. The repo was created 2026-10-13 and has about 219 stars.

**Chip**
- MediaTek MT7961 digital die with an MT7972 analog die. This is the "MT7921AU" Wi-Fi 6 / 6E USB 3 part.
- It does **not** use Realtek, and it does **not** use the MT7612U. waybeam-sdr notes that the MT7612U has no raw-IQ path.

**Tested dongles**
- COMFAST `3574:6211`. TechInfoDepot maps this ID to the CF-952AX V2. Some CF-953AX units report it too.
- EDUP AX3000 / AX3000M (EP-AX1672), generic MediaTek ID `0e8d:7961`.
- Other generic `0e8d:7961` boards: COMFAST CF-951AX / CF-953AX per TechInfoDepot, and Fenvi.
- Netgear A8000 (`0846:9060`) has the same chip but uses a different USB ID. The library gates on chip ID plus USB ID, so the A8000 needs a one-line ID addition. It is untested.

**How IQ is captured**
- It repurposes the chip's internal **ICAP** (I/Q capture engine for calibration and debug).
- Path: PHY → ICAP → circular SRAM → device DMA → USB 3 bulk.
- It boots a **1,632-byte original NDS32 RAM program** through the boot ROM. No vendor firmware is loaded.
- All changes are volatile. Nothing is written to flash or eFuse. After a replug the dongle is a normal Wi-Fi adapter again.

**Rates and format**
- 10, 20, 40 (default) and 80 MS/s complex. The span equals the rate.
- Output is cs16 holding 14-bit samples.
- Issue #17 reports that the 2 LSBs are always 0, so the data is really 12-bit.
- USB load: about 80 MB/s at 10 MS/s, 161 MB/s at 20 or 40 MS/s, and 322 MB/s at 80 MS/s. 80 MS/s has overruns on some hosts (#23).

**Tuning and gain**
- Tunes 2156–2610 MHz and **4500–6615 MHz** in roughly 48 Hz steps. Live retune takes about 87 ms and causes a phase transient.
- Reception was verified from 5250 to 5815 MHz and from 6135 to 6615 MHz.
- Gain is set by raw codes. 5 GHz needs LNA 4–5. There is no AGC and no ppm correction.
- At 40 MS/s the analog filter rolls off about 3 dB at ±18 MHz.
- Issue #21: the chip's frame detectors zero out about 1.2 µs runs. A fix is in PR #21 (Flipper's branch): clear bits 22:21 of `0x83088200`. This matters little for analog FM video.

**OS support**
- **Linux (Raspberry Pi 5) and macOS (Apple Silicon)**, using libusb only. Install with `brew install cmake pkg-config libusb`.
- PR #3 sets 256 queued USB transfers on macOS, tested on an Apple Silicon Mac.
- PR #18 notes occasional `kIOReturnNotResponding` control-transfer drops on macOS.
- macOS has no driver for this dongle, so libusb can claim it directly.

**Interfaces**
- A librtlsdr-like C API.
- A SoapySDR module (`driver=birria`) for gqrx, SDR++ and GNU Radio.
- A UDP example and a CyberEther block.

**Maturity**
- The README calls it "experimental". It is uncalibrated, but the code is active and well tested (about 20 hardware tests).

**Flipper One**
- Flipper Devices demoed BirriaSDR on the Flipper One's built-in MT7921AU. Their `flipper-devel` fork carries the zero-run fix.

**FPV / analog video demos**
- **m8n6/SkyTune-FPV** (https://github.com/m8n6/SkyTune-FPV), created 2026-12-13, about 4 stars.
  - It is a Windows x64 app for MT7921AU over libusbK, built on BirriaSDR-windows.
  - Bench: analog auto-scan locked a PAL VTX at 5865 MHz in colour, with 97.75% horizontal sync and about 49.5 fields/s.
  - It also decoded HDZero 720p60 at about 60 fps on R5.
  - The analog decoder is kepyur's.
- **m8n6/mt7921e-sdr** (https://github.com/m8n6/mt7921e-sdr): MT7921 **PCIe** card (MT7921A-K, `14c3:7961`) on a Linux RK3576 board.
  - Sustained 40 MS/s for 202 s with no errors.
  - Live PAL colour video at 5865 MHz, LO at 5860 MHz.
  - It was proposed upstream as BirriaSDR PR #22.

**Consumer products with the MT7921 family**
- USB dongles: COMFAST CF-951AX / 952AX / 953AX, EDUP AX3000M, Netgear A8000, Fenvi.
- Laptops: the **AMD RZ608 = MT7921K** M.2 card is common in 2021–2023 AMD laptops. The **AMD RZ616 = MT7922** is newer.
  - PCIe IQ works through m8n6/mt7921e-sdr or snokvist/waybeam-sdr `mediatek/`. Both are **Linux kernel-module only**.
- MT7925 is listed as a placeholder in BirriaSDR. It is **not** supported.
- MT7996 routers (Gemtek W1700K) reach 320 MS/s through h0m3us3r/w1700k-sdr. This is not household-typical.

**Related project: Mtk79ICAP** (https://github.com/MtkWifiRev/Mtk79ICAP)
- It is a forked mt76 driver plus a patched vendor firmware for the same dongle.
- Rates: 20 / 40 / 80 MS/s continuous, with SoapySDR support.
- Linux only. It needs a kernel module build.
- The only advantage is that monitor mode keeps working. BirriaSDR is strictly better on a Mac.

## 2. Other chips

| Chip / project | Raw IQ? | Rate | 5 GHz? | Host OS | Verdict |
|---|---|---|---|---|---|
| **RTL8812BU / 8822B**: snokvist/waybeam-sdr (https://github.com/snokvist/wifi-sdr) + OpenIPC/devourer | Yes, from the baseband logic-analyser (LA) tap into the TX FIFO ring, shipped by a MIPS16e2 RAM program | 2.5–40 MS/s continuous on USB 3 (only 2.5–5 on USB 2); 80 MS/s gapped. 12-bit, 2 coherent paths | Yes, ch 16–233 on a 5 MHz grid plus a digital shift (covers 5362–5945) | libusb (Linux, macOS, Windows/WinUSB), WebUSB, Android | **Best.** Mature FPV apps exist (kepyur, fpvDROID) |
| RTL8812CU / 8822C, RTL8812EU | Yes, same LA tap | USB 2 only on the tested boards, so 2.5–5 MS/s continuous | Yes | libusb | Too slow for video: 5 MS/s gives about 263 samples/line and a soft greyscale picture at best |
| RTL8812AU / 8821AU (Jaguar1) | No LA block | – | – | – | Not usable |
| RTL8814AU | Has an LA block (64 KB) | not ported | – | – | Possible future |
| MT7612U | No raw-IQ path (waybeam notes `mt7612u-sdr.md`) | – | – | – | Not usable |
| MT7921 / MT7922 PCIe (AMD RZ608 / RZ616 laptops): waybeam-sdr `mediatek/`, m8n6/mt7921e-sdr | Yes, ICAP | 40 MS/s on 2 chains, 80 MS/s on 1 | Yes, up to 5945 MHz (older modules refuse 5850–5925) | **Linux kernel module**; takes over the laptop's Wi-Fi | Good if a household Linux-capable laptop has this card |
| ESP32-C5: ESPARGOS esp-sdr (https://github.com/ESPARGOS/esp-sdr) | Yes (modem diag dump to SRAM) | 4–80 MS/s **bursts** of 16k samples; the C5 is not continuous | Yes, about 4.8–6.0 GHz (C5 only) | USB serial at 2 Mbaud | Bursts only, so no continuous video to the host |
| ESP32-C5: **Twotoz/C5VRX** (https://github.com/Twotoz/C5VRX, about 673 stars) | Demodulates on chip (MODEM_DIAG + BitScrambler WBFM) | – | 5.8 GHz, 48 channels | Standalone; CVBS out through a 6-bit resistor DAC | Works, but needs a $7 XIAO ESP32-C5 plus resistors, and the Mac then needs a CVBS capture path. Not household |
| ESP32-C6 / S3 / S31 | C6 and S3 are 2.4 GHz only; the S31 streams 20 MS/s | – | No | – | Not usable at 5.8 GHz |
| Broadcom (Nexmon) | nexmon_sdr is **TX only**. nexmon_csi gives CSI, not IQ. TheOddSock/pi5-wifi-sdr gives Pi 5 BCM43455c0 RX IQ continuous | 769 kS/s on 5 GHz (SDIO-limited); 20/80 MS/s **snapshots** | Yes | Linux on a Pi | Far too slow: about 40 samples/line. Not usable |
| Qualcomm ath9k | Spectral scan gives FFT bins only; no raw ADC stream path found | – | – | – | Not usable |
| Intel AX2xx (PicoScenes etc.) | CSI only | – | – | – | Not usable |

## 3. Signal chain and expected picture

**Signal**
- FM carrier at 5658 MHz (R1), deviation of a few MHz, about 18 MHz occupied (Carson's rule).
- At 25 mW and 1–30 m the signal is very strong: tens of dB of CNR even with the dongle's stock antennas. Use a low gain code to avoid clipping.

**Capture rate**
- At 20 MS/s the stream covers ±10 MHz, so it fits the 18 MHz signal. The RTL8822B's BW20 DFIR is about 18.4 MHz at −3 dB.
- At 40 MS/s there is ample margin.
- Both chips put a DC blind spot at the LO. kepyur therefore tunes **4.5–7.5 MHz off the carrier at 40 MS/s** and mixes it back in software.
- On BirriaSDR, tune to about 5652 or 5664 MHz at 40 MS/s and NCO-shift.

**Demodulation**
1. Optional halfband decimation.
2. Channel low-pass at about 15–18 MHz.
3. FM discriminator: `angle(x[n]·conj(x[n−1]))`, scaled by fs/2π to get Hz.
4. Video low-pass at about 4.2 MHz and de-emphasis, if the VTX uses it.
5. Sync-tip and blanking level tracking, then horizontal sync PLL and vertical sync detection.
6. NTSC chroma: 3.58 MHz subcarrier with burst PLL and a comb filter.

**Resolution**
- Samples per active line = fs × 52.6 µs: about 1052 at 20 MS/s and 2104 at 40 MS/s.
- The limit is the 4.2 MHz video band, so the result is full-quality analog NTSC, about 440 effective lines.
- kepyur outputs 720x484 at 59.94 fields/s (29.97 fps) in colour.
- Even 10 MS/s works in kepyur (about 526 samples/line). It loses colour on narrow swings and goes soft.

**CPU load**
- Demod at 20–40 MS/s takes about 1–2 cores of native C++/NEON.
- kepyur logs 30–85 ms of CPU per second of signal on a PC for the combiner, plus the demod. That is trivial for an Apple Silicon Mac.

**Getting the video onto the Mac**
- **Option A, RTL8812BU dongle plugged into the Mac.** Two ready-made ways:
  - The fpvDROID macOS .dmg (unsigned; use Gatekeeper "Open Anyway").
  - The kepyur web app in Chrome over WebUSB.
  - Either way, nothing needs to be developed.
  - Caveats:
    - The dongle cold-plugs at USB 2. The apps switch it to USB 3 themselves, and colour needs USB 3.
    - kepyur #36: an M2 Mac mini saw disconnects on its built-in USB-A ports but worked through a USB-C hub. It ran 20 MS/s for 20 s with no loss, and 40 MS/s with one restart.
    - kepyur #20: another Mac dropped the device with LIBUSB_ERROR_IO, likely the cable or hub.
- **Option B, MT7921AU dongle plugged into the Mac.** BirriaSDR builds natively with Homebrew libusb.
  - No macOS FPV app exists for it yet.
  - Write a small C++/Python app: `birriasdr_read_async` → FM demod → sync. kepyur's `native/dsp/` decoder is portable C++ (GPL) and can be fed BirriaSDR cs16 through its IQ-source abstraction. SkyTune-FPV already does exactly this on Windows.
  - Alternative: SoapySDR plus a GNU Radio flowgraph with a custom video sink.
- **Option C, PCIe MT7921/MT7922 in a Linux laptop.**
  - Load the waybeam-sdr `mediatek/` module (it takes over that laptop's Wi-Fi).
  - Demodulate locally, then send decoded frames (about 10 MB/s raw RGB at 720x484x30, much less as MJPEG/H.264) to the Mac over Ethernet. A Wi-Fi link must not use the capture card.
  - Raw IQ at 160 MB/s is too much for a household network, so do not relay IQ.

## Honest verdict

**Feasibility**
- Feasible, and already demonstrated by others in 2026: analog FPV video from a $20–30 consumer Wi-Fi dongle, decoded live in colour.
- On macOS specifically there is a ready app (fpvDROID .dmg) and a web app (kepyur WebUSB) for **RTL8812BU** dongles. **MT7921AU** has a macOS-tested IQ library but no Mac video app.

**Risks**
- Every project is experimental, a few weeks to three months old, and validated on a handful of units.
- macOS USB 3 stability depends on the port and cable.
- Gain codes need hand-tuning.
- None of this is calibrated.

**Main obstacle: the hardware**
- The household probably has to own one of the specific dongles. Generic "AC1200 USB 3" sticks are often RTL8812BU (`0bda:b812`), but many are RTL8812AU, which does not work.
- Otherwise the household needs a Linux-runnable laptop with an MT7921/MT7922 card.
- Built-in Mac Wi-Fi (Broadcom/Apple) has **no** known raw-IQ path.

## Key sources
- https://github.com/luigifcruz/BirriaSDR (README, docs/mt7921.md, issues #3 #17 #21 #22 #23)
- https://www.rtl-sdr.com/birriasdr-2-4-5-ghz-sdr-discovery-on-a-mass-produced-usb3-0-wi-fi-dongle/
- https://www.rtl-sdr.com/mtk79icap-another-mt7921-wi-fi-sdr-project-with-soapysdr-support-and-80-mhz-bandwidth/ , https://github.com/MtkWifiRev/Mtk79ICAP
- https://github.com/m8n6/SkyTune-FPV , https://github.com/m8n6/mt7921e-sdr
- https://github.com/snokvist/wifi-sdr (waybeam-sdr), https://github.com/OpenIPC/devourer
- https://github.com/gilankpam/kepyur (docs/DEVELOPMENT.md, issues #20 #36), https://gilankpam.github.io/kepyur/
- https://github.com/Auburn/fpvDROID (macOS .dmg)
- https://github.com/ESPARGOS/esp-sdr , https://github.com/Twotoz/C5VRX , https://rtl-sdr.com/various-projects-independently-find-hidden-sdr-capabilities-in-esp32-microcontrollers
- https://github.com/seemoo-lab/mobisys2018_nexmon_software_defined_radio (TX only), https://github.com/TheOddSock/pi5-wifi-sdr
- https://wireless.docs.kernel.org/en/latest/en/users/drivers/ath9k/spectral_scan.html
- https://en.techinfodepot.shoutwiki.com/wiki/COMFAST_CF-952AX , https://en.techinfodepot.shoutwiki.com/wiki/Netgear_A8000
