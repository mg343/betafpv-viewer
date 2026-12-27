# Routers as a 5.8 GHz FM-video receiver: MediaTek Filogic and Realtek in depth

_web/repo research from 12/26, nothing bought or tested yet. short version in the README section "receiving the vtx with commodity radios"._


Researched 2026-12-26. Sources: the repos were cloned and read (code, docs, issues), plus web search.
Goal: get ≥10 MS/s of continuous raw IQ near 5.66–5.9 GHz from router hardware, then FM-demodulate NTSC on a MacBook.

## TL;DR ranking

| # | Hardware | Continuous IQ? | Reaches 5.8 GHz? | Effort / risk | Verdict |
|---|---|---|---|---|---|
| 1a | **OpenWrt One** (MT7981B + MT7976C) + `alphafox02/openwrt-one-sdr` v0.2.0 | Yes, 40 MS/s, 14-bit (Ci8 or Ci16) over Ethernet | **Not tested, but should work.** The 5190/5230 limit is a channel-grid choice in a shell script plus regulatory domain. Ch149/157 HE40 (centres 5755/5795) should only need a script edit and `country=US` | Low. Release image; sysupgrade; built-in USB-C console; NOR recovery switch, so very hard to brick | **Best easy bet.** Have to buy it (~$90–100). 5.8 GHz is an unverified 1-line change |
| 1b | **Gemtek W1700K / W1700K2 / XR1710G / Axon W1701K** (MT7996 + AN7581): Lumen/Quantum Fiber and Brightspeed ISP gear, + `h0m3us3r/w1700k-sdr` | Yes, 40–320 MS/s, fully custom firmware | **Yes, by design.** The LO is "any Hz" in 4.647–7.509 GHz on the 5 GHz die, so all of 5362–5945 is covered | Medium. Needs a 3.3 V USB-UART on the console header, a **Linux** host for install (TFTP + build), and 1 GbE gives 40 MS/s at 8+8 bit. Backup and `init/restore` to stock exist | **Most capable and proven at any frequency.** Cheap used ($40–70 on eBay), and some US homes already have one. Harder install |
| 2 | Other **MT7981** consumer routers: Xiaomi AX3000T (RD23 only), Cudy WR3000/TR3000, GL.iNet GL-MT3000, ASUS RT-AX52, Routerich AX3000… | Probably, by porting #1a | Same as #1a | Medium-high. Rebuild the pinned OpenWrt (24.10.0-rc2) for the target with the project's mt76 patch. Same `mt7981_wm.bin` blob (md5-gated). Retarget the exporter's netdev. Nobody has reported doing it | Plausible weekend port for someone comfortable with OpenWrt builds. Unproven |
| 3 | **MT7986** (Redmi AX6000, GL-MT6000 Flint 2, BPI-R3, ASUS TUF-AX4200/AX6000, Zyxel EX5601, "JIDU AX6000") | **No, snapshot only.** `AKoo7/MT7976-SDR` gets 205 µs ICAP shots (~8k samples) | Wi-Fi channels only | The streaming producer is not ported. The MT7986 WM firmware differs from the MT7981's (the CSI work also needed a firmware patch there) | Not live video today. Needs nds32 firmware RE |
| 4 | **MT7915/MT7905** on MT7621/MT7622 (TP-Link Archer AX23 v1, Linksys E8450/Belkin RT3200, Netgear WAX206, Cudy X6) | No public work | – | Different WM. The MIPS MT7621 host is too weak for 640 Mb/s of conversion+UDP | Dead end for this project |
| 5 | **MT7992 / MT7995("233") / MT7990** (GL-MT3600BE, GL Flint 4, BPI-R4+BE14) | Not yet (jstockdale lists these as "radio-side port" candidates) | MT7996-family synth probably similar | Months of RE | Not now |
| 6 | **Realtek** RTL8197F/RTL8198F + RTL8812F/RTL8822B/C AP routers | **No.** PHYDM "LA mode" (`phydm_adc_sampling.c`) dumps into the TX packet buffer, 64–128 KB (×2 "all") = ~16–32k samples ≈ 0.4–1.6 ms per trigger, then a slow readback | Wi-Fi channels | Realtek SDK firmware, little OpenWrt Wi-Fi support | Snapshots only. Dead end for live video |
| 7 | Qualcomm ath9k/ath10k/ath11k | FFT bins only (spectral) | – | – | Dead end (already established) |

