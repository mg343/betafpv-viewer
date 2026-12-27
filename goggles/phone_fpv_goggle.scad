// phone_fpv_goggle.scad
// Parametric UNIVERSAL phone cradle + box-goggle hood for watching analog FPV
// video on an Android phone running fpvDROID "Goggles Mode" (two side-by-side
// copies of the flat image). Units = mm. OpenSCAD 2021+ (tested 2026.12 snapshot,
// manifold backend). See NOTES.md for BOM / print settings / assembly.
//
// FRAME (cradle and hood share X/Y):
//   X = phone LONG edge (landscape, across both eyes). Lens axes at x = +-ipd/2.
//   Y = phone SHORT edge, +Y = up when worn. Lens axes at y = 0.
//   Cradle Z: base plate z in [0, base_th], phone lies screen-up on the plate.
//   Hood Z: z = 0 is the face side of the faceplate, +Z goes toward the phone.
//
// CLAMP: three sliding jaws, each in a through-slot, each locked by an M3
// thumbscrew from the plate underside into a side-loaded captive nut.
//   - 2x end jaws (no lip) slide in X, set SYMMETRIC about x=0 so the screen
//     centre always sits on the lens centre-line (matters for the two images).
//   - 1x top jaw (with lip) slides in Y and clamps the phone down onto the fixed
//     bottom datum wall (also with lip). Back it off to drop the phone in/out.
//   Preset ticks (C/S/L/U) + minor ticks (top slot: every 2 mm of width; end
//   slots: every 4 mm of length) are engraved on the underside next to every
//   slot: put the screw centre on the tick for your phone size.
//   End jaws are notched (with a bridge above the phone top) for the USB-C
//   plug of the receiver; long-edge clamp faces are relieved where the side
//   buttons are, so only the pads near the ends touch the phone.
//
// NOT test-printed yet. First-print tuning: fit_margin, slot_w vs tab, nut
// pockets, lens counterbore / lensring press fit, screen_dist (focus).

/* [What to render / print] */
part = "all";   // [all, cradle_set, cradle, jaw, endjaw_r, endjaw_l, hood, lensring, chk_plate, chk_walls, chk_jaws, chk_window, chk_phone, chk_contact, chk_hood]

/* [Phone size] */
preset = "standard";     // [compact, standard, large, ultra, custom]
custom_w = 74;           // phone width  (short edge), mm   (preset=custom)
custom_h = 155;          // phone height (long edge),  mm   (preset=custom)
custom_t = 9;            // phone thickness incl. case, mm  (preset=custom)
fit_margin = 0.5;        // clearance per side; PW = w + 2*fit_margin

/* [Universal clamp range] (PW / PH incl. fit margin) */
min_w = 62;  max_w = 86;   // top-jaw travel   (pocket width PW)
min_h = 138; max_h = 172;  // end-jaw travel   (pocket length PH)
max_t = 16;                // thickest phone+case allowed

/* [Optics / hood] */
lens_dia   = 34;         // biconvex lens diameter (Cardboard v2 = 34)
lens_edge  = 3.0;        // lens edge thickness (measure yours!)
focal_len  = 45;         // lens focal length, info only
screen_dist= 42;         // lens -> screen distance (just under f, see NOTES)
hood_t     = 12;         // phone thickness the hood depth is designed for
ipd        = 63;         // lens centre spacing (adult mean ~63)
face_w     = 150;        // hood face end, width
face_h     = 80;         // hood face end, height
strap_w    = 40;         // head strap width (slot = strap_w + 2)

/* [Thicknesses / hardware] */
wall       = 2.6;        // hood wall
base_th    = 3.0;        // cradle base plate
jaw_d      = 12;         // jaw block depth in clamp direction
btn_relief = 1.5;        // clamp-face recess in the side-button zone (|x| < btn_zone)
btn_zone   = 50;         // half-length of the button relief along the long edges
usb_notch  = [-14.5, 13.5]; // end-jaw notch (y) for a USB-C plug, covers port y over the whole width range
lip_overlap= 3.0;        // lip reach over the phone edge
lip_th     = 2.4;        // lip thickness
t_clear    = 0.6;        // phone top -> lip underside clearance
screw_d    = 3.4;        // M3 clearance
nut_af     = 5.5;        // M3 nut across flats (pocket adds 0.3)
nut_th     = 2.4;        // M3 nut thickness  (pocket adds 0.5)
slot_w     = 6.0;        // jaw slot width
tab_w      = 5.6;        // anti-rotation tab width (rides in slot)
tab_len    = 10;         // anti-rotation tab length along the slot (stays under the jaw block)
fp_th      = 3.0;        // hood faceplate thickness

