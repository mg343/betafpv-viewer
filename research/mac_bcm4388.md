# Raw IQ from the MacBook BCM4388 Wi-Fi chip — feasibility findings

_research/analysis from 12/26 on this repo's M4 Pro macbook: read-only look at the firmware files on disk + web research. nothing patched, loaded or bypassed. this is a write-up of why its a dead end, not a how-to._


Target: raw baseband IQ (≥~10 MS/s, continuous or long bursts) at 5.6–5.9 GHz, to
demodulate an analog FM video (VTX) signal. Chip: Broadcom BCM4388 (Apple "mriya"
module), firmware `wl0: Feb 2 2026 version 23.50.20.0.41.51.208`. macOS 26, SIP
enabled, no sudo.

**Bottom line up front:** The *silicon can do it* — the firmware contains Broadcom's
`sample_collect` ADC-capture engine that emits raw int16 I/Q, and the exact same engine
is what the Raspberry-Pi-5 BCM43455 "Wi-Fi SDR" project exploits. But on THIS Mac the
path is blocked at **two independent layers**: (1) macOS exposes no way for user space to
send an arbitrary Broadcom iovar to the chip, and (2) the BCM4388 runs **Apple-signed
firmware that the chip verifies**, so you cannot load a patched/manufacturing image the
way the Pi project does. A raw-sample path is **not plausible on this machine** without
building a signed-firmware-loading driver stack that does not exist for M4 on any OS —
and even disabling SIP does not get you there. Detail below.

---

## 1. Firmware analysis

Files in `/usr/share/firmware/wifi/C-4388__s-C0/` (hundreds of per-SKU symlinks;
`mriya.*` is this machine's module, a symlink set onto the shared `tokara`/board blobs):

| file | size | what it is |
|------|------|-----------|
| `tokara.trx` (← `mriya.trx`, `amami.trx`, …) | 2,252,957 B (~2.15 MB) | the RAM firmware image |
| `tokara.sig` (← `mriya.sig`) | 204 B | detached signature blob |
| `mriya.man` / `amami.man` / … | 136 B each | per-image manifest (hashes) |
| `amami.clmb` | 68,047 B | CLM blob (regulatory/rate limits) |
| `amami.txcb` | 1,039 B | TxCal blob |
| `amami.pcfb` | 300 B | PHY cal blob |
| `P-mriya_M-WLMT_V-{a,u}__m-4.{3,5,7}.txt` | ~ | NVRAM text (board tunables) |

**TRX format:** Not a classic Broadcom TRX — no `HDR0` (0x30524448) magic. First bytes
are `3d f2 b8 ba 16 f2 c6 ba …` (a 32-byte block repeated at 0x00 and 0x20, then zeros):
an Apple/Broadcom code image, **not compressed and not encrypted** — `strings` reads the
body fine (13,155 strings), so no decryption is needed to analyze it; the signature is
*detached* in the `.sig`.

**Signature / manifest are TLV blobs, verified by the chip.** Both `.man` and `.sig`
share a header `03 00 | c8 00 (=200) | 28 00 …` then TLV records: a `06 00 20 00` →
32-byte field (SHA-256) and, in the `.sig`, a `01 00 40 00` → 64-byte field (an ECDSA
P-256 r‖s signature). This is Broadcom's "fwsign"/Apple signed-firmware scheme. The 2026
Linux `brcmfmac` BCM4388 series adds a patch literally titled **"Load signed PCIe firmware
images"** — confirming the host must hand the chip the firmware *and* its signature, and
the chip's secure-boot ROM validates it before running. (Older chips — BCM4339/43455/4358
— are *not* signed; Quarkslab notes their RAM firmware integrity is only a CRC32. That gap
is exactly why Nexmon exists for those chips and **not** for BCM4387/4388.)

**Sample-capture features present in the firmware (grep of `trx_strings.txt`):**
- `sample_collect_buf_sz` — the capture-buffer size tunable
- `phy_rxiqest_sweep`, `rxiqen`, `rxiqgsen`, `enable_ppkt_rxiq`, `ppkt_rxiq_bw` — RX IQ estimation
- `phy_tx_tone`, `phy_txlo_tone`, `phy_tx_tone_amp` — TX tone generators
- `Manufacturing.test`, `gpaio`, TSSI (`tssi*`), `low_adc_rate_en`, many `*_adc_clk_*` PHY clocks
- NVRAM (`P-mriya…V-a…4.7.txt`) has `enable_ppkt_rxiq=1`, `ppkt_rxiq_bw=12`,
  `low_adc_rate_en=1`, `devid=0x4434`, `boardtype=0x0a76`, `sromrev=11`.

