# radio directions: better demods, what else the $25 dongle can hear, an rf corpus, wild ideas

web + repo reading 12/27. nothing touched (no drone, no serial, nothing run in vtx/ msp/ rf/, nothing plugged in or transmitted, no commits). sources inline. "local:" = a file in this repo or the gitignored `rx/vendor/` clones (fpvDROID, kepyur, fpv-snowcatcher, waybeam-sdr, devourer as pinned in `rx/BRINGUP.md`). **guess** = mine, not sourced. **calc** = my arithmetic, inputs stated. legal bits are a hobbyist reading of the statutes, not legal advice.

companion to `research/next_directions.md` (risks, MRC, OSD OCR, the CNR-ladder dataset). I try not to repeat it. where it already covers something, I point at it.

## TL;DR: top 5, ranked

1. **VTX-lit doppler radar in the living room** (one dongle, 2 coherent antennas, our own 25 mW VTX as the illuminator). a person walking shows up about 51 dB under the direct path, and cross-correlating 0.5 s buys back ~69 dB (calc). receive only, our own transmitter, no content involved. I found no one doing passive radar off an analog VTX, or with one $20 wifi dongle as both reference and surveillance channel. **best novelty for the effort**
2. **measure our VTX properly**: deviation, pre-emphasis, audio subcarrier, carrier offset, and **drift vs temperature** (the drone already sweeps itself from 43 to 69 C on usb power). published VTXs differ by about 2x in deviation (sync 1.12 MHz deep on one, 3.7 on another, black→white 3-4.8 MHz; local, kepyur/snowcatcher). I found no published VTX warm-up drift curve. cheap, fixes `rx/fmvideo.py`'s guesses, and every other experiment needs it
3. **prop / motor RPM read off the VTX envelope.** FM is constant-envelope, so any AM at the receiver comes from the channel or the supply. blade-pass and commutation lines should sit at 0.5-3 kHz (guess), and **blackbox already logs per-motor RPM** (`dshot_bidir = ON`, `motor_poles = 12`, rpm logging on; local `data/cli_dump.txt`), so there's ground truth. I found no prior work on reading rotor RPM off a drone's own video downlink
4. **a legal-by-design "own emitters + PHY features only" corpus**, SigMF-formatted, modelled on NIST's SCOS/SEA-DATA (which is already SigMF). raw IQ only from our own transmitters, amateur-band stations, radar and ovens. for everything else, PSD and burst features only: no demod, no headers, no MAC addresses. full 40 MS/s IQ is 13.8 TB/day (calc), so the design is triage-first
5. **2.4 GHz is in range: watch our own ELRS link, the microwave oven and the band, and on the MT7921 hear SiriusXM/Globalstar/n41 as signal shapes.** the 8812BU tunes 2.4 GHz ch 1-14 plus 5 GHz ch 16-233 (local, waybeam README). our own ELRS hops are fair game to decode. other people's BLE/zigbee/wifi are not (see legal). n41 5G sync signals on the MT7921 are a free **GPS-disciplined frequency reference** (guess, 3GPP ±0.05 ppm), which turns the drift measurements in #2 into absolute numbers