/* [hidden] */
$fn = 64;
eps = 0.02;

// ---------- resolve preset -> phone dims ----------
P_names = ["compact", "standard", "large", "ultra"];
P_w = [71, 74, 76, 79];
P_h = [146, 152, 160, 164];
P_t = [9, 10, 11, 12];
pi_ = search([preset], P_names)[0];
pw = pi_ == [] ? custom_w : P_w[pi_];
ph = pi_ == [] ? custom_h : P_h[pi_];
pt = pi_ == [] ? custom_t : P_t[pi_];

PW = pw + 2*fit_margin;      // pocket width  (datum wall -> top jaw face)
PH = ph + 2*fit_margin;      // pocket length (end jaw face -> end jaw face)
PT = pt;
jh = PT + t_clear + lip_th;  // jaw / datum wall height above plate top
jh_e = PT + t_clear + 4;     // end jaw height: 4 mm bridge over the USB notch

// ---------- layout ----------
so      = jaw_d/2 + 0.5;                 // screw offset from jaw inner face
Y0      = -(P_w[1] + 2*fit_margin)/2;    // datum face: centres a "standard" phone on y=0
dat_w   = 5;                             // datum wall thickness
dat_len = 2*84;                          // datum wall length (clear of hood bosses)
top_len = 130;                           // top jaw length (X); clamps only at its ends
end_y   = [Y0 + 4, Y0 + min_w - 1];      // end jaw span in y (stays below the top-jaw zone)
yc_e    = (end_y[0] + usb_notch[0])/2;   // end screw / slot line = middle of the lower prong
tab_off = (tab_len - tab_w)/2;           // tab capsule half-spacing
Xp      = max_h/2 + jaw_d + 4;           // plate half length
Yb      = Y0 - dat_w - 4;                // plate bottom edge
Yt      = Y0 + max_w + jaw_d + 4;        // plate top edge
plate_r = 4;
win     = [ -(min_h/2 - 6), (min_h/2 - 6), Y0 + 6, Y0 + min_w - 6 ];  // x0 x1 y0 y1
boss_in = 7;                             // hood bolt inset from plate edges
bolts   = [ for (sx=[-1,1], yy=[Yb+boss_in, Yt-boss_in]) [sx*(Xp-boss_in), yy] ];

// screw travel (centre of screw)
end_s0 = min_h/2 + so;  end_s1 = max_h/2 + so;     // |x|
top_s0 = Y0 + min_w + so; top_s1 = Y0 + max_w + so; // y

// hood depth: faceplate -> rim (rim sits on the plate top)
lens_z = fp_th + lens_edge/2;            // approx. lens principal plane
Hd     = lens_z + screen_dist + hood_t;  // screen of a hood_t phone lands at screen_dist
jh_max = max_t + t_clear + max(lip_th, 4);        // tallest jaw at max_t (end jaw)
skirt_h= jh_max + 3;                             // vertical skirt clears any jaw at any size

// ---------- sanity checks ----------
assert(PW >= min_w && PW <= max_w, str("PW ", PW, " outside clamp range"));
assert(PH >= min_h && PH <= max_h, str("PH ", PH, " outside clamp range"));
assert(PT <= max_t, "phone too thick");
assert(jh_e + 2 <= skirt_h, "end jaw taller than hood skirt");
assert(top_s1 + tab_off + slot_w/2 < Yt - 2, "top slot runs off plate");
assert(end_s1 + tab_off + slot_w/2 < Xp - 2, "end slot runs off plate");
assert(end_y[1] < Y0 + min_w, "end jaw would hit top jaw zone");
assert(top_len/2 - btn_zone >= 8, "top jaw pads too short");
assert(usb_notch[0] - end_y[0] >= tab_len + 4 && end_y[1] - usb_notch[1] >= 6, "end jaw prongs too short");
assert(Y0 + min_w/2 - 7.5 >= usb_notch[0] && Y0 + max_w/2 + 7.5 <= usb_notch[1], "USB notch misses the port");
assert(win[1] < min_h/2 && win[3] < Y0 + min_w && win[3] < top_s0 - tab_off - slot_w/2,
       "window under a jaw");