So the ADC-capture engine and its PHY plumbing are compiled into *production* firmware
(not stripped). The capture produces raw I/Q: the Broadcom `wlioctl.h` structs
`wl_samplecollect_args_t` (fields `trigger`, `timeout`, `mode`, `pre_dur`, `post_dur`,
`downsamp`, `be_deaf`, `agc`, `filter`, `nsamps`, `module_sel1/2`, `cores`) and
`wl_sampledata` with `WL_SAMPLEDATA_T_VERSION_SPEC_AN = 2 → "unpacked sample data,
int16 {(I,Q),Core(0..N)}"`. That is literally interleaved int16 IQ per antenna core.

---

## 2. Host path to iovars on macOS — there is none exposed

The driver stack is the modern DriverKit one: `AppleBCMWLANCore` / `AppleBCMWLANBusInterfacePCIe`
(seen in ioreg, id 0x100000f44) over `IO80211FamilyV2`. There is **no `wl`/`dhdutil`/`nexutil`**
equivalent on macOS, and nothing on disk (`which wl` → not found).

Surfaces checked for a raw-iovar / debug-command passthrough:
- **CoreWLAN `CWInterface` (175 methods, `methods.txt`)** — association, scan, channel,
  stats, `powerDebugInfo`. No `iovar`/`ioctl`/`driverCommand`/`rawCommand`/`dump` entry.
- **CoreWiFi `CWFInterface` (`cwf_methods.txt`)** — richer, but still no iovar passthrough.
  Notable: `performSensingWithParameters:` (Wi-Fi *sensing* / coarse CSI, **not** raw IQ)
  and `dumpLogs:` (text logs). Nothing that hands a byte buffer to the chip.
- **`Apple80211.framework`** (present) + `airportd` use the legacy `APPLE80211_IOC_*`
  ioctl enum. The opcodes that appear are feature-specific (RANGING, AWDL_PEER_TRAFFIC,
  LEAKY_AP_SSID_STATS, TRAP_INFO, DPS_SYMPTOMS…). This enum is a **fixed, curated list** —
  there is no generic "send Broadcom iovar" opcode, and `sample_collect` is not among them.
  Each setter already needs **root + a `com.apple.wifi.*` / `com.apple.private.*`
  entitlement**; without sudo even these are closed.
- **`wdutil`** — diagnostics/`diagnose`/`dump` only (and wants sudo); no iovar, no sample.
- **IOKit user client** — the AppleBCMWLAN nub's user client is for Apple's own
  framework; its external methods are undocumented and gated by entitlement + code signing.
  An unprivileged, unentitled process cannot open a privileged selector on it.

**Harmless read-only calls that DO work** (what the tools in `rf/`
already use) give only *energy/quality scalars*, never samples: CoreWLAN `rssi`,
`noiseMeasurement`, `aggregateNoise`, `CCA`, `wlanChannel`; and IOReport counters on
`AppleBCMWLAN*` — per-channel "CCA %" and "Noise", "Rx CRS glitches", "OFDM Desense".
`vtxsense.m`/`sniff.sh` already squeeze these for coarse 5.8 GHz energy detection. That is
the ceiling of the unprivileged host path — kHz-rate scalars, not MS/s IQ.

---

## 3. Web research

- **Broadcom `sample_collect` iovar** — real and long-standing in Broadcom/Cypress `wl`
  trees (`wlu.c` `wl_sample_collect`, structs in `wlioctl.h`, see §1). On Linux/Android
  it's driven via `wl`/`dhdutil` iovars; output is int16 IQ per core. Production Apple
  firmware *keeps* the engine (confirmed by strings), but reaching it needs iovar access.