**Side note (not a router, but decisive for a MacBook):** `luigifcruz/BirriaSDR` uses an MT7921AU/MT7961 USB dongle (COMFAST `3574:6211`, about $20). It streams **continuous** 10/20/40/80 MS/s of 14-bit IQ over USB 3 to **macOS (tested on Apple Silicon)**. It tunes 4500–6615 MHz in 28.6 Hz steps with no channel grid, and its README says "Reception was checked from 5250 to 5815 MHz". That is a better fit for the stated goal than any router path. If an MT7921/MT7922 USB adapter is in the house (or $20 away), use that. Routers are the fallback.

---

## 1. MediaTek ICAP: what each project actually does

### 1a. alphafox02/openwrt-one-sdr (MT7981B + MT7976C, OpenWrt One)
- Repo: https://github.com/alphafox02/openwrt-one-sdr (v0.2.0, 2026-10-16; issues disabled).
- Architecture: the **stock** MediaTek WM firmware plus a small injected nds32 "DMA producer" (`firmware/streaming/window_dma.S`). The producer follows the ICAP write pointer and drains 8 KiB chunks out through the MCU TX0 ring as `ext_eid 0xf1` events. A patched `mt7915e.ko` turns these into VITA-49 UDP packets in-kernel (`kernel/mt7915-icap/udp-export.inc`). Ci8 keeps the top 8 of the 14 bits; Ci16 is the full 14 bits. Packets are MTU-safe (~1 KB payload; no jumbo frames needed).
- The patcher refuses any blob except the stock OpenWrt One `mt7981_wm.bin`, md5 `e11d45ca356de61d17b1024097ef8137` (`apply-producer.py`). This is the chip's firmware, not the board's, so any MT7981 board on the same OpenWrt build carries the same file.
- **Why only 5190/5230 MHz:** the whole limit sits in `tools/live/iq-radio.sh`:
  ```sh
  # Only the lower primary of each U-NII-1 HE40 pair (36->5190, 44->5230).
  case "$channel" in 36|44) ;; *) return 1;; esac
  ...
  case "$value" in 5190000000) channel=36;; 5230000000) channel=44;;
  ```
  Tuning is just `uci set wireless.radio1.channel=N; htmode=HE40; wifi reload; sleep 25`. The stock Wi-Fi stack tunes the synthesizer, and the radio1 vif is an **AP**. The README says higher channels are "DFS/regulatory-gated through the Wi-Fi stack". My inference: the image sets no `country`, so the radio runs regdomain `00`, where 5735–5835 is NO-IR and 5250–5730 is DFS, so an AP can't start there. The host adapter (`host/controller/adapter.py`, `lo_range_hz: [2422e6, 5230e6]`) and the tests just mirror the script's grid. Nothing in the kernel patch or the firmware producer refers to a frequency.
- **Bypass (untested by anyone):**
  1. `uci set wireless.radio1.country=US` (or your real country).
  2. Extend the case list: 149→5755, 157→5795 (non-DFS U-NII-3 in the US). DFS blocks 100/108/116/124/132/140 (5510…5710) need a 60 s CAC as an AP, or monitor mode. 2.4 GHz already uses monitor mode, and Linux monitor vifs can sit on DFS/NO-IR channels because they don't transmit.
  3. Widen `lo_range_hz` in `host/controller/adapter.py`.
  The per-band "native sample lane" layout is selected by band (5 GHz uses every word), so it should be the same at 5.8 GHz. That is unverified.
- The lower-level path also takes arbitrary kHz. In the bring-up recipe (`docs/live-capture-recipe.md`), RF_AT test mode (`MCU_CE_CMD`, `ce 1 18 <kHz>` = CHNL_FREQ, then STARTRX) takes a frequency in kHz, not a channel. So off-grid centres (e.g. 5800000 kHz) are probably reachable through test mode. The streaming service, however, is built around the normal-Wi-Fi bring-up, so this is research, not a recipe.
- Limits from their own docs: 40 MS/s validated; "bounded runs pass, indefinite continuity unproven; residual overruns under sustained capture"; ~25 s per retune; no manual gain (stock AGC); passband flatness not measured.
- OpenWrt-forum gotcha: MT7981/MT7986 have background radar forced off in mt76, so "zero-wait DFS" doesn't work. That concerns DFS channels for APs, not channel 149 (https://forum.openwrt.org/t/whats-the-deal-with-mt76-and-background-radar/253759).