echo(str("PW=",PW," PH=",PH," PT=",PT," jh=",jh," plate=",2*Xp,"x",Yt-Yb,
         " Hd=",Hd," D(hood_t)=",screen_dist," D(PT)=",Hd-lens_z-PT,
         " insert ok=", PW + lip_overlap <= max_w));

// =====================================================================
module rrect(w, h, r){ offset(r) offset(-r) square([w,h], center=true); }
module rrect_xy(x0,x1,y0,y1,r){ translate([(x0+x1)/2,(y0+y1)/2]) rrect(x1-x0, y1-y0, r); }
module capsule(a, b, d){ hull(){ translate(a) circle(d=d); translate(b) circle(d=d); } }
module plate2d(){ rrect_xy(-Xp, Xp, Yb, Yt, plate_r); }

// ---------- jaw ----------
// local frame: u (=x) is the clamp axis pointing AWAY from the phone, inner
// face at u=0; v (=y) along the jaw; z=0 is the plate top.
// v0..v1 = jaw span, sv = screw position along v, relief = button-relief
// half-length (face recessed by btn_relief for |v| < relief), notch = [n0,n1]
// cut up to the phone top (USB plug passes under a bridge), h = block height.
module jaw(v0, v1, sv=0, lip=true, relief=0, notch=[], h=jh){
  len = v1 - v0;
  difference(){
    union(){
      translate([0, v0, 0]) cube([jaw_d, len, h]);
      if (lip) hull(){                                   // lip + small 45deg fillet
        translate([-lip_overlap, v0, jh-lip_th]) cube([lip_overlap+eps, len, lip_th]);
        translate([0, v0, jh-lip_th-t_clear]) cube([eps, len, t_clear]);
      }
      // anti-rotation tab inside the slot (shorter than base_th so the screw
      // clamps plate, not tab)
      translate([0,sv,-(base_th-0.6)]) linear_extrude(base_th-0.6+eps)
        capsule([so-tab_off,0], [so+tab_off,0], tab_w);
    }
    translate([so,sv,-base_th]) cylinder(d=screw_d, h=h+base_th+1);
    // side-loaded captive nut, entry from the outer face
    translate([0,sv,2]) linear_extrude(nut_th+0.5) {
      translate([so,0]) rotate(30) circle(d=(nut_af+0.3)/cos(30), $fn=6);
      translate([so, -(nut_af+0.3)/2]) square([jaw_d, nut_af+0.3]);
    }
    if (relief > 0)    // keep clear of power / volume buttons
      translate([-eps, -relief, -1]) cube([btn_relief+eps, 2*relief, jh-lip_th-t_clear+1]);
    if (len(notch)==2)
      translate([-1, notch[0], -base_th]) cube([jaw_d+2, notch[1]-notch[0], base_th + PT + t_clear]);
  }
}
module top_jaw(){ jaw(-top_len/2, top_len/2, 0, true, btn_zone); }
module end_jaw(){ jaw(end_y[0], end_y[1], yc_e, false, 0, usb_notch, jh_e); }   // right-hand (+x) one

// jaw placements (cradle frame, z=0 at plate bottom)
module place_top(pw_)  { translate([0, Y0+pw_, base_th]) rotate(90) children(); }
module place_end(ph_,s){ translate([s*ph_/2, 0, base_th]) mirror([s>0?0:1,0,0]) children(); }
module jaws_at(pw_, ph_){
  place_top(pw_) top_jaw();
  for (s=[-1,1]) place_end(ph_, s) end_jaw();
}

// ---------- underside scale ticks ----------
module tick_marks(){
  d = 0.6; lw = 0.8;
  // end slots: screw x = PH/2 + so
  for (s=[-1,1]) {
    for (H=[min_h:4:max_h]) translate([s*(H/2+so) - lw/2, yc_e + slot_w/2 + 5, -eps]) cube([lw, 2, d]);
    for (i=[0:3]) let(H=P_h[i]+2*fit_margin) {
      translate([s*(H/2+so) - lw/2, yc_e + slot_w/2 + 5, -eps]) cube([lw, 4.5, d]);
      translate([s*(H/2+so), yc_e + slot_w/2 + 11.5, -eps]) linear_extrude(d)
        mirror([1,0]) text(chr(ord(P_names[i])-32), size=3.5, halign="center", valign="center",
                           font="Liberation Sans:style=Bold");
    }
  }
  // top slot: screw y = Y0 + PW + so
  for (W=[min_w:2:max_w]) translate([slot_w/2 + 5, Y0+W+so - lw/2, -eps]) cube([2, lw, d]);
  for (i=[0:3]) let(W=P_w[i]+2*fit_margin) {
    translate([slot_w/2 + 5, Y0+W+so - lw/2, -eps]) cube([4.5, lw, d]);
    translate([slot_w/2 + 12, Y0+W+so, -eps]) linear_extrude(d)
      mirror([1,0]) text(chr(ord(P_names[i])-32), size=3.5, halign="center", valign="center",
                         font="Liberation Sans:style=Bold");
  }
}

