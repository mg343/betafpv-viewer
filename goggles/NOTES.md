# goggles

printed box goggle for watching the fpvDROID goggles-mode feed on an android phone. universal phone cradle (3 sliding jaws, thumbscrew lock, fits any phone in range) + a hood w/ two 34 mm cardboard lenses. one file: `phone_fpv_goggle.scad`, everything is parametric.

where its at (12/27): renders clean (openscad 2026.12.27 snapshot, manifold backend, 0 warnings). interference checks pass at every preset and at both ends of the travel. **nothing printed yet.**

![assembled](img/assembly_iso.png)

## parts

| part (`part=`) | file | print | what |
|---|---|---|---|
| `cradle` | `stl/cradle_<preset>.stl` | 1 | 204x111x3 base plate + fixed bottom datum wall w/ lip. 3 slots, scale ticks on the underside, 4 holes for the hood |
| `jaw` | `stl/jaw_<preset>.stl` | 1 | top jaw, 130 long, w/ lip. clamps the phone down onto the datum wall. button relief in the middle |
| `endjaw_r` + `endjaw_l` | `stl/endjaw_{r,l}_<preset>.stl` | 1 each | end jaws, no lip. notch + bridge for the usb-c plug. mirror images of each other |
| `hood` | `stl/hood.stl` | 1 | box from faceplate to cradle. lens seats, septum, nose cutout, strap ears, cable exits both ends, 4 bolt bosses w/ captive nuts |
| `lensring` | `stl/lensring.stl` | 2 | press-fit lens retainer |

- preset only changes **thickness** (wall / lip heights) on the cradle + jaws. width + length are set by sliding, so a `standard` cradle works on any phone 9-10 mm thick in range
- hood is the same for every preset (depth is set by `hood_t`, see optics)
- preview parts: `all` (whole thing), `cradle_set` (cradle + jaws + ghost phone). `chk_*` = interference tests, see below

## frame / layout
- phone sits **landscape**: long edge = X, across both eyes. lens axes at x = +-31.5, y = 0
- end jaws move **symmetrically** about x=0, so the screen centre always lands between the lenses (the draft had an L datum, which drifts the centre up to 8.5 mm off for long phones)
- short axis: fixed bottom datum + top jaw. datum is at y = -37.5, so a `standard` phone is centred on the lens axis. others come out off-centre vertically: compact -1.5, ultra +2.5, min -6.5, max +5.5 mm. fix it w/ fpvDROID's vertical offset slider

## presets + clamp range
pocket = phone + 2*fit_margin (0.5/side)

| preset | phone w x h x t (mm, w/ case) | pocket PW x PH | tick |
|---|---|---|---|
| compact | 71 x 146 x 9 | 72 x 147 | C |
| standard | 74 x 152 x 10 | 75 x 153 | S |
| large | 76 x 160 x 11 | 77 x 161 | L |
| ultra | 79 x 164 x 12 | 80 x 165 | U |
| custom | `custom_w/h/t` | | |

- clamp range: pocket width 62-86, length 138-172, thickness up to 16
- to drop a phone in, the top jaw has to back off by pocket + 3 mm (lip) <= 86, so **widest phone+case ~82 mm**
- thinner than the preset? stick 1-2 mm EVA foam on the plate under the phone (also fixes focus, see below)

## optics (numbers + sources)
- lens: **34 mm dia, f = 45 mm biconvex** (= google cardboard v2 replacement lenses). google's viewer spec says 34 mm PMMA, 80 deg FOV, 15 mm eyebox, 18 mm eye relief, virtual image at -667 mm: https://support.google.com/cardboard/manufacturers/answer/6323398 . f = 45 mm from https://en.wikipedia.org/wiki/Google_Cardboard . 34 mm / 45 mm lens sets are sold as cardboard lenses, e.g. https://www.shopapexel.com/products/apexel-lens-set-pop-tech-optical-glass-lens-bi-convex-34mm-diameter-45mm-focal-length-lenses-for-google-cardboard-vr
- the old cardboard v1 used 25 mm lenses. secondsight found 25 mm "doesnt quite cover the whole phone", 35-37 works: https://github.com/gwadej/secondsight-hardware . so 34 mm it is
- lens -> screen distance: virtual image at 667 mm w/ f=45 -> 1/D = 1/45 + 1/667 -> **D = 42.2 mm**. google's sample viewer profile lists 39.3 mm screen-to-lens, 63.9 mm inter-lens: https://support.google.com/cardboard/manufacturers/answer/6324808 . using **screen_dist = 42**
- D has to stay **below f (45)** or you cant focus. hood depth Hd = 58.5 is built for a 12 mm phone (`hood_t`), so D = 54 - phone_t:

