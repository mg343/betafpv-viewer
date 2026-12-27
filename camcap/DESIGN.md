# camcap: digitize the analog cam on the fc's stm32

goal: one bodge wire from the camera video to a free adc pin, capture frames on the stm32, send them out over usb (later the esp8285). **nothing flashed or soldered yet, this is the design + a clean local build.**

- board: BetaFPV Matrix 1S 5IN1 II, betaflight `BETAFPVG473_V2`
- mcu is really an **STM32G473CEU6** (48 pin UFQFPN). bf reports G474xx, same adc/comp/opamp/timer set
- flashed fw: bf 2026.6.0-alpha `e92c10887`, config rev `6703db5`. 168MHz (PLL from HSI), gyro loop 3.2kHz (cycle 314us), cpu load 37% idle

verdict: doable w/ one wire + a 100 ohm resistor, no new chips. expect 128x96 gray (~7-8 effective bits), one field per frame, 30-60 fps. 160x120 also works. per link:
- usb: stock vcp caps at 102 KB/s (= the ~99 KB/s measured in `msp/bw.py`) -> ~8 fps 128x96, 5 fps 160x120. a 3 line vcp patch gets ~0.8 MB/s -> ~60 fps
- esp8285 at 2-4 Mbaud: 16-32 fps 128x96
- elrs telemetry: a still every few s at best

capture cost ~2-3% cpu (one short isr per video line), ~15-21 KB ram. ~37.9 KB ram free.

## 1. pins

sources: cli dump resource map, `configs/BEFH/BETAFPVG473_V2/config.h`, ST open pin data for `STM32G473C(B-C-E)Ux` (`pins.py` pulls adc/comp/opamp/tim signals out of it), DS12288, RM0440. pads checked against betafpv's top/bottom diagrams.

| pin | now | pad? | adc (fast = IN1-5) | comp | opamp | notes |
|---|---|---|---|---|---|---|
| **PA9** | UART1 TX (unused) | **yes, "TX1"** (left edge) | **ADC5_IN2 (fast)** | COMP5_OUT only | - | **primary**. ADC5 unused by bf. ADC5 AWD -> **TIM20 ETR**, TIM20 unused |
| PA10 | UART1 RX (unused) | yes, "RX1" | none | COMP6_OUT only | - | digital only, 0-1V video never crosses the logic threshold. useless |
| **PB2** | LED_STRIP (feature off) | **yes, "RGB-LED"** (right edge, ~5mm from CAM) | ADC2_IN12 (slow) | COMP4_INM | OPAMP3_VINM0 | **fallback**. slow ch needs >=6.5 cyc sampling -> max ~2.8 MSPS 8bit / ~2.5 MSPS 10bit. ADC2 AWD -> TIM3 or TIM8 ETR. bf only uses TIM8 for bitbang dshot (`dshot_bitbang_timer=TIM1` frees it), TIM3 free w/ bitbang on |
| PA8 | BEEPER | no (BZ+/BZ- are the driver output) | ADC5_IN1 (fast) | COMP7_OUT | OPAMP5_VOUT | not reachable |
| PA1 | ADC_CURR | no, current sensor | ADC1/2_IN2 (fast) | **COMP1_INP** | OPAMP1/3_VINP | would be ideal, but used + not reachable |
| PA0 | ADC_VBAT | no | ADC1/2_IN1 | COMP1_INM, COMP3_INP | - | used |
| PC4 | LED1 (blue) | only the led pad | ADC2_IN5 (fast) | - | - | only by pulling the led, no |
| PB6 | LED0 (green) | no | none | COMP4_OUT | - | |
| PC10/PC11 | UART4 | no pads | none | - | - | |
| PA15/PB7 | I2C1 | no | none | PB7: COMP3_OUT | - | |
| PA13/PA14 | SWD | yes, "FC-DIO"/"FC-CLK" | none | - | - | keep for st-link recovery |

