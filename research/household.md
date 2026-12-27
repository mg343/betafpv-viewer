# Household 5 GHz radios (not routers, not USB Wi-Fi dongles) as a receiver for an 18 MHz FM analog NTSC carrier at 5658 MHz

_web/repo research from 12/26, nothing bought or tested yet. see the README section "receiving the vtx with commodity radios" for the short version._


Target: 5658 MHz (Raceband R1). The TX can be retuned anywhere from 5362 to 5945 MHz. FM, about 18 MHz occupied. To demodulate you need the instantaneous frequency at 1 to 8 MS/s or faster (samples per line = rate × 52.6 µs).

Wi-Fi channel arithmetic: ch132 (20 MHz) is centred on 5660 MHz, so 5658 sits 2 MHz below centre. ch134 (40 MHz) is centred on 5670 and ch138 (80 MHz) on 5690; both cover 5658 ±9 MHz. US ch132 is a DFS channel. That matters for TX but usually not for receive-only test firmware.

## Ranked summary

| # | Device | Covers 5658? | What it exposes | Rate / resolution | Path to Mac | Effort | Verdict |
|---|---|---|---|---|---|---|---|
| 1 | Analog 5.8 GHz AV sender / wireless backup-camera kit / analog toy-drone goggles, if one is in the house | No (5725–5875), but the TX can be retuned to the receiver's channel | Composite video output, already FM-demodulated | Full-resolution NTSC | Composite out → USB composite capture dongle → Mac | Trivial | Best if you own one. Most homes don't anymore |
| 2 | **Raspberry Pi 5** (likely also Pi 4 / 3B+ / 400 / CM4, untested), BCM43455c0 + pi5-wifi-sdr **snapshot** mode | Probably. LO tested 4748–6474 MHz (7 of 11 points). 5 GHz 80 MHz snapshots shown up to 5.825 GHz. ch132/138 not tested | **Raw IQ snapshots**: 16,000 complex int16 samples at 20 MS/s (800 µs) or 80 MS/s (200 µs) | Inside a burst: about 1050 samples per line at 20 MS/s, true FM demod. About 16 bursts/s (330 bursts in 20 s), so roughly 1–1.5% duty cycle | Pi on Ethernet/Wi-Fi → Mac (Python) | Medium-high | **Best real household path.** Gives slow-scan stills of a static scene (about 5–20 s per field), not live video |
| 3 | Raspberry Pi 5, pi5-wifi-sdr **continuous** stream | 5.2 GHz (ch40) is the only 5 GHz point validated. Other LOs unverified | Continuous IQ at 769 kS/s (5 GHz), made by 1-of-16 subsampling or a 6-tap "twin6" combine of the 20 MS/s stream | 769 kS/s ≈ 40 samples/line, but heavily aliased (no anti-alias filter) | rtl_tcp bridge on TCP 1234, so it would work with SDR++/GNU Radio on the Mac | High. The controller that runs it is **private**, so this is not reproducible from the public repo | Speculative. See the "slope detector" idea below |
| 4 | Laptop with **MediaTek MT7921K (AMD RZ608) / MT7922 (RZ616)** PCIe card (common in AMD laptops 2021–24) | Yes (Mtk79ICAP tunes any frequency in 5 GHz on a 5 MHz raster plus NCO) | Raw 14-bit IQ, 20/40/80 MS/s, continuous at 40/80 MHz with `iq_dense=1` | 1000+ samples/line, real time | Linux on the laptop → stream to Mac | Medium-high: Mtk79ICAP is USB-only (MT7921AU); porting to the mt7921e PCIe bus is needed. The WM firmware family is shared | Strong if such a laptop exists (same silicon as the MT7921AU dongle, see `wifi_iq.md`) |
| 5 | Old laptop with an **Atheros AR9280/AR9380/AR9462** (dual-band ath9k PCIe/mini-PCIe). Not AR9285/AR9485/AR9565, which are 2.4 GHz only | Yes (5 GHz channels; ath9k frequency tweaks are possible) | 56-bin FFT frames (spectral scan) | One frame every (fft_period+1)×4 µs at best, so ≤250 k frames/s in theory. Taking the spectral centroid of each frame gives inst. freq. at ≤13 px/line, less in practice | Linux live USB → Mac | Medium | Low-res proof of signal / sync only |
| 6 | Laptop with **Qualcomm QCA6174/QCA9377** (Killer 1435/1535, Dell/HP etc.), ath10k | Yes | ath10k spectral FFT (TLV via relayfs, `fft_eval`) | Not documented. Reported quirks (endless samples, bad bin lengths) | Linux | Medium | Same class as #5, less proven on these chips |
| 7 | Old phones: Nexus 5 (bcm4339), Nexus 6P (bcm4358), Galaxy S10/S20 (bcm4375) via Nexmon; Pi via nexmon_csi | Yes, 5 GHz up to 80 MHz | **CSI only, per decoded Wi-Fi frame**. Nexmon SDR on bcm4339/43455c0 is **TX-only** | Zero for an analog FM carrier (no OFDM preamble, so nothing is reported) | – | – | Dead end for RX. Broadcom's `wl sample_collect` (in wlu.c) is the same diagnostic collector pi5-wifi-sdr uses. In principle it could be reached on a Nexus 5 with Nexmon, but nobody has published that |
| 8 | Intel AX200/AX210/BE200 laptops (PicoScenes / CSI tools) | Yes | CSI per decoded 802.11 frame only. PicoScenes' arbitrary-frequency unlock is for QCA9300, not Intel | 0 for this signal | – | – | Dead end |
| 9 | iPhone / iPad / Mac Wi-Fi (sysdiagnose, Wireless Diagnostics profile) | Radio yes, access no | RSSI/noise per scan or per frame, about 1 Hz | 0 useful | – | – | Dead end, honestly |
| 10 | Android Qualcomm/MediaTek phones (Engineering mode, FTM/RTT, LTE B46/NR n46 LAA radios) | B46 is 5150–5925 | Qualcomm DIAG (QCSuper) gives L2/L3 frames and measurements, not IQ. MTK EM Wi-Fi RX test only counts packets | ~0 | – | – | Dead end. No public IQ over DIAG |
| 11 | Smart TVs, Chromecast/Fire TV/Roku, Switch/PS/Xbox, smart speakers, e-readers | Yes (5 GHz Wi-Fi) | Nothing beyond RSSI. Most use Broadcom/MediaTek/Realtek chips on locked firmware | 0 | – | – | Dead end |
| 12 | 5.8 GHz cordless phones, wireless HDMI (WHDI/Amimon), digital baby monitors, Wi-Fi cams/doorbells | Partly | Digital FHSS/OFDM receivers. No analog FM video path | 0 | – | – | Dead end |
| – | (not household, about $10) ESP32-C5 dev board, esp-sdr | 5 GHz | Raw IQ snapshots up to 16,380 samples at 4–80 MS/s | Snapshot only on C5 | USB | Low-medium | same snapshot idea as #2, cheaper and turnkey |

