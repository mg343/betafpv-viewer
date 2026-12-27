# betafpv_viewer

can i get the camera feed off a betafpv air65 II (tiny whoop) w/ just a laptop + usb cable? not interested in flying fpv, just want the video on a computer.

short answer so far: no, not over usb. notes below.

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
- VTX_CONFIG says ready=1 even w/ just usb plugged in. so smartaudio is answering -> vtx might be getting usb power?? TBD, check w/ battery in vs out
- A7 = 5745 = same center as wifi ch149, thats the one to key for the wifi test below

## so how do you actually get the video on a laptop
need something that receives 5.8GHz analog FM and turns it into frames. options, cheapest first:
- **UVC 5.8GHz receiver** (Eachine ROTG01 / ROTG02, Skydroid etc), ~$15-30. plugs into usb, shows up as a normal webcam -> opencv `VideoCapture(0)` works. tune it to the vtx channel (R1 5658 here). prob the easiest
- fpv goggles w/ AV out -> composite-to-usb (UVC) capture dongle
- tap the camera CVBS wire on the board straight into a composite->usb grabber (no rf at all, but now theres a wire on a whoop)
- SDR: HackRF / Pluto can see 5.8G. analog fpv is just FM video so it can be demodulated in software. see the [pysdr](https://pysdr.org) fpv chapter, SigDigger for looking at it
- [C5VRX](https://github.com/Twotoz/C5VRX) demodulates analog fpv on an ESP32-C5 (wifi chip!). cool bc its basically a wifi radio doing it. got me wondering about the laptop's own wifi (next section)

## can the laptop's own wifi see the vtx? (`rf/`, in progress)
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

## log

### 12/26
- usb = serial only, no uvc (above)
- cli dump: `vcd_video_system = NTSC`, vtx R1 5658MHz, power idx 1 (25mW), `OSD: MAX7456 (30 x 13)`
- msp probing: 0 unsolicited bytes, ~100 msg/s cap, best ~99 KB/s via DATAFLASH_READ. flash = blackbox logs only
- vtx runtime control + keyer script. A7 (5745) overlaps wifi ch149
- wifi sensing tools built (CoreWLAN poller + IOReport reader), 60s baseline on ch44. keyed vtx test on ch149 TBD
