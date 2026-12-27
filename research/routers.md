# Home routers / APs / mesh / ISP gateways as an FM-video receiver at ~5658 MHz

_web/repo research from 12/26, nothing bought or tested yet. see the README section "receiving the vtx with commodity radios" for the short version._


Scope: consumer routers, mostly running OpenWrt. Target: an FM carrier about 18 MHz wide (NTSC, 52.6 us active line, 15.734 kHz line rate, 59.94 fields/s). The transmitter can be retuned anywhere from 5362 to 5945 MHz, 25 mW, 1-30 m away. Received power is roughly -34 dBm at 1 m and -63 dBm at 30 m (free space), well above any Wi-Fi sensitivity limit.

## TL;DR ranking

| # | Router path | What it gives | Realistic picture | Confidence |
|---|---|---|---|---|
| 1 | **Gemtek / Quantum Fiber W1700K (MT7996) with `w1700k-sdr`** (an ISP gateway) | Continuous raw 14-bit complex IQ at 40/80/160/320 Msps. LO tunes 4.647-7.509 GHz | **Full NTSC.** At 40 Msps there are about 2100 samples per active line, so resolution is limited by video bandwidth (~440 TVL) at 59.94 fields/s live. A true FM demod | High that the capability exists (published, measured). Medium for this exact use (no video demo yet; Linux host needed) |
| 2 | **MT7981B + MT7976 routers (OpenWrt One) with `openwrt-one-sdr`** | Continuous raw 14-bit IQ at 40 Msps (ICAP block plus patched WM firmware), VITA-49 over Ethernet | Full NTSC, *if* it can be tuned to 5.66/5.745 GHz. **Today 5 GHz is limited to 5190/5230 MHz centres (U-NII-1), below the transmitter's 5362 MHz minimum**, so out of the box the two don't overlap | Medium-low until someone tunes it higher. Ports to other MT7981 routers (Xiaomi AX3000T, GL-MT3000, Cudy) are unproven |
| 3 | **ath9k spectral scan** (AR9380/AR9580/AR92xx 5 GHz radios: TP-Link TL-WDR3600/WDR4300, Netgear WNDR3700v2/3800/v4, WNDR4300, Buffalo WZR-HP-AG300H, …) | 56-bin (HT20) or 128-bin (HT40) magnitude FFT with peak index (`max_index`) and a 64-bit TSF. Peak bin gives an instantaneous-frequency estimate | **About 18-20 columns by up to 480 lines, about 4-5 bits of grey, as an equivalent-time still image built in 1-5 s of a static scene.** Live: only ~2-5 samples per line, so motion blobs | Medium. Every part exists, but nobody has demonstrated it |
| 4 | **ath10k spectral** (QCA988x/QCA9984/QCA9888/IPQ4019: Archer C7 v2-v5, Netgear R7800, Orbi RBR50, Google WiFi, Linksys EA6350v3/EA8500, ASUS RT-AC58U) | 64/128/256-bin FFT, `max_index`, TSF, delivered through firmware | Same as or slightly worse than ath9k. 64 bins gives the same ~2.9 us window. 256 bins gives 86 kHz bins but an ~11.6 us window, so ~4 columns | Medium-low (firmware-paced, irregular delivery) |
| 5 | ath11k spectral (IPQ8074/IPQ6018/IPQ5018/QCN9074: Xiaomi AX3600/AX9000, Dynalink DL-WRX36, Linksys MX4200/MX5300, …) | Down to 32 bins (16 in-band), so a shorter FFT window. 32-bit timestamp. DBR ring | Possibly better time resolution, but the rate is unmeasured and the period is hard-coded (224) in the driver | Low (unknown) |
| 6 | DFS radar pulse detector (ath9k/ath10k) | Per-pulse width in 0.8 us units plus TSF in us | Not an image. An FM carrier has a constant envelope, so it makes no pulses. A trick with the channel edge could give H-sync timestamps | Low, auxiliary at best |
| 7 | CCA/busy counters (`iw survey`), per-packet RSSI | ms-scale counters; RSSI only for decoded frames | Useless for video (presence detection only) | — |
| 8 | Broadcom routers (ASUS RT-AC86U and similar), mt76 "spectral" | Nexmon gives CSI only on decoded frames. Upstream mt76 has no spectral scan | Dead end, except the MediaTek ICAP raw-IQ path in rows 1 and 2 | — |