no free reachable pin w/ a COMP input, so sync detect = **adc analog watchdog (AWD)**. its output is hardwired to timer ETR (RM0440 tables 268, 293):
- `adc5_awd1..3` -> TIM20 ETR
- `adc2_awd1..3` -> TIM8 ETR, TIM3 ETR
- ADC3/4/5 can be triggered by `tim20_trgo` (RM0440 table 168)

wiring: cam plugs into "CAM IN", same line comes out on the **"CAM" pad** (top, next to GND/5V) and goes to the AT7456E VIN. jumper **CAM pad -> 100 ohm -> TX1 (PA9)**, ~15mm. or CAM -> RGB-LED (PB2), ~5mm.

caveats:
- high on PA9 turns on the UCPD dead battery 5.1k pulldown on PB6 (green led, harmless). set `PWR->CR3 |= PWR_CR3_UCPD_DBDIS` at init
- stock fw leaves PA9 in reset analog mode while UART1 has no function, so soldering before flashing is safe

## 2. capture

### levels
- ntsc into 75 ohm: sync tip 0, blanking 0.286V, peak white 1.0V, luma span 714mV
- VREF+ = VDDA (3.3V) on this package, no PGA on PA9
- codes over the luma span: 12bit 886 (~9.8 bits), **10bit 221 (~7.8 bits)**, 8bit 55 (~5.8 bits). adc TUE ~6 LSB at 12bit
- **use 10bit**, stretch black..white to 0-255 in sw
- if the CAM node is not terminated its ~2 Vpp, still fits

**unknown, check first (M0): dc level on the CAM pad**
- dc coupled (sync tip >= 0V): direct through 100 ohm
- ac coupled (sync tip negative): 100nF series + ~1V bias, eg 82k from the 5V pad + 22k to GND on the mcu side of the cap. pin pulls are off in analog mode so no zero part option
- per line sw black clamp (back porch avg) eats leftover dc drift

loading on the vtx video:
- fast ch at 2.5 cyc allows R_AIN <= 100 ohm (12bit) / 120 (10bit) / 180 (8bit). use 6.5 cyc for margin: <= 390 ohm at 10bit
- source = 37.5 + 100 ~ 140 ohm, ok at 6.5 cyc
- ~5pF sample cap kick into a 75 ohm node is nothing, vtx video unaffected

### adc clock / rates
bf clocks ADC12 + ADC345 from SYSCLK async /4 -> f_ADC = 42 MHz (max 60). conversion = sampling + (res + 0.5) cycles:

| res | sampling | cycles | time | rate |
|---|---|---|---|---|
| 10bit | 2.5 | 13 | 310 ns | 3.23 MSPS |
| 10bit | 6.5 | 17 | 405 ns | 2.47 MSPS |
| 12bit | 2.5 | 15 | 357 ns | 2.8 MSPS |
| 8bit | 2.5 | 11 | 262 ns | 3.8 MSPS |

- faster: PLLP=/6 (56 MHz, only adcs use PLLP) + adc prescaler /1 -> +33%. optional
- ntsc active line ~52.6us:
  - 128 px -> 411 ns/px, 10bit @ 6.5 cyc fits
  - 160 px -> 329 ns/px, 10bit @ 2.5 cyc fits
- dual interleaved ADC1+ADC2 is out, bf owns ADC1 (vbat, current, temp)

