(function () {
  "use strict";

  var RAIL_LENGTH = 180;
  var RAIL_CENTER_X = 90;
  var CARRIAGE_LENGTH = 32;
  var PIVOT_OFFSET = 12;
  var EDGE_INSERTION_DEPTH = 3;
  var MIN_WIDTH = 20;
  var MAX_WIDTH = 100;
  var DEMO_DURATION_MS = 30000;

  var WIRE_CHANNELS = [
    { awg: 18, wireDiameter: 1.024, x: 9, halfWidth: 0.72, depth: 0.86 },
    { awg: 20, wireDiameter: 0.812, x: 15, halfWidth: 0.62, depth: 0.74 },
    { awg: 22, wireDiameter: 0.644, x: 21, halfWidth: 0.6, depth: 0.64 },
    { awg: 24, wireDiameter: 0.511, x: 27, halfWidth: 0.6, depth: 0.6 },
    { awg: 26, wireDiameter: 0.405, x: 33, halfWidth: 0.6, depth: 0.6 }
  ];

  var DEMO_FRAMES = [
    { t: 0, width: 20, awg: 18, locked: false, note: "A 20 mm narrow board spans the closest jaw setting." },
    { t: 5, width: 60, awg: 20, locked: false, note: "The carriages slide apart to the 60 mm reference setting." },
    { t: 10, width: 100, awg: 22, locked: false, note: "The 100 mm wide setting still keeps both carriages on the 180 mm rail." },
    { t: 15, width: 100, awg: 22, locked: true, note: "The depth-stop teeth rotate into both PCB edge channels." },
    { t: 20, width: 44, awg: 24, locked: true, note: "The 24 AWG groove is the finer wire channel in the fourth position." },
    { t: 25, width: 80, awg: 26, locked: true, note: "The 26 AWG groove is the smallest channel and the demo ends with the depth stops engaged." }
  ];

  function clampWidth(value) {
    var number = Number(value);
    if (!Number.isFinite(number)) {
      return 60;
    }
    return Math.min(MAX_WIDTH, Math.max(MIN_WIDTH, Math.round(number)));
  }

  function layoutForWidth(widthValue) {
    var width = clampWidth(widthValue);
    var jawSpacing = width - 2 * EDGE_INSERTION_DEPTH;
    var leftInner = RAIL_CENTER_X - jawSpacing / 2;
    var rightInner = RAIL_CENTER_X + jawSpacing / 2;
    return {
      width: width,
      jawSpacing: jawSpacing,
      insertionDepth: EDGE_INSERTION_DEPTH,
      boardLeft: leftInner - EDGE_INSERTION_DEPTH,
      boardRight: rightInner + EDGE_INSERTION_DEPTH,
      leftInner: leftInner,
      rightInner: rightInner,
      leftOuter: leftInner - CARRIAGE_LENGTH,
      rightOuter: rightInner + CARRIAGE_LENGTH,
      leftPivot: leftInner - PIVOT_OFFSET,
      rightPivot: rightInner + PIVOT_OFFSET
    };
  }

  function channelForAwg(awgValue) {
    var awg = Number(awgValue);
    for (var index = 0; index < WIRE_CHANNELS.length; index += 1) {
      if (WIRE_CHANNELS[index].awg === awg) {
        return WIRE_CHANNELS[index];
      }
    }
    return WIRE_CHANNELS[2];
  }

  function demoPlan() {
    return DEMO_FRAMES.map(function (frame) {
      return {
        t: frame.t,
        width: frame.width,
        awg: frame.awg,
        locked: frame.locked,
        note: frame.note
      };
    });
  }

  function formatMm(value, digits) {
    return Number(value).toFixed(digits === undefined ? 1 : digits);
  }

  function buildProofText(state) {
    var layout = layoutForWidth(state.width);
    var channel = channelForAwg(state.awg);
    var lockText = state.locked ? "engaged as 3 mm insertion-depth stops" : "disengaged with the teeth clear of the edge channels";
    return "Nominal CAD state. " +
      layout.width + " mm physical PCB width gives " + formatMm(layout.jawSpacing) + " mm jaw spacing, with inner faces at " + formatMm(layout.leftInner) + " mm and " + formatMm(layout.rightInner) + " mm. " +
      "Each board edge inserts " + formatMm(layout.insertionDepth) + " mm beyond its jaw face. " +
      channel.awg + " AWG uses a " + formatMm(channel.halfWidth * 2, 2) + " mm V opening. " +
      "Both depth-stop levers are " + lockText + ". They do not lock the PCB. This is geometry validation only, not a printed-part result.";
  }

  function api() {
    return {
      RAIL_LENGTH: RAIL_LENGTH,
      CARRIAGE_LENGTH: CARRIAGE_LENGTH,
      PIVOT_OFFSET: PIVOT_OFFSET,
      MIN_WIDTH: MIN_WIDTH,
      MAX_WIDTH: MAX_WIDTH,
      DEMO_DURATION_MS: DEMO_DURATION_MS,
      WIRE_CHANNELS: WIRE_CHANNELS.slice(),
      clampWidth: clampWidth,
      layoutForWidth: layoutForWidth,
      channelForAwg: channelForAwg,
      demoPlan: demoPlan,
      buildProofText: buildProofText
    };
  }

  globalThis.SolderGripModel = api();

  if (typeof document === "undefined") {
    return;
  }

  var state = {
    width: 60,
    awg: 22,
    locked: false,
    demoTimer: null,
    demoStart: 0,
    demoFrameIndex: -1
  };

  var els = {
    widthInput: document.getElementById("widthInput"),
    widthOutput: document.getElementById("widthOutput"),
    gaugeButtons: Array.prototype.slice.call(document.querySelectorAll(".gauge-button")),
    lockButton: document.getElementById("lockButton"),
    demoButton: document.getElementById("demoButton"),
    resetButton: document.getElementById("resetButton"),
    demoProgress: document.getElementById("demoProgress"),
    demoTime: document.getElementById("demoTime"),
    proofCard: document.getElementById("proofCard"),
    jawFacesData: document.getElementById("jawFacesData"),
    carriageEndsData: document.getElementById("carriageEndsData"),
    wireData: document.getElementById("wireData"),
    camData: document.getElementById("camData"),
    railLayer: document.getElementById("railLayer"),
    wireLayer: document.getElementById("wireLayer"),
    pcbLayer: document.getElementById("pcbLayer"),
    jawLayer: document.getElementById("jawLayer"),
    leverLayer: document.getElementById("leverLayer"),
    dimensionLayer: document.getElementById("dimensionLayer"),
    detailLayer: document.getElementById("detailLayer")
  };

  function sx(mm) {
    return 70 + mm * 4.1;
  }

  function sy(mm) {
    return 55 + mm * 3.1;
  }

  function n(value) {
    return Math.round(value * 100) / 100;
  }

  function attrs(values) {
    return Object.keys(values).map(function (key) {
      return key + "=\"" + values[key] + "\"";
    }).join(" ");
  }

  function el(name, values, text) {
    var markup = "<" + name + " " + attrs(values) + ">";
    if (text !== undefined) {
      markup += text + "</" + name + ">";
    } else {
      markup += "</" + name + ">";
    }
    return markup;
  }

  function railOutlineMarkup() {
    var outline = [
      [0, 6], [5, 0], [36, 0], [44, 6], [136, 6], [144, 0], [175, 0], [180, 6],
      [180, 58], [175, 64], [144, 64], [136, 58], [44, 58], [36, 64], [5, 64], [0, 58]
    ];
    var points = outline.map(function (point) {
      return n(sx(point[0])) + "," + n(sy(point[1]));
    }).join(" ");
    return el("polygon", { class: "rail-body", points: points });
  }

  function renderRail() {
    var mouthY0 = sy(28);
    var mouthY1 = sy(36);
    var floorY0 = sy(26);
    var floorY1 = sy(38);
    var markup = railOutlineMarkup();
    markup += el("rect", {
      class: "rail-end",
      x: n(sx(5)), y: n(sy(2)), width: n(sx(36) - sx(5)), height: n(sy(62) - sy(2)), rx: 8
    });
    markup += el("rect", {
      class: "rail-end",
      x: n(sx(144)), y: n(sy(2)), width: n(sx(175) - sx(144)), height: n(sy(62) - sy(2)), rx: 8
    });
    markup += el("rect", {
      class: "dovetail-groove",
      x: n(sx(0)), y: n(floorY0), width: n(sx(RAIL_LENGTH) - sx(0)), height: n(floorY1 - floorY0), rx: 5
    });
    markup += el("rect", {
      class: "dovetail-groove",
      x: n(sx(0)), y: n(mouthY0), width: n(sx(RAIL_LENGTH) - sx(0)), height: n(mouthY1 - mouthY0), rx: 3
    });
    els.railLayer.innerHTML = markup;
  }

  function renderWireChannels() {
    var markup = "";
    WIRE_CHANNELS.forEach(function (channel) {
      var selected = channel.awg === state.awg;
      var x = sx(channel.x);
      markup += el("line", {
        class: "wire-channel" + (selected ? " wire-channel-selected" : ""),
        x1: n(x), y1: n(sy(1)), x2: n(x), y2: n(sy(18.5)),
        "data-awg": channel.awg
      });
      markup += el("text", {
        class: "wire-label",
        x: n(x), y: n(sy(23.3))
      }, String(channel.awg));
    });
    els.wireLayer.innerHTML = markup;
  }

  function renderPcb(layout) {
    var y0 = sy(31.2);
    var y1 = sy(32.8);
    var markup = el("rect", {
      class: "pcb-body",
      x: n(sx(layout.boardLeft)), y: n(y0),
      width: n(sx(layout.boardRight) - sx(layout.boardLeft)), height: n(y1 - y0), rx: 2
    });
    markup += el("line", {
      class: "pcb-edge-line",
      x1: n(sx(layout.boardLeft)), y1: n(y0 - 5), x2: n(sx(layout.boardLeft)), y2: n(y1 + 5)
    });
    markup += el("line", {
      class: "pcb-edge-line",
      x1: n(sx(layout.boardRight)), y1: n(y0 - 5), x2: n(sx(layout.boardRight)), y2: n(y1 + 5)
    });
    els.pcbLayer.innerHTML = markup;
  }

  function carriageMarkup(side, layout) {
    var isLeft = side === "left";
    var inner = isLeft ? layout.leftInner : layout.rightInner;
    var outer = isLeft ? layout.leftOuter : layout.rightOuter;
    var x0 = sx(Math.min(inner, outer));
    var x1 = sx(Math.max(inner, outer));
    var spineY0 = sy(28.275);
    var spineY1 = sy(35.725);
    var headY0 = sy(26);
    var headY1 = sy(38);
    var slotY0 = sy(32 - 4.3 / 2);
    var slotY1 = sy(32 + 4.3 / 2);
    var headX0 = isLeft ? sx(inner - 15) : sx(inner);
    var headX1 = isLeft ? sx(inner) : sx(inner + 15);
    var slotX0 = isLeft ? sx(inner - 6) : sx(inner);
    var slotX1 = isLeft ? sx(inner) : sx(inner + 6);
    var fingerA = isLeft ? inner - 5.8 : inner + 5.8;
    var markup = "";

    markup += el("rect", {
      class: "jaw-body",
      x: n(x0), y: n(spineY0), width: n(x1 - x0), height: n(spineY1 - spineY0), rx: 4
    });
    markup += el("rect", {
      class: "jaw-body",
      x: n(Math.min(headX0, headX1)), y: n(headY0), width: n(Math.abs(headX1 - headX0)), height: n(headY1 - headY0), rx: 4
    });
    markup += el("rect", {
      class: "jaw-slot",
      x: n(Math.min(slotX0, slotX1)), y: n(slotY0), width: n(Math.abs(slotX1 - slotX0)), height: n(slotY1 - slotY0), rx: 2
    });
    markup += el("line", {
      class: "flex-finger",
      x1: n(sx(inner)), y1: n(slotY0), x2: n(sx(fingerA)), y2: n(slotY0)
    });
    markup += el("line", {
      class: "flex-finger",
      x1: n(sx(inner)), y1: n(slotY1), x2: n(sx(fingerA)), y2: n(slotY1)
    });
    return markup;
  }

  function renderJaws(layout) {
    var markup = carriageMarkup("left", layout) + carriageMarkup("right", layout);
    [layout.leftPivot, layout.rightPivot].forEach(function (pivot) {
      markup += el("circle", {
        class: "pivot-post", cx: n(sx(pivot)), cy: n(sy(32)), r: 10
      });
    });
    els.jawLayer.innerHTML = markup;
  }

  function leverMarkup(side, layout) {
    var isLeft = side === "left";
    var pivot = isLeft ? layout.leftPivot : layout.rightPivot;
    var angle = state.locked ? (isLeft ? -90 : 90) : (isLeft ? 0 : 180);
    var transform = "translate(" + n(sx(pivot)) + " " + n(sy(32)) + ") rotate(" + angle + ")";
    var markup = "<g transform=\"" + transform + "\">";
    markup += el("circle", { class: "lever-plate", cx: -8, cy: 0, r: 34 });
    markup += el("rect", { class: "lever-plate", x: 5, y: -12, width: 126, height: 24, rx: 12 });
    markup += el("rect", { class: "lever-tooth", x: -49, y: -5, width: 18, height: 10, rx: 3 });
    markup += el("circle", { class: "pivot-post", cx: 0, cy: 0, r: 8 });
    markup += "</g>";
    return markup;
  }

  function renderLevers(layout) {
    els.leverLayer.innerHTML = leverMarkup("left", layout) + leverMarkup("right", layout);
  }

  function renderDimensions(layout) {
    var y = 282;
    var x0 = sx(layout.boardLeft);
    var x1 = sx(layout.boardRight);
    var mid = (x0 + x1) / 2;
    var markup = el("line", {
      class: "dimension-line", x1: n(x0), y1: y, x2: n(x1), y2: y
    });
    markup += el("text", {
      class: "dimension-text", x: n(mid), y: y - 9, "text-anchor": "middle"
    }, layout.width + " mm physical PCB width");
    els.dimensionLayer.innerHTML = markup;
  }

  function renderDetails() {
    var channel = channelForAwg(state.awg);
    var opening = formatMm(channel.halfWidth * 2, 2);
    var depth = formatMm(channel.depth, 2);
    var wire = formatMm(channel.wireDiameter, 3);
    var markup = "";

    markup += el("rect", { class: "detail-box", x: 58, y: 318, width: 382, height: 166, rx: 14 });
    markup += el("text", { class: "detail-title", x: 78, y: 346 }, "Compliant PCB edge grip");
    markup += el("text", { class: "detail-copy", x: 78, y: 368 }, "Open channel 4.3 mm. Relaxed pad gap 1.5 mm.");
    markup += el("text", { class: "detail-copy", x: 78, y: 386 }, "Twin printed flex fingers share the 0.1 mm design preload.");
    markup += "<g transform=\"translate(84 404)\">";
    markup += el("rect", { x: 0, y: 24, width: 250, height: 20, rx: 5, fill: "rgba(255,173,102,0.24)", stroke: "#ffbe7d" });
    markup += el("rect", { x: 0, y: 72, width: 250, height: 20, rx: 5, fill: "rgba(255,173,102,0.24)", stroke: "#ffbe7d" });
    markup += el("rect", { x: 62, y: 50, width: 126, height: 15, rx: 3, fill: "#07101a", stroke: "#ffe0ba" });
    markup += el("rect", { x: 92, y: 47, width: 66, height: 21, rx: 2, fill: "rgba(53,215,139,0.78)" });
    markup += el("text", { class: "detail-copy", x: 202, y: 61 }, "1.6 mm PCB");
    markup += "</g>";

    markup += el("rect", { class: "detail-box", x: 470, y: 318, width: 382, height: 166, rx: 14 });
    markup += el("text", { class: "detail-title", x: 490, y: 346 }, channel.awg + " AWG tinning channel");
    markup += el("text", { class: "detail-copy", x: 490, y: 368 }, opening + " mm opening, " + depth + " mm deep V channel.");
    markup += el("text", { class: "detail-copy", x: 490, y: 386 }, "Reference solid wire diameter " + wire + " mm.");
    markup += "<g transform=\"translate(512 410)\">";
    markup += el("path", { d: "M 0 0 L 82 62 L 164 0", fill: "none", stroke: "#ffad66", "stroke-width": 7, "stroke-linecap": "round", "stroke-linejoin": "round" });
    markup += el("circle", { cx: 82, cy: 35, r: 24, fill: "rgba(230,240,248,0.82)", stroke: "#ffffff", "stroke-width": 2 });
    markup += el("text", { class: "detail-copy", x: 184, y: 31 }, "wire sits proud");
    markup += el("text", { class: "detail-copy", x: 184, y: 50 }, "for iron access");
    markup += "</g>";

    els.detailLayer.innerHTML = markup;
  }

  function render() {
    var layout = layoutForWidth(state.width);
    renderRail();
    renderWireChannels();
    renderPcb(layout);
    renderJaws(layout);
    renderLevers(layout);
    renderDimensions(layout);
    renderDetails();

    els.widthInput.value = String(layout.width);
    els.widthOutput.value = layout.width + " mm";
    els.widthOutput.textContent = layout.width + " mm";
    els.jawFacesData.textContent = formatMm(layout.leftInner) + " / " + formatMm(layout.rightInner) + " mm";
    els.carriageEndsData.textContent = formatMm(layout.leftOuter) + " / " + formatMm(layout.rightOuter) + " mm";
    var channel = channelForAwg(state.awg);
    els.wireData.textContent = channel.awg + " AWG, " + formatMm(channel.halfWidth * 2, 2) + " mm opening";
    els.camData.textContent = state.locked ? "Engaged" : "Disengaged";
    els.lockButton.setAttribute("aria-pressed", state.locked ? "true" : "false");
    els.lockButton.textContent = state.locked ? "Disengage both depth stops" : "Engage both depth stops";
    els.gaugeButtons.forEach(function (button) {
      var selected = Number(button.getAttribute("data-awg")) === state.awg;
      button.classList.toggle("is-selected", selected);
      button.setAttribute("aria-pressed", selected ? "true" : "false");
    });
    els.proofCard.textContent = buildProofText(state);
  }

  function stopDemo() {
    if (state.demoTimer !== null) {
      window.clearInterval(state.demoTimer);
      state.demoTimer = null;
    }
    els.demoButton.disabled = false;
    els.demoButton.textContent = "Run 30s judge demo";
  }

  function applyDemoFrame(frame) {
    state.width = frame.width;
    state.awg = frame.awg;
    state.locked = frame.locked;
    state.demoFrameIndex = DEMO_FRAMES.indexOf(frame);
    render();
    els.proofCard.textContent = frame.note + " " + buildProofText(state);
  }

  function runDemo() {
    stopDemo();
    state.demoFrameIndex = -1;
    state.demoStart = performance.now();
    els.demoButton.disabled = true;
    els.demoButton.textContent = "Demo running";
    els.demoProgress.value = 0;
    els.demoTime.textContent = "0.0s";

    state.demoTimer = window.setInterval(function () {
      var elapsedMs = performance.now() - state.demoStart;
      var elapsed = Math.min(DEMO_DURATION_MS, elapsedMs) / 1000;
      els.demoProgress.value = elapsed;
      els.demoTime.textContent = elapsed.toFixed(1) + "s";
      var active = DEMO_FRAMES[0];
      for (var index = 0; index < DEMO_FRAMES.length; index += 1) {
        if (elapsed >= DEMO_FRAMES[index].t) {
          active = DEMO_FRAMES[index];
        }
      }
      if (DEMO_FRAMES.indexOf(active) !== state.demoFrameIndex) {
        applyDemoFrame(active);
      }
      if (elapsedMs >= DEMO_DURATION_MS) {
        stopDemo();
        els.demoProgress.value = 30;
        els.demoTime.textContent = "30.0s";
        els.proofCard.textContent = "Demo complete. " + buildProofText(state);
      }
    }, 80);
  }

  els.widthInput.addEventListener("input", function () {
    stopDemo();
    state.width = clampWidth(els.widthInput.value);
    render();
  });

  els.gaugeButtons.forEach(function (button) {
    button.addEventListener("click", function () {
      stopDemo();
      state.awg = Number(button.getAttribute("data-awg"));
      render();
    });
  });

  els.lockButton.addEventListener("click", function () {
    stopDemo();
    state.locked = !state.locked;
    render();
  });

  els.demoButton.addEventListener("click", runDemo);

  els.resetButton.addEventListener("click", function () {
    stopDemo();
    state.width = 60;
    state.awg = 22;
    state.locked = false;
    els.demoProgress.value = 0;
    els.demoTime.textContent = "0.0s";
    render();
  });

  render();
})();