## Details

### 1. Analog 5.8 GHz consumer video gear
- AV senders (RF-Link AVS-5808/5811/5812, Jaycar AR18xx/19xx, SecurView AVTXRX5.8, Pro2 AVS-5800, Monacor AV-5840) and many cheap wireless backup-camera kits are **wideband FM PAL/NTSC in 5725–5875 MHz, 4–8 channels**. Channel plans vary by brand: for example 5740/5760/5780/5800 MHz, or 20 MHz steps from 5725. FCC filing SU5-T5808: "5725~5875MHz (8 Channels)"; listings say "FM-FM" modulation.
- Our TX can go up to 5945 MHz, so **retune it onto the sender's channel** (Boscam A/E/F bands overlap these plans) and the receiver puts out composite video. You then need a USB composite grabber on the Mac.
- Caveats: audio subcarrier and deviation differences are harmless for video. Many "5.8 GHz" backup kits are actually 2.4 GHz analog or digital. 5.8 GHz cordless phones are digital FHSS (useless).
- Sources: https://www.bhphotovideo.com/c/product/483124-REG/RF_Link_AVS_5808_AVS_5808_5_8GHz_Wireless_8_Channel.html/specs , https://manualmachine.com/securview/avtxrx58/20327693-user-manual , https://manuals.online/rf-link/receiver/avs5811/user-manual/2kxf4 , https://www.desertcart.lk/products/133591005-5-8-ghz-wireless-video-transmitter-and-receiver-kit-vehicle