### pipeline (all hw except one isr per line)
```
CAM ─100Ω─ PA9 ─► ADC5_IN2 (10-bit, triggered by TIM20_TRGO, AWD1 window = [sync_thr, 1023])
                     │  ├─ ADC5 DMA request ─► DMA2 chX (circular) ─► ring[1024] uint16 (2 KB)
                     │  └─ adc5_awd1_out (high while sample < sync_thr) ─► TIM20 ETR (ETRSEL=11)
TIM20: ARR = Δ (pixel clock, 168 MHz ⇒ 6 ns steps), TRGO = update (→ ADC trigger),
       slave RESET mode on ETRF rising (= H-sync leading edge, ETR filter rejects 1-sample noise)
       Trigger IRQ (TIF) once per sync edge  ──► camcapLineIsr()
```
- sample grid restarts every sync edge -> line locked, jitter +-1/2 px (any non-pll digitizer has that)
- adc converts on every TIM20 tick so the AWD sees every sample
- `camcapLineIsr()` at 15.7 kHz:
  - DMA `CNDTR` -> where the new line starts in the ring
  - prev line length tells full line (~154 samples at 411ns) from half line (eq / broad pulses)
  - >=12 half lines in a row = vertical interval, first full line after = field line ~10, field parity from the run phase
  - wanted line: add 2 consecutive field lines into a 16bit row accumulator. h-locked sampling + ntsc subcarrier flips 180 deg every line (227.5 cycles/line) -> **2 line sum is a comb filter that kills the 3.58 MHz chroma** for free
  - subtract back porch black (clamp), scale to 8bit, write row to framebuffer
  - 96 rows = pairs from the central 192 of ~242 active lines, 120 rows = all 240 in pairs
- field end: flip framebuffer to output. next frame waits if its still being sent

fallback PB2: same thing w/ ADC2_IN12 -> AWD -> TIM3 ETR (or TIM8 after `dshot_bitbang_timer=TIM1`), ADC2 triggered by `TIM3_TRGO`. 10bit @ 6.5 cyc (405ns) -> up to 128 px. ADC2 shares the ADC12 common block w/ bf's ADC1 but independent mode + same /4 clock, no conflict.

### resources
- ram: local build at the same commit: .data 6 396 + .bss 70 384 + DMA_RAM 12 256 = 89 036 B of the 124 KB region -> **~37.9 KB free**

| item | size |
|---|---|
| ring buffer | 2 KB |
| row accumulator | 0.3 KB |
| framebuffer 128x96x8bit | 12 KB (160x120: 19.2 KB) |
| bigger vcp tx buffer (optional) | +2 KB |

  - 128x96 can be double buffered (24.6 KB). 160x120 single buffered (pause capture while sending) or 4bpp at 9.6 KB
  - ~8 KB reclaimable if needed (UART5/LPUART/escSerial/dshot-burst/dronecan buffers)
- flash: 378 KB text of 496 KB -> ~110 KB free, camcap ~5 KB
- dma: DMA1 + DMA2, 8 ch each, DMAMUX routes anything anywhere. used: ADC1 on DMA1 ch7 (`dma ADC 1 6`), bitbang dshot 3 ports -> 3 ch, SPI1 gyro / SPI2 osd / SPI3 flash up to 6. so <=10 of 16. camcap needs 1 (+1 if uart tx dma). put it on **DMA2 low prio** so it never stalls bitbang on DMA1. check w/ `dma show`, `timer show`
- timers: TIM20 unused. TIM7 = vcp poll, dont touch. TIM1/TIM8 = bitbang. TIM3 only used w/ bitbang off
- cpu (estimate):

| load | est |
|---|---|
| line isr (classify) | ~0.4us x 15 734/s ~ 0.6% |
| accumulate/scale | ~1.5-3.5us x ~200 lines/field (~6 000-12 000/s) ~ 1-3% |
| dma bus | 2.4-3.2 M transfers/s on DMA2, ~10% of AHB slots, small stall |
| usb at 0.6 MB/s via `serialWriteBuf` | ~1% |
| uart tx dma | ~0% |

  isr sits below gyro/EXTI/dshot prio, worst case preempts the pid loop a few us out of 314. measure w/ `tasks`, a `DEBUG_CYCLETIME` style debug mode, and blackbox gyro noise w/ capture on vs off before flying it

## 3. output

frame sizes (8bpp / 4bpp): 64x48 = 3 072 / 1 536 B, 80x60 = 4 800 / 2 400, 128x96 = 12 288 / 6 144, 160x120 = 19 200 / 9 600. +~2% framing. capture caps at 59.94 fields/s.

