# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

static HTML, CSS, and vanilla JavaScript. This is confirmed by the delegated build brief. The page must work offline from the local file system without a server, external font, library, image, analytics, or network call.

## Users

Primary users are MakerWorld judges and makers evaluating the SolderGrip 3D print concept. They need to understand the PCB width range, wire gauge channels, motion sequence, and print honesty boundary quickly. Inferred from the delegated brief because this is a subagent build with no interview round.

## Product Purpose

The companion page explains and demonstrates a print-flat compliant PCB and wire soldering jig. Success means a judge can run the 30 second demo, understand the 20 mm to 100 mm PCB range, identify the correct wire channel from 18 to 26 AWG, and see that no physical print is being claimed.

## Positioning

The jig differs from screw or magnet vises by combining a sliding dovetail rail, compliant printed edge fingers, and drop-on horizontal depth-stop levers with no screws, springs, magnets, or metal hardware. Inferred from the delegated brief.

## Operating Context

The page is opened locally beside STL and 3MF files. It is a companion to a CAD submission, not a substitute for printed-part photographs or measured print validation.

## Capabilities and Constraints

Confirmed constraints are offline operation, ASCII source text, accessible controls, explicit `type="button"` buttons, an `aria-live="polite"` proof card, and a 30 second judge demo. The title must stand alone with no eyebrow above it and no tagline or helper line under it.

## Evidence on Hand

The real evidence is parametric CAD geometry, mesh validation, and the labeled CAD render in `docs/`. There is no physical print evidence. The page must not fabricate print photos, measured accuracy, or test outcomes.

## Product Principles

- Show the mechanism rather than making unsupported performance claims.
- Keep every control usable offline with keyboard and pointer.
- Treat dimensions as nominal CAD intent until a real print is measured.
- Keep the judge demo short, legible, and repeatable.
