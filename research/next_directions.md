# next directions: what breaks, what to improve, is the data worth anything

web + repo reading 12/27, nothing touched (no drone, no serial, nothing in vtx/ msp/ rf/ run). sources inline. "local:" = a file in this repo or in the gitignored `rx/vendor/` clones (fpvDROID 3d00bf7, kepyur 2f751c5, snowcatcher 3841105, waybeam-sdr 1e2fdf4). **guess** = mine, not sourced. "calc" = my arithmetic from stated inputs.

## TL;DR

the big surprise first: **most of part 2 is already built.** fpvDROID / kepyur / snowcatcher already do 2-antenna maximal-ratio combining, auto gain with an overload rule, DC blind-spot repair, a comb filter, lost-bank fill, and kepyur has an offline 7-field motion-compensated denoiser ("Enhance") with measured gains of 0.2-8.1 dB. so our value isnt another viewer, its measurement + offline tools + (maybe) a small dataset.

top 3 risks
1. **usb 3 link on the mac drops banks at 40 MS/s, or the dongle falls off the bus.** offset tuning (the clean way around the chip's DC notch) needs 40 MS/s. there are mac reports both ways. test = `engine-test` 60 s on each port before anything else
2. **bench overload + bench heat pull in opposite directions.** 25 mW at 0.3-1 m is roughly -21 to -31 dBm into the dongle (calc), and snowcatcher's default is a fixed 30 dB gain. fpvDROID's auto gain doesn't turn analog down when tuned beside the channel at 40 MS/s. moving the drone further off helps overload but not heat (it cooked to 69 C on usb power alone). so: 1-3 m, manual gain 10-20, short sessions
3. **android phone usb 3 compatibility**, mostly samsung (S24 FE, S25, S26 Ultra, Z Fold8 have open or fixed reports; S23 fine; Pixel 8 needed an OS update). the goggles plan depends on a phone we haven't tested. usb 2 fallback = black and white only

top 3 improvements
1. **use the apps' DSP, don't rebuild it.** our own `rx/fmvideo.py` is for offline measurement (deviation, pre-emphasis, threshold curve), not viewing
2. **IQ-domain noise injection.** take one strong recording, add calibrated AWGN, demod → a threshold curve (PSNR vs CNR) and perfectly aligned clean/noisy pairs with real FM click physics. that one tool unlocks: a PLL / threshold-extension demod test (textbook 2-5 dB), a denoiser benchmark, and the dataset below
3. **read the OSD with template matching (no ML).** betaflight's `.mcm` fonts are public and the grid is fixed (30x13). gets vbat / throttle / timer / LQ out of the video, and lets us use the OSD as a **video↔blackbox time sync**. the artificial horizon element is currently **off** in this config (`osd_ah_pos = 78`, no visible bit). guess: turning it on would give attitude-driven sub-frame sync

data ideas worth doing (1, maybe 2)
1. **"analog FPV CNR ladder" set**: strong-signal IQ + injected-noise IQ at known CNR + real attenuated captures of the same static scenes + kepyur Enhance as the baseline. I didn't find any public analog-FPV denoising dataset, but the audience is small (the 2-3 app authors, hobbyists). worth it only as a small benchmark (~1-5 GB). verdict: do it, because it's nearly free once experiments 3/7/8 run
2. (weak) video + 800 Hz blackbox from a $100 whoop: **not valuable for VIO** (no ground-truth pose, interlaced analog, there's plenty of existing VIO data). only useful as a Gyroflow-style sync/stabilization toy

not valuable / skip: RF fingerprinting (needs many VTXs, we have one), RF drone detection datasets (crowded, and analog FPV is trivially easy to detect), direction finding (2 elements, indoor multipath), learned demod straight from IQ (expensive, small gain over a PLL + image denoiser).

---

## part 1: what could go wrong

ranked by likelihood x impact. L/I = low/med/high.

### 1. usb 3 link on the mac (L high, I high)
- the apps send the dongle a usb2→usb3 switch after it opens. on 40 MS/s the stream is ~160 MB/s (one path, cs16) and the 2-path word is 318.85 MB/s on the wire (local: `rx/vendor/waybeam-sdr/FINDINGS.md` §"8822B dual-path tap"). fpvDROID desktop: "The adapter sends up to 320 MB a second, so give it a port whose neighbours are not busy" (local: `rx/vendor/fpvDROID/docs/desktop.md`)
- mac evidence:
  - fail: kepyur #20, T4U on a mac, "answers very slowly and then drops off the USB bus (LIBUSB_ERROR_IO, device gone)", maintainer suspects hub/cable https://github.com/gilankpam/kepyur/issues/20
  - partial: kepyur #36, M2 mac mini + Buffalo through a usb-c hub. 20 MS/s 31/31 s locked, 0 drops. 40 MS/s had 1148 dropped banks per 30 s, plus one restart w/ ~10 s of no frames ("too many banks dropped"). the transfer-only test said 0 gaps, so **a clean usb test doesn't prove a clean live picture** https://github.com/gilankpam/kepyur/issues/36
  - ok: fpvDROID desktop tested on an M1 Pro (macOS 27), 40 and 20 MS/s, "no block lost in the minute and a half it ran" (local: `rx/vendor/fpvDROID/docs/desktop.md` §What has been tested). snowcatcher author measured on an M4 Pro (local: `rx/BRINGUP.md`)
  - windows: kepyur #18 lost 86% of banks at 40 MS/s and 40% at 20 on an AMD chipset port, and the on-screen DROP counter didn't show it https://github.com/gilankpam/kepyur/issues/18
- recording at 40 MS/s needs deep URB queues + no file writes on the usb thread, otherwise it fails in seconds (256 URBs ok, 32 failed at 8-14 s; disk writes missed deadlines 4/4) (local: waybeam FINDINGS §dual-path). snowcatcher's `record` is built on that streamer. guess: fine, but any 1 s record should be checked for gaps
- power: snowcatcher says a *powered* usb 3 hub "helped a little" on an old PC, esp. with the T5U Plus (local: `rx/vendor/fpv-snowcatcher/README.md` §If the adapter isn't found). macbook usb-c gives ≥900 mA at usb 3 (guess, usb 3 spec). T4U draw not found
- macOS version: the reports above say macOS 27.x. this mac is macOS 26 (Darwin 25.5). snowcatcher uses `nusb` (IOKit, no libusb) (local: `rx/vendor/fpv-snowcatcher/PLAN.md`). I found no 26-specific report either way
- **mitigation/test:** experiment 2 below (engine-test 60 s on each port, adapter seated, nothing else on that side). if 40 drops: 20 MS/s + blind-spot repair (fpvDROID) instead of offset tuning, accept a weaker picture. record 0.5-1 s bursts only, to the internal SSD

### 2. receiver overload at bench range (L high, I med)
- link budget (calc): FSPL at 5658 MHz = 20log10(d m) + 47.5 dB. 25 mW = 14 dBm, ~2 dBi each end (guess) → **-21 dBm at 0.3 m, -31 dBm at 1 m, -41 dBm at 3 m, -51 dBm at 10 m**
- wifi receivers are built for ~-30 dBm max OFDM input (802.11 "receiver maximum input level", guess from memory, not re-checked). analog FM is constant-envelope so it clips more gracefully than OFDM, but a clipped ADC still makes harmonics + a wrong combiner weight
- snowcatcher default = fixed **30 dB**, range ~0-47 (local: `rx/BRINGUP.md` §tuning + gain). kepyur took fpvDROID's rule: "a fixed 15 dB ..., 0 dB while the stream is clipped" (local: `rx/vendor/kepyur/docs/DEVELOPMENT.md` ~l.361)
- **catch**: fpvDROID's guide says auto gain turns down for a close transmitter "for analog, only at 20 MS/s or when not tuned beside the channel" (local: `rx/vendor/fpvDROID/docs/guide.md` l.114). so the default (40 MS/s, tuned beside) can sit overloaded on the bench
- fpvDROID #65: Tab S9+ with the VTX ~1 m away, HDZero auto gain "hunts" (local copy via `gh issue view 65 -R Auburn/fpvDROID`) https://github.com/Auburn/fpvDROID/issues/65
- no AGC in the raw path: the apps use fixed-gain mode with CCA off (local: waybeam FINDINGS §4 "Fixed-gain mode"). so gain is ours to pick
- **mitigation/test:** experiment 3 (gain sweep 0/10/20/30/40 at 1 m and 3 m, look at adc rms + clip fraction + h-lock). rule of thumb for the bench: 1-3 m, manual 10-20 dB

### 3. bench heat (L high, I high, it already happened)
- VTX runs off usb 5V alone, so it's transmitting whenever the drone is plugged in. pit mode doesn't work at runtime on this VTX (README test1, `pit_readback=0`). core hit 69 C on 12/26 (memory note + `rx/BRINGUP.md` §3). betaflight's alarm is `osd_core_temp_alarm = 70` (local: `data/cli_dump.txt`)
- a 1S AIO in still air has no prop wash (guess, obvious). heat + overload means you can't "just move it closer for a better picture"
- **mitigation:** short sessions (≤3-5 min, guess), a small desk fan on the drone, unplug when not looking. log core temp during every RF session (it's in the OSD + MSP). never raise VTX power on the bench (memory rule). heat also drifts the VTX carrier (guess, free-running PLL ref), which experiment 5 measures

### 4. android phone usb 3 (L med-high for samsung, I high for the goggles goal)
from fpvDROID/kepyur issues:
- Galaxy S24 FE (Exynos, Android 17): never comes back after the usb 3 switch, 10/10 attempts; usb 2 works in b&w but showed no picture until Vsync was turned on. open 12/27 https://github.com/Auburn/fpvDROID/issues/218
- Galaxy S25 + Comfast 0bda:b812: constant restarts. another user's S25 works fine. S26 Ultra "froze 50 times in 2 minutes". S23 fine. maintainer: "the majority of USB issues come from Samsung devices" https://github.com/Auburn/fpvDROID/issues/64
- Z Fold8 + T3U Plus: usb 3 switch fixed in v1.0.1, then "RX-DMA stall" 8x in 20 s https://github.com/Auburn/fpvDROID/issues/115
- Pixel 8 wouldn't switch to usb 3 until system update CP3A.261005.005 https://github.com/Auburn/fpvDROID/issues/131
- Tab S9+: Vsync-off front-buffer drawing showed static over a clean picture, fixed in #66 https://github.com/Auburn/fpvDROID/issues/65
- feed stays lost after a dropout until gain is toggled (older build). same report: **~150 m LOS range with a T3U Plus at 25 mW in a dense neighbourhood** https://github.com/Auburn/fpvDROID/issues/146
- Quest: kepyur can't make the usb switch reliable, freezes ~2.5 s every 1-4 min (local: `rx/vendor/kepyur/README.md` ~l.100) + https://github.com/gilankpam/kepyur/issues/44
- thermal: kepyur's Enhance won't run from Android thermal status "moderate" on (local: kepyur DEVELOPMENT.md §Enhance "When"). no measured live-decode thermal numbers found. fpvDROID shows phone battery + temp on screen (local: fpvDROID README l.93)
- **mitigation/test:** experiment 11 (fpvDROID Signal → Developer options → USB check, 2 min, then 10 min goggles mode w/ temp). try the newest OS update first. have a 2nd phone. "usb 3 OTG adapter, no hub". a usb 2-only phone gives soft b&w at 5 MS/s (local: `rx/BRINGUP.md`)

### 5. our own decoder vs a real VTX (L high, I low for viewing, med for the data work)
- `rx/fmvideo.py` assumes linear FM, **no pre-emphasis**, sync tip at -4.8 MHz, 63 kHz/IRE (local: `rx/BRINGUP.md` §rx/fmvideo.py). none of that is checked against a real VTX
- RTC6705-class VTX datasheet: audio is ±25 kHz deviation on 6.0/6.5 MHz subcarriers, 12 kHz pre-emphasis corner **for audio**. I didn't find a video deviation or video pre-emphasis figure https://der-frickler.net/_media/modellbau/fpv/sky-rf/rtc6705-dst-001.pdf, https://hub.allspice.io/AllSpiceMirrors/incutec-OpenVTX/src/branch/main/research/rtc6705-replacement.md. the Air65's VTX may not even be an RTC6705 (guess)
- fmvideo's 4.2 MHz LP removes the audio subcarriers either way. whoops usually have no mic, so guess: carrier absent or unmodulated
- the apps solved polarity ("signal acquired upside down is acquired again", local: kepyur DEVELOPMENT.md l.357) and carrier search, so this only bites our offline pipeline
- **test:** experiment 5 (histogram of instantaneous frequency → sync/blank/white levels, edge overshoot on OSD chars = pre-emphasis, carrier offset ppm, 6.0/6.5 MHz lines in the demod spectrum)

### 6. DC notch / tuning raster / band edges (L low, I med)
- the chip notches its own centre, so the apps tune beside the channel. snowcatcher: `centre_for(5658) = 5650`, a 5 MHz grid, VTX at +8 MHz (local: `rx/vendor/fpv-snowcatcher/crates/fpv-radio/src/live.rs` l.227 + test l.1327). fpvDROID: "Tune beside the channel ... Needs 40 MS/s", else "Blind spot repair" at 20 MS/s (local: fpvDROID `docs/guide.md` l.112-113). kepyur measured 12.6 → 25 dB constant-envelope estimate w/ repair on a strong 2-path recording (local: kepyur DEVELOPMENT.md l.366)
- so **20 MS/s + offset doesn't fit** an ~18 MHz FM signal (calc: 8 MHz offset + 9 MHz half-width > 10 MHz Nyquist). 20 MS/s = centred + software repair. that ties risk 6 to risk 1
- band: R1 5658 is in every app's raceband list. the 8822B 5G band bring-up bug (receive level followed the band the adapter was *opened* in, ~17 dB) was fixed in devourer #612/#651 (local: waybeam FINDINGS §"The band of the bring-up"). the snowcatcher build here is from 12/25, guess: it has those fixes, worth checking the pinned devourer commit
- R1 also sits right on **wifi ch132** (5650-5670). README test2 shows ch132 CCA 98% from the VTX. the reverse also happens: a neighbour AP on ch132-144 (80 MHz) drops OFDM bursts into the picture. fpvDROID's spectrum tab marks 5 GHz networks + whether they're busy (local: fpvDROID README §Spectrum). DFS channels are used less, guess

### 7. wrong hardware revision (L low, I high but cheap to check)
- T4U **V1/V2 = RTL8812AU** (no LA tap, won't work), V3 = RTL8812BU https://community.tp-link.com/en/business/forum/topic/176760, https://techinfodepot.shoutwiki.com/wiki/TP-LINK_Archer_T4U_v3
- TP-Link sub-revisions (V3.x0 = x6/x8/x9) are grouped on one download page https://www.tp-link.com/hk/support/download/archer-t4u/v3/. guess: same chip, check the label + usb id anyway
- `rx/check_dongle.sh` already catches 2357:0101 / 0bda:8812 (AU). firmware is pinned by sha (`rtw8822b_fw.bin` a72da690…, same blob as linux-firmware, local: waybeam FINDINGS l.99-101). low risk
- not every 8812BU calibrates the same: the IQK/LCK race failed on 10/10 opens on 2.4 GHz on Techkey units, timed out 12/12 on a T3U on another computer (local: waybeam FINDINGS §band-iqk). 5 GHz passed. low risk for us

### 8. multipath + range indoors (L med, I med)
- ~150 m LOS outdoors w/ 25 mW (#146 above). FM threshold (calc, guess-level inputs): noise floor -174 + 10log10(18 MHz) + NF ~7 ≈ -94 dBm, +10 dB threshold → **~-84 dBm**. 98 dB of path loss = ~335 m free space. that fits 150 m in a real neighbourhood
- indoors, walls cost ~5-15 dB each at 5.8 GHz and the 2nd ring of reflections gives ghosts/fades (guess, textbook). the MRC combiner covers flat fades on one antenna, not ghosting (a delayed copy of the whole signal = a horizontal ghost)
- **test:** experiment 7 (SNR/lock ladder through 0/1/2 walls)

### 9. latency (L low, I low)
- snowcatcher ~27 ms glass to glass full screen on an M4 Pro (author, local: `rx/BRINGUP.md`). fpvDROID phone 8 ms first pixel (local: fpvDROID README l.10-11). we're not flying, so this is a nice-to-have. measure once (experiment 10)

### 10. legal (US, brief)
- receive-only: no license needed for watching your own VTX (guess, general rule. 47 USC 605-type interception issues are about other people's communications)
- transmit: **5658 MHz is below the 5725-5875 Part 15.249 band**, and 15.249 allows 50 mV/m at 3 m anyway https://www.law.cornell.edu/cfr/text/47/15.249, which is ~0.75 mW EIRP (calc: (E·d)²/30). a 25 mW VTX on R1 is only legal as an **amateur station**: 5.650-5.925 GHz is open to Technician and up in Region 2 https://www.law.cornell.edu/cfr/text/47/97.301. AMA: "very few FPV video systems are certified for unlicensed use under Part 15" https://Modelaircraft.Org/sites/default/files/590.pdf
- so a Technician license covers bench + flying. no commercial use under ham rules (secondary source https://hamradioprep.com/fpv-drones-using-a-ham-radio-license/). if the dataset ever becomes something commercial, that's a problem
- 5650 is the TDWR weather radar edge (5600-5650, guess from memory). R1 at 5658 with ±9 MHz of FM spills a little below 5650 (calc). another small reason to pick a different channel if this gets serious

---

## part 2: how to improve it

### 2.1 two coherent antennas
what's there:
- the chip gives both paths in one sample word, coherent (shared LO). A/B coherence median 0.92 at 20 MS/s BW20 vs 0.36 on noise. path B leads A by ~146 ns (5.9 samples @ 40 MS/s), delay it before combining (local: waybeam FINDINGS §dual-path tap). snowcatcher measured it as 1 sample at its tap (local: `crates/fpv-dsp/src/diversity.rs` header)
- **MRC is already in all three apps.** snowcatcher: per-block phase-align B to A, weight by sqrt(signal), noise from PA/PB/|C|. its unit tests assert **+3 dB** with equal signals and **>+8 dB** over A alone when A fades (local: `rx/vendor/fpv-snowcatcher/crates/fpv-dsp/src/diversity.rs` l.9-19, tests l.227-239). fpvDROID "Combine" default, "Best" = selection (local: fpvDROID README §Diversity). kepyur same (local: kepyur README l.18)
- theory: 2-branch MRC = 3 dB array gain + diversity gain against Rayleigh fades (a large share of the 1%-outage margin, textbook, guess on the exact dB)
- beyond 2 antennas: fpvDROID #215 asks for 4-antenna combining across 2 dongles. open, no answer. two dongles don't share an LO, so it's post-demod line selection, not coherent MRC https://github.com/Auburn/fpvDROID/issues/215

direction finding:
- 2 coherent elements → 1-D phase interferometry, with a front/back ambiguity https://ingchips.github.io/application-notes/an_aoa/fundamentals.html. λ at 5658 = 5.3 cm, λ/2 = 2.65 cm. the T4U's antennas are further apart than that (guess, ~5+ cm) → grating ambiguity. the per-path phase offset at each open is unknown → needs a calibration source at a known bearing. indoors, multipath dominates
- nobody in these repos does it (devourer has precoder/beamsteer *TX* sims, local: `rx/vendor/devourer/tools/precoder/beamsteer_feasibility_sim.py`)
- **verdict:** a fun 1-evening plot (phase diff vs dongle rotation, outdoors), no real value. RSSI ratio between the two antennas is a cheaper "which side" cue

### 2.2 better demod at range
- PLL / threshold extension: a PLL demod is "a passive discriminator with a 5 db improvement in threshold" (patent claim), plus 2-3 dB more from postdetection tricks (NASA) https://patents.google.com/patent/US4918532, https://ntrs.nasa.gov/citations/19720014482. a thesis warns reliable threshold extension "for all picture contents" is "a formidable task" https://oro.open.ac.uk/57636. realistic: **2-4 dB** (guess). fpvDROID already has "weak-signal work" in its analog decoder (local: kepyur README l.119), not clear if that's a PLL
- sync under noise: snowcatcher already fills up to 16 lost banks (3.3 ms) so line/field timing carries on (local: `live.rs` l.238-240). a line flywheel (lock to the 15.734 kHz average and only nudge on confident edges) is the classical win. guess: the apps have it, our fmvideo doesn't (2-pass threshold per line)
- frame averaging for static scenes: N-frame averaging = 10log10(N) dB on white noise (calc: 16 frames = 12 dB) but FM-threshold clicks are impulsive → **median, not mean** (guess, standard). kepyur Enhance is the moving-scene version: 7 fields, noise-weighted, motion on small copies (local: kepyur DEVELOPMENT.md §Enhance "The repair")
- **plan:** experiment 8 gives the PSNR-vs-CNR curve. then try a 2nd-order PLL demod in fmvideo and read the threshold shift off the same curve. that's the only honest way to claim dB

### 2.3 ML
prior work:
- analog **tape** restoration: TAPE (WACV 2024, pretrained, 26,392 synthetic frames) https://github.com/miccunifi/TAPE and Swin-UNet (ACM MM 2022) https://github.com/miccunifi/analog-video-restoration. trained on *synthetic* tape noise + dropouts. VHS noise ≠ FM-below-threshold "sparklies" + sync tearing
- general video denoisers: FastDVDnet ~2.48 M params, 0.024 s per 480p colour frame on an RTX 4090. PocketDVDNet distils it to 648 K params, "real-time" for 5-frame patches https://arxiv.org/abs/1907.01361, https://arxiv.org/html/2601.16780. self-supervised vs synthetic training comparison https://arxiv.org/pdf/2204.11493
- learned FM demod: DeepDeFM (IEEE OJ-COMS 2024, IQ in → audio-type signals, beats classical under noise/fading/jamming) https://doaj.org/article/ca062506318d4aec903093599208c1a3. LSTM FM speech receiver https://arxiv.org/pdf/1704.02046. **no learned demod for FM video found**
- I found **no analog FPV video denoising dataset or model** (search came up empty: general video denoising only)
- the bar to beat is kepyur Enhance: classical, runs on a phone at 0.6 s per second of video asleep on a charger, gains 0.2-8.1 dB (half the 40 clips ≥3.0 dB) (local: kepyur DEVELOPMENT.md §Enhance "Measured")

what runs where (guesses unless cited):
- M4 Pro: a ~0.6-2.5 M param 5-frame denoiser at 640x480 gray is a few GFLOP per frame (guess) → real time on the GPU via MLX or Core ML is plausible. no FastDVDnet Core ML benchmark found
- phone: PocketDVDNet-size on NNAPI/GPU at 480i = maybe 30 fps on a flagship (guess). the apps already spend phone CPU on decode + MRC, and thermal is the limit (risk 4). offline enhance (kepyur-style) is the realistic phone path
- learned IQ demod: 40 M complex samples/s. even 1 k MAC/sample = 40 GMAC/s (calc). doable on the M4 GPU, silly on a phone. expected gain only near threshold, where a PLL gets most of it. **verdict: skip**

recommended order: (1) PLL demod + median stacking (classical, measurable). (2) fine-tune PocketDVDNet/FastDVDnet on IQ-noise-injected pairs, compare against kepyur Enhance on the same clips. (3) only if (2) beats Enhance by >2 dB, port it

### 2.4 reading telemetry from the video (OSD OCR)
- betaflight configurator ships the MAX7456 fonts as `.mcm` (default, bold, clarity, betaflight, digital, ...) https://github.com/betaflight/betaflight-configurator/tree/master/resources/osd/2. AT7456E is register compatible (local: `research/lateral_ideas.md` §2). the C03/whatever font loaded on this FC is probably betaflight default (guess, OSD_CHAR_READ is unsupported in this build, README)
- grid = 30x13 NTSC canvas (README, OSD_CANVAS). chars 12x18. position encoding: bit 11 = visible, low 10 bits = y*32+x (betaflight convention, guess from memory). visible now: vbat (2401), timer 2 (2454), throttle (2390), current, mAh, LQ, rssi dBm, flymode, craft name, crosshairs (local: `data/cli_dump.txt`). **artificial horizon off** (`osd_ah_pos = 78`)
- method: per frame, find the char grid once (OSD is rendered at a fixed raster offset to h-sync), then normalized cross-correlation of each cell against the 256 glyphs. no ML needed. prior work did generic OCR (MMOCR + CLAHE) on drone HUDs: VORTEX https://arxiv.org/abs/2412.18505
- uses: (a) battery/LQ/throttle without any link. (b) **time sync**: throttle % jumps or the timer's 1 s tick give coarse video↔blackbox alignment. guess: with `osd_ah` on, the horizon line is drawn from FC attitude, so cross-correlating its tilt with blackbox roll gives ~1 field (16.7 ms) sync. turning it on = a config change, out of scope here. (c) char error rate vs CNR is a cheap, objective "picture quality" metric for experiment 7
- effort: ~1 evening. verdict: **do it**, it's the cheapest useful thing on this list

---

## part 3: is this data valuable

### 3.1 paired IQ + demod video + camcap wired + MSP/blackbox
- what exists:
  - VIO: UZH-FPV (FPV racing quad, Snapdragon cams + 1 kHz IMU, laser-tracker ground truth, 27 seqs, >10 km) https://fpv.ifi.uzh.ch/. TII "Race Against the Machine" (betaflight-based racer, ~102 Hz visual/inertial + mocap) https://arxiv.org/pdf/2311.02667, https://github.com/tii-racing/drone-racing-dataset. Blackbird (100 Hz IMU, 190 Hz RPM, 3 cams) https://arxiv.org/pdf/1810.01987. EuRoC / TUM VI (standard benchmarks, url from memory: https://projects.asl.ethz.ch/datasets/doku.php?id=kmavvisualinertialdatasets, https://cvg.cit.tum.de/data/datasets/visual-inertial-dataset). <50 g nano-quad set w/ Vicon + IMU + PWM https://arxiv.org/pdf/2603.09908
  - RF: DroneRF (2.4 GHz) https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6727013/. CardRF (IQ of RC + video links, 2.4 + 5.8 GHz, per a secondary summary) https://arxiv.org/pdf/2603.00106. RFUAV https://arxiv.org/html/2503.09033v1. CageDroneRF (real + synthetic, models not named in the abstract) https://arxiv.org/abs/2601.03302. RadioML / TorchSig Sig53 (synthetic modulation classification, 53 classes) https://arxiv.org/pdf/2207.09918, https://github.com/TorchDSP/torchsig. DroneDetect (url from memory) https://ieee-dataport.org/open-access/dronedetect-dataset-radio-frequency-dataset-unmanned-aerial-system-uas-signals-machine
- **camcap as ground truth is weak.** it's 128x96 gray at ~7-8 effective bits (local: `camcap/DESIGN.md`). the demodulated picture at high CNR is ~640x480 and much better. so "clean" = strong-signal IQ, not the wire. camcap only helps if the question is "what does the RF chain *itself* add at high CNR" (VTX nonlinearity, pre-emphasis, deviation clipping), and at 128x96 it can't resolve most of that. verdict: don't build camcap for the dataset
- verdict on the 4-way pairing: **nobody needs all four at once.** split it (3.2 and 3.4)

### 3.2 self-supervised / paired denoising data (worth doing, small)
- the free trick: **inject noise in the IQ domain.** a strong 40 MS/s recording at ~40 dB CNR (kepyur #36 saw "SNR near 40 dB" at bench range) + AWGN at CNR 25…0 dB → re-demod. you get pixel-aligned clean/noisy pairs where the clicks, sync slips and colour loss come from the real demod + real VTX/camera, not a hand-made noise model. that beats tape-style synthetic noise (TAPE/Swin-UNet) and avoids the alignment problem of "same scene at many distances"
- add a small real set (same static scene, attenuated by distance/walls/foil) to check that the synthetic CNR matches reality (fading + multipath aren't in AWGN). our `fmvideo.py` synthesizer is a 3rd tier (fully synthetic, wrong camera)
- also gives Noise2Noise-style training for free: two independent noise draws on the same IQ (calc, trivially true)
- who'd care: fpvDROID/kepyur/snowcatcher authors (their decoders are tuned on their own handful of recordings: kepyur Enhance numbers are from 10 takes, local: DEVELOPMENT.md), PlayRX-style hobby devs, anyone doing analog video restoration. small audience. dual-use: the same denoiser helps intercepting analog strike-drone feeds (Ukrainian D·Vision receiver does exactly that) https://www.tomshardware.com/tech-industry/drones/pocket-sized-ukrainian-receiver-intercepts-russian-strike-drone-video-feeds-up-to-six-miles-away-device-only-slightly-heavier-than-a-smartphone-intercepts-analog-video-signals-sent-to-russian-operators. that's a reason to share demod-domain frames + a benchmark, not a turnkey weak-signal interceptor
- size: ~20-50 scenes x 1 s IQ @ 40 MS/s 1 path = 160 MB each → 3-8 GB raw (calc). ship cs8 at 20 MS/s or just the demodulated fields + the noise recipe → <1 GB
- build: `rx/inject.py` (AWGN at a CNR measured from the recording's own carrier vs noise floor), batch decode, a scorer (PSNR/SSIM vs the clean decode + OSD char error rate from 2.4)
- effort: 1-2 days after the dongle works. verdict: **do it, as a benchmark + our own threshold curve.** don't oversell it as a dataset paper

### 3.3 RF fingerprinting / detection / spectrum monitoring
- detection: analog FPV is trivial to detect (big FM carrier, 15.734 kHz line structure). already done by PortaPack "FPV Detect" (power-based) https://github-wiki-see.page/m/portapack-mayhem/mayhem-firmware/wiki/FPV-Detect, iNTERCEPT https://www.jaredwatkins.com/research/drone-detection/open-source/intercept/, wartime products (D·Vision above), CNN papers incl. a 2026 one with ~40 k labelled spectrogram images from an SDR EW framework https://arxiv.org/abs/2607.16455. the $20 dongle as a *cheap sensor* is the only new bit, and fpvDROID's scan + spectrum tab already is that sensor (local: fpvDROID README §Spectrum). our mac-wifi CCA detector (README test2) is also cute but done
- fingerprinting individual VTXs: general RF fingerprinting is a big field (oscillator offset, IQ imbalance, nonlinearity) https://arxiv.org/pdf/2201.00680v3.pdf, https://arxiv.org/html/2510.09775v3. I found nothing specific to analog VTXs → some novelty. but **it needs tens of VTX units**, and we have one. the carrier offset/drift + PA turn-on transient from experiment 5 would be features (guess)
- verdict: **not valuable for us** (one transmitter). revisit only if someone hands over a box of whoops

### 3.4 video + IMU from a $100 whoop (VIO / world models)
- data: MSP RAW_IMU/ATTITUDE at 99.9 Hz over usb (README), blackbox at **800 Hz** to 16 MB flash (`blackbox_sample_rate = 1/4` of the 3.2 kHz loop, local: `data/cli_dump.txt`)
- limits: no ground-truth pose (no mocap/laser tracker = the thing that makes UZH-FPV/Blackbird/TII valuable). analog NTSC interlaced, unknown rolling shutter + C03 AGC/WDR (local: `research/lateral_ideas.md`). timestamps: video has no clock, so sync has to come from OSD (2.4) or a motion cross-correlation (that's what Gyroflow does with betaflight blackbox logs) https://github.com/gyroflow/gyroflow, https://oscarliang.com/how-to-use-gyroflow-video-stabilization-tool-for-fpv/. a tethered whoop on usb (needed for MSP) can't really fly
- who'd care: almost nobody for VIO. the field has plenty of better-instrumented sets (3.1 links)
- verdict: **not valuable as a dataset.** as a personal toy: gyro-stabilized analog video (blackbox + Gyroflow, needs a lens profile for the C03) is a fun weekend

### 3.5 outside the box
- **VLM watching the feed:** VLM-as-pilot work exists, mostly in sim (VLN-Pilot, Tello in Unity) https://arxiv.org/abs/2602.05552, plus RaceVLA/CognitiveDrone cited in https://arxiv.org/html/2503.02465v2. an *observer* agent (describe the room, find an object, read the OSD) on noisy analog frames is easy to try with frames from the record button. an agent *flying* the whoop needs CRSF injection + indoor safety → don't. a "how robust are VLMs to analog FPV noise at CNR x" eval would be cheap with the 3.2 pairs (guess, didn't search for it specifically). verdict: fun eval, low value
- **imitation learning data:** needs stick inputs (blackbox logs RC + setpoint) + video while a human flies → needs untethered flight + DVR. data quality is poor next to sim. verdict: no
- **4-antenna / 2-dongle diversity:** open feature request (#215). post-demod line selection across two dongles is a real, unclaimed improvement for spectators. effort high (two 160 MB/s streams on one mac, guess: usb bandwidth is the wall). verdict: maybe later, upstream it to fpvDROID rather than our own app

---

## first experiments when the dongle arrives

each <1 h. drone rules from memory: short sessions, antenna on, **never raise VTX power**, watch core temp, unplug when idle. all IQ to `rx/captures/` (gitignored).

| # | what | how | measure / pass |
|---|---|---|---|
| 1 | right dongle + usb 3 | label says V3. `rx/check_dongle.sh` before + after `fpv-snowcatcher live R1` | 2357:0115, then "USB 3 SuperSpeed". 10 min |
| 2 | link stability per port | `fpv-snowcatcher engine-test R1 --seconds 60` on each usb-c port, 40 MS/s, then again w/ the mac on battery | dropped banks per port. pass = 0-few/min. 40 is mandatory for offset tuning (risk 1, 6). 30 min |
| 3 | overload knee | drone at 1 m then 3 m. `record 5658 … --seconds 0.5 --gain-db {0,10,20,30,40}`. `fmvideo.py decode` each | adc rms % FS, clip fraction, h-sync regular %, jitter ns. pick the bench gain. ≤5 min of VTX time total |
| 4 | diversity really works | `record … --path-b` at 3 m, rotate the dongle 0/90/180°. offline: per-path power, A/B coherence, apply the B skew, MRC vs A-only through fmvideo | MRC gain in dB (expect ~+3 equal, more in a fade). also check the app's Combine vs A in its signal meter |
| 5 | real VTX parameters | one strong 1 s capture. histogram of instantaneous freq; spectrum of the demod; edge shape around OSD chars; carrier offset at t=0 and after 5 min warm | sync/blank/white freqs → kHz/IRE, deviation pk-pk, pre-emphasis overshoot y/n, 6.0/6.5 MHz present y/n, ppm offset + drift vs core temp. fixes fmvideo's assumptions |
| 6 | heat budget | drone on usb, VTX 25 mW, log core temp every 10 s (OSD/MSP, outside this task's scope to script now), desk fan on vs off | minutes to 60 C. sets the session length for everything else |
| 7 | SNR ladder indoors | static scene, receiver at 1, 3, 10 m, through 0/1/2 walls. 1 s IQ each + the app's SNR/lock readout | SNR, lock %, OSD char error rate (after 2.4). first real-noise slice of the 3.2 set |
| 8 | threshold curve, offline | take #5's strong capture, add AWGN at CNR 25…0 dB in 1 dB steps, decode | PSNR + h-lock vs CNR. where's the knee (expect ~9-10 dB for a discriminator). baseline for any PLL / denoiser claim. no drone needed |
| 9 | OSD template match | load betaflight `default.mcm`, find the 30x13 grid on decoded frames, match vbat cells; log MSP vbat at the same time (separate session) | char accuracy vs CNR (use #8's frames), vbat agreement ±0.01 V |
| 10 | glass to glass | drone camera at the mac screen showing a ms counter; phone 240 fps slow-mo films both the counter and the snowcatcher window | ms, vs the author's ~27 ms |
| 11 | android phone | fpvDROID apk, usb 3 OTG adapter, Signal → Developer options → USB check (2 min), then 10 min goggles mode | usb 3 y/n, link freezes/2 min, phone temp after 10 min. try 2 phones if you have them |
| 12 | wifi on R1 | fpvDROID spectrum tab at R1 vs a clean channel (eg. one with no AP marks) | busy 5 GHz APs near 5658. if the picture gets OFDM hits, note it (don't retune the VTX in this task, the vtx scripts are a separate decision) |