**Honest verdict:** Real watchable video from a router needs a **raw-IQ path**. Today that means the W1700K ISP gateway (MT7996), which covers 5658 MHz directly, or an MT7981 router if its tuning can be pushed above 5.3 GHz. Spectral-scan routers (ath9k/ath10k) can only make a **~20-column "silhouette" still image** of a static scene with clever equivalent-time folding, or a live motion/sync detector. The hard limit there is the ~2.9 us FFT window. The report rate is not what limits it.

---

## 1. Spectral scan internals (from driver source)

### ath9k (AR92xx, AR93xx/AR95xx)
- Control is through debugfs `spectral_scan_ctl`: `disable | background | manual | chanscan | trigger`. Data comes from the relayfs `spectral_scan0` as binary TLV. Background mode "returns samples endlessly whenever the hardware is not busy sending/receiving" ([kernel docs](https://wireless.docs.kernel.org/en/latest/en/users/drivers/ath9k/spectral_scan.html)).
- Parameters, with ranges from `common-spectral.c`:
  - `fft_period` 0-15: the PHY hands an FFT to the MAC every (fft_period+1)×4 us. 0 means 4 us, a theoretical ceiling of **250,000 FFT/s**.
  - `period` 0-255: period×256×Tclk, with Tclk 44 MHz (HT20) or 88 MHz (HT40).
  - `count` 0-255: 0 means endless on AR93xx.
  - `short_repeat` 0/1: 4 us vs 204 us dwell.
- Sample struct `fft_sample_ht20` (from `spectral_common.h`): `max_exp, freq, rssi, noise, max_magnitude(12b), max_index(6b), bitmap_weight, tsf(u64), data[56]`. That is 76 bytes with the TLV. HT40: 128 bins, plus separate lower/upper `max_index`, `max_magnitude` and RSSI.
- **Bin width.** FFT_eval maps HT20 as 22 MHz / 64 bins = **343.75 kHz** (`fft_eval_bin_freq(freq, 22.0, 64, …)`). Papers quote 312.5 kHz, the OFDM subcarrier spacing ([Airshark](https://conferences.sigcomm.org/imc/2011/docs/p137.pdf)). Either way it is 64 points over about 20-22 MHz, so **the FFT window is about 2.9-3.2 us**. HT20 shows 56 bins (≈17.5-19.3 MHz). HT40 shows 128 bins over ≈40-44 MHz at the same bin width.
- **TSF caveat, from source.** `ath_cmn_process_fft(..., rx_status->mactime)` (`recv.c`) passes one TSF per PHY-error frame. Every FFT in a multi-FFT AR93xx report gets **the same TSF**, so intra-burst timing must be reconstructed as index×(fft_period+1)×4 us. That only works if no FFTs were dropped inside the burst.
- Drops: when the relay is full, the driver logs "FFT report ignored, no space left on output buffers". The relay is 256 × 1024 B = 256 KiB per CPU, which is only ~45 ms of buffering at 5.6 MB/s. Samples that fail the magnitude/index check are discarded.
- **Measured rates (the important reality check):**
  - AR9280: minimum inter-sample time **116 us**, median 122 us, 75th percentile 147 us, max 4.94 ms. Airshark ran at ≈2.5k samples/s with channel hopping, ≈8.6k/s at best dwelling on one channel ([Airshark Table 2](https://conferences.sigcomm.org/imc/2011/docs/p137.pdf)).
  - AR928x/QCA988x: "rate of up to 50 kHz". Most intervals are under 75 us, but **20% arrive later**, so delivery is irregular and needs timestamp resampling ([OfdmFi, arXiv 1912.04093](https://arxiv.org/pdf/1912.04093) §VI).
  - AR93xx with fft_period=0, short_repeat=0, period=0: a user expected 51 FFT per 204 us burst but got about **15**, roughly 73k/s ([vswr1 blog comments](https://vswr1.wordpress.com/2013/09/11/fooling-around-with-atheros-spectral-scan-in-ath9k/)).
  - Working range: **~8k-70k reports/s, irregular**, nowhere near 250k/s.

### ath10k (QCA988x, QCA99x0, QCA9984/9888, QCA4019)
- Debugfs `spectral_count` and `spectral_bins` (64/128/256), plus `spectral_scan_ctl`. The relay is 1140 B × 2500 sub-buffers.
- Firmware WMI defaults: `period 35, priority 1, fft_size 7, init_delay 80, rpt_mode 2, bin_scale 1` (`wmi.h`). The driver doesn't expose period; changing it needs a one-line patch.
- Sample struct `fft_sample_ath10k`: `chan_width_mhz, freq1, freq2, noise, max_magnitude, total_gain_db, base_pwr_db, tsf(u64), max_index(s8, signed offset from DC), rssi, relpwr_db, avgpwr_db, max_exp, data[]`.
- Reported widths are scaled to 22/44/88 MHz, because the sampled band is about 110% of nominal ([ath10k spectral patch](https://ath10k.infradead.narkive.com/qDbeegNN/patch-0-2-ath10k-spectral-scan-support)). Bin width:
  - 20 MHz: 64 bins ≈ 344 kHz, 256 bins ≈ 86 kHz (OfdmFi quotes 78.125 kHz).
  - 80 MHz: 256 bins ≈ 344 kHz over 88 MHz. 64 bins at 80 MHz is rejected as bogus.
- Count is ignored in HT20/HT40 (samples keep flowing), which actually helps here.
- Interesting firmware option in the `wmi.h` comment: **`rpt_mode 1` = "2-dword summary of metrics for each completed FFT"**, with no bins. That is peak index plus magnitude only, exactly what a discriminator needs, and possibly at a higher rate. The upstream parser expects bins, so this would need a driver patch. Untested.
- Measured rate: "up to 50 kHz", irregular (OfdmFi).

### ath11k (IPQ8074/IPQ6018: max 512 bins; QCN9074/IPQ5018: max 1024 bins; QCA6390/WCN6855: no spectral)
- `ATH11K_SPECTRAL_MIN_BINS 32`, giving 16 in-band bins at minimum, so the window is about half of ath9k's. `SCAN_COUNT_MAX 4095`. Period hard-coded to `ATH11K_WMI_SPECTRAL_PERIOD_DEFAULT 224`. The timestamp is **32-bit**.
- The relay is sized for 41 channels × 70 samples. Data arrives through the direct-buffer-ring (DBR).
- I found no rate measurements.

### mt76 (MediaTek)
- There is no spectral-scan interface upstream. MediaTek's high-value feature is the **ICAP raw IQ capture** block, used by `openwrt-one-sdr` (MT7981) and `w1700k-sdr` (MT7996). See section 2.

### Broadcom routers
- No public receive raw-IQ or spectral FFT path. Nexmon on bcm4366c0 (ASUS RT-AC86U) gives CSI only for decoded 802.11 frames ([nexmon_csi](https://github.com/seemoo-lab/nexmon_csi)). Broadcom's raw-IQ work is transmit-only (Nexmon SDR). Dead end for this target.

## 2. Raw-IQ routers: the only path to real video

### Gemtek W1700K / W1700K2 (Quantum Fiber ISP gateway, MT7996 + MT7976 + 2× MT7977, Airoha AN7581, 10 GbE): [h0m3us3r/w1700k-sdr](https://github.com/h0m3us3r/w1700k-sdr)
- **Tuning:** LO 4.647-7.509 / 4.707-7.576 GHz, steps of about 12-14 Hz, ~1 ms retune. **5658 MHz is covered directly.**
- **Rates:** 40/80/160/320 Msps, 14-bit native. Analog filter 20-320 MHz. AGC or manual LNA/BB gain.
- **Streaming:** continuous into a 1 GiB DRAM ring. The host marks gaps.
- **Link speeds:**
  - 5 Gb/s: 160 Msps lossless (measured).
  - 1 Gb/s: "40 Msps at 16 bits" (arithmetic only, not tested).
  - A 5 GbE RTL8159 USB adapter costs about $80.
- **Software:** SoapySDR driver (`driver=w1700k`), so GNU Radio / SDR++ style pipelines apply.
- **Install and risk:**
  - The first install needs a 3.3 V USB serial console. `init/install` backs up the NAND and `init/restore` returns the unit to stock.
  - The project warns that undocumented register access can hang the SoC until a power cycle.
  - Some W1700K2 units use a W25N04LV NAND, which is untested and blocked by default.
- **Host:** Linux. A Mac would need a Linux VM or container with a fast NIC, or a port of the host tools. Not verified on macOS.
- **Video math at 40 Msps:**
  - 20 MHz of passband is enough for most of the 18 MHz signal (80 Msps is safer).
  - 40e6 × 52.6 us = 2104 samples per active line, so the picture is bandwidth-limited NTSC.
  - Live at 59.94 fields/s with a standard quadrature FM discriminator, then de-emphasis, sync separation and line/field timing.
- **Caveat:** it is an ISP-supplied gateway that is hard to find outside the US. Commenters paid about €110 used ([rtl-sdr.com](https://www.rtl-sdr.com/turning-a-wi-fi-7-router-into-a-320-msps-sdr/), [CNX](https://cnx-software.com/2026/10/16/w1700k-sdr-turns-a-wi-fi-7-router-into-a-320-msps-software-defined-radio-receiver)). It is unlikely to already be in a typical house unless the ISP is Quantum Fiber. Other MT7996 boards (BPI-R4, GL.iNet Flint 4) are unconfirmed.

### OpenWrt One (MT7981B + MT7976, 2.5 GbE): [alphafox02/openwrt-one-sdr](https://github.com/alphafox02/openwrt-one-sdr)
- **Rates and streaming:**
  - 40 Msps complex, 14-bit, as Ci16 or Ci8 in VITA-49 UDP sent from a kernel worker.
  - Ci8 at 40 Msps is about 640 Mb/s, so it fits a 1 GbE port.
  - "Bounded runs pass, indefinite continuity unproven."
- **Tuning:**
  - 2.4 GHz centres 2422-2462 MHz.
  - **5 GHz: only 5190/5230 MHz (U-NII-1). "Higher 5 GHz channels are DFS/regulatory-gated through the Wi-Fi stack."**
  - The RF test STARTRX command takes `CHNL_FREQ` in kHz ([live-capture recipe](https://raw.githubusercontent.com/alphafox02/openwrt-one-sdr/main/docs/live-capture-recipe.md)), so tuning to 5660000 or 5745000 kHz might work. **Untested; this is the key experiment.** U-NII-3 (5745-5825 MHz) is non-DFS in the US, and the transmitter can sit exactly there.
- **Firmware:** patches the stock WM firmware on the device (nds32 toolchain build) and the mt76 driver. Guarded boot drops back to stock after an unclean run. Retuning takes about 25 s (radio reload).
- **Other routers:** Xiaomi AX3000T, GL.iNet GL-MT3000 (Beryl AX), Cudy WR3000/TR3000 and Routerich AX3000 use the same MT7981B + MT7976 silicon and OpenWrt firmware blob. The CSI-extraction mt76 patches were tested on the AX3000T ([OpenWrt forum](https://forum.openwrt.org/t/csi-extraction-for-mediatek-based-wi-fi-chipsets/244703)). **ICAP raw IQ has not been reported on any of them.** A cheap (~$30-60) and plausible port, with real risk.

### related raw-IQ precedents outside routers
- [djObsidian/wifi-sdr](https://github.com/djObsidian/wifi-sdr) lists Wi-Fi chips with raw IQ: RTL8822BU 5160-5885 MHz at 40 Msps, MT7921AU, RTL8922AE 4900-7115 MHz, and ESP32-C5 5150-5895 MHz.
- **C5VRX** (ESP32-C5) already does real-time 5.8 GHz analog FPV to CVBS ([README](https://raw.githubusercontent.com/Twotoz/C5VRX/main/README.md)).
- **fpv-snowcatcher** receives 5.8 GHz analog FPV on **macOS** with an RTL8812BU USB adapter ([GitHub](https://github.com/Astro-Pete/fpv-snowcatcher)).
- These are probably simpler than any router route.

## 3. The spectral "peak-bin FM discriminator": numbers

The idea is f_inst(t) ≈ f_c + (max_index + interpolation) × Δbin for each FFT report, with the report's time from the TSF.

**Frequency/grey resolution**
- Δbin ≈ 344 kHz (ath9k/ath10k-64), 86 kHz (ath10k-256), or ~690 kHz (ath11k-32).
- If sync-tip to peak-white swings 6-10 MHz (Carson: 18 MHz ≈ 2(Δf + 4.2 MHz), so Δf ≈ 4.8 MHz peak), that gives **~17-29 raw grey levels** (≈4-5 bits).
- Interpolation helps. A 3-point parabolic or Gaussian fit on the log-magnitudes of the peak and its neighbours, or a centroid, using 8-bit bins plus `max_exp` at high SNR (we have 30-60 dB), can plausibly reach 1/4-1/8 bin, so **~60-150 levels**.
- What limits it is window smearing, not SNR: within one window the carrier moves, so the spectrum is a smeared chirp rather than a tone.
- The 6.5 MHz audio subcarrier and pre-emphasis add spread. In the end the brightness estimate is the window's dominant frequency.

**Horizontal resolution (the real limit)**
- The FFT integrates over about 2.9-3.2 us, like a boxcar with its first null near 330 kHz of video frequency.
- 52.6 us / 2.9 us ≈ **18 independent columns per line, whatever the report rate.**
- ath10k-256 at 20 MHz has a ~11.6 us window, so ≈4.5 columns. ath11k-32 has about 1.45 us, ~36 columns, but coarse bins and an unknown rate.
- Equivalent-time folding with random sub-us offsets plus deconvolution might push ath9k to about 25-35 columns, with noise. No better.

**Live (no accumulation)**
- 8.6k/s works out to about 0.55 reports per line; 50k/s to about 3.2 per line; 73k/s to about 4.6 per line. Even the theoretical 250k/s is only ~16 per line, 13 of them in the active line.
- Live output is about 3-5 columns × 262 lines at 59.94 fields/s, or a full-field 18×240 image only every ~0.1-0.5 s. The irregular timing leaves holes.
- Good enough for moving blobs or checking sync and presence. Not a picture.

**Equivalent-time still image (static scene)**
- Fold the timestamps modulo the frame period: 2 fields, 525 lines, 33.3667 ms.
- The line period has to be estimated to sub-ppm accuracy. The transmitter crystal is ±20-50 ppm, and a 1 us column over 5 s needs 0.2 ppm. Do it by maximising sync-tip contrast in the folded data, a 1-D search plus a linear drift term between the TSF crystal and the transmitter crystal. Also detect field parity from the vertical-sync/equalising pattern.
- Grid of 18-20 columns × 480 lines is about 9.6k cells. At 4 samples per cell that's ≈40k reports, so **≈5 s at 8.6k/s or ≈0.8 s at 50k/s**. At 240 lines (one field) it takes half as long.
- **Result: an ~20×240-480 grey "silhouette" still in 1-5 s.** With shot-to-shot timing jitter and deconvolution, maybe ~30×480.
- Shared-TSF bursts (ath9k AR93xx) need intra-burst index × 4 us reconstruction. If FFTs are dropped inside a burst, the timing gets ambiguous. Use short_repeat=1 (one FFT per frame, each with its own TSF), or ath10k (TSF per phyerr).

**Channel placement**
- Option 1: HT20 on channel 132 (5660 MHz) with the transmitter at 5658. That is a DFS channel: monitor/receive is passive, but check that OpenWrt/regdb allows a monitor interface there.
- Option 2: retune the transmitter to 5745, 5765, 5785, 5805 or 5825 MHz and use the matching non-DFS U-NII-3 channel. Neighbouring Wi-Fi will then be there too, but at 1-30 m the FM carrier will dominate.
- Option 3: HT40 (128 bins, ~40-44 MHz) gives margin for the full 18 MHz plus drift. Remember that HT40 reports lower and upper halves with separate max_index values.
- An 18 MHz signal in a 17.5-19.3 MHz HT20 view is marginal: the peaks of the white excursion may fall off the edge.

## 4. Other router features
- **DFS radar detector (ath9k `dfs.c`):**
  - Per pulse it reports the duration in 0.8 us units (8000/11 ns in fast clock), RSSI (primary/extension) and the TSF in us.
  - A constant-envelope FM carrier makes **no pulses**.
  - Edge trick: put a 20 MHz sub-channel edge at the sync-tip frequency. The in-band energy then pulses for ~4.7 us every 63.6 us, so pulse events would mark H-sync. A patched driver could log them as a timing reference for spectral folding.
  - Practically fragile: it would flood the DFS pipeline at 15.7 k pulses/s, and the pattern detector would drop them (only the raw events are useful). AR9130+ also attach FFTs to long radar pulses, which is used for chirp detection.
- **CCA/busy/survey counters** (`iw dev survey dump`): cumulative ms counters polled at ~10-100 Hz, so far too slow.
- **Per-packet RSSI** only exists for decoded frames. The FM carrier is never decoded.
- **Qualcomm "ADC capture"/BB capture:** nothing public for ath9k/10k/11k. CSI tools (Atheros CSI Tool on AR9580) give CSI only on received packets.

## 5. Practical notes
- **ath9k 5 GHz routers likely to be in a drawer:**
  - TP-Link TL-WDR3600 / TL-WDR4300 (AR9344 plus **AR9580** 5 GHz).
  - Netgear WNDR3700 v1/v2 and WNDR3800 (AR9220 5 GHz), WNDR3700v4 / WNDR4300 (AR9580).
  - Buffalo WZR-HP-AG300H.
  - Ubiquiti gear (airView is itself based on spectral scan).
  - Note: 8 MB-flash/64 MB-RAM AR9344 units are near end-of-life for current OpenWrt. 23.05/24.10 still build ath79 for WDR4300 (128 MB RAM).
- **ath10k:** Archer C7 v2-v5 (QCA9880/QCA9886), Netgear R7800 (QCA9984), Linksys EA8500 (QCA9980), Google WiFi and EA6350v3 (IPQ4019, `qca4019` has spectral), ASUS RT-AC58U.
- **Kernel config:** spectral is **not in stock OpenWrt images**. Build from the buildroot with `PACKAGE_ATH_DEBUG` and `PACKAGE_ATH_SPECTRAL` ("Atheros spectral scan", under kmod-ath). It cannot be added as a package later ([OpenWrt forum](https://forum.openwrt.org/t/spectral-scan-not-working-on-18-06/24939), [commit](https://lists.infradead.org/pipermail/lede-commits/2018-January/005699.html)). ath10k-ct also supports spectral.
- **Usage:**
  ```
  iw phy phy1 interface add mon0 type monitor
  ip link set mon0 up
  iw dev mon0 set freq 5660 HT20        # or HT40+
  echo 0 > .../ath9k/spectral_fft_period
  echo 1 > .../spectral_short_repeat
  echo 0 > .../spectral_period
  echo background > .../spectral_scan_ctl
  echo trigger > .../spectral_scan_ctl
  cat .../spectral_scan0 | nc <mac> 9999
  ```
- **Throughput to the Mac:** 76 B/sample × 70k/s ≈ 5.3 MB/s.
  - SSH (dropbear) on a 560 MHz MIPS 74Kc manages about 2-5 MB/s, which is marginal. Use plain `nc` on a wired LAN.
  - Better: a tiny C filter on the router that emits only (tsf, max_index, 3 neighbour bins, rssi), ≈16 B/sample, about 1 MB/s.
  - The relay buffer holds only ~45 ms, so the reader must never stall.
- **Bricking risk:**
  - ath79 sysupgrade/TFTP recovery is well trodden; the TL-WDR4300 has TFTP recovery and a serial header.
  - MT7981 routers have U-Boot recovery, and the OpenWrt One has NOR+NAND dual boot.
  - W1700K needs serial for the first install, with NAND caveats.
  - Firmware patching (MediaTek) can hang the radio, but the projects report it recovers after a power cycle.
- **Legality:** receive only, no transmission needed. The MediaTek SDR projects hold transmit disabled during capture.

## Sources
- ath9k spectral docs: https://wireless.docs.kernel.org/en/latest/en/users/drivers/ath9k/spectral_scan.html
- ath10k spectral docs: https://wireless.docs.kernel.org/en/latest/en/users/drivers/ath10k/spectral.html
- Driver source (torvalds/linux master): ath/spectral_common.h, ath9k/common-spectral.c, ath9k/ar9003_phy.c, ath9k/recv.c, ath9k/dfs.c, ath10k/spectral.c, ath10k/wmi.h, ath10k/core.c, ath11k/spectral.c, ath11k/wmi.h, ath11k/core.c
- FFT_eval (bin mapping 22 MHz/64): https://github.com/simonwunderlich/FFT_eval
- Airshark, IMC 2011 (AR9280 inter-sample 116 us minimum; ~2.5k/s): https://conferences.sigcomm.org/imc/2011/docs/p137.pdf
- OfdmFi (ath9k/ath10k up to 50 kHz, irregular): https://arxiv.org/pdf/1912.04093
- vswr1 blog and comments (AR93xx ~15 of 51 FFT per 204 us): https://vswr1.wordpress.com/2013/09/11/fooling-around-with-atheros-spectral-scan-in-ath9k/
- ath10k spectral patch thread (110% bandwidth, count issue): https://ath10k.infradead.narkive.com/qDbeegNN/patch-0-2-ath10k-spectral-scan-support
- w1700k-sdr: https://github.com/h0m3us3r/w1700k-sdr ; rtl-sdr.com coverage: https://www.rtl-sdr.com/turning-a-wi-fi-7-router-into-a-320-msps-sdr/
- openwrt-one-sdr: https://github.com/alphafox02/openwrt-one-sdr
- wifi-sdr chip list: https://github.com/djObsidian/wifi-sdr
- OpenWrt spectral config: https://forum.openwrt.org/t/spectral-scan-not-working-on-18-06/24939 ; https://lists.infradead.org/pipermail/lede-commits/2018-January/005699.html
- MT7981 CSI patches (AX3000T): https://forum.openwrt.org/t/csi-extraction-for-mediatek-based-wi-fi-chipsets/244703
- nexmon_csi: https://github.com/seemoo-lab/nexmon_csi
