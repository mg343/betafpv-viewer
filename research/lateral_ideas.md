# Lateral footholds: Air65 II camera → MacBook (research only, nothing touched on the drone)

_web/repo research from 12/26, nothing bought or tested yet. see the README section "receiving the vtx with commodity radios" for the short version._


Context used: `data/cli_dump.txt` (BETAFPVG473_V2 resource map), `camcap/DESIGN.md` (pin/ADC analysis), ST open pin data for the G473C (`camcap/pins.py`), the MAX7456 and AT7456E datasheets (links at the bottom), and Betaflight `drivers/max7456.c`.

## TL;DR, blunt

1. **No firmware-only trick gives a real video image.** Physics says every no-wire channel (crosstalk, power rail, RF self-interference, Wi-Fi loss) is 20 to 60 dB too weak or too slow. The best case for any of them is a static-scene picture built up over seconds to minutes of averaging. That is a fun proof, not a viewer.
2. **The best "no soldering" answer is still a galvanic connection, made without solder:** a Kapton-masked copper-tape or pressed-wire jumper from the CAM pad to PB2/PA9, or a needle tap into the camera cable's video wire. The ADC draws only µA, so a pressure contact is enough. Rank #1.
3. **The best new firmware-only primitive is the AT7456E's STAT register.** STAT[3] (~HSYNC) and STAT[4] (~VSYNC) can be read over SPI2. That gives a free, wire-free line and field clock locked to the camera. It removes the COMP/AWD sync-detect problem from the main plan. It also enables synchronous averaging and equivalent-time sampling, which every weak-channel idea below depends on.
4. **The best new transport twist is to drop the ELRS protocol and use the SX1280 raw.** FLRC/GFSK at 0.65 to 2 Mb/s on air, received by the **Pocket's internal ESP32 + SX1281 module**. That gives roughly 50 to 100 KB/s downlink, about 50 to 100× ELRS telemetry, with better range than ESP8285 Wi-Fi. It is only useful once the video has been captured.
5. **Dead ends, verified:** the VTX can't emit anything Wi-Fi decodes (5 GHz Wi-Fi is OFDM-only, and 802.11b exists only at 2.4 GHz). The VTX MCU, C03 camera, ESP8285 TOUT, OSD black-level loop and power-rail imaging are all dead.

## Ranking (plausibility × no-solder)

