# Analog / RF front-end tricks: 5.658 GHz FM-video → something in the house

_web/repo research from 12/26, nothing bought or tested yet. see the README section "receiving the vtx with commodity radios" for the short version._


Scope: turn an ~18 MHz-wide FM NTSC carrier (TX tunable 5362–5945 MHz, 25 mW on the bench) into a signal a household device can use, built from salvaged parts. I researched this on the web and checked the numbers myself (path loss, diode sensitivity, injection-lock range). Nothing below has been bench-tested.

## 0. Numbers every option shares

**Link budget** (25 mW = +14 dBm, ~2 dBi on the TX, 2 dBi RX unless stated):

| Distance | FSPL @5.658 GHz | RX power (2 dBi RX) | FSPL @11.316 GHz (2nd harmonic) |
|---|---|---|---|
| 0.1 m | 27.5 dB | ≈ −9 dBm | 33.5 dB |
| 0.3 m | 37.0 dB | ≈ −19 dBm | 43.1 dB |
| 1 m | 47.5 dB | ≈ −29.5 dBm | 53.5 dB |
| 3 m | 57.0 dB | ≈ −39 dBm | 63.1 dB |
| 10 m | 67.5 dB | ≈ −49.5 dBm | 73.5 dB |
| 30 m | 77.0 dB | ≈ −59 dBm | 83.1 dB |

The thermal noise floor in 18 MHz with NF 6 dB is about −95 dBm. A superhet/mixer path therefore has 35–65 dB of carrier-to-noise to spare at bench distances. A diode with no gain ahead of it has far less.

