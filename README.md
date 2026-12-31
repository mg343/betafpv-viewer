# betafpv_viewer

getting the camera feed off a betafpv air65 II (tiny whoop) onto a computer, and onto an android phone in a headset. not flying fpv, just want the video.

**it works (12/28).** the whole chain runs: raw 5.8 GHz FM off the drone -> a $20 usb wifi dongle used as an sdr -> ntsc decode -> picture on the mac. our own decoder `rx/fmvideo.py` pulls clean frames (below); snowcatcher's `live` gives the real-time colour view.

![decoded air65 camera feed, in colour](rx/first_light_color.png)

_a frame straight out of our own `rx/fmvideo.py` (`--color`), off the live vtx. the osd reads R1 / AIR65 F / 3.50V / HOR. ([grayscale/luma version](rx/first_light.png))_

how it works, start to finish:
- the video only exists as analog FM at 5.8 GHz (R1, 5658 MHz). usb is serial only and the fc never has the pixels, so usb alone cant do it
- way in = a cheap usb wifi dongle (TP-Link Archer T4U V3, RTL8812BU) used as an sdr: it exposes raw iq, software demods it to ntsc. **arrived + brought up: usb 3, 0 dropped banks, decodes the live feed** (`rx/`, start w/ `rx/BRINGUP.md`)
- two decoders: snowcatcher `live` for the real-time colour picture, our own `rx/fmvideo.py` for grabbing + understanding frames end to end
- headset: android phone running fpvDROID goggles mode in a printed universal phone goggle (`goggles/`, designed, not printed yet)
- the mac's own wifi can detect the vtx (`rf/`) but cant give iq
- backup w/ no rf at all: bodge wire cam -> stm32 adc (`camcap/`). designed, nothing flashed

## hardware
- drone: betafpv air65 II, board = BetaFPV Matrix 1S 5IN1 II AIO
- betaflight target BETAFPVG473_V2, STM32G474 @ 168MHz, BMI270 gyro/acc, AT7456E (MAX7456 clone) osd on SPI2, 16MB spi flash
- vtx = SmartAudio on UART2, CRSF rx on UART3
- fw: Betaflight 2026.6.0-alpha (e92c10887), MSP API 1.48, craft name "AIR65 F"
- laptop: macbook, wifi chip is broadcom BCM4388
- full cli dump (version/status/vcd/vtx/serial/resource/dump) in `data/cli_dump.txt`, made w/ `msp/cli.py`

## usb
- plugging it in only gives a CDC serial port: VID 0x0483 PID 0x5740, "Betaflight _ BETAFPVG473_V2"
- no UVC, macos doesnt see a new camera
- so the only thing on usb is the betaflight serial (cli + MSP)

## video path
fully analog:

```
camera CVBS -> AT7456E/MAX7456 (overlays osd chars) -> vtx (FM) -> 5.8GHz
```

the stm32 just writes osd characters to the max7456 over spi. it never digitizes the video, so theres no frame buffer anywhere the fc can read.

## msp (whats readable over usb)
scripts in `msp/`, all read only. `msp.py` is a tiny v1/v2 client, the rest import it. outputs next to each script (`*_out.txt`).

- `idle.py`: fc sends **0 bytes** in 15s unless asked. nothing streams on its own
- `query.py`: pokes ~45 msp cmds. useful ones:
  - VTX_CONFIG: devtype=3 (smartaudio) band=5 ch=1 (R1) freq=5658 power=1 ready=1
  - OSD_CONFIG video_system=2 (NTSC), OSD_CANVAS 30x13
  - OSD_CHAR_READ (86), CAMERA_CONTROL (98), DISPLAYPORT (182) -> unsupported (`!` reply) in this build
  - RAW_IMU @ **99.9 Hz** req/resp
- `bw.py`: throughput. fc answers ~100 msgs/s max (`serial_update_rate_hz = 100`), pipelining doesnt help

