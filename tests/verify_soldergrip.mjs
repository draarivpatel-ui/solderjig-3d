import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";
import vm from "node:vm";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const cadDir = path.join(root, "cad");
const mainStls = [
  "soldergrip_rail_base.stl",
  "soldergrip_jaw_pair.stl",
  "soldergrip_cam_lever.stl"
];

function readText(relativePath) {
  return fs.readFileSync(path.join(root, relativePath), "utf8");
}

function readBinaryStl(filename) {
  const buffer = fs.readFileSync(path.join(cadDir, filename));
  assert.ok(buffer.length >= 84, filename + " is too short");
  const count = buffer.readUInt32LE(80);
  assert.equal(buffer.length, 84 + count * 50, filename + " byte length mismatch");
  const triangles = [];
  for (let index = 0; index < count; index += 1) {
    const base = 84 + index * 50;
    const normal = [0, 1, 2].map((axis) => buffer.readFloatLE(base + axis * 4));
    const vertices = [];
    for (let vertex = 0; vertex < 3; vertex += 1) {
      const at = base + 12 + vertex * 12;
      vertices.push([0, 1, 2].map((axis) => buffer.readFloatLE(at + axis * 4)));
    }
    assert.equal(buffer.readUInt16LE(base + 48), 0, filename + " attribute bytes must be zero");
    triangles.push({ normal, vertices });
  }
  return { count, triangles };
}

const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const cross = (a, b) => [
  a[1] * b[2] - a[2] * b[1],
  a[2] * b[0] - a[0] * b[2],
  a[0] * b[1] - a[1] * b[0]
];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const norm = (a) => Math.sqrt(dot(a, a));
const vertexKey = (v) => v.map((x) => x.toFixed(5)).join(",");
const edgeKey = (a, b) => [vertexKey(a), vertexKey(b)].sort().join("|");

function componentCount(mesh) {
  const parent = mesh.triangles.map((_, index) => index);
  function find(x) {
    while (parent[x] !== x) {
      parent[x] = parent[parent[x]];
      x = parent[x];
    }
    return x;
  }
  function join(a, b) {
    const ra = find(a);
    const rb = find(b);
    if (ra !== rb) parent[rb] = ra;
  }
  const owners = new Map();
  mesh.triangles.forEach((triangle, index) => {
    for (const vertex of triangle.vertices) {
      const key = vertexKey(vertex);
      if (owners.has(key)) join(index, owners.get(key));
      else owners.set(key, index);
    }
  });
  return new Set(mesh.triangles.map((_, index) => find(index))).size;
}

function validateMesh(filename) {
  const mesh = readBinaryStl(filename);
  const undirected = new Map();
  const oriented = new Map();
  let volume6 = 0;
  let minZ = Infinity;
  for (const [index, triangle] of mesh.triangles.entries()) {
    const [a, b, c] = triangle.vertices;
    assert.ok([...triangle.normal, a, b, c].flat().every(Number.isFinite), filename + " nonfinite number");
    const computed = cross(sub(b, a), sub(c, a));
    const area2 = norm(computed);
    assert.ok(area2 / 2 > 1e-10, filename + " degenerate triangle " + index);
    const stored = norm(triangle.normal);
    assert.ok(stored > 0.999 && stored < 1.001, filename + " non-unit normal " + index);
    assert.ok(dot(triangle.normal, computed) / (stored * area2) > 0.999, filename + " winding/normal mismatch " + index);
    volume6 += dot(a, cross(b, c));
    for (const v of triangle.vertices) minZ = Math.min(minZ, v[2]);
    for (let edge = 0; edge < 3; edge += 1) {
      const p = triangle.vertices[edge];
      const q = triangle.vertices[(edge + 1) % 3];
      undirected.set(edgeKey(p, q), (undirected.get(edgeKey(p, q)) ?? 0) + 1);
      const key = vertexKey(p) + ">" + vertexKey(q);
      oriented.set(key, (oriented.get(key) ?? 0) + 1);
    }
  }
  const badEdges = [...undirected.values()].filter((count) => count !== 2).length;
  assert.equal(badEdges, 0, filename + " has unpaired or over-shared edges");
  let badWinding = 0;
  for (const [key, count] of oriented.entries()) {
    const [a, b] = key.split(">");
    if ((oriented.get(b + ">" + a) ?? 0) !== count) badWinding += 1;
  }
  assert.equal(badWinding, 0, filename + " has inconsistent winding");
  assert.ok(volume6 / 6 > 0, filename + " signed volume is not positive");
  assert.ok(Math.abs(minZ) < 0.002, filename + " does not print with z minimum 0, got " + minZ);
  return { ...mesh, volume: volume6 / 6, minZ, components: componentCount(mesh) };
}

