# rx bring-up: TP-Link Archer T4U v3 (RTL8812BU) -> live fpv on the mac

day-the-dongle-arrives checklist. everything below is already staged (built / downloaded / checksummed) on 12/27, nothing needed the dongle except the final check. drone side: vtx on **R1 5658 MHz, 25 mW, NTSC** (from MSP VTX_CONFIG), leave it there.

paths are relative to the repo root. `rx/vendor/` is gitignored (upstream clones + downloads).

## whats staged

| thing | where | notes |
|---|---|---|
| FPV_Snowcatcher 0.4.1, built from source (3841105) | `rx/vendor/fpv-snowcatcher/dist/FPV_Snowcatcher.app` + CLI `rx/vendor/fpv-snowcatcher/target/release/fpv-snowcatcher` | rust, pure-rust usb (nusb), no libusb needed. built locally + ad-hoc signed, so no gatekeeper prompt. realtek fw `rtw8822b_fw.bin` sha256 a72da690...8418 (matches the build script's pin). decoder bench on this M4 Pro: 3.26x real time on 3 cores, NTSC lock 99% |
| Snowcatcher 0.4.1 release zip (backup) | `rx/vendor/releases_snowcatcher_v0.4.1/FPV_Snowcatcher-0.4.1-macos-universal.zip` | sha256 `f5407460b9c9e89684e3a9b91cef5aeb3660eca80a935a8b7600b7c3a1ea1ae6` (= the .sha256 file + github digest). not needed since the source build works |
| fpvDROID 1.3.1 macOS dmg | `rx/vendor/releases_fpvdroid_v1.3.1/fpvdroid-macos-universal.dmg` | sha256 `e192bb7555b7012fe2bf905f6c0e616218d0441f32f3d68ae24d91d485ca1147` (= github digest), `hdiutil verify` VALID. inside: fpvDROID.app 1.3.1, universal, ad-hoc signed, macOS 13+. `spctl` says rejected (unsigned), see gatekeeper steps |
| fpvDROID 1.3.1 android apk | `rx/vendor/releases_fpvdroid_v1.3.1/fpvdroid.apk` | sha256 `ce8b033b25fb44dc00e14e748c26c081589f341cfe5076bd0e3c268018d4e157` (= github digest) |
| kepyur web | https://gilankpam.github.io/kepyur/ | chrome/edge only (webusb), nothing to install. returns 200 |
| source clones (reference) | `rx/vendor/{fpvDROID,kepyur,waybeam-sdr,devourer}` | not built (see "raw iq" below for why) |
| prereqs | `brew install rustup libusb cmake pkg-config` | rustup is keg-only: `export PATH=/opt/homebrew/opt/rustup/bin:$PATH` to rebuild. rust 1.101.0. libusb only matters for waybeam/devourer |

**2357:0115 (T4U v3) support, out of the box:** snowcatcher yes (`crates/rtl8822b/src/adapters.rs`, marked tested), fpvDROID desktop yes (`desktop/platform/adapter_ids.h`) + android, kepyur yes (web `ADAPTERS` + android, "Tested" in README), waybeam-sdr yes (`src/session.h` alias table). no patches needed.

## 1. plug in

- **straight into a MacBook usb-c port** through the usb-c -> usb-a **usb 3** adapter (blue tongue / SS). no hub, no dock. if the antennas get in the way use a short *usb 3* extension cable on the usb-a side
- both antennas screwed on (snowcatcher combines them, 2 antenna diversity)
- macOS may pop "Allow accessory to connect?" -> **Allow**
- no driver, no kext. the apps claim it directly over usb. macOS wont use it as wifi anyway (no driver), fine

## 2. check it

```sh
rx/check_dongle.sh
```

wants: `DONGLE 2357:0115 ... chip RIGHT: RTL8812BU, TP-Link Archer T4U v3`. link will say **USB 2 high speed 480 Mb/s** at first, thats normal: it cold-plugs at usb 2 and the apps kick it to usb 3 when they open it. run it again after step 3 is running, it should say **USB 3 SuperSpeed 5 Gb/s / GOOD TO GO** (exit 0). exit 3 = wrong chip (eg 2357:0101 / 0bda:8812 = 8812AU, no iq tap), take it back.

also `rx/vendor/fpv-snowcatcher/target/release/fpv-snowcatcher probe` lists it + its link (no window).

## 3. snowcatcher first

power the drone (usb power alone runs the vtx). **short sessions, antenna on, never raise vtx power on the bench, unplug the drone when not looking at it** (it cooked to 69 C core temp on 12/26).

app (double-click equivalent):
```sh
open rx/vendor/fpv-snowcatcher/dist/FPV_Snowcatcher.app
```
or CLI, which logs to the terminal:
```sh
cd rx/vendor/fpv-snowcatcher
target/release/fpv-snowcatcher live R1                # R1 = 5658
target/release/fpv-snowcatcher live R1 --gain-db 20   # if its torn/sparkly up close
```
keys: S scan all 48 channels (~1.5 s), A auto-tune to the strongest, arrows = channel/band, G spectrum, M signal meter, R record mp4 (-> ~/Movies/FPV DVR), P screenshot, F full screen, Q quit. headless checks: `target/release/fpv-snowcatcher scan`, `... engine-test R1 --seconds 20` (counts dropped banks).

measured on an M4 Pro by its author: ~27 ms glass to glass full screen, 30 ms windowed.

## 4. fpvDROID desktop (if snowcatcher misbehaves)

quit snowcatcher first (one app owns the dongle at a time).

gatekeeper steps (its unsigned):
1. double-click `rx/vendor/releases_fpvdroid_v1.3.1/fpvdroid-macos-universal.dmg`
2. drag **fpvDROID** to Applications (or anywhere, eg `~/Applications`)
3. double-click fpvDROID. if macOS says "fpvDROID Not Opened" / "Apple could not verify..." -> click **Done** (not Move to Trash)
4. **System Settings -> Privacy & Security**, scroll down to Security: "fpvDROID was blocked to protect your Mac" -> **Open Anyway** -> touch id / password -> **Open**
5. only once. (the file was fetched with `gh`, which doesnt set the quarantine flag, so it might just open with no prompt. fine either way. dont `xattr -d` anything)

then Channel tab -> Raceband 1, or type `R` `1`, or Scan. double-click the picture for full screen (lowest latency, 5-8 ms line-to-screen on an M1 Pro per their docs). Cmd+R records. CLI: `/Applications/fpvDROID.app/Contents/MacOS/fpvdroid --channel R1 --fullscreen`. log: `~/Library/Application Support/fpvDROID/fpvdroid.log`.

## 5. kepyur in chrome (zero install fallback)

close the other apps. Chrome or Edge (not Safari/Firefox, no webusb) -> https://gilankpam.github.io/kepyur/ -> **Connect** -> pick the "802.11ac NIC" 2357:0115 -> Scan or pick R1. keys: C channels, S stats, F full screen. 20 MS/s default, 40 optional in settings. open it once at home and it works offline after.

## tuning + gain

- R1 = 5658 MHz. snowcatcher `record`/live tune the chip ~6 MHz below the vtx (5650 centre for R1, vtx sits at +8 MHz) so the chip's dc filter doesnt eat the video. the apps do this themselves
- scan if R1 shows nothing, the vtx may have moved (`vtx/` scripts are off limits for this, just scan)
- gain: snowcatcher default **30 dB** fixed (range ~0-47, IGI 0x50-dB/0.95). drone 1-3 m away at 25 mW is a strong signal: if the picture is torn / blotchy while the meter says strong, go down (20, then 10). across the house, 30-40. fpvDROID/kepyur have the same in Settings
- ntsc, 4:3. fpvDROID's View tab, snowcatcher picks ntsc/pal itself

## if its wrong

- **usb 2 only** (check_dongle still says 480 Mb/s with an app running, or the app says USB 2 / B&W): usb 2 = 5 MS/s max = soft b&w at best. unplug 10 s, replug straight into the *other* usb-c port, swap the usb-c->a adapter (must be usb 3), drop any extension/hub. kepyur issue #20 (T4U v3 on a mac, `LIBUSB_ERROR_IO`) was probably cable/hub
- **"adapter in use" / not found**: another app or a kepyur tab has it. close all, replug, start one
- **no picture, nothing on scan**: drone vtx actually on? (usb power is enough, ch was 98% busy on the wifi survey). antennas on both ends. 1+ m apart. scan (S) / auto (A). then grab raw iq (below) and look at it with `rx/fmvideo.py --offset auto`
- **picture but dropouts / torn lines**: lower gain if close, 20 MS/s instead of 40 (fpvDROID/kepyur settings), other port, nothing else heavy on usb. `fpv-snowcatcher engine-test R1 --seconds 20` says how many banks were lost
- **app logs**: snowcatcher `~/Library/Application Support/FPV_Snowcatcher/fpv-snowcatcher.log` (app bundle) or next to the binary (CLI)

## android (phone in the goggles)

for `goggles/phone_fpv_goggle.scad`.
1. phone: android 10+, 64-bit, usb-c, ideally usb 3 (colour needs usb 3 end to end; usb 2 phones get b&w)
2. get `fpvdroid.apk` onto the phone: usb file transfer / google drive / or `adb install rx/vendor/releases_fpvdroid_v1.3.1/fpvdroid.apk` (needs `brew install android-platform-tools` + usb debugging). sha256 above
3. open it in Files -> allow "install unknown apps" for Files when asked -> Install
4. dongle via a **usb 3 OTG adapter** (usb-c male -> usb-a female), no hub. allow when android asks if fpvDROID may use the device
5. Channel tab -> R1 (or Scan). tap the small picture for full screen
6. **Goggles mode** (View tab): picture twice side by side. sliders for size, eye spacing, h/v offset to line up with the lenses
7. if it says usb 2: other OTG adapter. "usb link keeps freezing" = some phones do that, try another phone. Signal -> Developer options -> USB check
(kepyur's apk is a fine alternative: `gh release download v0.2.0 -R gilankpam/kepyur -p 'kepyur-v0.2.0-android.apk'`, sha256 06a1dc9b...d966 per github. not downloaded)

## raw iq -> our own decoder

snowcatcher's CLI dumps raw iq (40 MS/s, path A, cs16 = int16 I,Q, 12-bit << 4, + a .json with sample_rate / centre_hz). **~160 MB per second**, keep it short:
```sh
mkdir -p rx/captures
cd rx/vendor/fpv-snowcatcher
target/release/fpv-snowcatcher record 5658 ../../captures/r1 --seconds 1            # chip at 5650, vtx +8 MHz
target/release/fpv-snowcatcher record 5658 ../../captures/r1 --seconds 1 --gain-db 20
cd ../../..
python3 rx/fmvideo.py decode rx/captures/r1.cs16 --freq 5658 --frames 3    # -> rx/frame_000.png ...
python3 rx/fmvideo.py decode rx/captures/r1.cs16 --offset auto             # if unsure where the carrier is
python3 rx/fmvideo.py decode rx/captures/r1.cs16 --freq 5658 --flip        # if it locks but looks inverted / no lock
```
`record` bails if the dongle is on usb 2: start `live` once (it switches to usb 3), quit, then record. `--path-b` also writes the 2nd antenna. `rx/captures/` and `*.cs16` are gitignored.

decode prints adc rms (% of full scale, aim ~10-50), sync tip / blanking frequencies (synthetic: -4.8 / -2.3 MHz), h-sync count + timing jitter, v-syncs and field parity.

waybeam-sdr's `wsdr_probe stream --out` does the same dump but needs `mipsel-linux-gnu` binutils to assemble its on-chip programs, which homebrew doesnt have, so not built. snowcatcher ships its streamer prebuilt, so its `record` is the iq tool.

## rx/fmvideo.py

plain numpy: mix -> 10 MHz channel lp (/2 to 20 MS/s at 40) -> `angle(x[n] conj x[n-1])` -> 4.2 MHz video lp + 3.58 MHz notch -> sync threshold midway tip/blank (2 passes) -> h-sync (3.5-7 us pulses, sub-sample edges) / equalizing / broad (>15 us) -> v-sync = run of >=3 broad pulses, field parity from where it falls in the line -> per-line sync-tip/back-porch clamp (median over 7 lines) -> 640x240 fields -> 640x480 interlaced frame. polarity auto. grayscale only.

`python3 rx/fmvideo.py test` (synthetic 3-frame NTSC: 8 gray bars, ramp, checkerboard, disc, burst, proper eq/broad pulses; FM at 63 kHz/IRE, sync -4.8 MHz, starts mid-frame), 12/27:

| case | h-sync | regular | jitter | v-sync | frame corr | per-line corr | mean abs err |
|---|---|---|---|---|---|---|---|
| A 20 MS/s cf32, carrier +1.06 MHz decoded as +1.00, 15 dB snr | 1335 | 99.6% | 18.2 ns | 5 | **0.9947** | 0.9977 | 4.4/255 |
| B 40 MS/s, cs16 file + json, +8 MHz, `--freq 5658` path, 15 dB | 1335 | 99.6% | 12.9 ns | 5 | **0.9958** | 0.9987 | 3.3/255 |
| C 20 MS/s, +1 MHz, 9 dB (near FM threshold) | 1331 | 99.3% | 29.3 ns | 5 | **0.9889** | 0.9918 | 8.0/255 |

all PASS. source vs decoded: `rx/test_source.png`, `rx/test_decoded.png` (case A). pure noise -> "no h-sync found", exit 1. ~2.5 s per 0.1 s of 40 MS/s iq, so offline only.

caveats until real rf goes through it: assumes linear FM, no pre-emphasis (a real vtx may use some -> edges a bit off), fixed line numbering from the v-sync (a camera with odd timing may shift rows), and progressive (non-interlaced) cameras get line-doubled fields.

## what the stress test says (12/27, `python3 rx/stress.py`, table in `rx/STRESS.md`)
synthetic signal shaped like a real `record` capture (40 MS/s, +8 MHz, cs16), all 52 cases pass. what matters for the real thing:
- picture holds down to ~4 dB snr over the 40 MHz band (~7 dB in channel), corr 0.978. at 2 dB its gone (57% of h-syncs regular, no v-sync)
- lost usb banks are the weak spot. `record` just leaves them out of the file, so the line timing tears: 0.5% lost = fine (0.996), 2% = 0.946, 5% = 0.775, 10% = no frame. same 2% w/ zero stand-ins = 0.995. so if the .json says `dropped` more than ~1% of `banks`, re-record (other port, no hub, or 20 MS/s) before blaming the decoder. fmvideo now prints the recorder's dropped/skipped/mended counts
- adc level barely matters from +3 to -30 dBFS (fm is constant envelope). fmvideo warns if >1% of samples clip or the level is under -40 dBFS
- vtx off by up to 3 MHz from what we tell it, 2 MHz/s thermal drift, deviation x0.5-x1.6, pre-emphasis, iq imbalance, a flipped spectrum (w/ --offset auto): all still ~0.996
- a dc spur at the chip centre used to kill it (it sits 8 MHz below R1, inside our channel). fixed: dc block before mixing when the offset is > 2.5 MHz
- wifi on ch132 (same freq as R1) at the vtx's level drops it to ~0.92 and costs v-syncs. if the picture tears in bursts, check for a ch132 ap nearby
- path B (`record --path-b` -> NAME-b.cs16) now finds NAME.json
- speed: ~0.03x real time, 88 ms of signal in ~2.7 s. fine for checking captures, not for live (thats what snowcatcher / fpvDROID are for)

## first bring-up on real hardware (12/28)
dongle arrived, plugged into the mac (usb-c -> usb-a usb 3 adapter, no hub). drone on battery (no usb to the FC, so no msp).
- `check_dongle.sh`: cold-plugs at usb 2 (expected). after any streaming command it renegotiates to **USB 3 SuperSpeed 5 Gb/s, GOOD TO GO**. (fixed a `print`->`printf` so the script also runs under bash, not just zsh)
- firmware: RTL8822B cut 3 (UMC) 2T2R, downloads + boots in ~1.6 s. one harmless `LCK timed out: LO not locked` warning during cal, IQK still completes
- `record 5658 --discard --seconds 8`: **39063 banks, 320M samples, 8.000 s in 8.025 s wall, 0 dropped / 0 skipped / 0 stray / 0 mended**. the stress test's worry (lost usb banks) is a non-issue on this machine's usb 3 path
- `live R1 --fullscreen --seconds 8`: wgpu/Metal renderer, window opens, **0 banks lost, DSP load 48%**, chip thermal 28 °C. real-time with headroom
- logging gotcha: the app only mirrors logs to the terminal when stderr is a tty. piping/redirecting hides them, and macOS `script` block-buffers a long run. to watch a long run, don't; to capture a short one, run it under `script -q FILE ...` and read FILE after it exits
- **signal:** with the drone mid-reboot ("telemetry lost", being replugged) the scan saw nothing above ~1.5 dB over floor on any channel, and a capture at 5658 had only a weak ~6 dB hump sitting at the chip centre, not the +8 MHz a healthy 5658 carrier should show. i.e. the rx chain is proven end to end; getting a picture is now purely about the drone transmitting a clean R1 carrier
- to view the camera: `fpv-snowcatcher live R1` (window, press F for full screen), or open `dist/FPV_Snowcatcher.app`. it auto-locks when the carrier is present