| what | rate |
|---|---|
| ATTITUDE loop | 99.9 req/s, 1199 B/s |
| OSD_CONFIG loop (239B reply) | 99.9 req/s, 24473 B/s |
| DATAFLASH_READ 4KB, 1 at a time | 18.7 req/s, 76910 B/s |
| DATAFLASH_READ 4KB, 10 in flight | **98960 B/s (792 kbit/s)** |

so best case ~99 KB/s out of the fc. for comparison:
- raw NTSC 720x480 yuv422 30fps = ~20.7 MB/s -> ~210x too slow
- 320x240 gray 30fps = ~2.3 MB/s -> ~23x too slow
- and anyway the fc never has the pixels (see video path), so this is moot

- `flashscan.py`: dumped the used flash (14.28MB of 16.78MB) at 98.7 KB/s, 145s
  - 18 blackbox logs (`H Product:Blackbox flight data recorder ...`), looptime 312
  - entropy 5.74 bits/byte, 0 JPEG/PNG/RIFF/GIF signatures. 10 "h264 nal" (`00 00 00 01 67`) hits, prob just blackbox data w/ lots of zero bytes, no sps/frames around them checked yet
  - no images stored anywhere. dump itself is gitignored (`*.bin`)

## vtx control (`vtx/`)
- `vtxctl.py`: read/set vtx band/chan/freq/power/pit over msp, **runtime only** (never sends EEPROM_WRITE, power cycle undoes it). payload layout from betaflight [`src/main/msp/msp.c`](https://github.com/betaflight/betaflight/blob/master/src/main/msp/msp.c) MSP_SET_VTX_CONFIG, see also [`vtx_smartaudio.c`](https://github.com/betaflight/betaflight/blob/master/src/main/io/vtx_smartaudio.c)
- only sends the 11 byte form, the optional vtxtable extension after it would clobber the vtxtable
- `keyer.py`: toggles vtx on/off (pit mode) or hops channels on a timer, logs each change + readback to `keyer_<ts>.csv`, restores the start settings on exit/ctrl+c

vtxtable on this fc (MHz):
```
A BOSCAM_A  5865 5845 5825 5805 5785 5765 5745 5725
B BOSCAM_B  5733 5752 5771 5790 5809 5828 5847 5866
E BOSCAM_E  5705 5685 5665 5645 5885 5905 5925 5945
F FATSHARK  5740 5760 5780 5800 5820 5840 5860 5880
R RACEBAND  5658 5695 5732 5769 5806 5843 5880 5917
L LOWRACE   5362 5399 5436 5473 5510 5547 5584 5621
power idx: 1=25mW 2=100 3=200 4=400 5=PIT
```
- current: R1 5658MHz, 25mW, NTSC
- VTX_CONFIG says ready=1 even w/ just usb plugged in. so smartaudio is answering -> vtx might be getting usb power?? -> **yes**, vtx runs off usb 5V alone. ch132 was 98% busy (CCA, see wifi test) before a battery was ever plugged in
- A7 = 5745 = same center as wifi ch149, thats the one to key for the wifi test below

## ways to get the video onto a computer
need something that receives 5.8GHz analog FM and turns it into frames. options, cheapest first:
- **UVC 5.8GHz receiver** (Eachine ROTG01 / ROTG02, Skydroid etc), ~$15-30. plugs into usb, shows up as a normal webcam -> opencv `VideoCapture(0)` works. tune it to the vtx channel (R1 5658 here). prob the easiest
- fpv goggles w/ AV out -> composite-to-usb (UVC) capture dongle
- tap the camera CVBS wire on the board straight into a composite->usb grabber (no rf at all, but now theres a wire on a whoop)
- SDR: HackRF / Pluto can see 5.8G. analog fpv is just FM video so it can be demodulated in software. see the [pysdr](https://pysdr.org) fpv chapter, SigDigger for looking at it
- [C5VRX](https://github.com/Twotoz/C5VRX) demodulates analog fpv on an ESP32-C5 (wifi chip!). cool bc its basically a wifi radio doing it. got me wondering about the laptop's own wifi (next section)

## receiving the vtx with commodity radios
survey of what ordinary radios can pick up 5.8G analog FM. full notes w/ sources in `research/` (`wifi_iq.md`, `routers.md`, `household.md`, `analog_rf.md`, `lateral_ideas.md`). web/repo research from 12/26 (dongle since bought, see receiver section).

big one: **RTL8812BU usb wifi dongles expose raw IQ** through a baseband logic-analyser (LA) tap, via [snokvist/waybeam-sdr](https://github.com/snokvist/wifi-sdr) (was wifi-sdr) + [OpenIPC/devourer](https://github.com/OpenIPC/devourer). 40 MS/s continuous on usb 3, 12bit, 2 antennas, ~5362-5945 MHz
- dongles: TP-Link Archer T3U / T3U Plus (`2357:0138`) / T4U v3 (`2357:0115`), BUFFALO WI-U3-866DHP (`0411:03d0`), generic AC1200 `0bda:b812`. ~$15-30
- decoders that do analog NTSC/PAL **in colour**, 720x484:
  - [kepyur](https://github.com/gilankpam/kepyur): WebUSB web app (https://gilankpam.github.io/kepyur/, chrome/edge), readme says "macOS: nothing to set up". 20 MS/s default, 40 optional
  - [fpvDROID](https://github.com/Auburn/fpvDROID): macOS 13+ .dmg (unsigned, gatekeeper "open anyway")
- mac reports:
  - works: kepyur issue #36, M2 Mac mini + Buffalo thru a usb-c hub (built-in usb-a ports kept disconnecting), 20 MS/s, live NTSC colour w/ OSD, 12/24/26. 20 MS/s ran 20s w/ no loss, 40 MS/s needed one restart
  - fails: kepyur issue #20, T4U v3, `LIBUSB_ERROR_IO` (prob cable/hub)
- dongle cold plugs at usb 2, the apps kick it to usb 3 (colour needs usb 3)
- **RTL8812AU does NOT work** (no LA block). lots of "AC1200" sticks are AU so check the usb id
- at 20 MS/s thats ~1050 samples per active line, so its limited by the 4.2 MHz video bw not the sampling = full quality analog

others, ranked (for a mac, cheapest/easiest first):

| # | path | what you get | mac? | effort | notes |
|---|---|---|---|---|---|
| 1 | RTL8812BU dongle + kepyur / fpvDROID | raw IQ 20-40 MS/s -> live colour NTSC | yes, ready apps | low (buy ~$20 dongle) | best. 1 mac success, 1 mac failure reported |
| 2 | MT7921AU dongle (COMFAST CF-952AX `3574:6211`, EDUP AX3000M `0e8d:7961`) + [BirriaSDR](https://github.com/luigifcruz/BirriaSDR) | raw IQ only, 10-80 MS/s, 4500-6615 MHz. [SkyTune-FPV](https://github.com/m8n6/SkyTune-FPV) shows live PAL colour on windows | IQ lib tested on apple silicon, no mac video app | medium (glue BirriaSDR -> kepyur decoder) | |
| 3 | analog 5.8G AV sender / backup cam receiver already in the house | composite out | via usb composite grabber | trivial if you have one | retune vtx onto its channel (5725-5875) |
| 4 | Gemtek W1700K ISP gateway (MT7996) + [w1700k-sdr](https://github.com/h0m3us3r/w1700k-sdr) | raw 14bit IQ 40-320 MS/s, LO 4.647-7.509 GHz, covers 5658 | linux host | high (serial console install) | rare outside quantum fiber, ~€110 used |
| 5 | MT7981 router (OpenWrt One) + [openwrt-one-sdr](https://github.com/alphafox02/openwrt-one-sdr) | raw IQ 40 MS/s | linux/udp | high | **stuck at 5190/5230 MHz today (<5.3 GHz)**, below the vtx's 5362 min. key test = tune it higher |
| 6 | Pi 5 wifi (BCM43455c0) + [pi5-wifi-sdr](https://github.com/TheOddSock/pi5-wifi-sdr) snapshots | 16k sample bursts at 20/80 MS/s, ~16 bursts/s (~1-1.5% duty) | pi -> mac | medium-high | slow-scan stills (~5-10 s each), no live video. continuous mode is 769 kS/s (~40 samples/line) + private controller |
| 7 | ath9k spectral scan router (WDR4300, WNDR3800, ...) | 56 bin FFT, peak bin as FM discriminator | linux/nc | medium | ~2.9us FFT window -> ~18-20 columns max. ~20x240-480 gray still in 1-5s, live = blobs |
| 8 | diode detector (crystal video): resonator skirt slope + microwave schottky + 2-3 transistor amp -> TV AV in | analog B&W-ish composite | via TV / grabber | medium (soldering) | recognizable at 0.3-1m w/ a good diode (eg from a doppler motion sensor), snowy at 3m |
| - | ESP32-C5 [C5VRX](https://github.com/Twotoz/C5VRX) | on chip demod -> CVBS out | via grabber | low (~$7 board) | not household but easy |
| - | mac built-in wifi, phones, TVs, intel/nexmon CSI | nothing usable | | | dead ends (CSI only on decoded frames, no IQ) |

plan of record: RTL8812BU dongle (went w/ the T4U V3). **done, it works** — see the receiver section below

### mac built-in wifi = dead end for iq (`research/mac_bcm4388.md`)
- this mac = M4 Pro, wifi = Broadcom BCM4388 (module "mriya", fw image `tokara.trx`)
- the raw adc capture engine **is** in the firmware: strings `sample_collect_buf_sz`, `phy_rxiqest_sweep`, `rxiqen`, `enable_ppkt_rxiq`, and nvram has `enable_ppkt_rxiq=1`. same engine the pi 5 BCM43455 sdr hack uses
- but its unreachable, 2 separate reasons:
  1. firmware is signed: `tokara.sig` = detached ECDSA-P256 sig + SHA-256 manifest. the 2026 linux brcmfmac patch is literally "Load signed PCIe firmware images". so no loading patched firmware like on the pi (43455 isnt signed, just crc32)
  2. macos has no host path to the `sample_collect` iovar. no `wl`/`nexutil`, and CoreWLAN / CoreWiFi / Apple80211 have no generic iovar or sample opcode. unprivileged ceiling = the CCA/noise/rssi scalars `rf/vtxsense.m` already reads
- nexmon does 4339/43455/4358/4366, not 4387/4388. asahi doesnt support M4
- so: mac wifi = coarse channel energy sensor (vtx detection, already shown), never an iq/video source. receiver has to be external (RTL8812BU dongle / an MT7921-7922 card in the house / an sdr)

### check whats already in the house first
survey 2 (`research/landscape.md`, `pcs.md`, `gadgets.md`, `routers_deep.md`): which household stuff already has an iq capable radio. in order:
1. **usb wifi stick w/ RTL8812BU**: `0bda:b812`, TP-Link `2357:0138` / `012d` / `0115`. check on the mac w/ `ioreg -p IOUSB -l | grep -i -E "idVendor|idProduct|USB Product"`. then:
   - fpvDROID desktop (macos/win/linux desktop PR merged 12/26, 5-8 ms line to screen on an M1 Pro)
   - [FPV_Snowcatcher](https://github.com/Astro-Pete/fpv-snowcatcher) (apple silicon, ~30 ms glass to glass on an M4 Pro, mp4 recording)
   - kepyur webusb in chrome
2. **AMD laptop / mini pc w/ a MediaTek card**: MT7922 (RZ616, `14c3:0616`) or MT7921 (RZ608, `14c3:7961`). boot an ubuntu live usb (secure boot off) + [waybeam-sdr](https://github.com/snokvist/waybeam-sdr) `mediatek/` module + [wsdr-studio](https://github.com/snokvist/wsdr-studio), or [corki1337/wifi-fpv](https://github.com/corki1337/wifi-fpv) (~22 ms on the laptop). fragile, single author, register tables may not match another card
3. **Steam Deck LCD** (RTL8822CE): received analog fpv (line lock at 5810/5850 MHz, 20 MS/s) per waybeam FINDINGS 12/24, but the pcie bring-up code isnt published. **ROG Ally** (MT7922) = same as #2
4. **routers**:
   - OpenWrt One (MT7981): 40 MS/s, but tuning is gated to ch36/44 by a shell script + regdomain. bypass (country=US + add ch149/157) is untested
   - Gemtek W1700K (MT7996): tunes 4.6-7.5 GHz, covers the whole vtx range. ISP box, serial console needed to install
5. **MT7921AU usb dongle** + BirriaSDR on macos: raw IQ only, no mac video app yet

dead: phone + mac built-in wifi, intel / qualcomm / most realtek laptop cards (realtek pcie = snapshots only), tv boxes / fire tv (sdio bus too slow, ~3-6 MS/s, or locked down)

the landscape doc calls the on-drone plan (`camcap/`) not viable, but thats vs full video. its grayscale low-res (128x96) by design, still valid as its own thing

## laptop's own wifi as a vtx detector (`rf/`)
laptop wifi = broadcom BCM4388. it cant demodulate anything: macos gives no IQ / spectral scan / CSI, and nexmon doesnt support the 4388. but a 25mW FM carrier sitting in a wifi channel should still show up as noise / busy time / rate drops. plan:
- park the vtx on A7 = 5745 = wifi ch149 (phone hotspot on ch149 so the laptop is associated right there)
- key it on/off w/ `vtx/keyer.py onoff A7` (pit mode, 10s on / 10s off)
- log wifi metrics at the same time, line up w/ the keyer csv timestamps

tools (`rf/build.sh` builds into `rf/bin/`, objc bc swiftc was broken here):
- `wifisense.m`: CoreWLAN poller. `poll hz secs out.csv` logs rssi, noise, snr, txRate, txPower, channel ~10Hz. also `scan` / `scanch` (scan only some channels), `probe` (calls harmless getters), `methods`
- `iorep.m`: reads the wlan driver's IOReport channels, no root needed. 1338 channels listed, 195 w/ CCA in the name (per-channel "Channel CCA", interface avg CCA, ...). CCA = how busy the radio thinks the channel is, prob the best bet
- `cwfscan.m`: uncached scan through private CoreWiFi `performScanWithParameters:` w/ a channel list + dwell time, eg `cwfscan 149 100 5`
- `cwf*.m`, `dump.m`, `lqmprops.m`, `sp.m`: little one-offs for poking the private CoreWiFi classes. dumps in `methods.txt`, `cwf_methods.txt`, `probe.txt`

baseline (`rf/baseline_poll.csv`, 600 samples / 60s @ 10Hz, ch44 80MHz, vtx not keyed):

| | min | max | mean | std |
|---|---|---|---|---|
| rssi [dBm] | -55 | -44 | -50.7 | 1.83 |
| noise [dBm] | -95 | -94 | -94.7 | 0.45 |
| txRate [Mbps] | 585 | 866 | 684.7 | 83.5 |
| getter call [ms] | 6.6 | 18.2 | 10.5 | 1.87 |

iorep also has per-channel **state histograms**: "Channel CCA State N" (residency in 0-25/25-50/50-75/75-100% busy bins) and "Channel Noise State N" (NF bins from <-90 up to >-69 dBm) for channels the radio has visited, eg 1, 3, 132, 136, 149. these are cumulative so diffing two samples gives busy/noise time over that window, w/ no root

noise only moves in 1dB steps and barely at all, so if the vtx shows up its prob in CCA / txRate not noise. results TBD

### result: it works (detection only)
the laptop's BCM4388 can see the vtx, no extra hw, no sudo. signal = per-channel CCA % from IOReport ("Channel CCA N"), which only refreshes when the radio scans that channel. `rf/vtxsense.m` does targeted scans of 132,136,140,149 every 10.5s (about half come back "Resource busy", so fresh numbers ~every 20s) + logs CCA/noise + link stuff at 5Hz. `rf/correlate.py` lines it up w/ the keyer csv. data in `rf/data/`.

test1, pit mode on/off (30s/30s, 5 cycles): **dead end**. vtx never actually went into pit, `pit_readback=0` every time, PIT cmds never confirmed (3.18s timeout). smartaudio on this vtx just doesnt take runtime pit. so it was transmitting the whole time and ch132 CCA sat at 98% throughout

test2, freq hop R1 5658 <-> A7 5745, 40s dwell, 3 cycles (`keyer.py hop R1,A7`):

| vtx on | ch132 (5660) CCA % | ch149 (5745) CCA % | ch136 / ch140 |
|---|---|---|---|
| R1 5658 | 98 (n=6, std 0) | 0-5 (mean 0.8) | 0 / 0 |
| A7 5745 | 0 (n=6) | 100 (mean 83, the one 0 was a stale first scan right after the hop) | 0 / 0 |

```
python3 rf/correlate.py rf/data/test2_sense.csv rf/data/test2_events.csv by_freq
Channel_CCA_132   hop@5658 n=6 98.00±0.00    hop@5745 n=6 0.00±0.00
Channel_CCA_149   hop@5658 n=6 0.83±2.04     hop@5745 n=6 83.33±40.82
```
- 6/6 hops tracked, ch136/140 stayed ~0 so its not just general busyness
- so the wifi chip is basically an energy detector at 5.8G. tells you which channel the vtx is on + that its on. cant demodulate, no video out of this
- `rf/sniff.sh`: monitor mode capture on a channel (needs sudo, drops wifi while it runs). an analog vtx sends no 802.11 frames so theres not much to catch, havent run it

## battery + elrs rx notes
- battery plugged in partway thru test2: 1S 3.85V, fine
- w/ battery: RX rate 0, arming flags RXLOSS CLI (pocket radio was off, so expected)
- onboard rx = ESP8285 + SX1280, elrs product "BETAFPV 2.4GHz AIO RX". betafpv lists stock fw as 3.4.3 but this unit runs **3.5.6** (ee188b) ISM2G4, target `Unified_ESP8285_2400_RX` (so esp8285 confirmed). looks unpowered on usb only
- rx wifi: turned on from the pocket's elrs lua (WiFi Connectivity -> Enable RX WiFi). rx puts up the default "ExpressLRS RX" ap (default elrs pw), joined it from the mac, web ui at http://10.0.0.1
  - w/ pocket off it never showed up in the mac wifi list, even tho "wifi auto-on interval" = 60s. only came up via lua
  - runtime opts: uart baud 420000, serial protocol CRSF, lock on first connection ON, model match off, telemetry not forced off, binding storage persistent (bound)
  - "Use as AirPort Serial device" OFF. airport = transparent serial over the elrs link -> candidate pipe for M4
  - theres also a home network option (rx joins an existing wifi in station mode instead of its own ap)
- elrs has an MSP2WIFI bridge (esp8285 wifi -> msp), ceiling ~40-180 kB/s. elrs 4.2.0-RC1 PR #3815 keeps the link up while wifi is on
- none of that helps on its own bc the fc still never has pixels

## on-drone capture, no receiver (`camcap/`, backup)
everything needs one bodge wire: camera video -> a free STM32 ADC pad. then:
- M1: grab the raw adc waveform, see sync pulses over usb
- M2: build low-res frames, send over usb (~99 KB/s cap, so tiny gray frames, few fps)
- M3: record frames to the 16MB flash during flight, pull them off after
- M4: live thumbnail over elrs telemetry
- M5: esp8285 wifi (MSP2WIFI style) for more bandwidth

-> worked out in **`camcap/DESIGN.md`**: CAM pad -> 100 ohm -> TX1 pad (PA9 = ADC5_IN2, fast, unused by bf) w/ TIM20, sync from the adc analog watchdog. fallback RGB-LED pad PB2 (ADC2_IN12, slow). 10bit @ 2.5-3.2 MSPS, 2 line avg kills chroma. 128x96 = 12 KB of ~37.9 KB free ram. ~8 fps on stock usb (512B / 5ms), ~60 fps w/ a vcp patch (~0.8 MB/s). bf builds clean at e92c10887 (`make CONFIG=BETAFPVG473_V2`, ~110 KB flash free). its own milestones there (M0 dc check .. M4 esp). **nothing flashed yet**
- `camcap/viewer.py` decodes the raw field into an image; synthetic self-test passes (0.90 corr), ready for real samples once the wire + M1 firmware exist. pulls the field over MSP2 (CAMCAP_START/READ/STOP, ids 0x3100-0x3103), finds the h-sync edges, rebuilds 128x96 gray. `python3 camcap/viewer.py test` = no hardware: 240 sync edges, corr 0.900, source vs decoded in `camcap/test_source.png` / `camcap/test_decoded.png`

## receiver (`rx/`) — working
dongle: TP-Link Archer T4U V3 (RTL8812BU) + a usb-c to usb-a (usb 3) adapter. `2357:0115` is already in the supported id lists of snowcatcher, fpvDROID and kepyur, no patching.

**first light (12/28):** dongle brought up on **usb 3 SuperSpeed**, firmware booted, 8 s at 40 MS/s with **0 dropped / 0 skipped banks**, real-time, DSP load 48%. scan saw R1 at **43.7 dB over floor** ("video-like"). a 2 s capture decoded through our own `rx/fmvideo.py`: adc 59% full scale, 0% clipped, 3038 h-syncs, **99.6% at 1-line spacing, 2.2 ns jitter, 5 full frames** -> `rx/first_light.png`. live colour view via `fpv-snowcatcher live R1`. full log in **`rx/BRINGUP.md`**.

- to watch the camera: `fpv-snowcatcher live R1` (window, F for full screen), or open `rx/vendor/fpv-snowcatcher/dist/FPV_Snowcatcher.app`
- to grab a frame ourselves: `fpv-snowcatcher record 5658 cap --seconds 2` then `python3 rx/fmvideo.py decode cap.cs16 --freq 5658 --out frame.png` (add `--color` for colour)
- `rx/fmvideo.py` now decodes **colour** too (`--color`): chroma demod at 3.58 MHz, phase-locked per line to the colour burst, YUV->RGB. `rx/first_light_color.png`
- `rx/check_dongle.sh`: right chip? usb 3? (bash + zsh)
- own decoder synthetic test (`python3 rx/fmvideo.py test`): 20 MS/s 15 dB snr corr 0.9947, 40 MS/s cs16 file 0.9958, 9 dB snr 0.9889
- stress test (`python3 rx/stress.py`, `rx/STRESS.md`): 52 synthetic cases pass (low snr, offset/drift, adc overload, lost usb banks, wifi on ch132, multipath, dc spur, flipped spectrum, no signal). works down to ~4 dB band snr. the one thing to watch — lost usb banks — measured **0** over the real capture
- third party code cloned into `rx/vendor/` (gitignored, link upstream)

## goggles
- parametric "universal" phone fpv goggle in openscad (`goggles/phone_fpv_goggle.scad`), phone size / ipd / lens params up top
- 3 sliding jaws locked by m3 thumbscrews into captive nuts, so any phone ~62-86 x 138-172 mm fits. hood bolts on, 34 mm / 45 mm cardboard lenses, 42 mm lens to screen, 63 mm apart (fpvDROID sliders line the image up)
- renders clean in openscad, all 4 presets + both travel ends pass interference checks. plate + hood are 204x111 mm so needs a 220 mm bed. not printed yet
- notes, print settings, bom, stls + renders in **`goggles/NOTES.md`**

## log

### 12/26
- usb = serial only, no uvc (above)
- cli dump: `vcd_video_system = NTSC`, vtx R1 5658MHz, power idx 1 (25mW), `OSD: MAX7456 (30 x 13)`
- msp probing: 0 unsolicited bytes, ~100 msg/s cap, best ~99 KB/s via DATAFLASH_READ. flash = blackbox logs only
- vtx runtime control + keyer script. A7 (5745) overlaps wifi ch149
- wifi sensing tools built (CoreWLAN poller + IOReport reader), 60s baseline on ch44. keyed vtx test on ch149 TBD
- keyed vtx tests: pit mode doesnt work on this vtx (test1). freq hop R1<->A7 (test2) shows up clearly in per-channel CCA: ch132 98% / ch149 0-5% at 5658, ch132 0% / ch149 100% at 5745, 6/6 hops. laptop wifi = vtx detector
- vtx is powered by usb 5V (was the ready=1 TBD). battery 1S 3.85V ok, rx shows RXLOSS w/ radio off
- elrs rx notes + plan, all routes need a bodge wire to an stm32 adc pin
- elrs rx wifi up: laptop on the rx's ap, web ui at 10.0.0.1. rx runs elrs 3.5.6 on an ESP8285 (not 3.4.3). airport serial option = possible M4 pipe
- camcap design (cam pad -> TX1 adc capture), local bf build ok, nothing flashed yet. mcu is really STM32G473CEU6
- survey of commodity radios for 5.8G FM (research/). RTL8812BU dongle + kepyur/fpvDROID = ready made mac path (1 mac success report, 1 failure). RTL8812AU doesnt work. nothing bought yet
- survey 2: whats already in the house w/ an iq capable radio (rtl8812bu sticks, amd laptops w/ mt7921/7922, steam deck lcd, openwrt one / w1700k). nothing tested
- mac built-in wifi (BCM4388) cant be an iq source: capture engine is in the fw but fw is signed + no iovar path on macos. detection only
- camcap/viewer.py (mac side decoder) + synthetic self-test: 240 sync edges, 0.90 corr. no real samples yet (needs the wire + M1 fw)

### 12/27
- looked again at whether the mac's own BCM4388 can give raw iq: no public path. fw is signed + theres no host path to the capture engine on macos. https://github.com/Ro0t-set/bcm4388-wifi-notes hit the same wall
- so picked the RTL8812BU dongle route, bought the T4U V3 + usb-c adapter
- staged receiver software in `rx/` (vendor clones ignored) + own fm demod decoder. fmvideo synthetic test corr 0.995
- parametric universal phone goggle in openscad (`goggles/`), stls for 4 presets + hood rendered, not printed yet
- stress tested rx/fmvideo.py against snowcatcher's real capture format (52 synthetic cases, all pass). fixed a dc spur bug + path B json lookup, added overload / dropped bank warnings. lost usb banks are the thing to watch
- research round 2: ai / defense / radio direction notes + contrarian next steps (`research/*_directions.md`)

- **12/28: first real picture.** dongle arrived, decoded the live Air65 feed off R1 (5658). `rx/first_light.png` is a frame straight from our own `rx/fmvideo.py` (grayscale/luma). snowcatcher `live` gives the colour real-time view. full bring-up notes in `rx/BRINGUP.md`
- **12/28 (cont.): full bring-up on real hw.** usb 3 SuperSpeed, firmware boots in ~1.6 s, 8 s @ 40 MS/s with 0 dropped banks, DSP load 48%. R1 carrier 43.7 dB over floor. live capture decodes at 99.6% line lock / 2.2 ns jitter / 5 frames. fixed `check_dongle.sh` to run under bash too. readme now leads with "it works" + the decoded frame
- **12/31: colour.** our own `rx/fmvideo.py` now decodes colour (`--color`), not just luma: pulls the 3.58 MHz chroma subcarrier, phase-locks it per line to the colour burst, YUV->RGB. `rx/first_light_color.png`. so the whole chain, raw iq -> colour picture, is ours end to end (snowcatcher stays the live real-time viewer)