### 1b. h0m3us3r/w1700k-sdr (MT7996, AN7581 host)
- Repo: https://github.com/h0m3us3r/w1700k-sdr (983★, active Dec 2026). It is **entirely custom** WM/WA/ROM-patch firmware with no MediaTek code, and needs no Wi-Fi channels.
- Tuning (issue #4, owner): "LO locks within 2.081–2.748, 4.647–7.509 and 4.707–7.576 GHz (on 2.4, 5 and 6 bands)". Each band has a physical bandpass filter in front, but 5362–5945 sits inside the 5 GHz path's normal ~5.15–5.9 passband (5.9+ may be attenuated). Retuning takes ~1 ms mid-stream.
- Rates: 40/80/160/320 MS/s. On a **1 GbE** link: 80 MS/s at 8+8 bit or 40 MS/s at 16-bit (README table). There is also a 1500-MTU mode (`"export": {"piece": 1456}`).
- Hardware: Gemtek W1700K / W1700K2 (Lumen / Quantum Fiber Wi-Fi 7 pod), XR1710G (Brightspeed, merged), and Axon W1701K (Quantum Fiber extender: 2×2.5 GbE, and the 5 and 6 GHz bands work). eBay listings seen at about $40–70 (https://www.ebay.com/p/4072880267, https://www.ebay.com/p/10074176395). A collaborator says Amazon sellers have new units (issue #8).
- Install: 3.3 V serial console, `init/install` (backs up NAND first, then TFTP/Kermit), and a **Linux host** (Python, nftables/systemd for the TFTP redirect; `make` builds the toolchain). `init/restore` returns the unit to stock. Host tools use Linux shm and NetworkManager, so a Mac needs a small custom UDP receiver (see §3), or the tools run in a Linux VM or on a Pi.
- Porting map (jstockdale, issue #8): MT7996 "233"/MT7995 and MT7992 are "radio-side ports". MT7981/MT7986 are "not suitable as host" for 320 MS/s but are fine for 40 MS/s. MT7915/16/86 have "half bandwidth". The issue also lists boards: Nokia Valyrian, Adtran SDG-8733/8734, LTC Velo7 Max (under bring-up), ZBT Z8803BE, ASUS BT8 (MT7988D, 2.5 GbE), GL Flint 4 (MT7995), and BPI-R4+BE14.
- Issue #33: a fork has on-device narrowband DDC (`t0x0/w1700k`, `w1700k-ddcd`, experimental). It could cut the stream to ~20 MS/s for a weak link.

### 1c. MT7986: AKoo7/MT7976-SDR
- https://github.com/AKoo7/MT7976-SDR (created 2026-12-24, 3★). Runs on JIDU AX6000 (MT7986A + MT7976). "ICAP raw-IQ… ~40 MHz wide, in **205 µs snapshots — a probe, not a continuous receiver**". The FFT web UI runs on the device, and normal Wi-Fi is replaced while it runs.
- A 205 µs shot is about 3 NTSC lines, so it can't produce a picture. Getting continuous capture on MT7986 means porting the openwrt-one-sdr producer into `mt7986_wm.bin`, which means new nds32 addresses. For CSI, MT7986 needed a firmware patch because "0xc2 was removed from the dispatch loop" (https://forum.openwrt.org/t/csi-extraction-for-mediatek-based-wi-fi-chipsets/244703). Expect the same kind of differences.

### 1d. Has anyone captured at 5.6–5.9 GHz?
- **Yes, on MT7996** (w1700k-sdr: the LO is arbitrary across 4.647–7.509 GHz, and its screenshots show 5170–5330).
- **Yes, on MT7921 USB** (BirriaSDR: "Reception was checked from 5250 to 5815 MHz").
- **No public report on MT7981 or MT7986.**

## 2. Popular consumer routers by chip (check the exact hardware revision)

| Chip | Routers | OpenWrt without serial? |
|---|---|---|
| MT7981B + MT7976C(N) | OpenWrt One; Xiaomi AX3000T **RD23** (RD03v2 is IPQ5018, avoid); Cudy WR3000 / TR3000; GL.iNet GL-MT3000 Beryl AX (2.5 GbE WAN); ASUS RT-AX52; Routerich AX3000 | OpenWrt One: yes (sysupgrade + NOR recovery). AX3000T: yes via XMiR-Patcher, then sysupgrade. Avoid ubootmod, which has caused bricks. Cudy: yes, via vendor "intermediate" firmware in the web UI. GL-MT3000: yes, U-Boot web recovery at 192.168.1.1 |
| MT7986A/B + MT7975/MT7976 | Xiaomi Redmi AX6000, GL-MT6000 Flint 2, Banana Pi BPI-R3, ASUS TUF-AX4200 / TUF-AX6000 / RT-AX59U, Zyxel EX5601-T0 (ISP), JIDU AX6000 | Mostly yes |
| MT7621/MT7622 + MT7915/MT7905+MT7975 | TP-Link Archer AX23 v1 (MT7621+MT7905+MT7975, per the OpenWrt commit), Linksys E8450/Belkin RT3200, Netgear WAX206, Cudy X6 | Mostly yes |
| MT7996 + AN7581 | Gemtek W1700K/W1700K2, XR1710G, W1701K (Lumen/Quantum Fiber, Brightspeed) | **No**, serial needed for the first install |
| MT7988 + MT7996/MT7995 | GL Flint 4, ASUS ZenWiFi BT8, BPI-R4, Adtran SDG-8733/4, LTC Velo7 Max | N/A, no SDR port yet |
| Not MediaTek | Xiaomi AX3600 (Qualcomm IPQ8071A), TP-Link Archer AX55 v1 (Qualcomm), ASUS BT10 (Broadcom) | – |

## 3. Throughput and where to demodulate

- 40 MS/s Ci8 = 640 Mb/s of payload, about 78k packets/s at ~1 KB each. That **fits gigabit Ethernet**. Ci16 needs 1.28 Gb/s and therefore 2.5 GbE (OpenWrt One's WAN port is 2.5 GbE; a USB-C RTL8156-class 2.5 GbE adapter on the Mac).
- macOS can take ~80k UDP pps with a C receiver, a large `SO_RCVBUF` (raise `kern.ipc.maxsockbuf`), and one busy thread. That is borderline but OK. Ci8 is the safer choice.
- Doing the DSP on the router isn't worth it. The MT7981's 2× A53 at 1.3 GHz already spends CPU on the in-kernel conversion. FM-demodulating 20–40 MS/s (decimating FIR, conj-multiply discriminator, composite decimation to ~14.3 MS/s) costs about 1–2 GFLOP/s, and the result is still ~115 Mb/s of 8-bit composite. An M-series Mac does the whole chain at <10 % of one core. Send IQ, demodulate on the Mac.
- Mac DSP chain: VRT parse → DC removal → (optional) frequency shift → low-pass ±10 MHz, decimate 40→20 MS/s → FM discriminator (arg(x[n]·conj(x[n−1]))) → de-emphasis (optional) → resample to 4×fsc = 14.318 MS/s → H-sync slicer/PLL (15.734 kHz) and V-sync detection → 2D frame buffer → display. Luma first; chroma (3.58 MHz QAM with burst PLL) as a second step. Audio is on a 6.5 MHz FM subcarrier. A Python/numpy prototype is fine for recorded files; a live pipeline wants C, Swift, or numba.

## 4. Recipes

### Recipe A: OpenWrt One (lowest risk, untested at 5.8 GHz)
1. Buy an OpenWrt One with its 3 antennas (MMCX). Get a USB-C 1 GbE or 2.5 GbE adapter for the Mac.
2. Flash `openwrt-one-sdr-v0.2.0-squashfs-sysupgrade.itb` via LuCI/sysupgrade. The board comes up at 192.168.1.1.
3. On the Mac: unpack `sdr-tools`, then `./setup.sh 192.168.1.1`. The script copies the board's own `mt7981_wm.bin`, patches it locally (md5-checked), and installs the driver and services. Reboot. The script needs only ssh/scp/python3, so it should run on macOS; `host-link.sh` is Linux-only, so set the Mac adapter to 10.77.0.11/24 by hand.
4. On the board: `uci set wireless.radio1.country=US; uci commit`. Edit `/root/iq-radio.sh` (or the installed copy of `tools/live/iq-radio.sh`): add `149|157` to the 5 GHz case and `5755000000) channel=149;; 5795000000) channel=157;;` to `validate_frequency`.
5. Set the drone VTX to **Fatshark F4 5800 MHz**, then tune 5795. Or set it to F2 5760 and tune 5755. This keeps the FM carrier ±5 MHz off DC and the ~18 MHz signal inside the ±20 MHz window.
6. `iq-radio.sh tune 5795000000`, wait 25 s, check `iw dev` shows `center1: 5795`, then start Ci8 streaming (`iq-udp-start.sh eth0 <board-ip> 10.77.0.11 <mac-mac> 4991 40000000 0 5795000000 vrt8`, per `tools/live/README.md`).
7. On the Mac: a VRT-UDP receiver feeding the FM/NTSC chain from §3.

Risks: very low brick risk (NOR recovery switch, built-in USB-C serial console, and a guarded boot that falls back to stock firmware after an unclean run). Possible failure points: the AP refusing ch149 (check `logread`), the sample-lane layout differing above U-NII-1, stock AGC hunting on a continuous carrier, and residual overruns (brief picture tears).

### Recipe B: Gemtek W1700K / W1701K (proven any-frequency)
1. Get a unit (eBay $40–70, or check whether the house's Quantum Fiber/Lumen pod is one; it's ISP equipment, so ask first). You also need a 3.3 V USB-UART and a Linux machine (a Pi 5, an x86 box, or a UTM VM with USB/Ethernet passthrough on the Mac).
2. `make` the repo on Linux (~10 min plus downloads). Then `init/host/link up IFACE`, `init/host/tftp-forward enable IFACE` (or `--stock-transport serial`), and `init/install`. The install backs up NAND to the host first. The W25N04LV NAND variant is gated.
3. Stream on the `wan` port: 1 GbE allows 40 MS/s at 16 bits per pair, or 80 at 8 bits. Run `w1700k` with LO = the drone frequency − 5 MHz, any of 5362–5945.
4. Receive on the Mac with a custom UDP receiver (the export format is documented in `host/w1700k/README.md`), or run `w1700k-stream` on the Linux box and forward demodulated video.

Risks: serial work on the board. The NAND backup plus `init/restore` give a way back to stock. The unit stops being a Wi-Fi router while it runs the SDR firmware.

### Expected picture (both recipes)
Link budget: 25 mW = 14 dBm. Free-space loss at 5.8 GHz is ~48 dB at 1 m, 68 dB at 10 m, and 77 dB at 30 m, so the received signal is about −34, −54 and −63 dBm. The noise floor in 18 MHz with a ~7 dB noise figure is about −94 dBm, giving roughly 30–60 dB C/N. FM video above its ~12 dB threshold gives a clean, sparkle-free picture across the whole 1–30 m range. Expect full 480i luma (B&W first, colour once a chroma decoder exists). Overrun gaps will show as torn or rolling frames until the sync re-locks. At 1 m the front end may be overloaded, so point the antenna away or add distance.

## 5. Honest verdict
- The **MT7981 limit is soft**: a shell-script channel list plus regdomain, not silicon. But nobody has yet shown 5.7–5.8 GHz on it, and the stack only tunes on the Wi-Fi channel grid with a ~25 s retune.
- **MT7996 (W1700K family) is the only router path proven to tune arbitrarily across 5.36–5.95 GHz**, at the cost of a serial and Linux install.
- MT7986/MT7915/MT7992 routers and all Realtek routers **cannot give live video today**.
- If a cheap MT7921 USB Wi-Fi dongle is an option, BirriaSDR on macOS beats every router path for this goal.

## Sources
- https://github.com/alphafox02/openwrt-one-sdr (README, `tools/live/iq-radio.sh`, `docs/live-capture-recipe.md`, `docs/control-plane.md`, `kernel/mt7915-icap/udp-export.inc`, `firmware/streaming/*`, release v0.2.0)
- https://github.com/h0m3us3r/w1700k-sdr (README, `init/README.md`, `docs/boards/*`, issues #1, #4, #6, #8, #33)
- https://github.com/AKoo7/MT7976-SDR (README, INSTALL)
- https://github.com/luigifcruz/BirriaSDR (README)
- https://github.com/aircrack-ng/rtl8812au `hal/phydm/phydm_adc_sampling.c` (Realtek LA-mode buffer sizes and rates)
- https://forum.openwrt.org/t/csi-extraction-for-mediatek-based-wi-fi-chipsets/244703
- https://forum.openwrt.org/t/whats-the-deal-with-mt76-and-background-radar/253759
- https://forum.openwrt.org/t/openwrt-support-for-xiaomi-ax3000t/180490
- https://lists.infradead.org/pipermail/lede-commits/2023-March/017562.html (Archer AX23 v1 chips)
- https://forum.openwrt.org/t/asus-tuf-ax4200-support/155738
- https://docs.banana-pi.org/en/openwrt-one/GettingStarted_openwrt-one , https://openwrt.org/toh/openwrt/one
- https://www.rtl-sdr.com/turning-a-wi-fi-7-router-into-a-320-msps-sdr/ , https://www.cnx-software.com/2026/10/16/w1700k-sdr-turns-a-wi-fi-7-router-into-a-320-msps-software-defined-radio-receiver/
- eBay W1700K/W1701K listings: https://www.ebay.com/p/4072880267 , https://www.ebay.com/p/10074176395
