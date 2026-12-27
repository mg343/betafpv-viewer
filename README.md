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

## log

### 12/26
- usb = serial only, no uvc (above)
- cli dump: `vcd_video_system = NTSC`, vtx R1 5658MHz, power idx 1 (25mW), `OSD: MAX7456 (30 x 13)`