| link (payload) | 64x48 | 128x96 8bpp | 128x96 4bpp | 160x120 8bpp | 160x120 4bpp |
|---|---|---|---|---|---|
| usb vcp stock, 512 B per 5ms poll = 102 KB/s | 32 fps | 8.2 | 16 | 5.2 | 10 |
| usb vcp patched (1ms poll, 2 KB blocks) ~0.8 MB/s, FS bulk max ~1.2 MB/s | 60 | 60 | 60 | 41 | 60 |
| uart 921 600 (92 KB/s) | 29 | 7.3 | 15 | 4.7 | 9.4 |
| uart 2 Mbaud (200 KB/s) | 60 | 16 | 32 | 10 | 20 |
| uart 4 Mbaud (400 KB/s) | 60 | 32 | 60 | 20 | 41 |
| elrs telemetry ~10 kbit/s (1.25 KB/s) | 2.5 s/frame | 10 s | 5 s | 16 s | 7.8 s |

- usb cap lives in `src/platform/STM32/vcp_hal/usbd_cdc_interface.c`: `CDC_POLLING_INTERVAL 5` (ms, TIM7 isr), `APP_TX_BLOCK_SIZE 512`, `APP_TX_DATA_SIZE 2048`. patch -> 1 / 2048 / 4096, costs 2 KB ram + a 1 kHz TIM7 isr
- uart to esp8285: hardwired to **UART3** (PB10/PB11, CRSF 420k now). 2-4 Mbaud needs an elrs rx fw fork. stm32 usart at 168 MHz does >=10 Mbaud, esp8285 tops out ~4-4.5 Mbaud
  - TX1 would be the only other uart pad and its the video pin here. use PB2 for video if TX1/RX1 has to stay a uart
- elrs telemetry: last resort. 32x24 or 64x48 at 4bpp w/ rle/delta, a frame every 1-3 s

## 4. bf fork

base: `e92c10887` (exact flashed build), `src/config` submodule at `6703db5` matches "config rev" in `status`.

built locally, clean (`BUILD_EXIT 0`):
```
git clone https://github.com/betaflight/betaflight && cd betaflight && git checkout e92c10887
make arm_sdk_install          # GCC 13.3 arm-none-eabi into ./tools
make configs                  # pulls betaflight/config submodule
make CONFIG=BETAFPVG473_V2 -j8   # → obj/betaflight_2026.6.0-alpha_STM32G47X_BETAFPVG473_V2.hex
# size: text 381 231, data 6 396, bss 84 688
```
- shipped fw is a cloud build w/ some stuff cut (GPS etc show "Unavailable"). local default build has more, harmless. check `feature` + `status` after flashing
- feature flag: `EXTRA_FLAGS=-DUSE_CAMCAP` or in the fork's target `config.h`
- (build tree + .hex are gitignored, not in this repo)