**surprises**
- **the "better FM demod" is mostly done already, in the open apps.** kepyur's **ridge demodulator** (a Viterbi track through the short-time spectrum) measured picture-over-noise **+10/+8/+6 dB at CNR 3/0/-3 dB, vs the discriminator's -10/-14/-19 dB** (local `rx/vendor/kepyur/docs/DEVELOPMENT.md` ~l.287-305). fpvDROID's carrier-tracking "Weak signal recovery" gives "shapes … down to about 0 dB" (local `fpvDROID/docs/development.md` l.161-170). the textbook PLL buys ~5 dB. these do ~9-10 dB. so the headroom left over a good demod is small (guess, 1-3 dB, and it would come from an image prior, not from tracking)
- **fpvDROID decodes HDZero with the same dongle** (kepyur's OFDM decoder, 720p60/540p90/1080p30), and its spectrum tab names DJI by its 2.5 ms TDD frame (local `fpvDROID/README.md` §HDZero/§Spectrum, `docs/development.md` l.73-91)
- the 8812BU can **transmit** too: CW, continuous OFDM, injection, plus a trick that shapes a packet's payload into a rough 4 MHz arbitrary waveform (SNR 9.5 dB, ≤3.4 ms). MT7921/22 can send arbitrary IQ at 50 kS/s-5.85 MS/s (local `waybeam-sdr/README.md` l.111-118, `notes/tx-feasibility.md`). "legal? no" is too strong: with a ham ticket, on 2390-2450 / 5650-5925 MHz, in the clear and identified, Part 97 covers it (AREDN runs commercial wifi gear this way). still **not doing it** in this task
- **R1 (5658) sits right on top of TDWR** (5600-5650 MHz airport weather radar, 250 kW peak, 45 sites) https://en.wikipedia.org/wiki/Terminal_Doppler_Weather_Radar. the dongle can hear TDWR pulses, and probably strongly (calc below). it's also a reason to move the VTX off R1 eventually (not touching vtx/ here)
- 47 USC 605(a) literally forbids divulging the **"existence"** of an intercepted radio communication, not just its content https://www.law.cornell.edu/uscode/text/47/605. spectrum occupancy surveys get published all the time (NIST, NTIA). but that word is why the corpus design below stores PHY statistics of the band, not "device X talked at time T"

---

## part 1: demodulators

### 1.1 what the open apps already do (local reading, all in `rx/vendor/`)

| app | demod | weak-signal tricks | measured |
|---|---|---|---|
| fpv-snowcatcher | discriminator after channel filter, 2-path MRC | lost-bank fill (≤16 banks / 3.3 ms), comb | MRC +3 dB equal / >+8 dB in a fade (unit tests, `crates/fpv-dsp/src/diversity.rs`) |
| fpvDROID 1.3.1 | discriminator | **carrier tracking** ahead of the discriminator, through a narrower filter (`native/dsp/carrier_track.h`), on below ~15 dB. line hold, comb, unfolding each line from its own sync tip | OSD letters keep 80/100 contrast at 8 dB CNR. "down to about 0 dB" for shapes (`docs/development.md` l.161-170) |
| kepyur | discriminator + **ridge demod** (STFT 32 pt, Viterbi frequency track, a line-fold prior for sync) when weak. line PLL "after tinkerglass" | Enhance (7-field motion-compensated denoise, offline) | ridge vs discriminator at CNR 3/0/-3 dB: **+10/+8/+6 vs -10/-14/-19 dB** picture/noise. hsync found 82.8 → 95.5 % on a real indoor take. cost 60 → 124 ms CPU per s of video on a PC (`docs/DEVELOPMENT.md` ~l.287-305) |
| C5VRX (ESP32-C5) | "tracking demodulator" on the chip, R-DAC CVBS | n/a | https://github.com/Twotoz/C5VRX, https://circuitdigest.com/news/seven-resistors-and-an-esp32-c5-this-open-source-fpv-receiver-uses-the-wi-fi-radio-to-catch-analog-drone-video |
| tinkerglass analog mod (DJI Goggles 3) | ? adjustable bandwidth / channel filter, beta | SYNC.md ideas kepyur borrowed | https://www.firstquadcopter.com/reviews/analog-fpv-on-dji-goggles-3-tinkerglass-review/ (repo not found by search) |
| uAVD, SigDigger, pysdr chapter | plain discriminators | none | https://www.rtl-sdr.com/uavd-analog-video-decoder-windows-software-for-sdrs/, https://pysdr.org/content/fpv_video |
| our `rx/fmvideo.py` | angle(x·conj(x[n-1])), 4.2 MHz LP, 3.58 notch, 2-pass sync | none | synthetic only, 0.995 corr |

things kepyur **tried and dropped**: per-antenna ridge, a mean of tracks, lag products ahead of the angle, a wide discriminator steering a narrow one (local, same section). that list saves us a week.

### 1.2 classical theory, with numbers
- discriminator threshold ≈ 9-10 dB CNR in the IF bandwidth (kepyur: "less than about 9 dB", fpvDROID: "less than 10 dB"; local)
- PLL threshold extension: "a passive discriminator with a 5 dB improvement in threshold", with a faint picture to ~8.5 dB lower https://patents.google.com/patent/US4918532. FMFB 5-7 dB in practice https://www.allaboutcircuits.com/technical-articles/fm-threshold-extended-demodulators-insights-on-fmfb-and-pll-based-designs/. up to ~7 dB https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/4816770. an arcsin demod claims linear down to ~10 dB below the normal threshold https://patents.google.com/patent/US9455853. NASA, postdetection tricks 2-3 dB more https://ntrs.nasa.gov/citations/19720014482
- EKF / polynomial-phase Kalman demods: "several dB" of threshold extension, worse below it https://core.ac.uk/download/14980876.pdf. I found no MAP-sequence or particle-smoother FM *video* demod paper
- ML demods: DeepDeFM (audio-type FM) https://doaj.org/article/ca062506318d4aec903093599208c1a3. LSTM FM receiver https://arxiv.org/pdf/1704.02046. **nothing for FM video found** (same as next_directions)
- **above-threshold picture SNR vs deviation (calc, textbook FM)**: discriminator noise PSD ∝ f², so unweighted S/N(p-p luminance / rms) = CNR · 3·B·Δf_pp² / f_v³. with B = 18 MHz, f_v = 4.2 MHz and Δf_pp (blank→white) = 6.3 MHz (fmvideo's 63 kHz/IRE): **S/N ≈ CNR + 14.6 dB**. with a 3 MHz black→white VTX (kepyur saw 3-5 MHz, max 4.8): **CNR + 8.2 dB**. so **a low-deviation VTX costs ~6 dB of picture**, which is why #2 in the TL;DR matters. no weighting, no pre-emphasis in these numbers

### 1.3 what a better demod buys in range (calc)
- free space: 6 dB = 2x range. discriminator threshold ~-84 dBm (next_directions §8 calc: -174 + 72.6 + NF 7 + 10) → ~335 m FS at 25 mW. ridge-class at ~0 dB CNR → -94 dBm → **~1060 m FS**
- in clutter with path-loss exponent ~3.5 (guess): 9 dB = 10^(9/35) ≈ **1.8x**. so the reported ~150 m in a neighbourhood (fpvDROID #146 https://github.com/Auburn/fpvDROID/issues/146) → ~270 m for "you can still tell what it is" (guess)
- MRC: another ~3 dB (local snowcatcher tests) → ×1.2 in clutter (calc)

### 1.4 what's actually left to try
- **an image-prior demod** (guess): ridge/carrier-track only use line-to-line sync structure. a joint demod+denoise that learns from IQ-noise-injected pairs (next_directions §3.2 recipe) could use spatial and temporal picture priors. expected 1-3 dB (guess). cost ~40 GMAC/s at 1 k MAC/sample (calc) → M4 GPU offline only
- **2-antenna ridge before combining**: kepyur tried it and dropped it because MRC removes the shared noise. so no
- **honest verdict**: don't write a new live demod. port kepyur's ridge into `rx/fmvideo.py` as a reference so our CNR-ladder curves (next_directions exp 8) have three curves (discriminator / carrier-track / ridge) on *our* VTX

### 1.5 measure-the-VTX ideas (all receive-only, one strong 1-5 s capture each)
| what | how | why / expected |
|---|---|---|
| deviation, levels | histogram of instantaneous freq. sync tip / blank / white peaks | snowcatcher's real VTX: sync -6, blank -2.3, white +4 MHz (local `apps/fpv-snowcatcher/src/main.rs` l.608). kepyur: one R4 VTX sync 1.12 MHz deep, black→white 3-5, widest 4.8 (local DEVELOPMENT l.256-262, l.1163). ours = ? → fixes fmvideo's `F_BLANK, HZ_PER_IRE` |
| pre-emphasis | step response on OSD char edges (white strokes on grey), overshoot + ringing in the demod output | CCIR 405-style video pre-emphasis would show as ~tens of % overshoot (guess). RTC6705 datasheet gives 12 kHz pre-emphasis for *audio* only https://der-frickler.net/_media/modellbau/fpv/sky-rf/rtc6705-dst-001.pdf |
| audio subcarrier | demod spectrum 5-7 MHz | RTC6705: 6.0 / 6.5 MHz, ±25 kHz (above). a whoop with no mic → unmodulated tone or nothing (guess). its frequency is a 2nd crystal-derived clock to track drift with |
| carrier offset | mean of sync-tip frequency over 1 s | one measured VTX: +197 kHz at 5645 MHz = **+35 ppm** static (vk4ghz, GPS-locked analyser; page 403'd for me, numbers from the search snippet https://vk4ghz.com/fpv-5-8-ghz-tx-on-spectrum-analyzer/). RTC6705 = 8 MHz crystal, 40 kHz steps https://hub.allspice.io/AllSpiceMirrors/incutec-OpenVTX/src/branch/main/research/rtc6705-replacement.md |
| **drift vs temperature** | offset every 10 s while core temp (OSD/MSP) logs, within the ≤60 C session rule | at 5658 MHz 1 ppm = 5.66 kHz (calc). typical AT-cut ~±10-30 ppm over 0-70 C (guess) → tens to ~150 kHz. the estimator is far finer: CRLB on a 4.7 µs sync tip at 40 MS/s, per-sample SNR ~400 → ~300 Hz/line → **~2.4 Hz in 1 s** (calc). the catch: the **dongle's crystal drifts too** (it warms up). separate them with a reference (exp 3) |
| phase noise / short-term jitter | line-to-line sync-tip frequency residual after removing the slow drift. also h-sync timing jitter vs a perfect 15734.264 Hz grid | gives the VTX PLL's close-in noise plus camera line-clock jitter. only relative, since the dongle LO's noise is mixed in (guess) |
| line rate | fit the h-sync grid over 10 s | the camera's crystal, separate from the RF crystal: a 3rd clock |

---

## part 2: what else can a $25 wifi-chip SDR hear

### 2.0 what the hardware covers
- **RTL8812BU**: 2.4 GHz ch 1-14 (2412-2484 centres) and 5 GHz **ch 16-233** on a 5 MHz grid, including the ch 65-99 gap (local `waybeam-sdr/README.md` l.88-89; gap verified 5330-5490 MHz, `FINDINGS.md` l.414). ch16-233 = **5080-6165 MHz centres** (calc, 5000 + 5·ch). only ~5180-5945 verified in what I read, so the 6 GHz end is a guess. 40 MS/s continuous on usb 3, **80 MS/s gapped** (~77 MHz per 102.4 µs bank, ~1/3 duty), 12 bit, 2 coherent paths (local README l.77-97). 2.4 GHz has a ~1 MHz deep dip at the centre, and the IQK race needs devourer ≥14b1642 (local FINDINGS l.394-408, l.591-624)
- **MT7921AU** (BirriaSDR): 2156-2610 MHz https://www.rtl-sdr.com/birriasdr-2-4-5-ghz-sdr-discovery-on-a-mass-produced-usb3-0-wi-fi-dongle/ and 4500-6615 MHz (local `research/wifi_iq.md`), 40 MS/s 14 bit. Mtk79ICAP does 80 MHz on both bands (patched fw, linux) https://www.rtl-sdr.com/mtk79icap-another-mt7921-wi-fi-sdr-project-with-soapysdr-support-and-80-mhz-bandwidth/. it's on the Flipper One too, decoding analog FPV https://www.rtl-sdr.com/flipper-one-update-built-in-wi-fi-chip-turned-into-an-sdr-with-birriasdr/. Hackaday writeup https://hackaday.com/2026/10/18/turning-a-wi-fi-adapter-into-an-sdr/
- **ESP-SDR**: ESP32 family, 80/40/16 MS/s **bursts** of ≤16380 samples, C5 does 5 GHz too. S3/C6 do continuous FFT. found "with the help of LLMs" https://raw.githubusercontent.com/ESPARGOS/esp-sdr/main/README.md. the whoop's ESP8285 isn't on the list
- **LR2021-SDR** (Semtech LoRa chip): 100 MHz-2.74 GHz, but only 125-250 kS/s (SPI-bound) https://github.com/SAMS0N1TE/lr2021-sdr, https://www.cnx-software.com/2026/10/20/semtech-lr2021-lora-chip-gets-the-sdr-treatment-supports-100-mhz-to-2-74-ghz/
- the drone's own SX1280 isn't an SDR. it gives RSSI only (guess, from the datasheet's RSSI-instantaneous command, memory)

### 2.1 survey table
"decode?" = technically. "ok to?" = see part 3.3 legal. ✓ own / public / non-communication, ✗ others' content.

| signal | band | in range? | physics / numbers | who's done it | feasible with our kit | ok to? | verdict |
|---|---|---|---|---|---|---|---|
| own analog VTX | 5658 | yes | -21…-51 dBm at 0.3-10 m (next_directions calc) | everyone | yes | ✓ | core |
| others' analog FPV | 5.36-5.95 | yes | same | fpvDROID scan etc | yes | amateur-band transmissions are excepted in 18 USC 2511(2)(g)(ii)(III) and 47 USC 605. a Part 15 user is murkier (guess) | watch, don't archive content |
| HDZero | 5.8, 27 / 17 MHz OFDM | yes | continuous OFDM, QPSK-like headers + 16QAM (local hdz README) | kepyur, fpvDROID (synthetic + kepyur-hd's private recordings) | yes, needs a fast machine | own: ✓ | if we ever own one |
| DJI O3/O4, Walksnail | 5.8, 10-60 MHz, TDD 2.5 ms | detect yes. 40/60 MHz modes are wider than one retune | encrypted video | detection: fpvDROID/FPVDesktopWiFiReceiver (local) | detection only | metadata ✓ | detection |
| DJI DroneID | 2.4/5.8, OFDM, decoder wants 15.36 / 30.72 MS/s | probably (40 MS/s resample, guess) | unencrypted on older models | RUB NDSS'23 https://www.ndss-symposium.org/wp-content/uploads/2023-217-paper.pdf, https://github.com/proto17/dji_droneid, https://github.com/anarkiwi/samples2djidroneid | offline, yes (guess) | grey. it's location data broadcast for authorities. FAA Remote ID is meant for public receipt (guess, memory) | skip unless we own a DJI |
| wifi 802.11a/n/ac | 2.4/5/(6?) | yes | 20-80 MHz OFDM | gr-ieee802-11 (memory), devourer itself | yes | **✗ content**. Joffe v. Google: unencrypted wifi payload isn't "readily accessible" https://caselaw.findlaw.com/us-9th-circuit/1643851.html. MAC headers = "addressing" (pen register definition, 18 USC 3127(3)) https://www.law.cornell.edu/uscode/text/18/3127 | **features only** (PSD, duty, burst length, bandwidth) |
| BLE / classic BT | 2402-2480, 1-2 MHz GFSK | yes, 40 MS/s = half the band | ice9 channelizes 4-60 MHz from a HackRF https://github.com/mikeryan/ice9-bluetooth-sniffer | ice9 + 8812BU via Soapy (guess) | others ✗, own ✓ | own devices only |
| 802.15.4 / zigbee / thread | 2405-2480, 2 MHz O-QPSK | yes | | gr-ieee802-15-4 (memory) | yes | same as BLE | own only |
| **ExpressLRS (own)** | 2400-2480, LoRa 203-1625 kHz BW / FLRC, FHSS | yes. 40 MS/s sees ~half the hop set at once | LoRa at 50-500 Hz, FLRC up to 1000 Hz https://en.wikipedia.org/wiki/ExpressLRS. sensitivity -105…-115 dBm (expresslrs.org). GNU Radio ELRS sim on gr-lora_sdr https://events.gnuradio.org/event/26/contributions/771/ | gr-lora_sdr https://github.com/tapparelj/gr-lora_sdr. no FLRC decoder found | detect hops: easy. decode LoRa: offline yes | own link ✓ | **fun, see 2.3** |
| microwave oven | ~2.45 GHz, ±tens of MHz, on ~half of each mains cycle | yes | magnetron frequency depends on load and oven https://wpcdn.web.wsu.edu/wp-labs/uploads/sites/1254/2022/12/374-Zhou-IFSET.pdf. NIST oven interference data https://catalog.data.gov/dataset/microwave-oven-interference-measurements-at-2-4-ghz. SDR leakage measurements https://www.scielo.br/j/rbef/a/zm37bdKWSsJfzxNkXg5nq9D/?lang=en | | yes | ✓ not a communication | **corpus staple**. bonus: a free 60 Hz mains-phase clock (guess) |
| 5.8 GHz doppler motion sensors (LED lamps, switches) | ~5.8 GHz CW, 0.1-2 mW | yes | PD-V1: 0.10-0.15 mW EIRP, Part 15.249 https://p.globalsources.com/IMAGES/PDT/SPEC/665/K1228557665.pdf, https://sigidwiki.com/wiki/Microwave_motion_sensor_(doppler_radar_module) | sigidwiki | yes, a narrow CW line | ✓ | sneaky household emitter, good label class |
| old 5.8 GHz cordless phones | 5725-5850 FHSS | yes | | | yes | **✗**. cordless phone calls are protected (Wiretap Act, guess from memory of the 1994 amendment) | occupancy only |
| **TDWR** weather radar | 5600-5650 | yes | 250 kW peak, 0.5° beam, ~1 min surface scans, 45 sites (wiki above). main-beam EIRP ~136 dBm (calc: 84 dBm + ~52 dBi from 41253/0.5², guess). at 20 km FSPL 133.5 dB → **~+2 dBm main beam, ~-30…-40 dBm in sidelobes** (calc, LOS, sidelobe -30…-40 dB guess) | NTIA TDWR/DFS reports https://its.ntia.gov/publications/download/11-479.pdf, https://its.ntia.gov/publications/download/11-473.pdf. gr-pdw pulse descriptor words https://pubs.gnuradio.org/index.php/grcon/article/download/151/129 | yes, ~1 µs pulses = ~40 samples (pulse width guess) | ✓ radar isn't a communication (guess) | **starter exp 2** if a TDWR is within a few tens of km |
| other DFS radars | 5250-5350, 5470-5725 | yes | pulses, 1-5 µs, 300-1300 Hz PRF typical for weather https://its.ntia.gov/media/33251/tutorial_c_slides.pdf | | yes | ✓ | in the corpus |
| automotive radar | 24 / 77 GHz | **no** | | | | | dead |
| C-V2X | 5895-5925 | yes (ch 179-185 range) | LTE sidelink. FCC moved ITS to C-V2X (2nd R&O, Dec 2024) https://www.federalregister.gov/documents/2024/12/13/2024-28980/use-of-the-5850-5925-ghz-band | | occupancy yes | content ✗ (positions of cars, guess) | occupancy near roads |
| wifi 6E (5925-6165) | | maybe (8812BU 6 GHz end unverified). MT7921 to 6615 | | | | features only | |
| LTE-LAA / NR-U (band 46) | 5150-5925 | yes | rare deployments (guess) | | | sync signals only | opportunistic |
| **C-band satellite downlink** | 3.7-4.2 GHz | **no** (8812BU ≥~5.08, MT7921 4.5+) | 5.925-6.425 is the *uplink* | | | | dead |
| SiriusXM | 2320-2345 | MT7921 only | strong terrestrial repeaters in cities (guess) | | spectrum shape yes | subscription content ✗ | shape only |
| Globalstar downlink | 2483.5-2500 | 8812BU ch14 edge / MT7921 | CDMA, below the noise without despreading (guess) | | long shot | data ✗ | skip |
| 5G n41 / LTE b41 | 2496-2690 | MT7921 to 2610 | PSS/SSS/SSB, BS frequency error ±0.05 ppm (3GPP TS 38.104, memory) | LTE-Cell-Scanner-style tools (memory) | yes (guess) | measuring the carrier ≠ content (guess). don't decode the system info | **frequency reference** |
| QO-100 | uplink 2.4, downlink 10.5 GHz | no (and not visible from the US, guess) | | | | | dead |
| laptop pixel-clock harmonics | 5346, 5494.72 MHz seen | yes | waybeam found them in the ch65-99 survey (local FINDINGS l.416-417) | | yes | TEMPEST-style *imaging* would be content-like (guess). keep it to harmonics | label class "unintentional radiator" |

### 2.2 passive radar (the headline idea)
- **prior art**: wifi passive radar uses a reference + surveillance channel and cross-correlates for range-doppler https://discovery.ucl.ac.uk/id/eprint/10103371/1/Passive%20WiFi%20Radar%20for%20Human%20Sensing%20Using%20A%20Stand-Alone%20Access%20Point.pdf, people counting 98% up to 4 people https://discovery.ucl.ac.uk/10102047/1/Conference%20Paper_accepted.pdf, multi-antenna 802.11ax range-doppler-angle https://dipot.ulb.ac.be/dspace/bitstream/2013/369527/3/storrer2024_preprint.pdf, overview https://spectrum.ieee.org/see-through-walls-by-the-glow-of-your-wifi. analog TV as an illuminator (Griffiths '86): good for **doppler, poor for range**, and the sync pulses add ambiguity sidelobes https://theiet.org/media/11277/television-based-bistatic-radar.pdf, https://new.eurasip.org/Proceedings/Eusipco/2002/articles/paper662.pdf. these setups usually need two synced SDRs. **our dongle already gives 2 coherent paths with a shared LO** (A/B coherence 0.92, path skew 146 ns; local FINDINGS §dual-path)
- **VTX as the illuminator, the numbers (calc)**: 14 dBm, 2 dBi each end, λ = 5.3 cm, human RCS ~0.5 m² (guess), 3 m to the person, 3 m to the receiver → bistatic echo ≈ **-93 dBm**. direct path at 3 m ≈ -41 dBm, so the echo is ~52 dB under. CAF processing gain B·T = 18 MHz × 0.5 s → **~69.5 dB**. noise in 18 MHz ≈ -94 dBm. so the echo after integration is ~70 dB over noise. the real limits are direct-path cancellation (ECA) and 12-bit ADC dynamic range (~70 dB, guess)
- **doppler**: 2v/λ → 1 m/s walking ≈ **38 Hz**, breathing chest ~5 mm/s → ~0.2 Hz (calc). 0.5 s → 2 Hz bins. **range resolution** c/B ≈ 17 m (calc) → no range indoors, doppler only. 2 paths → coarse angle with ambiguity (next_directions §2.1)
- **the trick**: the shared dongle LO + the VTX's own phase noise land in both channels, so they mostly cancel in the cross-correlation (guess). an even cleaner reference: demodulate the video and re-modulate it (the FM-radio passive radar trick, guess) to get a noise-free reference
- **wifi AP version**: same code with our own AP's beacons/traffic as the illuminator (bursty, so it needs burst-aware doppler per the UCL caveat). 80 MS/s gapped (~77 MHz) gives ~4 m range bins (calc) but only 1/3 duty
- privacy: sensing people through walls is a different problem from wiretap law. keep it to our own room and our own illuminator (guess, common sense)
- **verdict: do it (starter exp 1).** I found no "VTX passive radar" or single-wifi-dongle passive radar project

### 2.3 own-link and own-drone ideas
- **ELRS hop watcher**: record 2400-2440 + 2440-2480 (two 40 MS/s dongles or alternating). LoRa chirps are trivially detectable (dechirp → a tone). get: hop sequence, packet rate, on-air LQ independent of the radio's own LQ, telemetry slot timing. decode with gr-lora_sdr offline. own link → legal. verdict: weekend toy, nice corpus class (labelled LoRa at known SF/BW)
- **prop/motor RPM from the VTX envelope** (TL;DR #3). physics: |IQ| of a constant-envelope FM signal should be flat. propellers a few cm from the VTX antenna chop/reflect it → AM at N_blades × f_rot. motor current ripple modulates the VTX supply → AM/FM at the commutation rate (guess). motors: `motor_poles = 12` → 6 pole pairs, so electrical = 6 × mech (local cli dump). hover RPM for a 65 mm whoop ~20-35 k (guess) → f_rot 330-580 Hz, blade-pass ~1-2 kHz, commutation 2-3.5 kHz. confounders: FM→AM conversion at the 15.734 kHz line rate and 30/60 Hz from the channel filter's slope, so lines below ~5 kHz should be clean (guess). related: propeller modulation on drone signals https://arxiv.org/pdf/2407.19084, vibration-induced Hz-level shifts used for payload estimation (DroneScale) https://people.cs.umass.edu/~phuc/papers/2020_SenSys_DroneScale.pdf, blade lines spaced by blades × rotation https://repository.aaup.edu/bitstream/123456789/1439/1/Published-%20remotesensing-12-03075.pdf. **ground truth = blackbox eRPM per motor** (dshot_bidir ON). needs motors spinning = a flight by the user, not a bench run (props on bench = safety + heat). verdict: **do it, after flying is routine**
- **carrier doppler = radial velocity**: 1 m/s = 18.9 Hz at 5658 (calc), and the sync-tip estimator above gives ~2.4 Hz/s → ~0.13 m/s at 1 Hz, ~0.4 m/s at 10 Hz (calc). but thermal drift and any APL-dependent sync level (if the VTX doesn't clamp sync, guess) leak in. verdict: fun plot, low value
- **the whoop as a flying RF sensor**: the SX1280 can sample RSSI (guess), so an ELRS fork could sweep 2.4 GHz RSSI into telemetry. ~3-4 min flights, single-digit kB/s. verdict: cute, low value, and it means flashing firmware (out of scope)

### 2.4 arrays, sync, distributed sensing
- **2 coherent antennas**: AoA is next_directions §2.1 (1-D, grating ambiguity, needs calibration). new: **use the VTX itself as the calibration source** at a known bearing (it's coherent across both paths), then track the bearing while it flies. still multipath-limited indoors
- **multi-dongle coherent array**: KrakenSDR-style = one clock into all tuners + a switched noise source for phase calibration https://www.crowdsupply.com/krakenrf/krakensdr, https://www.rtl-sdr.com/unleash-the-krakensdr-5-channel-coherent-capable-rtl-sdr-coming-soon-direction-finding-passive-radar/. for 8812BUs that means lifting each crystal and feeding a common reference (guess: 40 MHz, unverified), then calibrating LO phase after every retune. usb: 2 × 160-320 MB/s on one mac (guess: OK only on separate controllers). nobody has done it with wifi dongles that I found. fpvDROID #215 asks for 2-dongle diversity https://github.com/Auburn/fpvDROID/issues/215. verdict: **high effort, medium payoff**. 4 elements resolve the ambiguity and allow nulling
- **timing tricks without shared clocks**:
  - wifi beacons sit on an exact 102.4 ms grid (waybeam: median residual 0 samples over 455 beacons, local FINDINGS l.297-299). that's a free shared timebase for dongles in one room. TDOA via a reference emitter (the ADS-B MLAT idea, memory)
  - the VTX's h-sync edges are a 15.734 kHz pulse train. cross-correlating sync edges between 3+ receivers → TDOA. ~140 ns edges (guess) averaged over thousands of lines → maybe ~10 ns ≈ 3 m (guess)
  - n41 5G (MT7921) → absolute frequency (above). the oven → mains phase (guess)
- **phones/laptops as a sensor network**: phone/mac built-in wifi = no IQ (local `research/mac_bcm4388.md`). phones + OTG 8812BU = yes (fpvDROID android). so "distributed" = N phones each with a dongle, NTP for ms and beacons for µs. verdict: possible, but the corpus doesn't need it

### 2.5 transmitting (research only, nothing sent)
- 8812BU: CW tone, continuous 6 Mb/s OFDM, packet injection (devourer). payload-shaped waveforms ~4 MHz wide, ≤3.4 ms, SNR 9.5 dB. no arbitrary-IQ DAC path (local `waybeam-sdr/notes/tx-feasibility.md`, README l.111). MT7922/7921: arbitrary IQ 50 kS/s-5.85 MS/s, but the kernel module whitelists 2422…5825 MHz, "for approved tests" (local README l.116-118)
- legal (guess-level): as a Part 15 device it's only authorized as certified. modified firmware or arbitrary waveforms are outside the grant (guess). **under Part 97** (Technician+), 2390-2450 and 5650-5925 MHz are amateur (5650-5925 per next_directions, 47 CFR 97.301 https://www.law.cornell.edu/cfr/text/47/97.301). you need ID and no encryption. AREDN does exactly this with commercial wifi gear https://arednmesh.readthedocs.io/en/latest/arednNetworkDesign/frequency_bands.html
- what it would unlock later: a known calibration beacon for AoA, an active CW doppler radar (the 8812BU's CW tone + the other path receiving), channel sounding. verdict: **later, with a licence, low power, own room**. not in a starter experiment

---

## part 3: the corpus

### 3.1 what exists (and what's missing)
| dataset | what | size | licence |
|---|---|---|---|
| RadioML 2018.01A | 24 mods, synthetic channel + OTA, 1024-sample frames, ~2 M (often cited 2.5 M) | HDF5 tar (GB-class, exact size not found) | CC BY-NC-SA 4.0 https://deepsig.squarespace.com/datasets-old |
| TorchSig Sig53 | 53 classes, ~5 M synthetic, plus a generator | | https://arxiv.org/abs/2207.09918, https://github.com/TorchDSP/torchsig |
| WiSig | 10 M wifi packets, 174 tx, 41 USRP rx, 1 month | raw 1.4 TB, full processed 76.9 GB | CC BY-NC-SA 4.0 https://cores.ee.ucla.edu/downloads/datasets/wisig, https://arxiv.org/abs/2112.15363 |
| RFUAV | 37 UAVs, USRP, real-world | ~1.3 TB | https://arxiv.org/abs/2503.09033v2, https://huggingface.co/datasets/BEBO0o/RFUAV |
| CageDroneRF, multi-scenario UAV RF, DroneRF | drone RF | | https://arxiv.org/abs/2601.03302, https://arxiv.org/abs/2603.00106, https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6727013/ |
| **NIST SEA-DATA / SCOS** | spectrum occupancy sensors, **stored as SigMF**, REST-scheduled actions | NIST public data repo | https://pages.nist.gov/SEA-DATA/ |
| NIST 2.4/5 GHz telework occupancy, COVID residential occupancy | channel power / occupancy from homes | | https://catalog.data.gov/dataset/distributed-sensing-of-radio-spectrum-occupancy-amid-covid-19 |
| NTIA 5850-5925 occupancy | measured occupancy of 5.9 GHz | | https://libcat.library.tamu.edu/Record/in00002760696 |

**gaps I found**: no analog-FPV IQ set with labelled VTX parameters (deviation, temperature, distance), no long-term *residential* 5.6-5.9 GHz feature set from a cheap sensor, no labelled "household non-comm emitters at 2.4/5.8" set (ovens, doppler lamps, pixel clocks). WiSig/RFUAV-class data costs USRPs. a $25 dongle that can do the same thing is the novelty (guess)

### 3.2 storage math (calc)
| stream | rate | per hour | per day |
|---|---|---|---|
| 40 MS/s cs16, 1 path | 160 MB/s | 576 GB | 13.8 TB |
| 2 paths | 320 MB/s (318.85 on the wire, local FINDINGS) | 1.15 TB | 27.6 TB |
| 12-bit packed, 1 path | 120 MB/s | 432 GB | 10.4 TB |
| cs8, 1 path | 80 MB/s | 288 GB | 6.9 TB |
| lossless (FLAC-style on int IQ) | ~1.5-2.5x smaller (guess. thermal floor ≈3 LSB per waybeam, so ~2-3 bits/sample of pure noise can't compress) | | ~6-9 TB |
| PSD 1024 bins × 10/s × fp16 | 20 KB/s | 74 MB | **1.8 GB** |
| 600 MHz 5 GHz sweep (fpvDROID-style, ~2 s/sweep), 4096 bins fp16 | ~4 KB/s | 15 MB | 0.35 GB |
| burst features (start, dur, f0, bw, peak/mean dBFS, class, AoA phase; ~32 B) @ 2000 bursts/s busy | 64 KB/s | 230 MB | 5.5 GB |
| triggered IQ snippets, own/allowed emitters only, ~1 ms each, 1/s | 160 KB/s | 0.6 GB | 14 GB |

so: **weeks of features fit on a laptop SSD. weeks of raw IQ need a NAS rack.** triage = always-on PSD + burst features, IQ only on a trigger, only for allowed classes. a classical classifier first (FM-video line comb at 15.734 kHz, OFDM cyclic prefix autocorrelation, LoRa dechirp, pulse PDW, oven 60 Hz gating). the ML classifier gets trained on the labelled own-emitter set

### 3.3 legal (US). where the line is
- **18 USC 2511** bans intercepting the *contents* of electronic communications. "contents" = "any information concerning the substance, purport, or meaning" (2510(8)) https://www.law.cornell.edu/uscode/text/18/2510. exceptions in 2511(2)(g): readily accessible systems, radio "for the use of the general public", public safety readily accessible, **amateur / CB / GMRS stations**, marine and aero, and **(iv) intercepting to identify the source of harmful interference** https://www.law.cornell.edu/uscode/text/18/2511
- **Joffe v. Google (9th Cir 2013)**: unencrypted wifi payload isn't "readily accessible to the general public" → collecting it is a violation https://caselaw.findlaw.com/us-9th-circuit/1643851.html, https://en.wikipedia.org/wiki/Joffe_v._Google,_Inc.
- **47 USC 605(a)**: no unauthorized person shall intercept and "divulge or publish the **existence**, contents, substance…". excepted: broadcasts for general public use, distress, **amateur and CB** https://www.law.cornell.edu/uscode/text/47/605
- **pen register (18 USC 3121/3127)**: a device that "records or decodes dialing, routing, addressing, or signaling information" https://www.law.cornell.edu/uscode/text/18/3127. logging other people's MAC addresses / BSSIDs / BLE adv addresses gets close (guess). → **don't decode headers**
- raw IQ of someone else's packet *contains* the content in demodulable form. whether storing it un-decoded is an "acquisition of contents" seems untested (guess). → **don't persist third-party IQ**
- radar pulses, oven leakage, pixel clocks, doppler lamps: not communications (guess) → free to record
- interference hunting (2511(2)(g)(iv)) covers a short look at what's stomping our VTX channel. it doesn't cover archiving it

**design rule that stays clean (recommendation)**
1. raw IQ is persisted **only** for: our own VTX / ELRS / our own AP or dongle TX (when licensed), amateur-band stations (FPV in 5650-5925 under Part 97), radar, ovens, unintentional radiators. everything else: a ring buffer in RAM, discarded within seconds
2. third-party emitters → **PHY features only**: PSD, occupancy, burst timing/length, bandwidth, centre, power, coarse class (OFDM / FM-video / chirp / pulse / CW), AoA phase. **no demodulation past "what kind of waveform", no preambles turned into bits, no MAC/BSSID/IDs**
3. publish aggregates (hourly occupancy per 5 MHz bin), not per-burst logs with timestamps, so we stay far from "existence of a communication" (guess, belt and braces)
4. labelled *content* classes come only from our own transmitters (VTX at known settings, own ELRS at known rates, own HDZero/DJI if bought)
5. location: coarse (city-level) or none. it's a home

### 3.4 format (SigMF)
- `.sigmf-meta` + `.sigmf-data` pairs https://github.com/gnuradio/SigMF/blob/sigmf-v1.x/sigmf-spec.md, https://pysdr.org/content/iq_files. `core:datatype` = `ci16_le` (snowcatcher cs16). 2 paths → `core:num_channels: 2` interleaved, or 2 files in a SigMF collection (guess on which one tools like better)
- global: hw `RTL8812BU T4U v3`, devourer/waybeam commit, gain dB, DFIR set (BW20/BW40, matters per local FINDINGS l.262-286), path-B skew (146 ns / 1 sample), core temp of drone + dongle if known
- captures: `core:frequency` = the *true* centre (snowcatcher tunes 8 MHz beside), `core:datetime`
- annotations: `core:label` from a fixed vocabulary (`fm_video_ntsc`, `hdzero`, `lora_elrs`, `wifi_ofdm_feature_only`, `radar_pulse`, `oven`, `cw_doppler_sensor`, `pixel_clock`). custom namespace `bfv:` for VTX params (deviation, sync depth, ppm, temp_c), `bfv:cnr_db`, `bfv:injected_noise` (next_directions §3.2)
- features (not IQ) as parquet beside it, one row per burst / per PSD frame. SigMF is for the IQ. copy NIST SCOS's action naming for the schedule (survey / acquire / sweep) https://pages.nist.gov/SEA-DATA/
- licence for a public release: CC BY 4.0 (guess). no commercial use while the VTX runs under ham rules (next_directions §10)

### 3.5 is it worth it (contrarian)
- a neighbourhood raw-IQ corpus = legally hot + mostly wifi noise + worse than WiSig/RFUAV. **no**
- worth it: (a) **"one VTX, every condition"**: deviation/temperature/distance/CNR ladder, labelled, ~5-20 GB. (b) **weeks of 5.1-5.95 GHz residential PSD/features** with radar and ovens labelled, ~2-6 GB/week. (c) a small **household non-comm emitter set**. all cheap, and (b) is the one nobody has from a $25 sensor (guess)

---

## part 4: wild ideas, quick verdicts

| idea | physics check | prior art | our kit | verdict |
|---|---|---|---|---|
| VTX passive radar (doppler) | echo -93 dBm, +69.5 dB CAF gain, 38 Hz/(m/s) (calc) | wifi PWR (UCL, ULB), analog-TV PBR (Griffiths) | yes, 1 dongle | **do (exp 1)** |
| prop RPM from the VTX envelope | AM lines at 0.3-3.5 kHz (guess) | propeller modulation papers, none on a video downlink | yes + a flight + blackbox | **do, later** |
| VTX thermal drift curve | 5.66 kHz/ppm, 2.4 Hz/s estimator (calc) | 1 static offset found (+35 ppm) | yes + a reference | **do (exp 3)** |
| TDWR / DFS radar logger | +2 dBm main beam, -30…-40 sidelobe at 20 km (calc) | NTIA reports, gr-pdw | yes | **do (exp 2)** |
| ELRS hop watcher | LoRa dechirp, 40 MHz windows | gr-lora_sdr, GRCon25 ELRS sim | yes | weekend toy |
| n41 5G as a freq reference | ±0.05 ppm (3GPP, memory) | LTE cell scanners (memory) | MT7921 only (don't have one) | if we get an MT7921 |
| 2-dongle coherent array | shared ref + noise cal | KrakenSDR | crystal surgery | later |
| TDOA from VTX sync edges | ~3 m with averaging (guess) | MLAT ideas | 3 receivers | skip for now |
| learned image-prior demod | 1-3 dB (guess) | none for FM video | M4 offline | only after the CNR ladder |
| dongle as TX / active radar | legal under Part 97 only | AREDN, devourer CW | yes, technically | later + licence |
| flying RF sensor (SX1280 RSSI) | kB/s, 3 min flights | | needs an ELRS fork | skip |
| phones as a sensor mesh | no IQ from built-in wifi | | phone + dongle each | skip |
| decode others' wifi/BLE/DroneID | easy | many | yes | **no (legal)** |
| C-band satellite | out of range | | | dead |

---

## part 5: three starter experiments (receive-only, legal, a weekend each)

drone rules from memory: **never raise VTX power, short sessions, antenna on, core temp ≤60 C, unplug when idle**. VTX stays on R1 25 mW as it is now (no vtx/ scripts). IQ to `rx/captures/` (gitignored), SigMF meta beside each. the VTX transmitting at all is under the user's ham licence (next_directions §10). these experiments add no transmitters.

### exp 1: "doppler radar off our own VTX" (weekend)
- **setup**: drone on usb on a shelf, VTX on R1, a fan on it. dongle 2-3 m away, antenna A toward the drone, antenna B toward the open room. snowcatcher `record 5658 --path-b --seconds 1` repeated, or 0.5 s bursts every 2 s for 2 min (gain 10-20, per next_directions exp 3). person walks toward/away, then side to side, then stands still breathing, then the room empty
- **processing** (new `rx/pbr.py`, offline): delay-align B (1 sample / 146 ns), use A (or a demod→remod clean copy of A) as reference, ECA-cancel the direct path + zero-doppler clutter from B, cross-ambiguity over ±100 Hz at range bin 0-1, 0.5 s CPI
- **measure**: doppler spectrogram. peak at ±(2v/λ) ≈ ±38 Hz per m/s. direct-path cancellation depth (dB). noise floor after CAF vs prediction (~70 dB SNR for a person at 3 m, calc). empty room vs occupied
- **pass**: walking clearly separated from empty, sign of the doppler matches the direction. stretch: breathing line at ~0.2-0.5 Hz with a 10-20 s CPI
- legal: our own emitter, no content, our own room

### exp 2: "what's on 5.1-5.95 GHz this week" feature logger + TDWR check (weekend to build, then runs)
- **setup**: dongle alone (**drone unplugged**), on the mac, sweep the 8812BU 5 GHz range in 40 MHz steps (fpvDROID's spectrum tab already sweeps ~2 s. or a small loop over waybeam's Soapy `wsdr` module), plus a fixed 10-minute dwell centred ~5625 MHz (TDWR band) at 40 MS/s, **features only** written, IQ kept in RAM
- **features**: per 5 MHz bin PSD at 1 Hz. per burst: t, dur, f0, bw, peak dBFS, class (pulse <10 µs / OFDM burst / continuous / CW). for pulses: PDW (width, PRI) à la gr-pdw. hourly occupancy aggregates
- **measure**: occupancy by channel by hour (wifi), whether TDWR-like pulse trains show up (~µs pulses, a PRI pattern, a ~1 min revisit as the beam sweeps past: guess), the ch132 picture with the drone off vs README test2, any 5.8 GHz CW doppler-lamp lines in the house
- **pass**: 7 days of features < 5 GB. a labelled table of what lives in the band. TDWR yes/no (location-dependent: if no TDWR is within LOS, say so, which is also data)
- legal: radar + PHY statistics only, no demod, no IDs

### exp 3: "VTX fingerprint + thermal drift" (weekend)
- **setup**: drone cold (sat unplugged ≥1 h), plug in, VTX R1 25 mW, dongle at 2-3 m, gain set per next_directions exp 3. every 15 s: 1 s capture at 40 MS/s, plus core temp from the OSD (or the MSP log, separate session). stop at **60 C** or 10 min, whichever first. fan off for one run, on for a second run (a different slope). **reference for the dongle's own drift**: a nearby AP's beacon CFO (preamble only: L-STF/L-LTF phase slope, no decode past it) at the same timestamps, or (better) run the dongle 30 min warm first so its drift is flat (guess)
- **measure** (extend `rx/fmvideo.py`): sync tip / blank / white frequencies → kHz/IRE and sync depth. pre-emphasis overshoot on OSD edges. 6.0/6.5 MHz lines. carrier offset in ppm vs temp (expect a curve of a few to tens of ppm: guess). line-rate drift (camera crystal) vs temp. line-to-line sync-frequency jitter (short-term stability)
- **pass**: a ppm-vs-°C plot with error bars <0.5 ppm (calc says ~0.0004 ppm per 1 s from noise alone. the dongle's drift is the real error bar). fmvideo's constants replaced with measured ones. an S/N-vs-CNR offset predicted from the measured deviation (1.2 calc), to check later against next_directions exp 8
- legal: own transmitter

---

## sources I could / couldn't get
- **got**: law.cornell.edu (18 USC 2510/2511/3127, 47 USC 605), wikipedia TDWR, rtl-sdr.com wifi-sdr category + Flipper One post, cnx-software LR2021, ESP-SDR README (raw github), arxiv abstract for Sig53, oscarliang hdzero (no PHY numbers in it)
- **search snippets only, not opened**: patents (PLL/FMFB numbers), NTIA TDWR reports, UCL/ULB passive radar papers, RFUAV/WiSig pages, DJI DroneID repos, FCC 5.9 GHz order, ELRS docs, Joffe summaries, KrakenSDR, NIST SEA-DATA, microwave oven papers
- **blocked**: vk4ghz.com (403). the +197 kHz / 35 ppm number is from the search snippet
- **not found**: RTC6705 thermal drift spec, a published analog-VTX warm-up curve, HDZero PHY numbers from Divimath (only via fpvDROID's local docs: 27/17 MHz OFDM), a tinkerglass analog repo, an FLRC decoder, a single-dongle or VTX-illuminated passive radar, rotor RPM from a video downlink, any ML FM-video demod. X/twitter not tried (no access)
- **local** was the richest source by far: kepyur's DEVELOPMENT.md and fpvDROID's development.md have measured dB for every demod trick they tried