### 2/3. Raspberry Pi BCM43455c0: what exists
- **Hackaday 2018, "The Raspberry Pi 3B+ as an SDR without the SDR"**: Nexmon SDR (MobiSys 2018, seemoo-lab). It loads arbitrary IQ into Template RAM and **transmits** on 2.4/5 GHz from bcm4339 (Nexus 5) and bcm43455c0 (Pi 3B+). **Transmit only.** The Pi 3B (non-plus) and Zero W can't do it (802.11n PHY). The Pi Zero 2 W is 2.4 GHz only.
  https://hackaday.com/2018/04/14/the-raspberry-pi-3b-as-an-sdr-without-the-sdr , https://github.com/seemoo-lab/mobisys2018_nexmon_software_defined_radio , https://www.rtl-sdr.com/nexmon-sdr-using-the-wifi-chip-on-a-raspberry-pi-3b-as-a-tx-capable-sdr/
- **pi5-wifi-sdr (TheOddSock, late 2026; Adafruit blog 2026-11-30)**: this is the receive project. It uses the chip's built-in diagnostic sample collector, the same thing as Broadcom `wl sample_collect`.
  - **Snapshots**: stock `brcmfmac` plus Infineon/Cypress **manufacturing-test firmware** (user-supplied), with no kernel build. Each snapshot is 16,000 complex int16 samples, i.e. 800 µs at 20 MS/s or 200 µs at 80 MS/s. `pi5-specan` showed 330 bursts in a 20 s window (about 16 bursts/s) across 5 GHz ch42/155 (80 MHz) and ch165, and a stitched range of 2.4–5.835 GHz. LO tests cover 4748–6474 MHz, but some edge LO pairs failed and calibrated tuning is an open item.
  - **Continuous**: patched WLTEST firmware 7.120.5.1 plus a private brcmfmac module. It ran 833 kS/s (2.4 GHz) and 769 kS/s (5.2 GHz ch40) for a one-hour, gap-free run, with 1,024-sample frames and an rtl_tcp bridge. The decimation is 1-of-16 or "twin6" (inputs 0,1,2,8,9,10 of each 16), with **no real anti-alias filter**. **The acquisition controller is private, so this is not turnkey.**
  - https://github.com/TheOddSock/pi5-wifi-sdr , https://theoddsock.github.io/pi5-wifi-sdr/ , https://theoddsock.github.io/pi5-wifi-sdr/reading/report.html , https://github.com/TheOddSock/pi5-wifi-sdr/blob/main/docs/tools-specan-rtltcp.md , https://blog.adafruit.com/2026/11/30/using-the-raspberry-pi-5-onboard-wifi-chip-as-a-receive-only-sdr/
- **How #2 would give an image (my design, untested):**
  1. Set the MFG firmware to ch132/20 MHz (5660) or ch138/80 MHz. The other option is to retune the TX near a channel centre the tool already uses (ch149–165 at 5745–5825 is inside the TX range: for example, put the TX at 5805 or 5825 MHz to match the 80 MHz ch155 = 5775±40 or ch165 = 5825 that pi5-specan already visits).
  2. FM-demodulate each 800 µs burst: arg(x[n]·x*[n−1]) at 20 MS/s gives about 12 full lines at about 1050 px.
  3. Bursts land at random phases of the 16.68 ms field. Place them vertically by cross-correlating overlapping line content (for a static scene) and anchor the placement with bursts that contain vertical blanking (about 8% of bursts).
  4. Host timestamps carry SDIO jitter (tens of µs, under 2 lines), which helps.
  5. Coverage: about 263/12 ≈ 22 bursts per field minimum, about 70–100 to fill it, so **about 5–10 s per still**. Live video is impossible on this path.