code layout (bf's `AGENTS.md` conventions):

| file | what | size |
|---|---|---|
| `src/main/drivers/camcap.h`, `src/platform/STM32/camcap_stm32g4xx.c` | LL setup: ADC5 (cal, 10bit, EXTSEL=TIM20_TRGO, AWD1, DMA circular), TIM20 (ARR, MMS=update, SMS=reset, TS=ETRF, AF1.ETRSEL=11, ETR filter, TIF irq), dma via `dmaAllocate()`/DMAMUX `DMA_REQUEST_ADC5`, pin via `IOInit(..., OWNER_CAMCAP)`, `UCPD_DBDIS` | ~350 LOC |
| `src/main/io/camcap.c` | line state machine, comb/clamp/scale, framebuffer ping-pong, output framing | ~300 LOC |
| `TASK_CAMCAP` in `fc/tasks.c` | streams finished frames, low prio, ~100 Hz | |
| PG + cli settings, `resource CAMCAP 1 A09` | `camcap_width/height/bpp/fps`, `camcap_sync_thr`, `camcap_line_offset`, `camcap_h_offset` | |
| `msp.c` + `msp_protocol_v2_betaflight.h` | new MSP2 ids (unused range eg 0x3100-0x3103): `CAMCAP_CONFIG`, `CAMCAP_START/STOP`, `CAMCAP_STATUS`, `CAMCAP_READ {offset u32, len u16}` (<=4 KB chunks, DATAFLASH_READ already does 4 KB) | |
| streaming | unsolicited msp via `mspSerialPush()` from the task, or raw serial on UART3 for the esp path | |
| vcp patch | the 3 defines above | |

total ~5 KB flash, 15-21 KB ram.

safety in code:
- refuse START when armed, early milestones stop capture on arm
- isr doesnt touch scheduler state
- dma low prio, isr nvic prio below gyro EXTI / SPI DMA / dshot

flashing (macos, keep config):
1. save `diff all` (`data/cli_dump.txt` has one)
2. rom dfu: hold **"FC&RX-BOOT"** (bottom) while plugging usb, or configurator's bootloader reboot. `dfu-util -l` should show `0483:df11`
3. flash the **.hex** w/ betaflight configurator -> firmware flasher -> load firmware [local], **full chip erase off**. or `STM32_Programmer_CLI -c port=usb1 -d fw.hex -v -g 0x08000000`
   - dont `dfu-util` a raw .bin from the elf, it spans the config sector at 0x08004000 and wipes settings
4. recovery: g4 rom bootloader is in system memory, cant be erased, so BOOT button + dfu always works
   - assumes default option bytes (nSWBOOT0=1, BOOT0 pin honoured)
   - last resort: SWD pads FC-CLK/FC-DIO + st-link
   - imu is BMI270, which this target's `config.h` supports (betafpv's warning about official fw is for unsupported imus)

bench: cam needs 5V from the BEC -> battery + usb. vtx transmits on battery so **antenna on** or low `vtx_power`. props off.

## milestones
- **M0, no code, dc check**
  - multimeter on the CAM pad, cam on
  - optional w/ stock fw on PA9: `dma ADC 5 <free opt>`, `resource ADC_RSSI 1 A09`, `feature RSSI_ADC`. rssi then = mean video voltage scaled by `rssi_scale` (bf's G4 adc tag map already has PA9 -> ADC5_CH2). no flashing. restore after
  - pick direct 100 ohm vs ac coupling + bias
- **M1, one raw field over usb, no sync hw**
  - msp cmd starts ADC5 continuous, 8bit, ~1.3 MSPS (24.5 cyc sampling), DMA normal mode grabs 22 KB (a bit over one 16.7 ms field)
  - host pulls it w/ 4 KB `CAMCAP_READ` chunks (~0.2 s at stock 100 KB/s)
  - python on the mac finds sync, shows **64x48** (~67 samples per active line) + plots raw levels
  - ~120 LOC. proves wiring, levels, dma
- **M2**: AWD + TIM20 line locked pipeline, 128x96 framebuffer, `CAMCAP_READ` polling. target 5-8 fps on stock vcp
- **M3**: vcp patch + push streaming. 30-60 fps 128x96 tethered. measure cpu/`tasks` + gyro jitter
- **M4**: UART3 -> esp8285 raw stream (needs the elrs fork) or elrs telemetry thumbnails. then test armed

## risks / open
- cam dc coupling (M0)
- unknown series R / termination on the CAM + RGB-LED nets
- AWD threshold drift w/ ac coupling -> set `sync_thr` from the per field min
- h jitter +-1/2 px, fine at 128
- interlace: one field per frame, half line offset ignored
- dshot bitbang timing when armed (DMA2 low prio, then verify)
- prior art for sync on stm32: SPRacing PixelOSD (H7, COMP+DAC+timers), bf RP2350 `FB_OSD`