| # | Idea | Needs | P(works as stated) | Result if it works | Score |
|---|------|-------|-------------------|-------------------|-------|
| 1 | Solderless galvanic or capacitive jumper (tape, needle, pressed wire) | Tape, wire, firmware | **0.85** | Same as the main plan (128×96 gray, 30 to 60 fps) | ★★★★★ |
| 2 | AT7456E STAT HSYNC/VSYNC polling as the sync source | Firmware only | **0.6** (clone fidelity is the risk) | Line and field timing, no comparator. Enables 3, 4 and 7 | ★★★★☆ (enabler) |
| 3 | Floating-pad and floating-SPI2 crosstalk probe + internal OPAMP PGA + VSYNC-locked averaging | Firmware only | 0.1 for an image, 0.25 to see line-correlated content | Static-scene ghost image after 1 s to minutes of averaging | ★★★☆☆ (cheap lottery ticket) |
| 4 | SX1280 raw FLRC downlink → Pocket internal ESP32 → Mac | Firmware (BF + 2× ELRS fork) | 0.5 | 50 to 100 KB/s, about 10 fps at 128×96×4 bpp, ELRS-class range | ★★★☆☆ (transport, needs #1) |
| 5 | OSD as a fast FSK keyer for the VTX (char-cell timing in place of SmartAudio) | Firmware only | 0.6 for keying, 0.3 for ≥100 bps at the Mac | 100 bps to 1 kbps VTX→Mac data. A 32×24 1-bit thumbnail every ~1 to 10 s | ★★☆☆☆ (transport, needs #1) |
| 6 | Wi-Fi packet loss as an FM slope detector of the stock VTX + equivalent-time folding | Nothing on the drone (VTX tab only) + Mac script + a 5 GHz AP | 0.15 | A **vertical** brightness profile (≈60 rows × 1 column) of a static scene | ★★☆☆☆ (party trick, truly zero-touch) |
| 7 | RF slope detection of the VTX's own 5.8 GHz field by ESD diodes on floating pins | Firmware only | 0.03 | Same ghost as #3 | ★☆☆☆☆ |
| 8 | Power-rail or current-sense side channel (PA0/PA1) | Firmware only | <0.05 for even a 1-pixel light meter | Maybe a "lens covered" bit | ☆ |
| 9 | Undocumented AT7456E register readback (brightness/black level) | Firmware only | <0.05 | A frame-average brightness scalar | ☆ (10-min test, do it anyway) |
| 10 | Motor-tone acoustic modem → Mac mic | Firmware (BF/ESC beeps) | 0.7 for working, ~0 for video | 50 to 300 bps | ☆ (transport toy) |
| — | VTX emits 802.11 / DSSS | — | 0 | — | dead |
| — | VTX control MCU as a video ADC / reflash | — | ~0 | — | dead |
| — | C03 digital/UART output | — | 0 | — | dead |
| — | ESP8285 TOUT / Wi-Fi sensing | — | ~0 | — | dead |

---

## 1. Solderless jumper (the honest winner)

**Why it beats every clever idea.** The ADC needs a source impedance below about 400 Ω at 2 to 3 MSPS (10-bit, 6.5-cycle sampling; camcap/DESIGN.md §2). Only a real conductor (or a large capacitor) delivers that. A crosstalk "wire" made of fF couplings can't. It doesn't matter whether the conductor is soldered.

Variants, best first:
- **a. Kapton-masked copper tape, CAM pad → RGB-LED pad (PB2), ~5 mm.** Put Kapton over everything first. Punch two pinholes over just the CAM pad and the PB2 pad with a needle. Copper tape with conductive adhesive goes on top and is pressed with a fingernail. **Hazard:** CAM sits next to 5V/GND. A sliver of tape bridging 5V to CAM puts 5 V into the AT7456E VIN and the PB2 pin (PB2 is 5V-tolerant as GPIO, but not in analog mode). Check with a continuity meter before powering up. Add ~100 Ω in series (camcap/DESIGN.md) by using a 0402 resistor held under the tape, or accept the ADC's internal protection with tape alone. Tape resistance is about 10 mΩ.
- **b. Capacitive (no galvanic contact at all).** Keep the Kapton *unpunched* over one pad. Pad-to-tape capacitance through 25 to 50 µm Kapton is about ε₀·3.4·1 mm²/50 µm ≈ 0.6 pF (≈1.2 pF at 25 µm). Into a ~10 to 15 pF node that is a 4 to 8 % divider: ~30 to 50 mV of video ≈ 40 to 60 LSB at 12-bit. It is AC-coupled with no DC path, so you need a per-line clamp in software (camcap/DESIGN.md already has one). With one side galvanic and one side capacitive you get about 2× more. This is the "touch nothing electrically" version and it should still give a recognisable picture.
- **c. Needle tap on the camera cable.** The C03 uses a JST-0.8 3-wire lead. A sewing needle pushed through the insulation of the video wire (yellow/white, identify with a meter against the CAM pad), with a fine wire twisted around it, goes to the TX1 pad (PA9, ADC5_IN2 fast) and is held by Kapton. The board is untouched. The cable is replaceable (a spare C03 lead is cheap if it's ruined).
- **d. Conductive pen (silver ink) trace.** Works (≪1 Ω), but it is hard to remove cleanly. **Graphite pencil** gives 1 to 100 kΩ over 1.5 cm, which is too high for 2.5 MSPS. With 47.5-cycle sampling and 64 px lines it marginally works. Not recommended.

**Experiment (5 min, multimeter only, drone powered off):** check continuity CAM↔PB2 through the tape. Check *no* continuity CAM↔5V and CAM↔GND. Then run the M1 "software oscilloscope" from the main plan on PB2 (ADC2_IN12, slow channel, ≤2.5 MSPS) or PA9.

## 2. AT7456E STAT register as a free line/field clock (firmware-only enabler)

**What the datasheet gives** (MAX7456 rev, AT7456E claims register compatibility):
- STAT (read 0xA0): bit0 PAL, bit1 NTSC, bit2 LOS, **bit3 = ~HSYNC, bit4 = ~VSYNC** (the live states of the open-drain sync outputs), bit5 NVM busy, bit6 reset busy.
- HSYNC/VSYNC/LOS pins (17/18/12) exist, but the CLI resource map shows **no EXTI for them**. They are probably unrouted, so STAT over SPI is the only way in.
- The sync separator is locked to the camera's VIN. "VOUT sync to HSYNC" has fixed, specified delays (datasheet timing table), so STAT edges sit at a fixed offset from the real sync.
- SPI2 runs at 10 MHz (Betaflight `MAX7456_MAX_SPI_CLK_HZ`), or 20 MHz with `max7456_clock = DOUBLE`. One STAT read is 16 clocks plus CS overhead, about 1 µs at 20 MHz or 2 µs at 10 MHz. The H-sync output pulse is µs-wide, so it can be caught.

**How to use it:**
- **Field lock:** a TIM-triggered loop polls STAT only in a ±200 µs window around the predicted VSYNC. That costs about 0.2 % CPU, and the phase error is ±1 µs.
- **Line clock:** measure the VSYNC-to-VSYNC period over ~64 fields. That gives the camera's line period to ≪1 ppm relative to HSI (16.683 ms/262.5). Run a free-running TIM20 at that period and re-phase it every field. An *untrimmed* HSI (±1 %) would drift up to ~150 µs by line 240. Once the line period has been measured against VSYNC, the remaining error is set by HSI short-term wander (≪0.01 % over seconds), ≈ sub-µs by line 240. Horizontal jitter of ~0.5 to 1 µs is ≈ 1 to 2 px at 128 px/line. Acceptable for a thumbnail, worse than an AWD sync detect on the real signal.
- **Equivalent-time sampling (stills):** shift the ADC trigger by Δ = line/512 each field and interleave. A 2.5 MSPS ADC then yields 512 px/line for a *static* scene in ~4 fields per column phase. This works for the main plan too.
- **Synchronous averaging:** the ingredient that makes ideas #3, #6 and #7 even conceivable.

**Caveat:** Betaflight's driver has a comment that on some clones "lower 3 bits of STAT read as zero" even with sync present (`VIN_IS_NTSC_alt`, max7456.c:122). So the AT7456E's bit3/bit4 may be stuck or behave differently. **Test it first.**

**Experiment (firmware-only, 1 evening):** add a CLI command `stattrace` that reads STAT 20,000 times back-to-back at 20 MHz SPI (≈20 to 40 ms) with a DWT cycle-counter timestamp per read, and dumps the bit3/bit4 transitions. Pass criteria: bit3 toggles at 63.5 µs (NTSC), bit4 toggles at 16.68 ms, LOS=0. If bit3 is dead but bit4 works, field lock alone still enables averaging. Risk: none (read-only register). Hold off normal OSD updates during the trace.

## 3. Crosstalk "wireless wire": floating pads and floating SPI2 lines as E-field probes

**The genuinely non-obvious part.** Every SPI2 line to the OSD chip is ADC-capable, and three of them reach OPAMP inputs (from ST's G473C pin data):
| Net | Pin | ADC | OPAMP VINP (PGA, ×2 to ×64, internal route to ADC) |
|---|---|---|---|
| OSD SDOUT (MISO; **tri-stated by the OSD whenever CS is high**) | PB14 | ADC1_IN5, ADC4_IN4 | OPAMP2, OPAMP5 |
| OSD SCLK | PB13 | ADC3_IN5 | OPAMP3/4/6 |
| OSD SDIN (MOSI) | PB15 | ADC2_IN15, ADC4_IN5 | — |
| (OSD CS) | PB12 | ADC1_IN11, ADC4_IN3 | OPAMP6 — **keep driven high** |
| RGB-LED pad (floating pad near CAM) | PB2 | ADC2_IN12 | (VINM only) |
| TX1 pad | PA9 | ADC5_IN2 (fast) | — |
| Blue LED net | PC4 | ADC2_IN5 (fast) | — |
| SmartAudio wire to the VTX MCU (half-duplex, idle between frames) | PA2 | ADC1_IN3 | (VOUT only) |

The SPI2 traces are the only MCU nets that physically *end at the video chip*. Switch SCK/MOSI to analog (CS high, so the OSD ignores them) and each net becomes a high-impedance antenna running from the MCU to the AT7456E.

**Physics check (honest):**
- On the MAX7456/AT7456E HTSSOP-28, the SPI pins (8 to 11) and the video pins (VIN 22, VOUT 26, SAG 25) are on *opposite sides* of the package. In-package coupling is therefore negligible, and any useful coupling has to come from board routing (an SPI trace passing a CAM→VIN or VOUT→VTX trace).
- On a 4-layer board with a ground plane, adjacent-but-separated traces couple roughly 0.001 to 0.05 pF. Into a floating net of ~10 to 15 pF (trace + two pins + ADC S/H 5 pF), that gives 0.7 V × (0.001 to 0.05)/12 ≈ **0.06 to 3 mV**, or 0.07 to 4 LSB at 12-bit (0.8 mV/LSB).
- With PGA ×16 (G4 OPAMP GBW ≈13 MHz → ~0.8 MHz bandwidth at ×16; ×4 → ~3 MHz), that becomes 1 to 60 LSB. The noise floor is ADC ~2 LSB rms, plus *line-locked* digital interference from the OSD's own 27 MHz pixel engine, which will dominate. Subtract a lens-covered reference to remove it.
- Synchronous averaging over N fields gains √N. Coupling of 0.01 pF needs about N≈100 to 1000 fields (2 to 17 s) for a static grey-scale ghost. Coupling of 0.001 pF needs minutes.
- **The DC problem:** a floating net has no bias and will drift into an ESD clamp. Fixes: re-park it (drive low for ~1 µs in the horizontal blanking every line, then switch back to analog; leakage of ≤100 pA into 12 pF drifts only ~0.5 mV per line), and alternate low/high parking on alternate fields to recover both signal polarities near the ADC rails. Or enable the ~40 kΩ pull-up. That high-passes at ~300 to 400 kHz, so you get an *edge-detected* image, which can be integrated along each line in software.
- **Precedents:** compromising emanations from video signals (van Eck 1985; Kuhn 2003; Deep-TEMPEST 2024 recovers HDMI images through EM). Screaming Channels (2018) shows a mixed-signal chip leaking analog/digital activity into its own radio. Here it is the reverse coupling, on one PCB. These precedents work at 1 to 10 m with SDRs because the leaking signal is digital, high-amplitude and broadband. Our source is 0.7 V analog over mm distances, which is better geometry but a much weaker receiver.

**Verdict.** Unlikely to give a usable live picture. It is cheap to test once the main plan's "software oscilloscope" exists, because it is the same code with different pins plus #2.

**Experiment (firmware-only, after #2 works):**
1. `xprobe <pin> <pga_gain> <fields>` captures 240 lines × 128 samples, locked to VSYNC/HSYNC from STAT, averages over `fields`, and dumps over MSP.
2. Run it twice per pin: lens toward a bright window with a black bar taped on the lens, then lens covered. Diff the two.
3. Pins in order: PB2, PA9, PB14 (MISO, PGA via OPAMP2), PB13 (SCK, PGA via OPAMP3), PB15, PC4, PA2.
4. Pass: the diff image shows the bar at a consistent position (and it moves when you rotate the drone). Report SNR vs N.
5. Do the same with the VTX in PIT and at 400 mW. If the result changes, that's idea #7.

Ground truth: verify that the OPAMP output → ADC internal channel mapping is right in RM0440 (OPAMP1→ADC1_IN13, OPAMP2→ADC2_IN16, OPAMP3→ADC2_IN18/ADC3_IN13, OPAMP6→ADC4_IN17; I'm recalling this, so check it).

## 4. SX1280 raw downlink to the Pocket's internal module (a new transport twist)

- ELRS telemetry is ~1 KB/s because of the protocol (tiny telemetry payload per packet, 1:2 ratio), not because of the radio. The SX1280 itself does **FLRC at 1.3 Mb/s raw** (ELRS's F500/F1000 modes use it, ~650 kb/s after CR ½) and **GFSK up to 2 Mb/s**, with 127 to 255-byte payloads.
- **Downlink:** a custom ELRS-RX "video mode" (on the drone's ESP8285 + SX1280) bursts 120 to 127-byte packets back-to-back and drops to a short RC uplink slot every 4 ms. At ~650 kb/s effective, 127 B ≈ 1.6 ms airtime, so ~500 to 600 packets/s ≈ **60 to 75 KB/s**. That's ~10 to 12 fps at 128×96×4 bpp.
- **Ground side:** the Pocket's internal module is **ESP32 + SX128x** (ExpressLRS targets.json: "RadioMaster Pocket Internal 2.4GHz TX", platform esp32, Zorro layout). Its forked firmware receives and forwards over CRSF UART (5.25 Mbaud) → EdgeTX → USB-VCP, or over the module's own ESP32 Wi-Fi as UDP to the Mac. Wi-Fi is also 2.4 GHz, so it self-interferes; schedule it in gaps or prefer USB.
- **FC → RX:** raise CRSF UART3 from 420 kbaud to ~1.87 to 3 Mbaud. ESP8285 UART handles it.
- **Why it beats the "ESP8285 Wi-Fi bridge" already covered:** sensitivity is −99 dBm (FLRC) vs about −90 dBm for ESP 802.11b, and you keep a proper ELRS-style RC uplink on the same radio, with no Wi-Fi control loop. The cost is two firmware forks (RX and the Pocket internal module), and you must not brick the internal module (it has a Wi-Fi/UART recovery path).
- **Experiment:** flash a stock ELRS F1000 bind and measure link quality in the backyard, which gives the FLRC range baseline. Then build a minimal "spam FLRC packets" test with the ELRS codebase's SX1280 driver on a spare ELRS RX if you have one (not the drone's, to start).

## 5. Make the OSD the keyer, not SmartAudio (VTX→Mac data, faster)

- **The current keying path:** SmartAudio is 4800 baud half-duplex. A set-frequency command plus reply is ~30 ms, so ≲30 changes/s, plus RTC6705 PLL relock.
- **The twist:** the VTX already FM-modulates whatever luma it receives. The OSD can make VOUT solid white or black per 12×18-pixel character cell (local-background + white glyph = solid block, or LOS-style gray via VM1), with no VTX command at all. So the VTX carrier hops by the luma deviation (several MHz) at **character-cell timing**: ~1.7 µs horizontally, ~1.1 ms per text row, 60 fields/s.
- **Limit:** the Mac side can't resolve that. CCA/wdutil runs at ~1 Hz. Packet-loss timing (UDP flood from a 5 GHz AP on UNII-3 ch 149 to 165, overlapping 5745 to 5825) gives ~1 to 5 kHz sampling of "jammed or not". Realistic throughput is **≈100 bps to 1 kbps**, which is a 32×24 1-bit thumbnail every ~1 to 10 s. That's 100× the plan's 5 to 20 bps estimate, but still not video, and it still needs the FC to have the picture (#1).
- **Experiment:** OSD full-screen white (all cells LBC + 0xFF-style solid glyph) vs black at 2 Hz, with the VTX tuned so the white deviation lands in-channel and the black deviation doesn't. Log Mac UDP loss per 1 ms bin.

## 6. Zero-touch party trick: Wi-Fi packet loss as an FM discriminator of the *stock* camera video

- The VTX's instantaneous frequency = centre + k·luma. Tune the VTX (Betaflight VTX tab, nothing else) so the carrier sits on the *edge* of the Mac's 5 GHz channel: bright luma pushes it into the 20 MHz channel and dark luma doesn't. Set power and distance (PIT/25 mW, several metres) so in-channel jams and adjacent doesn't.
- **Receiver:** a UDP flood of short frames from the AP to the Mac. Loss/no-loss per packet, with pcap timestamps (~10 to 50 µs jitter), folded modulo the measured field period (equivalent-time sampling of a static scene).
- **What comes out:** loss probability vs raster time. Packets are ≥20 to 50 µs, about the same as a line, so there's **no horizontal resolution**. You get a vertical APL profile (~60 rows). The Wi-Fi AGC and the camera's AGC/WDR smear it. P ≈ 0.15.
- **Why include it:** it is the *only* idea here that touches neither the drone hardware nor its firmware. It wrecks home Wi-Fi on that channel while it runs.

## 7. RF self-interference: does the VTX's own field "demodulate" onto floating pins?

- FM is constant-envelope, so plain rectification by ESD diodes gives DC with no video. It needs **FM→AM conversion** (slope detection) from a frequency-selective path: antenna mismatch, the PA output network, or board standing waves. Deviation of a few MHz against a network with ~100s of MHz of bandwidth leaves ≲1 % AM. Rectified RF on a floating pin from 25 to 400 mW on the same board might be 10 to 100 mV, so ≲0.1 to 1 mV of video. That is right at the edge, and it overlaps #3's ghost.
- **Lever:** the VTX table includes LOWRACE 5362 MHz, far outside the antenna's design band, where slopes are steepest. Sweep all 48 channels × 5 powers while running #3's `xprobe`. If the diff image strength depends on the VTX channel, you've found it. Reference: ADI MT-096, RFI rectification.
- P ≈ 0.03. It costs nothing extra once #3 exists.

## 8. Power-rail and current-sense side channel (PA0 VBAT, PA1 current): dead for video

- **Content-dependent current:** a camera driving 0.3 to 1.0 V into a 75 Ω termination would swing ~10 mA with picture level. The MAX7456 VIN is a high-Z clamp input (AC-coupled 0.1 µF, datasheet), and FPV AIOs usually don't terminate, so the real swing is probably ≪1 mA. The OSD VOUT driver into the VTX input is AC-coupled (C_OUT in the typical circuit), so the *frame-average* current carries no APL information. The VTX PA is FM, so its current is constant.
- **Measurement chain:** the current-sense amplifier plus RC filter on PA1 is typically ~kHz bandwidth, which removes all line structure. Resolution is ~10 to 20 mA/LSB at 1S whoop scales. On top of that, **the C03 has AGC/auto-shutter/D-WDR** (vendor specs), which actively holds the average brightness constant. That kills even a light meter.
- **Expected SNR** of the frame-average brightness at PA1: below −20 dB per sample. Recoverable only as "lens covered vs not" after seconds of averaging, if at all.
- **Experiment (stock firmware, 2 min):** in the Configurator Power tab with motors off, read the current with the lens covered vs pointed at a lamp, repeated 5×. Expect no difference. If there *is* one, the camera output is terminated, which is useful for the main plan's levels anyway.

## 9. AT7456E internals beyond the overlay

- **OSDBL (0x6C/0xEC):** bit4 turns automatic OSD black-level control on or off. **Bits[3:0] are "factory preset, do not modify"** in both the MAX7456 and AT7456E datasheets. The loop sets the *inserted character* black level; nothing documents a readback of measured input black.
- **No ADC, no test/readback mode, no brightness detector** is documented in either datasheet. The AT7456E's documented differences are 512 characters (CA[8] via CMAL[6]) and slightly different timings. "Local background" (LBC) just replaces video with gray in the character box. It's output-only.
- **Experiment (10 min, read-only, safe):** dump every *read* address 0x80 to 0xFF twice, once with the lens covered and once with it pointed at a lamp, and diff. **Never write** unknown addresses, and never write CMM (NVM writes).
- P(a hidden brightness register) < 5 %. It is still the cheapest test on this page.

## 10. Other footholds checked

- **VTX control MCU (SmartAudio side).** Betaflight sees it as SMARTAUDIO on UART2, so there's a small MCU in front of the RTC6705-class synthesiser. On 5-in-1 AIO VTXs that MCU drives the synth's 3-wire SPI and a PA bias DAC/PWM. If it has an ADC, the ADC watches PA power or temperature, not the video line (the video goes straight into the synth's modulation input). SmartAudio has no firmware-update command, and there are no known exposed SWD pads for it. **Dead.** One footnote: the SmartAudio wire (PA2) is another floating probe for #3, and it ends at that MCU, which sits beside the modulator.
- **C03 camera.** 3 wires (CAM/GND/5V), JST-0.8, 1/3" CMOS, NTSC only, AGC/D-WDR. There is no OSD-menu joystick wire and no RunCam camera-control pin. **No digital output.** Any internal sensor/DSP test pads would need opening the camera and fine soldering, which is out of scope. **Dead.**
- **ESP8285.** TOUT is a 10-bit SAR. `system_adc_read_fast` reaches only ~tens to ~100 kS/s with Wi-Fi off, which is ≥20× too slow for line structure. On BetaFPV's integrated RX it is almost certainly unrouted. No video trace is anywhere near the RX section. "Wi-Fi sensing" / CSI is at 2.4 GHz, while the VTX starts at 5362 MHz. **Dead.**
- **The VTX emitting 802.11 / DSSS.** 802.11b/DSSS is a **2.4 GHz-only** PHY, and the VTX can't go below ~5.3 GHz. At 5 GHz every Wi-Fi chip only syncs on OFDM L-STF/L-LTF preambles (802.11a/n/ac/ax). That needs coherent I/Q with 20 MHz bandwidth and phase accuracy. The VTX is an FM VCO whose modulation input is band-limited video (~5 to 6 MHz, often pre-emphasised), and the OSD's pixel clock is ~6.75 MHz. It can't synthesise the preamble's 0.8 µs-periodic structure with correct phases. **Physically impossible** (not merely hard). The fastest VTX→Mac channel is energy/loss keying (#5), ~≤1 kbps.
- **SX1280/ESP8285 hearing the VTX.** Wrong band (2.4 vs 5.3 to 5.9 GHz). **Dead.**
- **PF0/PF1.** The MCU runs from HSI (no HSE crystal; camcap/DESIGN.md), so PF0 (ADC1_IN10) and PF1 (ADC2_IN10) are probably unconnected stubs. They make poor antennas with no nearby trace, but they cost nothing to add to the #3 sweep.
- **Motor-tone acoustic modem** (DShot beacon tones → Mac mic, FSK). 50 to 300 bps. A transport toy, not a capture method.

## Suggested order

1. **#9 and #2** (read-only SPI register work, one evening). If STAT bit3/bit4 work, you have wire-free sync.
2. **#1a/b** (tape jumper) + the main plan's capture, using #2 for sync if the AWD path is fussy.
3. **#3** as a one-evening lottery ticket using the same capture code (add #7's VTX-channel sweep for free).
4. **#4** only if a live, longer-range in-flight feed is wanted beyond the ESP Wi-Fi bridge.

## Sources

- MAX7456 datasheet (Analog Devices/Maxim), pin description, STAT/OSDBL, input clamp, LOS: https://www.analog.com/media/en/technical-documentation/data-sheets/MAX7456.pdf (copy: https://datasheet.chipsmall.com/MAX7456EUI/657632.pdf)
- AT7456E datasheet (Hangzhou Zhongke Micro), HTSSOP28, 512 chars, OSDBL[3:0] factory preset: https://file01.andesource.com/dkpdf/AT7456E_001.pdf
- Betaflight MAX7456 driver (STAT bits, clone quirk, SPI 10/20 MHz): https://github.com/betaflight/betaflight/blob/master/src/main/drivers/max7456.c
- Betaflight BETAFPVG473 board page: https://betaflight.com/docs/wiki/boards/current/BETAFPVG473
- BetaFPV C03 camera specs: https://betafpv.com/products/c03-fpv-micro-camera
- ExpressLRS targets (Pocket internal = ESP32): https://github.com/ExpressLRS/targets/blob/master/targets.json
- Oscar Liang, Radiomaster Pocket (internal module, CRSF 5.25 Mbaud): https://oscarliang.com/radiomaster-pocket
- Semtech SX1280 datasheet (FLRC 1.3 Mb/s, GFSK 2 Mb/s): https://www.semtech.com/products/wireless-rf/lora-connect/sx1280
- ExpressLRS telemetry bandwidth: https://expresslrs.org/info/telem-bandwidth
- STM32G4 RM0440 (OPAMP PGA, ADC internal channels, DMAMUX/timer triggers): https://www.st.com/resource/en/reference_manual/rm0440-stm32g4-series-advanced-armbased-32bit-mcus-stmicroelectronics.pdf
- Kuhn, "Compromising emanations" (UCAM-CL-TR-577): https://www.cl.cam.ac.uk/techreports/UCAM-CL-TR-577.pdf
- Deep-TEMPEST (2024): https://arxiv.org/abs/2407.09717
- Camurati et al., Screaming Channels (CCS 2018): https://s3.eurecom.fr/tools/screaming_channels/
- ADI MT-096, RFI rectification concepts: https://www.analog.com/media/en/training-seminars/tutorials/MT-096.pdf
