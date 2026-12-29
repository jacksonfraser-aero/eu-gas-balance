const MAP_T0 = Date.UTC(2024, 10, 1);
const TRAIL_MIN = 3 * 24 * 60;
const STALE_MIN = 6 * 60;
const STEP_MIN = 120;
const RECENT_MIN = 2 * 24 * 60;
const STATE_COLOR = ["match", ["get", "state"], 1, "#338ced", 0, "#b0b0b0", "#5a5a5a"];
const GATE = [[12.3, 54.3], [12.3, 55.5], [13.0, 55.5], [13.0, 56.4]];
const WINTERS = [["2024-25", "2024-11-01", "2025-04-01"], ["2025-26", "2025-11-01", "2026-04-01"], ["2026-27", "2026-10-01", null]];

const toMin = s => (Date.parse(s + "T00:00:00Z") - MAP_T0) / 60000;
const fmtTime = t => d3.utcFormat("%-d %b %Y, %H:%M")(new Date(MAP_T0 + t * 60000));
const fc = features => ({type: "FeatureCollection", features});

let S, fleet = [], map, span = [0, 0], playing = false;
const timeInput = document.getElementById("time");
const winterSel = document.getElementById("winter");
const playBtn = document.getElementById("play");

function prep() {
  fleet = S.ships.map(s => {
    const o = {mmsi: s.mmsi, name: s.name, t: [], x: [], y: [], k: [], seg: []};
    s.segments.forEach((pts, j) => pts.forEach(p => {
      o.t.push(p[0]); o.x.push(p[1]); o.y.push(p[2]); o.k.push(p[3]); o.seg.push(j);
    }));
    return o;
  });
}

function frame(t) {
  const pts = [], trails = [];
  const add = (run, k) => {
    if (run.length > 1) trails.push({type: "Feature", properties: {state: k}, geometry: {type: "LineString", coordinates: run}});
  };
  for (const s of fleet) {
    const i = d3.bisectRight(s.t, t) - 1;
    if (i < 0 || t - s.t[i] > STALE_MIN) continue;
    pts.push({type: "Feature", properties: {mmsi: s.mmsi, name: s.name, state: s.k[i]},
      geometry: {type: "Point", coordinates: [s.x[i], s.y[i]]}});
    const j0 = d3.bisectLeft(s.t, t - TRAIL_MIN);
    let run = [[s.x[j0], s.y[j0]]];
    for (let j = j0 + 1; j <= i; j++) {
      const p = [s.x[j], s.y[j]];
      if (s.seg[j] !== s.seg[j - 1]) { add(run, s.k[j - 1]); run = [p]; }
      else if (s.k[j] !== s.k[j - 1]) { run.push(p); add(run, s.k[j - 1]); run = [p]; }
      else run.push(p);
    }
    add(run, s.k[i]);
  }
  map.getSource("trails").setData(fc(trails));
  map.getSource("ships").setData(fc(pts));

  const recent = {};
  for (const u of S.unloadings) if (u.t <= t && u.t > t - RECENT_MIN) recent[u.terminal] = (recent[u.terminal] || 0) + u.gwh;
  map.getSource("terminals").setData(fc(Object.entries(S.terminals).map(([c, v]) => ({
    type: "Feature", properties: {gwh: recent[c] || 0}, geometry: {type: "Point", coordinates: [v.lon, v.lat]}}))));
  stats(t, pts.length);
}

function stats(t, n) {
  const imp = S.passages.filter(p => p.flow === "import" && p.t >= span[0] && p.t <= t);
  const unl = S.unloadings.filter(u => u.t >= span[0] && u.t <= t);
  const twh = a => (d3.sum(a, d => d.cargo_gwh ?? d.gwh) / 1000).toFixed(1);
  const row = (k, v) => `<div class="row"><span class="k">${k}</span><span>${v}</span></div>`;
  document.getElementById("stats").innerHTML =
    `<div class="k">${fmtTime(t)}</div>` +
    row("Carriers in view", n) +
    row("Laden imports through the gate, incl. Germany", `${imp.length} (${twh(imp)} TWh)`) +
    row("Terminal unloadings, PL LT FI", `${unl.length} (${twh(unl)} TWh)`) +
    `<div class="legend"><span><i style="background:#338ced"></i>Laden</span>` +
    `<span><i style="background:#b0b0b0"></i>In ballast</span>` +
    `<span><i style="background:#5a5a5a"></i>Draught unknown</span>` +
    `<span><i style="background:#efefef"></i>Terminal</span></div>`;
}