function zipEntries(relativePath) {
  const buffer = fs.readFileSync(path.join(root, relativePath));
  let eocd = -1;
  for (let index = buffer.length - 22; index >= Math.max(0, buffer.length - 65557); index -= 1) {
    if (buffer.readUInt32LE(index) === 0x06054b50) {
      eocd = index;
      break;
    }
  }
  assert.notEqual(eocd, -1, "3MF ZIP end record missing");
  const count = buffer.readUInt16LE(eocd + 10);
  const centralSize = buffer.readUInt32LE(eocd + 12);
  let offset = buffer.readUInt32LE(eocd + 16);
  const entries = new Map();
  for (let index = 0; index < count; index += 1) {
    assert.equal(buffer.readUInt32LE(offset), 0x02014b50, "bad central ZIP signature");
    const method = buffer.readUInt16LE(offset + 10);
    const crc = buffer.readUInt32LE(offset + 16);
    const compressedSize = buffer.readUInt32LE(offset + 20);
    const size = buffer.readUInt32LE(offset + 24);
    const nameLength = buffer.readUInt16LE(offset + 28);
    const extraLength = buffer.readUInt16LE(offset + 30);
    const commentLength = buffer.readUInt16LE(offset + 32);
    const local = buffer.readUInt32LE(offset + 42);
    const name = buffer.toString("utf8", offset + 46, offset + 46 + nameLength);
    assert.equal(buffer.readUInt32LE(local), 0x04034b50, "bad local ZIP signature");
    const localNameLength = buffer.readUInt16LE(local + 26);
    const localExtraLength = buffer.readUInt16LE(local + 28);
    const start = local + 30 + localNameLength + localExtraLength;
    const compressed = buffer.subarray(start, start + compressedSize);
    const data = method === 0 ? Buffer.from(compressed) : zlib.inflateRawSync(compressed);
    assert.equal(data.length, size, name + " uncompressed size mismatch");
    assert.equal(zlib.crc32(data) >>> 0, crc, name + " CRC mismatch");
    entries.set(name, data);
    offset += 46 + nameLength + extraLength + commentLength;
  }
  assert.equal(offset, buffer.readUInt32LE(eocd + 16) + centralSize, "ZIP central length mismatch");
  return entries;
}

test("binary STLs are watertight, outward wound, positive volume, and print flat", () => {
  const expectedComponents = new Map([
    ["soldergrip_rail_base.stl", 1],
    ["soldergrip_jaw_pair.stl", 2],
    ["soldergrip_cam_lever.stl", 2]
  ]);
  const expectedTriangles = new Map([
    ["soldergrip_rail_base.stl", 148],
    ["soldergrip_jaw_pair.stl", 1336],
    ["soldergrip_cam_lever.stl", 680]
  ]);
  for (const filename of mainStls) {
    const mesh = validateMesh(filename);
    assert.equal(mesh.count, expectedTriangles.get(filename), filename + " triangle count changed");
    assert.equal(mesh.components, expectedComponents.get(filename), filename + " connected component count");
  }
});