// ---------- cradle (plate + fixed datum wall), jaws are separate parts ----------
module plate_solid(){
  difference(){
    linear_extrude(base_th) plate2d();
    translate([0,0,-1]) linear_extrude(base_th+2) {
      capsule([0, top_s0-tab_off], [0, top_s1+tab_off], slot_w);
      for (s=[-1,1]) capsule([s*(end_s0-tab_off), yc_e], [s*(end_s1+tab_off), yc_e], slot_w);
      rrect_xy(win[0], win[1], win[2], win[3], 8);
      for (b=bolts) translate(b) circle(d=screw_d);
    }
    tick_marks();
  }
}
module datum(){
  difference(){
    translate([-dat_len/2, Y0-dat_w, base_th-eps]) cube([dat_len, dat_w, jh+eps]);
    translate([-btn_zone, Y0-btn_relief, base_th-1]) cube([2*btn_zone, btn_relief+eps, jh-lip_th-t_clear+1]);
  }
  hull(){
    translate([-dat_len/2, Y0-eps, base_th+jh-lip_th]) cube([dat_len, lip_overlap+eps, lip_th]);
    translate([-dat_len/2, Y0-eps, base_th+jh-lip_th-t_clear]) cube([dat_len, eps, t_clear]);
  }
}
module cradle(){ plate_solid(); datum(); }

// ---------- hood ----------
module face2d(){ rrect(face_w, face_h, 12); }
module flange2d(){                         // faceplate + strap ears
  hull(){ face2d(); rrect(face_w + 2*16, strap_w + 14, 6); }
}
module strap_slots2d(){
  for (s=[-1,1]) translate([s*(face_w/2 + 7), 0]) rrect(4, strap_w + 2, 1.9);
}
module nose_cut(){
  // trapezoid at the face, shrinking at 45deg as it goes into the hood
  hull(){
    translate([0,0,-1]) linear_extrude(eps) polygon([[-21,-face_h/2-1],[21,-face_h/2-1],[12,-10],[-12,-10]]);
    translate([0,0,29]) linear_extrude(eps) polygon([[-21,-face_h/2-1],[21,-face_h/2-1],[12,-face_h/2],[-12,-face_h/2]]);
  }
}
module hood_outer(){
  hull(){
    linear_extrude(fp_th) face2d();
    translate([0,0,Hd-skirt_h]) linear_extrude(skirt_h) plate2d();
  }
}
module hood_cavity(){
  hull(){
    translate([0,0,fp_th]) linear_extrude(eps) offset(-wall) face2d();
    translate([0,0,Hd-skirt_h]) linear_extrude(skirt_h+1) offset(-wall) plate2d();
  }
}
module hood_bosses(){
  bh = 9;
  intersection(){
    hood_outer();
    for (b=bolts) let(sx=sign(b[0]), sy=b[1]>0?1:-1) hull(){
      translate([b[0], b[1], Hd-bh]) cylinder(d=10, h=bh);
      translate([sx*(Xp-1), sy>0 ? Yt-1 : Yb+1, Hd-bh-9]) cube(1, center=true);
    }
  }
}
module hood_boss_holes(){
  for (b=bolts) let(sx=sign(b[0])) {
    translate([b[0], b[1], Hd-14]) cylinder(d=screw_d, h=15);
    // side-loaded nut 3 mm under the rim, entry from the hood centre side
    translate([0,0,Hd-3-(nut_th+0.5)]) linear_extrude(nut_th+0.5) {
      translate(b) rotate(30) circle(d=(nut_af+0.3)/cos(30), $fn=6);
      translate([b[0] - (sx>0 ? 12 : 0), b[1]-(nut_af+0.3)/2]) square([12, nut_af+0.3]);
    }
  }
}
// USB cable exit through both end walls of the skirt, at the rim. 45deg
// pointed roof so it prints face-down without support.
module cable_cuts(){
  y0 = usb_notch[0]-2; y1 = usb_notch[1]+2; h = max_t + 2; w = y1-y0;
  for (s=[-1,1]) translate([s*Xp, 0, 0]) rotate([0,90,0])
    linear_extrude(4*wall + 20, center=true)
      polygon([[-(Hd+1), y0], [-(Hd+1), y1], [-(Hd-h), y1], [-(Hd-h-w/2), (y0+y1)/2], [-(Hd-h), y0]]);
}
module lens_rings(){
  for (s=[-1,1]) translate([s*ipd/2, 0, fp_th-eps])
    difference(){
      cylinder(d=lens_dia+0.4+4, h=lens_edge+2+eps);
      translate([0,0,-1]) cylinder(d=lens_dia+0.4, h=lens_edge+4);
    }
}
module divider(){       // septum between the eyes, stops short of jaws / screen
  intersection(){
    hood_cavity();
    translate([-1.2, -200, fp_th-eps]) cube([2.4, 400, Hd - jh_max - 1 - fp_th]);
  }
}
module hood(){
  difference(){
    union(){
      difference(){ hood_outer(); hood_cavity(); }
      linear_extrude(fp_th + 1.5) difference(){ flange2d(); offset(-wall) face2d(); }
      lens_rings();
      divider();
      hood_bosses();
    }
    for (s=[-1,1]) translate([s*ipd/2, 0, -1]) cylinder(d=lens_dia-3, h=fp_th+2);
    translate([0,0,-1]) linear_extrude(fp_th+3) strap_slots2d();
    nose_cut();
    hood_boss_holes();
    cable_cuts();
  }
  // faceplate solid between the walls (cavity starts above fp_th)
}