- **Speculative live path on #3**: twin6 is a weighted sum of x[0..2] and x[8..10], i.e. a short FIR. For an FM carrier that changes slowly compared with 50 ns, |y| ≈ |H(f_inst)|·A, so the magnitude of that stream may already act as a crude **FM-to-AM slope discriminator**. That would give about 40 px/line of live video if |H| is monotonic across the occupied band.
  - The better option is a firmware tweak that exports x[n+1]·x*[n] (an adjacent-pair phase difference) once every 16 samples. That gives true inst. frequency at 1.25 MS/s (about 66 px/line).
  - This needs the private controller, or reimplementing it from their appendix, plus non-ch40 tuning.
- Pi 4/3B+/400/CM4 use the same BCM43455c0 over SDIO. The MFG-firmware snapshot route plausibly carries over, but it is untested (the author warns that revisions differ).

### 4. MediaTek MT7921/MT7922 laptops
- Mtk79ICAP (MtkWifiRev) on MT7921AU USB gives 14-bit IQ at 20/40/80 MS/s, continuous at 40/80 MHz, any frequency on 2.4/5/6 GHz, and has a SoapySDR module. It needs a patched WM firmware (`iq_dma_v67`) and a forked mt76 driver.
- AMD laptops ship the same family as PCIe parts: RZ608 = MT7921K, RZ616 = MT7922, both run by the mt7921e driver. A PCIe port is plausible (the firmware is shared), but nobody has done it.
- https://hackaday.com/2026/10/18/turning-a-wi-fi-adapter-into-an-sdr/ , https://github.com/MtkWifiRev/Mtk79ICAP , https://cateee.net/lkddb/web-lkddb/MT7921E.html , https://discussion.fedoraproject.org/t/does-rz608-supported-in-linux/82583

### 5/6. Atheros spectral scan in laptops
- ath9k: FFT frames every (fft_period+1)×4 µs, 56 bins per 20 MHz. https://wireless.docs.kernel.org/en/latest/en/users/drivers/ath9k/spectral_scan.html
- ath10k: background/manual modes, `fft_eval`; QCA6174/9377 behaviour is untested by its authors. https://wireless.wiki.kernel.org/_export/raw/en/users/drivers/ath10k/spectral , https://lists.infradead.org/pipermail/ath10k/2017-February/009255.html

### 7/8. CSI tools
- Nexmon CSI works per frame and needs traffic matching a MAC filter. Supported: bcm4339 Nexus 5, bcm43455c0 Pi 3B+/4B/5, bcm4358 Nexus 6P, bcm4366c0 RT-AC86U. https://github.com/seemoo-lab/nexmon_csi
- PicoScenes: arbitrary carrier/bandwidth only on QCA9300. AX210 gives CSI per frame. https://arxiv.org/abs/2010.10233v4
- Broadcom `wl sample_collect` exists in wlu.c. https://nest-open-source.googlesource.com/nest-learning-thermostat/5.10/cypress-utility/+/80843dad700fda88e79c17690cf3504b3a08fabd/src/wl/exe/wlu.c

### 10. Phones' cellular side
- QCSuper/DIAG gives radio frames, not IQ. QXDM is licensed. https://github.com/P1sec/QCSuper , https://osmocom.org/projects/quectel-modems/wiki/DIAG

### Not household but notable
- esp-sdr: the ESP32-C5 receives 5 GHz, with snapshots up to 16,380 samples at up to 80 MS/s. https://raw.githubusercontent.com/ESPARGOS/esp-sdr/main/README.md

## Honest verdict
- An analog 5.8 GHz AV sender or backup-cam receiver gives instant, full-quality video, if one exists in the house.
- Otherwise the **only household device with published receive-IQ at 5 GHz is the Raspberry Pi 5's Wi-Fi chip**. It is realistic for **slow-scan still images** (about 1000 px/line, seconds per frame) via MFG-firmware snapshots. Live video from it needs the private continuous-stream controller plus unproven tuning and filtering tricks (about 40–66 px/line at best).
- An AMD laptop with an RZ608/RZ616 card is the strongest *live* candidate, but only after someone ports Mtk79ICAP to PCIe.
- Phones, iPhones, TVs, consoles, streaming sticks and Intel/Nexmon CSI tools are dead ends for an analog FM carrier.