test("dimensions record the required mechanism, clearance, range, and zero interference", () => {
  const dimensions = JSON.parse(readText("cad/dimensions.json"));
  assert.equal(dimensions.jaw_carriages.sliding_clearance_per_side, 0.275);
  assert.ok(dimensions.jaw_carriages.sliding_clearance_per_side >= 0.25);
  assert.ok(dimensions.jaw_carriages.sliding_clearance_per_side <= 0.3);
  assert.deepEqual(dimensions.jaw_carriages.pcb_width_range, [20, 100]);
  assert.equal(dimensions.jaw_carriages.grip.pcb_nominal_thickness, 1.6);
  assert.equal(dimensions.jaw_carriages.grip.open_channel_width, 4.3);
  assert.equal(dimensions.jaw_carriages.grip.relaxed_finger_pad_gap, 1.5);
  assert.equal(dimensions.jaw_carriages.pcb_edge_insertion_depth_per_side, 3);
  assert.deepEqual(dimensions.jaw_carriages.jaw_spacing_range, [14, 94]);
  assert.equal(dimensions.jaw_carriages.nominal_pcb_width_in_assembly, 60);
  assert.equal(dimensions.jaw_carriages.nominal_jaw_spacing_in_assembly, 54);
  assert.equal(dimensions.jaw_carriages.grip.flex_beam_thickness, 1.2);
  assert.equal(dimensions.continuous_motion_sweep_validation.positions_total, 273);
  assert.equal(dimensions.continuous_motion_sweep_validation.required_maximum_interference_mm3, 0);
  assert.equal(dimensions.minimum_feature_gate.minimum_required_dimension_mm, 1.2);
  assert.equal(dimensions.zero_support_geometry_scan.required_unsupported_horizontal_downface_area_mm2, 0);
  assert.equal(dimensions.rail_base.wire_tinning_channels.length, 5);
  assert.deepEqual(dimensions.rail_base.wire_tinning_channels.map((item) => item.awg), [18, 20, 22, 24, 26]);
  const interference = dimensions.nominal_assembly.boolean_interference_mm3;
  assert.equal(Object.keys(interference).length, 10);
  assert.ok(Object.values(interference).every((value) => value === 0), "nominal assembly overlap is not exactly 0.0 mm3");
  assert.match(dimensions.nominal_assembly.interference_summary, /0\.0 mm3 overlap/);
  const motion = dimensions.depth_stop_motion_range_audit;
  assert.deepEqual(motion.widths_mm, [20, 60, 100]);
  assert.deepEqual(motion.disengaged_angles_deg, { right: 180, left: 0 });
  assert.deepEqual(motion.midswing_angles_deg, { right: 135, left: -45 });
  assert.deepEqual(motion.engaged_angles_deg, { right: 90, left: -90 });
  assert.equal(Object.keys(motion.boolean_interference_mm3).length, 12);
  for (const [name, pose] of Object.entries(motion.boolean_interference_mm3)) {
    if (name.endsWith("seated_pcb_probe")) {
      assert.equal(Object.keys(pose).length, 3);
      assert.ok(Object.values(pose).every((value) => value === 0), "seated PCB depth-stop overlap is not exactly 0.0 mm3");
    } else {
      assert.equal(Object.keys(pose).length, 10);
      assert.ok(Object.values(pose).every((value) => value === 0), "depth-stop range overlap is not exactly 0.0 mm3");
    }
  }
});