module lensring(){      // press-fit retainer, pushed in on top of the lens
  difference(){
    cylinder(d=lens_dia+0.3, h=2);
    translate([0,0,-1]) cylinder(d=lens_dia-4, h=4);
  }
}

// ---------- assembled preview: hood + cradle (flipped onto the rim) + jaws ----------
module on_hood(){ translate([0,0,Hd+base_th]) rotate([0,180,0]) children(); }
// the clamp pocket PW x PH x PT (phone + fit margin); grow pushes the jaw-side faces out
module phone_box(pw_, ph_, t_, grow=0){
  translate([-ph_/2 - grow, Y0, base_th]) cube([ph_ + 2*grow, pw_ + grow, t_]);
}

// =====================================================================
if (part=="lib") { }   // for include<> from test scripts
else if (part=="cradle") cradle();
else if (part=="jaw")    translate([0,0,jh]) rotate([180,0,0]) top_jaw();
else if (part=="endjaw_r") translate([0,0,jh_e]) rotate([180,0,0]) end_jaw();
else if (part=="endjaw_l") translate([0,0,jh_e]) rotate([180,0,0]) mirror([1,0,0]) end_jaw();
else if (part=="hood") hood();
else if (part=="cradle_set") { cradle(); jaws_at(PW, PH); %phone_box(PW, PH, PT); }   // preview only
else if (part=="lensring") lensring();
// ---- geometry checks: each must render EMPTY (except chk_contact) ----
else if (part=="chk_plate")  intersection(){ plate_solid(); jaws_at(PW, PH); }
else if (part=="chk_walls")  intersection(){ datum(); jaws_at(PW, PH); }
else if (part=="chk_jaws")   union(){
  intersection(){ place_top(PW) top_jaw(); place_end(PH, 1) end_jaw(); }
  intersection(){ place_top(PW) top_jaw(); place_end(PH,-1) end_jaw(); }
}
else if (part=="chk_window") intersection(){
  linear_extrude(base_th) rrect_xy(win[0], win[1], win[2], win[3], 8);
  linear_extrude(base_th) projection() jaws_at(PW, PH);
}
else if (part=="chk_phone")  intersection(){ phone_box(PW, PH, PT); union(){ cradle(); jaws_at(PW, PH); } }
else if (part=="chk_contact") intersection(){            // NON-empty: jaws touch phone within 0.05
  phone_box(PW, PH, PT, 0.05); jaws_at(PW, PH);
}
else if (part=="chk_hood")   intersection(){ hood(); on_hood(){ cradle(); jaws_at(PW, PH); } }
else {
  color("SlateGray") hood();
  on_hood(){
    color("Orange") cradle();
    color("Gold") jaws_at(PW, PH);
    %phone_box(PW, PH, PT);  // pocket = phone + fit margin
  }
}
