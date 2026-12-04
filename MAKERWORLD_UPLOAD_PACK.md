# SolderGrip 3D MakerWorld upload pack

Do not publish until every placeholder below is replaced with a real photograph of your own printed parts. This draft intentionally makes no physical print claim.

## Title

SolderGrip 3D Print-Flat Zero-Hardware PCB and Wire Soldering Jig

## Short description

A print-flat soldering jig concept with a weighted-profile slotted base rail, sliding dovetail jaw carriages, compliant PCB edge-grip fingers, printed depth-stop thumb levers, and five V-groove wire-tinning channels. The nominal design adjusts for physical PCBs from 20 mm to 100 mm wide. Jaw spacing is separately derived as the selected board width minus 6 mm because each edge inserts 3 mm. It uses no screws, springs, magnets, or other hardware.

## Required real print photographs

[INSERT REAL PRINTED PHOTO 1]

[INSERT REAL PRINTED PHOTO 2]

[INSERT REAL PRINTED PHOTO 3]

## Contest entry draft

I designed SolderGrip 3D as a compact soldering helper that is fully printable and uses no separate hardware. The base rail carries one sliding dovetail track. Two jaw carriages move along that track to fit narrow or wide PCBs. Each carriage uses printed flex fingers and a 4.3 mm wide edge channel to hold the side of a nominal 1.6 mm thick PCB. The governing flexural beam, pad, relief, and depth-stop tooth dimensions are at least 1.2 mm in the CAD model rather than sub-nozzle hairs. Separate printed depth-stop levers rotate on printed pivot posts through true quarter turns. Their teeth provide repeatable 3 mm edge-insertion stops; they do not lock or clamp the board.

The rail also includes five V-shaped wire alignment channels for 18, 20, 22, 24, and 26 AWG solid wire. The grooves are sized so the wire remains accessible to a soldering iron rather than being buried in plastic.

All parts are arranged in their supplied bed orientations on the build plate. The supplied STL orientations have their minimum z at the bed plane. The geometry scan finds no horizontal downward triangles above the bed plane in any supplied print orientation, so the parts are designed for zero supports. The jaw carriages are tall narrow parts, so good bed adhesion matters. A brim may help on some printers.

## Print settings draft

- Material draft is PETG or PLA
- Layer height draft is 0.2 mm
- Wall draft is at least 3 perimeters
- Infill draft is at least 35 percent for the rail and 25 percent for the smaller parts
- Supports are not part of the design intent
- Brim is optional for bed adhesion, especially for the jaw carriages

These are starting settings only. I am not claiming measured print performance. Extrusion accuracy affects the dovetail clearance, flex fingers, PCB slot, and lever bore clearance.

## Assembly draft

- Slide the left and right jaw carriages into the rail dovetail.
- Drop one depth-stop lever over each printed pivot post.
- Set the jaw spacing 6 mm narrower than the physical PCB width, matching the nominal 3 mm edge insertion depth.
- Quarter-turn both levers so their teeth enter the edge channels before insertion.
- Insert the PCB edges until they seat at the nominal 3 mm stop planes. For any other insertion depth, recalculate the jaw spacing before moving the carriages.
- Use the wire grooves only for alignment and short-duration tinning access.

## Safety note draft

This is a plastic alignment jig, not heatproof soldering equipment. Never rest a hot soldering iron on it. Never expose it to flame. Keep the iron, molten solder, flux, and heat-sensitive plastic under control, and use a heat-safe work surface.

## Honesty note draft

The CAD design is generated and checked as watertight geometry with zero nominal rigid-body overlap at the reference assembly pose. A separate sweep checks both depth stops in 1 degree steps through their documented quarter turns at 20, 60, and 100 mm physical PCB widths and reports exactly 0.0 mm3 collision in CAD. The same probe verifies the 3 mm stop-plane contact model, the 1.2 mm minimum-feature gate, and the absence of unsupported horizontal downfaces. These are geometry checks only. Physical fit depends on printer calibration and material behavior. I will update this entry only after printing and inspecting the parts.

## Tags draft

soldering jig, pcb holder, wire tinning, adjustable jig, zero hardware, no supports, workshop, electronics, compliant mechanism, dovetail

## Contest context

Drafted for the Jigs Design Challenge. The indexed contest context lists a Bambu Lab H2S as the Best Overall prize and `$1,990` as the gift-card prize total, with a Jan 11, 2027 closing date. Verify the live contest title, rules, topical fit, deadline, prize wording, and eligibility on the official contest page before publishing.

## AI assistance disclosure draft

This draft was produced with AI-assisted parametric scripting. Indexed contest guidance says direct text-or-image-to-3D AI output is ineligible, while narrower manual AI assistance is not defined. Confirm the live MakerWorld rule before publishing.