test("independent continuous sweep, minimum-feature, stop-contact, and downface probes pass", () => {
  const probe = spawnSync("python3", [path.join(cadDir, "check_soldergrip_motion.py")], {
    cwd: cadDir,
    encoding: "utf8"
  });
  assert.equal(probe.status, 0, probe.stderr || probe.stdout);
  const report = JSON.parse(probe.stdout);
  assert.equal(report.motion_sweep.angle_step_degrees, 1);
  assert.equal(report.motion_sweep.positions_per_width, 91);
  assert.equal(report.motion_sweep.positions_total, 273);
  assert.deepEqual(Object.keys(report.motion_sweep.by_width).sort(), ["100mm", "20mm", "60mm"]);
  assert.ok(Object.values(report.motion_sweep.pair_maxima_mm3).every((value) => value === 0), "continuous lever sweep collision is not exactly 0.0 mm3");
  for (const widthReport of Object.values(report.motion_sweep.by_width)) {
    assert.ok(Object.values(widthReport).every((value) => value === 0), "per-width sweep collision is not exactly 0.0 mm3");
  }
  const contact = report.depth_stop_contact_probe;
  assert.equal(contact.documented_depth_mm, 3);
  assert.deepEqual(contact.at_documented_depth, { left_overlap_mm3: 0, right_overlap_mm3: 0 });
  assert.ok(contact.at_plus_0p01mm.left_overlap_mm3 > 0.04, "left stop plane does not contact at the documented depth");
  assert.ok(contact.at_plus_0p01mm.right_overlap_mm3 > 0.04, "right stop plane does not contact at the documented depth");
  for (const [name, value] of Object.entries(report.minimum_feature_dimensions_mm)) {
    assert.ok(value >= 1.2, name + " is below the 1.2 mm minimum feature gate");
  }
  for (const side of ["left", "right"]) {
    const probes = report.geometric_feature_probes[side];
    assert.ok(probes.lower_flex_beam_fill_ratio >= 0.999999, side + " lower flex beam is not solid through its 1.2 mm gauge thickness");
    assert.ok(probes.upper_flex_beam_fill_ratio >= 0.999999, side + " upper flex beam is not solid through its 1.2 mm gauge thickness");
    assert.ok(probes.lower_pad_fill_ratio >= 0.999999, side + " lower pad tip is missing geometry");
    assert.ok(probes.upper_pad_fill_ratio >= 0.999999, side + " upper pad tip is missing geometry");
    assert.equal(probes.lower_relief_void_overlap_mm3, 0, side + " lower relief is not open");
    assert.equal(probes.upper_relief_void_overlap_mm3, 0, side + " upper relief is not open");
    assert.equal(probes.center_gap_overlap_mm3, 0, side + " relaxed PCB center gap is obstructed");
  }
  assert.equal(report.geometric_feature_probes.depth_stop_tooth_mesh.top_vertex_count, 4);
  assert.ok(report.geometric_feature_probes.depth_stop_tooth_mesh.tangential_width_mm >= 1.2);
  assert.ok(report.geometric_feature_probes.depth_stop_tooth_mesh.radial_length_mm >= 1.2);
  assert.ok(report.geometric_feature_probes.depth_stop_tooth_mesh.height_above_plate_mm >= 1.2);
  for (const [part, scan] of Object.entries(report.horizontal_downfaces)) {
    assert.equal(scan.unsupported_horizontal_downface_triangles, 0, part + " has unsupported horizontal downfaces");
    assert.equal(scan.unsupported_horizontal_downface_area_mm2, 0, part + " has unsupported horizontal downface area");
  }
});

