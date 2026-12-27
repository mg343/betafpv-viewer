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
- `query.py`: pokes ~50 msp cmds. useful ones:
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
  - entropy 5.74 bits/byte, 0 JPEG/PNG/RIFF/GIF signatures. 10 "h264 nal" hits but thats 5 bytes, chance in 14MB
  - no images stored anywhere. dump itself is gitignored (`*.bin`)

## log

### 12/26
- usb = serial only, no uvc (above)
- cli dump: `vcd_video_system = NTSC`, vtx R1 5658MHz, power idx 1 (25mW), `OSD: MAX7456 (30 x 13)`
- msp probing: 0 unsolicited bytes, ~100 msg/s cap, best ~99 KB/s via DATAFLASH_READ. flash = blackbox logs only
