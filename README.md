# SolderGrip 3D

SolderGrip 3D is a zero-hardware print-flat soldering jig concept drafted for the Jigs Design Challenge. The CAD package holds a slotted weighted-profile base rail, two sliding dovetail jaw carriages with compliant PCB edge-grip fingers, and two printed depth-stop thumb levers. It is designed for physical PCB widths from 20 mm through 100 mm with no screws, springs, magnets, or other hardware. The jaw spacing is always 6 mm narrower than the selected physical board width because each board edge has a nominal 3 mm insertion depth.

This repository contains generated CAD geometry and an offline interactive companion. It does not contain evidence of a physical print. No physical print result is claimed.

## Files

- `cad/soldergrip_rail_base.stl` is the 180 mm base rail with five V-groove wire-tinning channels for 18, 20, 22, 24, and 26 AWG reference wire.
- `cad/soldergrip_jaw_pair.stl` contains the mirrored left and right sliding jaw carriages in one STL.
- `cad/soldergrip_cam_lever.stl` contains two identical depth-stop thumb levers in one STL.
- `cad/soldergrip_zero_support_plate.3mf` is a print-oriented OPC build plate arrangement.
- `cad/generate_soldergrip.py` is the deterministic manifold3d generator used to make the STLs and 3MF.
- `cad/dimensions.json` records the nominal dimensions and rigid boolean interference audit.
- `index.html`, `styles.css`, and `app.js` form the offline SVG companion.
- `docs/render_hero_cad.png` is a labeled CAD render, not a printed-part photo.
- `MAKERWORLD_UPLOAD_PACK.md` is a paste-ready draft that still requires real printed photographs before publication.

## Intended mechanism

The base rail has one longitudinal dovetail groove. Each carriage has a 32 mm dovetail foot with 0.275 mm clearance per side and a 0.25 mm floor lift. The carriages slide along the rail to set the jaw spacing. Each carriage head has a 4.3 mm open edge channel for a nominal 1.6 mm thick PCB. Two printed flex fingers reduce the relaxed pad gap to 1.5 mm, so the intended PCB produces about 0.1 mm total nominal preload. The governing flex beam thickness, pad protrusion, relief width, and depth-stop tooth dimensions are all at least 1.2 mm in nominal CAD.

Each jaw also carries a printed pivot post. A separate depth-stop lever drops over the post with a designed 0.2 mm radial clearance fit. The right lever sweeps from 180 to 90 degrees and the left lever sweeps from 0 to -90 degrees. At the engaged poses, each 3.0 mm by 1.4 mm tooth presents a stop plane exactly 3 mm inside the 6 mm edge channel. The teeth are repeatable insertion-depth stops only. They do not lock, clamp, or positively retain the PCB; the compliant fingers supply the grip.

The wire channels are alignment grooves for tinning short wire ends. They are sized so typical solid wire sits proud of the channel opening for soldering-iron access.

## Print orientation

Every STL is exported in its intended print orientation with minimum z equal to 0. The build plate arranges the rail, two jaw carriages, and two depth-stop levers in their documented bed orientations. The independent geometry scan finds no horizontal downward triangles above any part's bed plane, so the zero-support orientation claim is a checked CAD geometry statement. It is still not a measured print-success claim.

The jaw carriages are tall narrow parts. Bed adhesion is important. Use a clean bed and consider a brim if your printer and material need extra adhesion. Do not scale the parts unless you understand that scaling also changes the sliding clearance, PCB slot width, flex-finger thickness, and pivot interference.

Nominal CAD dimensions are not printer calibration measurements. Print behavior depends on material, extrusion width, layer height, printer accuracy, and post-processing.

## Assembly concept

1. Remove each print cleanly and inspect for stringing or blobs in the dovetail and PCB channels.
2. Clear only loose debris. Do not force a carriage if it binds.
3. Slide one left and one right carriage into the dovetail groove.
4. Drop one depth-stop lever over each printed pivot post.
5. For repeatable edge insertion, quarter-turn both levers so the teeth enter the channels before inserting the PCB.
6. Insert each PCB edge until it seats at the nominal 3 mm stop planes. If a different insertion depth is intended, recalculate the jaw spacing for that depth before moving the carriages.

The fit is intentionally dependent on accurate extrusion. If the lever bore is too tight in a real print, do not crack the post. Ream or print a revised fit only after measuring the actual part.

## Heat and safety limits

This is plastic. It is not heatproof soldering equipment. The grooves and PCB channels are for alignment and short-duration access only. Never rest a hot soldering iron on the jig, never expose it to a flame, and do not assume that solder or flux contact is harmless. Use normal eye protection, ventilation, heat-safe work surfaces, and soldering safety practices.

## Offline companion

Open `index.html` directly in a browser. The companion has no external fonts, images, scripts, analytics, or network calls. It provides an interactive SVG diagram, a PCB width range from 20 mm to 100 mm, five wire-channel selections, a depth-stop state, and an explicit 30 second judge demo button.

The companion reports nominal CAD geometry. It does not simulate material strength, print accuracy, solder temperature, or actual clamping force.

## Verification

Install no dependencies. Node.js is enough.

```sh
npm test
```

The test checks binary STL length, triangle attributes, watertight edge pairing, winding, normals, positive signed volume, component counts, and z minimums. It validates the OPC ZIP structure, CRCs, 3MF XML, plate object count, z minimums, mesh topology, object bounds, and plate overlaps. A separate Python probe sweeps both depth stops through their documented quarter turns in 1 degree steps at 20, 60, and 100 mm physical PCB widths, checking 273 positions total and requiring exactly 0.0 mm3 collision. It also checks stop contact at the documented depth, minimum feature dimensions of at least 1.2 mm, and zero unsupported horizontal downfaces. The suite also checks key dimensions, zero nominal rigid interference, offline companion behavior, exact photo placeholders, ASCII text, privacy, and honesty language.

## Contest and AI-use context

The indexed contest context lists a Bambu Lab H2S as the Best Overall prize and `$1,990` as the gift-card prize total, with a Jan 11, 2027 closing date. Verify the live contest title, rules, topical fit, deadline, prize wording, and eligibility before publishing.

AI assistance note. This draft was produced with AI-assisted parametric scripting. Indexed contest guidance says direct text-or-image-to-3D AI output is ineligible, while narrower manual AI assistance is not defined. Confirm the live MakerWorld rule before publishing.

## Honesty status

All geometry statements are nominal CAD statements. The project has not been physically printed or measured in this workspace. Do not publish the MakerWorld entry until real printed photographs replace every placeholder in the upload pack and the printed fit is inspected honestly.