function setTime(t) {
  timeInput.value = t;
  frame(t);
}

function setWinter(i) {
  const [, a, b] = WINTERS[i];
  span = [toMin(a), b ? toMin(b) : d3.max(fleet, s => s.t[s.t.length - 1])];
  timeInput.min = span[0];
  timeInput.max = span[1];
  setTime(span[0]);
}

function stopPlay() {
  playing = false;
  playBtn.textContent = "Play";
}

function tick() {
  if (!playing) return;
  const t = Math.min(+timeInput.value + STEP_MIN, span[1]);
  setTime(t);
  if (t >= span[1]) return stopPlay();
  requestAnimationFrame(tick);
}

d3.json("data/ships.json").then(data => {
  S = data;
  prep();
    map = new maplibregl.Map({
    container: "map",
    style: "https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json",
    bounds: [[3, 53], [31, 66]],
    fitBoundsOptions: {padding: 20},
    renderWorldCopies: false,
    minZoom: 3,
    attributionControl: {compact: true},
  });
  map.addControl(new maplibregl.NavigationControl({showCompass: false}), "top-right");

  map.on("load", () => {
    map.addSource("gate", {type: "geojson", data: fc([{type: "Feature", properties: {}, geometry: {type: "LineString", coordinates: GATE}}])});
    map.addSource("trails", {type: "geojson", data: fc([])});
    map.addSource("ships", {type: "geojson", data: fc([])});
    map.addSource("terminals", {type: "geojson", data: fc([])});
    map.addLayer({id: "gate", type: "line", source: "gate", paint: {"line-color": "#9c9c9c", "line-width": 1.5, "line-dasharray": [2, 2]}});
    map.addLayer({id: "trails", type: "line", source: "trails", paint: {"line-color": STATE_COLOR, "line-width": 1.5, "line-opacity": 0.5}});
    map.addLayer({id: "terminals", type: "circle", source: "terminals", paint: {
      "circle-radius": ["+", 5, ["min", 14, ["/", ["get", "gwh"], 80]]],
      "circle-color": "#efefef", "circle-opacity": 0.85, "circle-stroke-color": "#191919", "circle-stroke-width": 2}});
    map.addLayer({id: "ships", type: "circle", source: "ships", paint: {
      "circle-radius": 5, "circle-color": STATE_COLOR, "circle-stroke-color": "#191919", "circle-stroke-width": 2}});

    const labels = [...Object.values(S.terminals).map(v => [v.name, v.lon, v.lat]), ["Gate", GATE[3][0], GATE[3][1]]];
    for (const [name, lon, lat] of labels) {
      const el = document.createElement("div");
      el.className = "term";
      el.textContent = name;
      new maplibregl.Marker({element: el, anchor: "left", offset: [12, 0]}).setLngLat([lon, lat]).addTo(map);
    }

    map.on("mouseenter", "ships", () => { map.getCanvas().style.cursor = "pointer"; });
    map.on("mouseleave", "ships", () => { map.getCanvas().style.cursor = ""; });
    map.on("click", "ships", e => {
      const f = e.features[0].properties;
      const n = S.passages.filter(p => p.mmsi === f.mmsi && p.flow === "import").length;
      const status = f.state === 1 ? "Laden" : f.state === 0 ? "In ballast" : "Draught unknown";
      new maplibregl.Popup({closeButton: false}).setLngLat(e.lngLat)
        .setHTML(`<b>${f.name}</b><br>MMSI ${f.mmsi}<br>${status}<br>Baltic imports in data: ${n}`).addTo(map);
    });

    winterSel.innerHTML = WINTERS.map((w, i) => `<option value="${i}">${w[0]}</option>`).join("");
    winterSel.value = WINTERS.length - 1;
    winterSel.addEventListener("change", () => { stopPlay(); setWinter(+winterSel.value); });
    timeInput.addEventListener("input", () => frame(+timeInput.value));
    playBtn.addEventListener("click", () => {
      if (playing) return stopPlay();
      if (+timeInput.value >= span[1]) setTime(span[0]);
      playing = true;
      playBtn.textContent = "Pause";
      requestAnimationFrame(tick);
    });
    setWinter(WINTERS.length - 1);
  });
});