- **Pi-5 BCM43455 "Wi-Fi SDR" (TheOddSock `pi5-wifi-sdr`, covered by rtl-sdr.com)** —
  the direct template. It repurposes the chip's **diagnostic/sample-collect** path:
  - *Snapshot mode:* **stock driver + manufacturing-test firmware → 16,000-sample bursts
    at 20 or 80 MSPS.** Enough to decode a BLE packet and to map LO tuning across
    **4748–6474 MHz** (covers our 5.6–5.9 GHz) and 2220–3001 MHz. This is a direct raw-IQ
    read of the ADC.
  - *Continuous mode:* needs **patched firmware + modified `brcmfmac`**, and then the
    SDIO bus caps it at ~**833 kSPS (2.4 G) / 769 kSPS (5 G)** — i.e. continuous is slow;
    the fast captures are the 16k bursts.
  - Wi-Fi is suspended during capture; uncalibrated; fixed-frequency.
  - **Why it works on the Pi and not here:** BCM43455c0 accepts freely-loaded
    manufacturing/patched firmware (no signature enforcement), and Linux `brcmfmac`/`nexutil`
    lets user space send the `sample_collect` iovar. Both are absent on the Mac.
- **Asahi Linux on Apple Silicon / M4** — M4 Wi-Fi is **not supported**. Asahi's M4 feature
  page lists Wi-Fi as out-of-tree "linux-asahi" only, and in practice M4 bring-up is still
  incomplete. The 2026 `brcmfmac` **BCM4388** series (Michael Reeves; LWN 1096795) was
  tested on an **M3** Air (J613), does basic STA only, 6 GHz deferred, and explicitly adds
  **signed-firmware loading**. So even under Linux you (a) have no M4 support and (b) would
  still face signed firmware — Linux `brcmfmac` does **not** let you load an arbitrary
  unsigned image on these chips; it loads the signed blob extracted from macOS as-is.
- **Nexmon** — supports BCM4339/43455c0/43430/4358/4366 etc.; **no BCM4387/4388 target
  exists**, precisely because those Apple chips enforce signed firmware. No public tool
  patches BCM4388 firmware.
- **Apple firmware signing** — firmware is "not redistributable," renamed-not-modified per
  board/SKU, and shipped with a detached `.sig` + `.man`; the kernel patch "Load signed
  PCIe firmware images" confirms the chip ingests signature+manifest. Consistent with the
  204-byte ECDSA-P256-shaped `.sig` and 136-byte hash manifest on disk.

---

## 4. Verdict

**(a) Without disabling security: NOT plausible.** There is no exposed iovar/ioctl path
from user space to the chip's `sample_collect` engine on macOS, at any privilege level —
the `APPLE80211_IOC_*` enum has no generic-iovar or sample opcode, and CoreWLAN/CoreWiFi
expose none. The best achievable is the existing coarse energy/CCA/noise sensing (kHz-rate
scalars), which cannot demodulate FM video. Wi-Fi *sensing* (`performSensingWithParameters:`)
yields coarse CSI, not ~10 MS/s IQ.

**(b) With reduced security: still NOT plausible.** Turning off SIP doesn't change the two blockers: there is still no host driver on macOS that sends the `sample_collect` iovar, and the chip only boots Apple-signed firmware, so a patched/manufacturing image like the Pi 5 hack uses can't be loaded (nobody but Apple has the key). Linux `brcmfmac` is the only other codebase that speaks to this chip, and it doesn't support M4 (on M3 its STA only, loading the signed blob unmodified).

**Conclusion:** the Mac's BCM4388 is a coarse channel-energy sensor only (per-channel CCA/noise, which `rf/vtxsense.m` already uses to detect the VTX). It is never going to be an IQ or video source. The receiver has to be external: an RTL8812BU USB dongle, a household MT7921/MT7922 card, or a real SDR (see the README section "receiving the vtx with commodity radios").

## Sources
- pi5-wifi-sdr (BCM43455 sample-collect SDR): https://github.com/TheOddSock/pi5-wifi-sdr , https://www.rtl-sdr.com/turning-the-raspberry-pi-5s-onboard-bcm43455-wi-fi-chip-into-a-receive-only-sdr/
- Nexmon (supported chips, no 4387/4388): https://github.com/seemoo-lab/nexmon
- brcmfmac BCM4388 series incl. "Load signed PCIe firmware images": https://lwn.net/Articles/1096795/
- Asahi Linux (M4 feature page): https://asahilinux.org/