test("3MF is a valid OPC ZIP with five watertight print-oriented objects on z zero", () => {
  const entries = zipEntries(path.join("cad", "soldergrip_zero_support_plate.3mf"));
  for (const name of ["[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model"]) {
    assert.ok(entries.has(name), "missing OPC entry " + name);
  }
  const xml = entries.get("3D/3dmodel.model").toString("utf8");
  assert.match(xml, /<model\b[^>]*unit="millimeter"/);
  assert.match(xml, /CAD build plate arrangement only\. This file is not evidence of a physical print\./);
  const objects = [...xml.matchAll(/<object id="(\d+)" type="model" name="([^"]+)">([\s\S]*?)<\/object>/g)];
  assert.equal(objects.length, 5);
  const buildIds = [...xml.matchAll(/<item objectid="(\d+)" \/>/g)].map((match) => match[1]);
  assert.deepEqual(buildIds, objects.map((match) => match[1]));
  const boxes = [];
  for (const [, , name, block] of objects) {
    const vertices = [...block.matchAll(/<vertex x="([^"\s]+)" y="([^"\s]+)" z="([^"\s]+)" \/>/g)].map((m) => m.slice(1, 4).map(Number));
    const triangles = [...block.matchAll(/<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)" \/>/g)].map((m) => m.slice(1, 4).map(Number));
    assert.ok(vertices.length > 0 && triangles.length > 0, name + " empty mesh");
    const minZ = Math.min(...vertices.map((v) => v[2]));
    assert.ok(Math.abs(minZ) < 0.002, name + " z minimum is not zero");
    const minX = Math.min(...vertices.map((v) => v[0]));
    const maxX = Math.max(...vertices.map((v) => v[0]));
    const minY = Math.min(...vertices.map((v) => v[1]));
    const maxY = Math.max(...vertices.map((v) => v[1]));
    assert.ok(minX >= 0 && minY >= 0 && maxX <= 220 && maxY <= 220, name + " outside bed");
    boxes.push({ name, minX, maxX, minY, maxY });
    const edgeCounts = new Map();
    let volume6 = 0;
    for (const tri of triangles) {
      const [a, b, c] = tri.map((index) => vertices[index]);
      volume6 += dot(a, cross(b, c));
      for (let edge = 0; edge < 3; edge += 1) {
        const p = vertices[tri[edge]];
        const q = vertices[tri[(edge + 1) % 3]];
        edgeCounts.set(edgeKey(p, q), (edgeCounts.get(edgeKey(p, q)) ?? 0) + 1);
      }
    }
    assert.ok(volume6 / 6 > 0, name + " 3MF signed volume not positive");
    assert.equal([...edgeCounts.values()].filter((count) => count !== 2).length, 0, name + " 3MF mesh not watertight");
  }
  for (let i = 0; i < boxes.length; i += 1) {
    for (let j = i + 1; j < boxes.length; j += 1) {
      const overlapX = Math.min(boxes[i].maxX, boxes[j].maxX) - Math.max(boxes[i].minX, boxes[j].minX);
      const overlapY = Math.min(boxes[i].maxY, boxes[j].maxY) - Math.max(boxes[i].minY, boxes[j].minY);
      assert.ok(!(overlapX > 0 && overlapY > 0), boxes[i].name + " overlaps " + boxes[j].name);
    }
  }
});

test("companion model exposes correct geometry and an exact 30 second demo plan", () => {
  const sandbox = {};
  vm.runInNewContext(readText("app.js"), sandbox, { filename: "app.js" });
  const model = sandbox.SolderGripModel;
  assert.ok(model, "SolderGripModel was not exported");
  assert.equal(model.DEMO_DURATION_MS, 30000);
  assert.equal(model.clampWidth(4), 20);
  assert.equal(model.clampWidth(140), 100);
  assert.deepEqual(JSON.parse(JSON.stringify(model.layoutForWidth(20))), {
    width: 20,
    jawSpacing: 14,
    insertionDepth: 3,
    boardLeft: 80,
    boardRight: 100,
    leftInner: 83,
    rightInner: 97,
    leftOuter: 51,
    rightOuter: 129,
    leftPivot: 71,
    rightPivot: 109
  });
  assert.deepEqual(JSON.parse(JSON.stringify(model.layoutForWidth(100))), {
    width: 100,
    jawSpacing: 94,
    insertionDepth: 3,
    boardLeft: 40,
    boardRight: 140,
    leftInner: 43,
    rightInner: 137,
    leftOuter: 11,
    rightOuter: 169,
    leftPivot: 31,
    rightPivot: 149
  });
  assert.equal(model.channelForAwg(18).halfWidth, 0.72);
  assert.equal(model.channelForAwg(26).depth, 0.6);
  const frames = model.demoPlan();
  assert.equal(frames.length, 6);
  assert.ok(frames.every((frame) => frame.t >= 0 && frame.t < 30));
  assert.ok(frames.some((frame) => frame.width === 20));
  assert.ok(frames.some((frame) => frame.width === 100));
  assert.deepEqual([...new Set(frames.map((frame) => frame.awg))], [18, 20, 22, 24, 26]);
  const proof = model.buildProofText({ width: 60, awg: 22, locked: false });
  assert.match(proof, /60 mm physical PCB width gives 54\.0 mm jaw spacing/);
  assert.match(proof, /Each board edge inserts 3\.0 mm/);
  assert.match(proof, /not a printed-part result/);
});

test("HTML and JavaScript are offline, accessible, and use explicit button types", () => {
  const html = readText("index.html");
  const js = readText("app.js");
  const css = readText("styles.css");
  const socialTags = [
    '<meta property="og:title" content="SolderGrip 3D">',
    '<meta property="og:description" content="Zero-hardware print-flat soldering jig with CAD-checked clearances, depth stops, wire channels, and an offline companion.">',
    '<meta property="og:url" content="https://aariv.xyz/solderjig-3d/">',
    '<meta property="og:image" content="https://aariv.xyz/solderjig-3d/docs/og-preview.png">',
    '<meta property="og:image:width" content="1200">',
    '<meta property="og:image:height" content="630">',
    '<meta property="og:image:alt" content="CAD render social preview of the SolderGrip 3D soldering jig with key design numbers.">',
    '<meta name="twitter:card" content="summary_large_image">',
    '<meta name="twitter:image" content="https://aariv.xyz/solderjig-3d/docs/og-preview.png">',
    '<meta name="twitter:image:alt" content="CAD render social preview of the SolderGrip 3D soldering jig with key design numbers.">',
  ];
  for (const tag of socialTags) {
    assert.ok(html.includes(tag), "missing social metadata: " + tag);
  }
  const social = fs.readFileSync(path.join(root, "docs/og-preview.png"));
  assert.equal(social.subarray(1, 4).toString("ascii"), "PNG", "social preview is not a PNG");
  assert.equal(social.readUInt32BE(16), 1200, "social preview width is not 1200");
  assert.equal(social.readUInt32BE(20), 630, "social preview height is not 630");
  assert.ok(social.length > 100000, "social preview is unexpectedly small");
  assert.ok(social.includes(Buffer.from("CAD RENDER - NOT A PRINTED PART PHOTO", "ascii")), "social preview lacks the honesty label metadata");
  assert.match(html, /aria-live="polite"/);
  assert.match(html, /Run 30s judge demo/);
  const htmlWithoutSocialMeta = html
    .split("\n")
    .filter((line) => !/^\s*<meta\s+(?:property="og:[^"]+"|name="twitter:[^"]+")[^>]*>\s*$/.test(line))
    .filter((line) => !/^\s*<link rel="canonical" href="https:\/\/aariv\.xyz\/solderjig-3d\/" \/>\s*$/.test(line))
    .join("\n");
  assert.ok(!/https?:\/\//.test(htmlWithoutSocialMeta + js + css), "companion uses a network URL outside social metadata");
  assert.ok(!/fetch\s*\(|XMLHttpRequest|import\s*\(/.test(js), "companion performs network or dynamic module work");
  const buttonTags = [...html.matchAll(/<button\b[^>]*>/g)].map((match) => match[0]);
  assert.ok(buttonTags.length >= 7, "expected demo, reset, lock, and five gauge buttons");
  assert.ok(buttonTags.every((tag) => /type="button"/.test(tag)), "every button needs explicit type=button");
  assert.ok(!/<script\b[^>]*type="module"/.test(html), "file-scheme module loading is not required");
  assert.match(html, /<script src="app\.js"><\/script>/);
});

test("documentation is honest, ASCII only, private, and keeps dollar amounts in backticks", () => {
  const pack = readText("MAKERWORLD_UPLOAD_PACK.md");
  const readme = readText("README.md");
  for (const index of [1, 2, 3]) {
    assert.match(pack, new RegExp("\\[INSERT REAL PRINTED PHOTO " + index + "\\]"));
  }
  assert.match(pack, /do not publish until/i);
  assert.match(readme + pack, /No physical print result is claimed|no physical print result is claimed/);
  assert.ok(!/print test passed|printed and tested|verified on my printer|measured printed accuracy/i.test(readme + pack));
  const textFiles = [
    "README.md", "MAKERWORLD_UPLOAD_PACK.md", "PRODUCT.md", "index.html", "styles.css", "app.js",
    "package.json", "tests/verify_soldergrip.mjs", "cad/generate_soldergrip.py", "cad/check_soldergrip_motion.py", "cad/render_cad.py", "cad/annotate_cad_renders.py", "cad/dimensions.json"
  ];
  for (const file of textFiles) {
    const text = readText(file);
    assert.ok(/^[\x00-\x7F]*$/.test(text), file + " contains non-ASCII text");
    assert.ok(!/\/Users\/|home\/|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/.test(text), file + " leaks a path or email");
  }
  for (const file of ["README.md", "MAKERWORLD_UPLOAD_PACK.md", "PRODUCT.md"]) {
    for (const line of readText(file).split("\n")) {
      for (let index = 0; index < line.length; index += 1) {
        if (line[index] === "$" && /\d/.test(line[index + 1] ?? "")) {
          assert.equal(line[index - 1], "`", file + " has an unbackticked dollar amount: " + line);
        }
      }
    }
  }
});

test("package test command is exactly the required offline node test", () => {
  const pkg = JSON.parse(readText("package.json"));
  assert.equal(pkg.scripts.test, "node --test tests/verify_soldergrip.mjs");
});
