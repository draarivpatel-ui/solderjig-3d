# SolderGrip 3D

SolderGrip 3D is a zero-hardware print-flat soldering jig concept for the 4th MakerWorld Jigs Contest. The CAD package holds a slotted weighted-profile base rail, two sliding dovetail jaw carriages with compliant PCB edge-grip fingers, and two printed depth-stop thumb levers. It is designed for nominal PCB widths from 20 mm through 100 mm with no screws, springs, magnets, or other hardware.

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

The base rail has one longitudinal dovetail groove. Each carriage has a 32 mm dovetail foot with 0.275 mm clearance per side and a 0.25 mm floor lift. The carriages slide along the rail to set PCB width. Each carriage head has a 1.8 mm open edge channel for a nominal 1.6 mm PCB. Two thin printed flex fingers reduce the relaxed pad gap to 1.5 mm, so the intended PCB produces about 0.1 mm total nominal preload.

Each jaw also carries a printed pivot post. A separate depth-stop lever drops over the post with a designed 0.2 mm radial clearance fit. A true quarter turn places the small tooth 3 to 5 mm inside the 6 mm edge channel, where it acts as a repeatable 3 mm insertion-depth stop. It does not lock, clamp, or positively retain the PCB; the compliant fingers supply the grip.

The wire channels are alignment grooves for tinning short wire ends. They are sized so typical solid wire sits proud of the channel opening for soldering-iron access.

## Print orientation

Every STL is exported in its intended print orientation with minimum z equal to 0. The build plate places the rail, two jaw carriages, and two depth-stop levers flat on the bed. The geometry is designed for zero supports in the supplied orientations.

The jaw carriages are tall narrow parts. Bed adhesion is important. Use a clean bed and consider a brim if your printer and material need extra adhesion. Do not scale the parts unless you understand that scaling also changes the sliding clearance, PCB slot width, flex-finger thickness, and pivot interference.

Nominal CAD dimensions are not printer calibration measurements. Print behavior depends on material, extrusion width, layer height, printer accuracy, and post-processing.

## Assembly concept

1. Remove each print cleanly and inspect for stringing or blobs in the dovetail and PCB channels.
2. Clear only loose debris. Do not force a carriage if it binds.
3. Slide one left and one right carriage into the dovetail groove.
4. Drop one depth-stop lever over each printed pivot post.
5. For repeatable edge insertion, quarter-turn both levers so the teeth enter the channels before inserting the PCB.
6. Insert each PCB edge until it seats at the nominal 3 mm stop planes. Swing the stops clear only when a deeper insertion is intended.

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

The test checks binary STL length, triangle attributes, watertight edge pairing, winding, normals, positive signed volume, component counts, and z minimums. It validates the OPC ZIP structure, CRCs, 3MF XML, plate object count, z minimums, mesh topology, object bounds, and plate overlaps. It also checks key dimensions, zero nominal rigid interference, offline companion behavior, exact photo placeholders, ASCII text, privacy, and honesty language.

## Honesty status

All geometry statements are nominal CAD statements. The project has not been physically printed or measured in this workspace. Do not publish the MakerWorld entry until real printed photographs replace every placeholder in the upload pack and the printed fit is inspected honestly.