| phone t | 9 | 10 | 11 | 12 | 16 |
|---|---|---|---|---|---|
| D (mm) | 45 | 44 | 43 | 42 | 38 |
| virtual image | inf | ~2 m | ~0.9 m | 0.63 m | 0.24 m |

  thinner than 9 mm -> D > f -> blurry. put foam under the phone. to push D out (far-sighted / blurry), add M3 washers between the hood rim and the plate on all 4 bolts (+1 mm each)
- IPD: adult mean ~63 mm, most people 50-75 (Dodgson 2004, https://typeset.io/pdf/variation-and-extrema-of-human-interpupillary-distance-4e58a40j0y.pdf). lenses fixed at **63**
- **no adjustable IPD.** the image is flat (same picture both eyes), and fpvDROID has sliders for size, eye spacing and h/v offset to line the pictures up w/ the lenses (https://github.com/Auburn/fpvDROID). 34 mm lens vs 15 mm eyebox = a few mm of slop. set fpvDROID eye spacing so the two image centres are 63 mm apart on the screen. if the IPD is way off, change `ipd` and reprint the hood

## other designs looked at
- secondsight (github, parametric openscad VR visor): 40 mm elastic strap, open-cell foam / cut-up mousepad on the face side, lens 25-37 mm. took: 40 mm strap, mousepad/neoprene foam
- TTVR modular headset (printables 74348): detachable phone cradle. took: cradle is its own part, bolted on (couldnt open the page, 403. only seen in search results)
- cardboard: the septum between the eyes
- face shape: went w/ a flat faceplate + thick foam instead of a face-curve or face-scan contour. prints flat, any face, no supports

## bom
| qty | part | notes |
|---|---|---|
| 7 | M3x12 thumbscrew (knurled head, DIN 464 style) | 3 jaws + 4 hood. any M3x12 + printed knob works |
| 7 | M3 hex nut, DIN 934 (5.5 AF, 2.4 thick) | captive, slide in from the side |
| 7+ | M3 washer, DIN 9021 large (9 mm OD) | the jaw slots are 6 mm wide, a normal 7 mm washer barely spans them. extras = focus shims |
| 2 | biconvex lens 34 mm / f45 | cardboard v2 lenses, PMMA or glass. **measure edge thickness**, set `lens_edge` (default 3) |
| 1 | head strap, 40 mm elastic w/ buckle | slots are 42 x 4. fpv goggle strap fits |
| ~0.5 m | face foam, 10-15 mm thick, ~20 mm wide | VR face cushion, EVA, neoprene or mousepad strips, glued/velcro on the faceplate rim |
| opt | 1-2 mm EVA sheet | under thin phones (focus + rattle) |
| 1 | short / right-angle usb-c OTG cable | for the rx dongle. exits through the end-wall notches |

## print settings
- PETG for cradle + jaws (a phone running the screen + a dongle in a closed box gets warm, PLA creeps ~55 C). PLA fine for hood + lensrings
- 0.2 mm layers, 0.4 nozzle
- cradle: 3 walls, 25% gyroid. flat, ticks/text side down. the 3 mm datum lip overhangs, no support (underside may sag a bit, theres 0.6 mm clearance to the phone)
- jaws: 4 walls, 40% infill. STLs are already flipped: top face (lip / bridge) on the bed, tab up. no supports. nut slot is a 6 mm bridge
- hood: 3 walls, 15% infill, **face down** as exported. walls flare outward <= 34 deg, nose cut is 45 deg, nut slots are 6 mm bridges, cable exits have 45 deg pointed tops -> no supports
- lensring: flat, 100% infill
- bed: plate + hood are **204 x 111**. fits 220+ beds (ender 3, mk4, bambu x1/p1/a1). does NOT fit an a1 mini (180)

## assembly
1. push M3 nuts into the side slots of the 3 jaws and the 4 hood bosses (a screw from the other side pulls them into the hex)
2. lenses into the hood seats from the inside, flat-ish side toward the face if theyre not symmetric. press a lensring on each (or 3 dots of hot glue if the ring is loose)
3. foam on the face side of the faceplate, all around the rim, leaving the nose cut clear. strap through the two ear slots
4. jaws onto the cradle: tab into the slot, thumbscrew + 9 mm washer from the underside into the nut, finger tight

## set a phone size + lock it
1. measure the phone **with its case** (w = short edge, h = long edge)
2. underside of the cradle: each slot has ticks. tall tick + letter = preset (C S L U), short ticks: top slot every 2 mm of width, end slots every 4 mm of length (each end jaw moves 2 mm)
3. loosen, set **both end jaws to the same tick** (keeps it centred), tighten
4. back the top jaw all the way up, tuck the phone's bottom edge under the datum lip, lay it down between the end jaws, usb port toward one of the end-jaw notches
5. slide the top jaw down until it touches, tighten. done, phone stays clamped in the cradle
6. cradle onto the hood rim (screen toward lenses), 4 thumbscrews from the back
7. fpvDROID goggles mode: eye spacing -> image centres 63 mm apart, size -> picture fits inside the lens view, vertical offset if the phone isnt `standard` width

phone out = 4 hood thumbscrews, then the top jaw. annoying but works. quick-release is a todo

## checks (`chk_*` parts)
render w/ `-D part="chk_x"`, at each preset and at min (custom 61x137x9) / max (85x171x16). result:
- `chk_plate` jaws vs plate: 0 volume (only face contact, tabs fit their slots at both ends of travel)
- `chk_walls`, `chk_jaws`, `chk_window`: empty (jaws dont hit the datum wall, each other, or sit over the lightening window anywhere)
- `chk_phone` pocket vs everything: 0 volume -> nothing intrudes into the PW x PH x PT pocket
- `chk_contact` pocket grown 0.05 mm vs jaws: non-empty, volume = 0.05 x pad area exactly -> jaw faces land exactly on PW / PH, only at the pads (button relief works)
- `chk_hood` hood vs assembled cradle + jaws: 0 volume (rim sits on the plate, everything inside clears)

## what changed vs the first draft (bugs found)
- hood was rotated 90 deg vs the phone: face/lenses across the short edge
- hood depth was eye_relief + f = 59 mm lens->screen -> past f, cant focus. now 42
- jaw lip was inside the jaw wall (didnt reach over the phone); lip underside sat 1.2 mm **below** the phone top
- jaw foot stuck 4 mm into the phone pocket, so the real clamp face was 4 mm short of PW/PH
- anti-rotation tab was centred on the screw (blocked it), 2.9 wide around a 3.4 hole, and stuck 0.1 below the plate so the screw would clamp the tab, not the plate
- lightening window ran under both jaw feet at min travel; height jaw foot hung off the plate at max
- jaws needed supports (3 mm lip overhang upside, foot overhang the other way) -> now separate parts, printed flipped
- usb-c port (where the rx dongle plugs in) was covered by an end jaw. side buttons would get pressed by a full-length clamp face
- phone centre drifted vs the lenses (L datum)

## untested / check on the first print
- slot 6.0 vs tab 5.6: should slide w/o slop. sand or tweak `tab_w`
- nut pockets (5.8 AF / 2.9 deep): nut should push in snug. tweak `nut_af`
- jaw clamp: is one M3 + friction enough, or does the jaw creep when the phone gets bumped
- datum lip sag, lip 3 mm over the screen edge: does it hide any picture (fpvDROID letterboxes 4:3 so prob not)
- lens seat 34.4 / lensring 34.3 press fit; `lens_edge` vs the real lens
- focus: D=42-45 w/ your phone. washers to go longer, foam under the phone to go shorter
- does the nose cut (42 wide, 30 tall) fit, is 10-15 mm foam enough eye relief (google says 18)
- strap ears (4.5 thick PLA bar) under strap tension
- heat + fogging: closed box, no vents yet
- usb plug: the notch fits up to ~15 x 9 mm overmolds, bridge sits 0.6 above the phone top. fat plugs on thin phones may not fit -> right-angle cable

## previews
- [assembly iso](img/assembly_iso.png), [assembly side (cable exit)](img/assembly_side.png)
- [cradle + jaws, standard](img/cradle_set_standard.png), [underside w/ ticks + thumbscrew tabs](img/cradle_set_underside.png), [underside flat](img/cradle_underside_flat.png)
- [min size 62x138](img/cradle_min.png), [max size 86x172](img/cradle_max.png)
- [top jaw as printed](img/jaw_print.png), [end jaw as printed](img/endjaw_r_print.png), [end jaw underside](img/endjaw_r_underside.png)
- [hood as printed (face down)](img/hood_print_face_down.png), [hood face side](img/hood_face_side.png), [hood end / cable exit](img/hood_end_cable.png)

## regenerate
```
brew install --cask openscad@snapshot   # plain `openscad` cask is disabled (gatekeeper)
OS=/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD
$OS --backend=manifold -o stl/hood.stl -D 'part="hood"' phone_fpv_goggle.scad
$OS --backend=manifold -o stl/cradle_standard.stl -D 'part="cradle"' -D 'preset="standard"' phone_fpv_goggle.scad
$OS --render --backend=manifold --imgsize=1200,900 --viewall --autocenter --camera=0,0,0,60,0,30,500 -o img/assembly_iso.png phone_fpv_goggle.scad
```