**Signal facts.** Analog FPV is FM NTSC. Audio rides on 6.0/6.5 MHz subcarriers at ±25 kHz deviation ([OpenVTX RTC6705 notes](https://hub.allspice.io/AllSpiceMirrors/incutec-OpenVTX/src/branch/main/research/rtc6705-replacement.md)). One TX spec sheet gives "FM, ~18 MHz bandwidth" with the deviation field left blank ([rigpix TX06](https://rigpix.com/atv/eachine_tx06.htm)). From Carson's rule with an 18 MHz occupied bandwidth, peak video deviation comes out around ±2.5 to ±5 MHz. I inferred that range; no source states it. PySDR demodulates a real FPV capture at only 10 MS/s with plain phase differencing ([PySDR ch. 25](https://pysdr.org/content/fpv_video.html)). Commercial FPV RX chips (RTC6715) use a 480 MHz IF and need about −80 dBm ([RTC6715 datasheet mirror](https://datasheetspdf.com/amp-datasheet/785220/RTC6715.html), [BATC 5.6 GHz wiki](https://wiki.batc.org.uk/5.6_GHz)).

**Key enabler: the TX is retunable over 583 MHz.** You never have to build a filter whose edge lands on 5658. Measure or guess where your filter skirt or LO is, then retune the drone to it.

**Mac audio input is a dead end for pictures.** Mac audio ADCs are sigma-delta converters with a digital decimation filter, so anything above about 20 kHz (or ~45–90 kHz on 96/192 kHz interfaces) is removed, not aliased. That rules out equivalent-time or undersampling tricks. NTSC needs ~4.2 MHz. At best you would get about 1–5 "pixels" per line. **It is still a very good diagnostic.** The 15.734 kHz line rate and the 59.94 Hz field rate both sit inside the audio band. Any detector output fed to the Mac line-in (through a 1:10 divider and a DC block) will show a sharp line at 15.734 kHz on a spectrum view, and you can hear it as a whine. That proves the detector and slope work before you build the video amplifier. Mac Wi-Fi gives no raw IQ access, so it is not an RF capture path.

**The realistic display.** Use a TV or monitor with composite AV-in (yellow RCA or a 3.5 mm "AV" jack), or a USB composite grabber (EasyCap) if one exists in the house. Point an iPhone/Continuity Camera at the TV. A TV with an analog NTSC (cable/antenna) tuner can also act as a ~90 dB-gain IF strip with AGC and a built-in slope detector (see options 3–4). Check the TV menu for "analog channels" or "Air/Cable analog scan". Many US sets sold up to roughly the mid-2010s still have NTSC tuners. Some newer ones do not.

---

## Option 1 (rank 1): Crystal-video receiver = antenna + filter-skirt slope + Schottky diode + video amp → TV AV-in

**Physics.** A crystal video receiver is an antenna, a wideband diode detector and a video amplifier ([rfessentials](https://rfessentials.com/rf-knowledge-base/how-do-i-design-a-crystal-video-receiver-for-simple-low-cost-signal-detection/), [ELINT ch. 3.8](https://www.globalspec.com/reference/60396/203279/3-8-Crystal-Video-Receivers)). An FM carrier has a constant envelope, so a diode alone outputs only DC. Put a frequency-selective element in front and park the carrier on its skirt. Instantaneous frequency then becomes amplitude, and the diode recovers baseband video. This is classic slope detection ([radio-electronics](https://www.radio-electronics.com/info/rf-technology-design/fm-reception/fm-slope-detector-discriminator.php), [AllAboutCircuits](https://www.allaboutcircuits.com/technical-articles/understanding-slope-detectors-for-fm-demodulation/)).

**Slope needed.** Power swing ΔP/P ≈ 0.23 × s[dB/MHz] × D[MHz p-p]. With D ≈ 5–10 MHz p-p:
- s ≈ 0.1 dB/MHz (patch-antenna edge, Wi-Fi ceramic filter skirt): ~±6–12 % modulation. That is weak, about a 12–15 dB SNR penalty.
- s ≈ 0.3–0.5 dB/MHz (a single resonator with loaded Q ≈ 200–400, 3 dB BW ≈ 15–30 MHz): ±25–60 % modulation. This is near ideal and the skirt stays roughly linear over the deviation.

**Slope elements from the house, best first:**
1. **Copper-pipe or tin-can cavity resonator** tuned with a brass screw, with SMA or wire-loop coupling in and out. Copper pipe end-cap bandpass filters are a known amateur microwave build ([KB9MWR 10 GHz pipe-cap filters](https://www.qsl.net/kb9mwr/projects/uwave/Copper%20Pipe%20End%20Cap%2010%20GHz%20Bandpass%20Filters.pdf)). Loose coupling gives high Q (steep, lossy). Tighter coupling gives lower Q. Retune the drone onto the −3 dB point.
2. **Waveguide just below cutoff.** TE11 cutoff for a circular pipe at 5.65 GHz needs ≈ 31 mm ID; 1¼" copper pipe is ≈ 32–35 mm. Attenuation is ≈ 145 dB/m at 1 % below cutoff and ≈ 205 dB/m at 2 % below. A 5–10 cm length therefore gives a 0–15 dB ramp over ~100 MHz, only ≈ 0.1–0.15 dB/MHz. It works but is shallow ([waveguide-below-cutoff glossary](https://www.rfessentials.com/resources/rf-glossary/waveguide-below-cutoff/)).
3. **The patch antenna of a salvaged 5.8 GHz Doppler module.** It is already tuned to about 5.8 GHz with a bandwidth of ~100–200 MHz. Retune the drone to its edge (for example 5.65–5.70 GHz). Zero extra parts, shallow slope.
4. **A 5 GHz Wi-Fi ceramic or SAW filter or diplexer** from a dead router (5150–5850 MHz pass), with the drone at 5362 or 5945 on the edge. Skirts are usually tens of dB over ~100–200 MHz. Shallow, and the parts are tiny.

**Diodes.** Sensitivity is the whole game.
- A real microwave Schottky biased at ~5–20 µA (HSMS-286x class): ~25 mV/µW and TSS ≈ −55 dBm at 5.8 GHz (2 MHz video BW). The zero-bias HSMS-2850 is specified only below 1.5 GHz (−57 dBm TSS, 40 mV/µW at 915 MHz) ([HSMS-285x datasheet](https://datasheetspdf.com/pdf/512977/AgilentTechnologies/HSMS-285x/1), [Avago AN1089](https://www.rf-microwave.com/app/resources/uploads/diodes/AN1089.pdf)).
- Likely household sources:
  - The mixer diode or mixer transistor in a 5.8/10.5 GHz Doppler motion-sensor module (ceiling lights, LED "radar" bulbs, some auto-doors). These come with a matched 5.8 GHz patch antenna attached ([HB100 teardown](https://www.allaboutcircuits.com/news/teardown-tuesday-hb100-doppler-radar-module/), [Hackaday Doppler teardown](https://hackaday.com/2017/09/11/doppler-module-teardown-reveals-the-weird-world-of-microwave-electronics)). Disable the oscillator (cut its supply) and the mixer becomes a detector.
  - The power-detector diode on an old router or Wi-Fi PA board.
  - 1N5711/BAT4x-class small-signal Schottkys. They do work at 5.8 GHz but I'd guess 15–20 dB worse (TSS around −35 to −40 dBm) because of junction capacitance. That is my estimate, not a datasheet figure.
- Germanium (1N34) and silicon junction diodes are hopeless at 5.8 GHz.

**SNR estimate (square-law region: video SNR rises ~2 dB per dB of RF above TSS, ≈ 8 dB SNR at TSS):**

| Setup | 0.3 m | 1 m | 3 m |
|---|---|---|---|
| Good diode, s=0.3 dB/MHz, 3 dB slope loss | ≈ −22 dBm → saturating/linear, excellent | −32.5 dBm → ~40+ dB SNR, clean | −42 dBm → ~25–30 dB, light snow |
| Poor salvaged diode (TSS −38 dBm), s=0.3 | ~35 dB, good | ~10–15 dB, heavy snow, sync marginal | nothing |
| Any diode, s=0.1 (antenna/filter edge only) | usable | marginal | nothing |

A recognizable picture needs ~20 dB p-p/rms; "good" needs ≥35 dB. A salvaged 5 GHz LNA from a router front-end module (+12–15 dB, 3.3 V; you must find the LNA-enable pin) ahead of the diode moves every column out by ~3×. A small dish or "cantenna" on the receive side adds another 10–15 dB.

**Video amplifier.** At −30 dBm a decent diode outputs about 1 µW × 25 mV/µW ≈ 25 mV DC with roughly 5–15 mV p-p video riding on it. A TV wants ~1 V p-p into 75 Ω, so you need about 40–50 dB of gain flat to ~4.5 MHz. Use two or three common-emitter stages with salvaged 2N3904/BC547-class transistors (fT 300 MHz), or any salvaged video op-amp. Then add an emitter follower to drive 75 Ω and a ~4.5 MHz low-pass (series L, shunt C) to remove the 6.0/6.5 MHz audio subcarriers, which otherwise show as herringbone.

**Polarity.** The TV expects sync tips negative. Pick the slope side (drone above or below the resonance) or use an odd or even number of inverting stages to get it right. A wrong polarity shows as a negative image that will not lock.

**Expected picture.**
- Monochrome or weak/unstable colour. The 3.58 MHz chroma survives only if the slope is linear and the amplifier is flat to 4 MHz.
- Some gray-scale compression or "solarizing" from skirt curvature.
- Recognizable at 0.3–1 m with a good diode and resonator. Snowy at 3 m unless an LNA or dish is added.
- 5 GHz Wi-Fi bursts from routers appear as flicker bars, because the detector is broadband outside the resonator. Turn 5 GHz Wi-Fi off during tests.
- Modern TVs may blank noisy video (video squelch). The BATC wiki notes this and mentions squelch-defeat or sync-processor fixes ([BATC](https://wiki.batc.org.uk/5.6_GHz)). An old CRT or a cheap car monitor is more forgiving.

**Effort.** Medium: a resonator plus about 15 discrete parts for the amplifier, built on copper-clad "dead-bug" style. Development uses the Mac line-in check (15.734 kHz line visible) first, then the TV.

**Risk.** Very low. Everything is receive-only and microvolts.

**Precedent.** Crystal video receivers are textbook ELINT and radar-warning practice. Slope detection of FM on AM receivers is a long-standing hobby trick ([Hackaday junk-bin downconverter: FM on an AM radio by slope detection](https://hackaday.com/2014/10/06/dusty-junk-bin-downconverter-receives-fm-on-an-am-radio)). I found no published "diode-only FPV video" build. FPV detector products and firmware lock on carrier power and use audio buzz, not pictures ([PortaPack FPV-Detect](https://github-wiki-see.page/m/portapack-mayhem/mayhem-firmware/wiki/FPV-Detect)).

**Verdict.** Best purely analog, household-parts path. The physics closes at bench range. The make-or-break parts are a genuinely microwave-grade diode and a resonator with a 0.3 dB/MHz-class skirt.

---

## Option 2 (rank 2, high upside, speculative): Doppler-module oscillator as LO → mixer IF → TV analog tuner (the TV does slope detection)

**Physics.** A 5.8 GHz Doppler module is a ~5.8 GHz free-running microstrip oscillator plus a mixer, often a single self-oscillating transistor ([Hackaday 2024 dissection](https://hackaday.com/2024/07/01/so-much-going-on-in-so-few-components-dissecting-a-microwave-radar-module), [self-oscillating-mixer patent](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/5280290), [RCWL-0516 notes](https://github.com/jdesbonnet/RCWL-0516)). Put the drone at f_LO ± f_IF. The mixer then outputs the full 18 MHz FM signal at f_IF. Pick f_IF in a band the TV's analog tuner covers, such as VHF-low ch 2–6 (54–88 MHz), VHF-high ch 7–13 (174–216 MHz) or a cable channel, and the TV tuner supplies ~90 dB of gain plus AGC. Its IF SAW Nyquist slope (~1.5 MHz wide at the picture carrier) acts as a slope detector. Put the FM rest frequency on the Nyquist slope so the sync tips (one deviation extreme) fall in the passband. That gives maximum carrier = sync, which is exactly NTSC negative modulation, so TV AGC and sync can lock.

**Link.** −30 dBm at 1 m minus ~10 dB conversion loss gives ≈ −40 dBm (+9 dBmV) into the TV, a strong signal. On RF grounds alone, range is fine even beyond 30 m (the module's patch antenna adds ~6 dBi).

**Problems.**
- **Unknown IF path.** The module's IF pin is filtered for a Doppler output in the Hz–kHz range by bypass capacitors and an op-amp. You must tap the mixer node and remove or replace the RF bypass capacitor (≈100 pF–1 nF, which shorts tens of MHz). Some modules pulse or duty-cycle the oscillator (the HFS-DC06 style outputs only a logic level) or are super-regenerative with ~20 kHz quench (RCWL family). Those chop the LO and need the pulsing defeated.
- **The LO is not stable.** Free-running microstrip oscillators drift MHz with temperature. That is fine for an 18 MHz FM signal and the TV's fine-tune or AFC, but you have to find the LO first. Two ways: watch the module's own leakage on the drone's goggles if you have them, or sweep the drone channel and scan TV channels.
- **Lots of clipping.** The TV's 6 MHz channel versus ±2.5–5 MHz deviation means the carrier swings far past the ~1.5 MHz Nyquist slope. Expect a high-contrast, posterized black-and-white picture with plausible sync, not a clean image.
- **Not every TV can be used.** Not every TV still has an analog tuner, and some blank analog "no signal" aggressively.

**Effort.** High: SMD surgery on a microwave board plus a coax pigtail to the TV's F-connector.

**Risk.** Low to moderate. The module is itself a 5.8 GHz transmitter at roughly 0 dBm, legal ISM. It interferes with your own drone link only if the two are close in frequency.

**Precedent.** The general principle (junk-bin downconverter plus slope detection on a detuned receiver) is precedented ([Hackaday 2014](https://hackaday.com/2014/10/06/dusty-junk-bin-downconverter-receives-fm-on-an-am-radio)). TV-tuner FM reception patents exist ([US5146338](https://patents.google.com/patent/US5146338)). I found no source for this exact module-to-TV-tuner build.

### Option 2b (exotic): injection-locked Doppler oscillator as a direct FM discriminator

Bring the drone's antenna within ~5–10 cm of the module (≈ −10 dBm injected) and tune the drone onto the module's free-running frequency. Adler's lock range ≈ (f0/2Q)·(V_inj/V_osc). With Q ~ 30 and −10 dBm into a ~0 dBm oscillator, that is ≈ ±25–30 MHz, wider than the deviation. The oscillator then tracks the FM. Its phase offset is proportional to the frequency error, so the built-in mixer's output (once its bypass capacitor is removed) is baseband video directly. Same video amplifier and TV AV-in as option 1. This is elegant: no filter, gain from the oscillator, and it is how injection-locked FM demodulators work. I calculated the lock range myself and found no FPV precedent. **Verdict: worth a 30-minute experiment only if a module is already open on the bench.** It is not a plan of record.

---

## Option 3 (rank 3): Ku-band satellite LNB on the drone's 2nd harmonic (11.3 GHz)

**Physics.** Cheap VTXs radiate a 2nd harmonic. At 5658 it lands at 11.316 GHz, inside the Ku band, and the deviation doubles to ~36 MHz occupied, like old analog satellite FM TV. Possible LOs in a US house:
- Universal 9.75 GHz → IF 1566 MHz (satellite-IF band, no household demodulator).
- North-American 10.75 GHz → 566 MHz.
- Legacy DirecTV/Dish DBS 11.25 GHz → 66 MHz, which is TV channel 4 ([satsig LNB table](https://www.satsig.net/lnb/explanation-description-lnb.htm), [LNB LO discussion](https://www.ecoustics.com/electronics/forum/home-video/LNBs-Part2-468951.doc)).

Drone retuning shifts the IF by 2 MHz per MHz. For example, an 11.25 GHz LO with the drone at 5.70–5.90 GHz gives IF 150–550 MHz, which covers TV channels 7–13 and the cable channels.

**Link.** I couldn't find measured harmonic levels. If the harmonic is −40 dBc (a guess), that is −26 dBm EIRP. At 1 m, with ~53.5 dB loss and a bare feedhorn of ~9 dBi, ≈ −70 dBm reaches an LNB with NF ~1 dB. In 36 MHz that is a C/N of ~25 dB, well above the FM threshold. On a dish it would work even at 30 m. So if the harmonic exists at all, the RF side works.

**Problems.**
- Harmonic level unknown. Better VTXs filter it.
- An IF below 950 MHz is outside the LNB's specified IF band. Gain is probably reduced but not zero. Untested.
- The LNB needs 13–18 V on the coax: a wall-wart plus a home-made bias-T (choke plus DC-block capacitor), or the satellite receiver's own LNB power through a power-passing splitter.
- Modern SWM/"Reverse-band" LNBs re-channelize and probably will not pass a stray carrier. Legacy LNBs only.
- The demodulator is again the TV analog tuner's slope, and with double deviation the clipping is worse.

**Effort.** Medium, if a legacy dish or LNB sits in a garage or on the roof.

**Risk.** Low, but keep the bias-T away from the TV's tuner input. The DC must not reach the TV.

**Precedent.** BATC members routinely retask LNBs for amateur bands using the formula IF = LO − f ([BATC forum](https://forum.batc.org.uk/viewtopic.php?p=11360), [BATC Es'hail-2 LNB page](https://wiki.batc.org.uk/Es'hail-2_LNBs_and_Antennaes)). The harmonic-reception twist is my own idea, untested.

---

## Option 4 (rank 4, low likelihood): C-band LNB, 5150 MHz LO, fundamental

IF = 5658 − 5150 = 508 MHz. Retuning the drone to 5362 gives 212 MHz (TV channel 13). The image band sits at 4642 MHz. But:
- The C-band LNB's input LNA and filter are built for 3.4–4.2 GHz, and the LO at 5150 sits above that band. The IF band is 950–1750 MHz.
- 5.6 GHz is out of band, probably attenuated by tens of dB. LNB gain (~60 dB) and a −30 dBm signal at 1 m could still leak through usefully, but that is unverified.
- Some dual-LO "5150/5750" C-band LNBs exist ([Swedish Microwave C-LNB 5.15/5.75](https://www.everythingrf.com/products/low-noise-blocks/swedish-microwave-ab/698-771-c-lnb-5-15-5-75-ghz)). With the drone at 5945, a 5750 LO gives a 195 MHz IF. Still no household FM-video demodulator for it except the TV-tuner slope.
- C-band LO stability is ±100 kHz or worse, which is irrelevant here ([satsig](https://www.satsig.net/topics/satsig-topic-num=1177408580.htm)).

**Verdict.** Physically fine but almost no US household has a C-band LNB. Only relevant if one turns up.

---

## Rejected or minor

- **2.4 GHz device harmonics as LO.** Wi-Fi and BT emit hopping or bursty OFDM, not CW, and no 2829 MHz source exists. A microwave-oven magnetron (2.45 GHz; 2nd harmonic 4.9 GHz → IF ≈ 750 MHz) is kilowatt-level, noisy and 60 Hz-modulated. **Dangerous, do not do it.** RCWL-0516 (3.18 GHz; 2nd harmonic 6.36 GHz → IF 400–700 MHz) is super-regenerative and quench-pulsed at 20 kHz, so it produces garbage IF.
- **5.8 GHz cordless phone, wireless speaker or Wi-Fi boards as receivers.** Narrow IFs (hundreds of kHz) or integrated digital transceivers, so they are useless as an 18 MHz FM path. They are useful only as donors of 5 GHz LNAs, ceramic filters, detector diodes and SMA pigtails for option 1.
- **FM broadcast radio (household or phone FM chip).** It has a real limiter and discriminator but a ~200 kHz IF. You would hear 15.7 kHz and 60 Hz buzz when the carrier sweeps through, which works as a detector, but you get no picture.
- **Mac audio in.** Diagnostic only (see §0).
- **Mac Wi-Fi.** No raw IQ capture.
- **not analog-frontend tricks, but decisive if available:**
  - **A 5.8 GHz analog wireless video receiver of any kind already in the house** (old analog baby monitor, wireless backup-camera kit, analog wireless security camera receiver, "wireless AV sender") is this exact receiver. Check for one before building anything.
  - **C5VRX** receives analog 5.8 GHz FPV directly on a ~$7 Seeed XIAO ESP32-C5 Wi-Fi radio, with software FM demodulation and a 6-resistor DAC to composite video. It is experimental ([C5VRX repo](https://raw.githubusercontent.com/Twotoz/C5VRX/main/README.md), [CircuitDigest](https://circuitdigest.com/news/seven-resistors-and-an-esp32-c5-this-open-source-fpv-receiver-uses-the-wi-fi-radio-to-catch-analog-drone-video)). Not a household part, but far easier than anything above.

## Ranking

| # | Path | Household parts likelihood | Picture | Effort | Risk |
|---|---|---|---|---|---|
| 1 | Crystal-video: resonator-skirt slope + Schottky + 2–3 transistor amp → TV AV-in → iPhone | Medium (needs a microwave-grade diode, best from a Doppler-light module) | B&W, compressed gray-scale, recognizable at 0.3–1 m (3 m with LNA/dish) | Medium | Very low |
| 2 | Doppler-module LO + mixer → TV analog tuner slope | Medium (module) × medium (TV with NTSC tuner) | High-contrast, posterized, possibly locked sync, long range | High | Low |
| 2b | Injection-locked Doppler module as FM discriminator | Same module | Unknown, could be the best of all | Medium if module already open | Low |
| 3 | Ku LNB on VTX 2nd harmonic → TV tuner | Low–medium (old dish) | Worse than 2 (double deviation) | Medium | Low |
| 4 | C-band LNB fundamental | Very low | As 2 | Medium | Low |
| — | Mac audio / Mac Wi-Fi / FM radio / magnetron | — | None (diagnostic only; magnetron dangerous) | — | — |

## Honest verdict

A purely analog, household-salvage receiver is physically possible at bench range. The strongest path is **option 1 (crystal-video with a resonator slope) into a TV's composite input, filmed by an iPhone**. The link budget at 0.3–1 m and 25 mW closes with real margin if the diode is microwave-grade. The expected result is a recognizable, snowy, mostly monochrome picture, not FPV-goggle quality.

The two things most likely to defeat it are both parts problems:
- **The diode.** Ordinary Schottkys lose ~15–20 dB at 5.8 GHz. A Doppler motion-sensor module is the realistic source.
- **The video amplifier gain** (~45 dB flat to 4 MHz). This is hand-built and soldered.

The superhet paths (option 2, option 3) have vastly better sensitivity but rest on unverified hacks and a TV that still has an analog tuner, and they yield a clipped picture. Before soldering anything, check the house for an existing 5.8 GHz analog AV receiver (baby monitor, backup camera, wireless camera kit). Also consider the ~$7 ESP32-C5 (C5VRX) route. Either beats every analog trick here by a wide margin.
