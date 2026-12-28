const CARGO_TWH = 1.1;
const W = 1100, H = 480, M = {t: 20, r: 220, b: 36, l: 52};
const parse = d3.utcParse("%Y-%m-%d");
const key = d3.utcFormat("%Y-%m-%d");
const fmtDate = d3.utcFormat("%-d %b %Y");
const pct = v => v.toFixed(1) + "%";
const season = yr => `${yr}-${String((+yr + 1) % 100).padStart(2, "0")}`;

let D, dates, x, y, state, defaultYear;
const g = {};
const lngInput = document.getElementById("lng");
const yearSel = document.getElementById("year");
const tip = document.getElementById("tip");

function simulate(wy, lng) {
  const b = D.beta;
  let s = D.storage;
  const out = [100 * s / D.capacity];
  for (let i = 0; i < D.days.length; i++) {
    const w = b.hdd * wy.hdd[i] + b.hdd_prev * wy.hdd_prev[i] + b.wind * wy.wind[i]
      + b.weekend * D.weekend[i] + b.holiday * D.holiday[i]
      + b.full_pct * 100 * s / D.capacity + b.lng * lng
      + (b["m" + D.month[i]] || 0) + D.level;
    s -= w;
    out.push(100 * s / D.capacity);
  }
  return out;
}

function quantile(arr, p) {
  const s = [...arr].sort((a, b) => a - b);
  const h = (s.length - 1) * p, lo = Math.floor(h);
  return s[lo] + (s[Math.min(lo + 1, s.length - 1)] - s[lo]) * (h - lo);
}

function compute(lng) {
  const paths = {};
  for (const [yr, wy] of Object.entries(D.weather_years)) paths[yr] = simulate(wy, lng);
  const all = Object.values(paths);
  const q = {p10: [], p50: [], p90: []};
  for (let i = 0; i < dates.length; i++) {
    const col = all.map(p => p[i]);
    q.p10.push(quantile(col, 0.1));
    q.p50.push(quantile(col, 0.5));
    q.p90.push(quantile(col, 0.9));
  }
  return {paths, q};
}

function kpi(id, v) {
  document.getElementById(id).innerHTML = `${pct(v)}<span class="twh">${Math.round(v * D.capacity / 100)} TWh</span>`;
}

function setup() {
  const svg = d3.select("#chart").append("svg").attr("viewBox", `0 0 ${W} ${H}`);
  x = d3.scaleUtc().domain([parse(D.this_winter.days[0]), dates[dates.length - 1]]).range([M.l, W - M.r]);
  const top = Math.ceil(Math.max(...D.this_winter.pct, ...D.last_winter.pct) / 10) * 10;
  y = d3.scaleLinear().domain([0, top]).range([H - M.b, M.t]);

  svg.append("g").attr("class", "grid").selectAll("line").data(y.ticks(top / 10)).join("line")
    .attr("x1", M.l).attr("x2", W - M.r).attr("y1", d => y(d)).attr("y2", d => y(d));
  svg.append("g").attr("class", "axis").attr("transform", `translate(0,${H - M.b})`)
    .call(d3.axisBottom(x).ticks(d3.utcMonth.every(1)).tickFormat(d3.utcFormat("%-d %b")).tickSizeOuter(0));
  svg.append("g").attr("class", "axis").attr("transform", `translate(${M.l},0)`)
    .call(d3.axisLeft(y).ticks(top / 10).tickFormat(d => d + "%").tickSizeOuter(0));

  const hist = Object.entries(D.end_march_history);
  const rec = hist.reduce((a, b) => (b[1] < a[1] ? b : a));
  svg.append("line").attr("x1", M.l).attr("x2", W - M.r).attr("y1", y(rec[1])).attr("y2", y(rec[1]))
    .attr("stroke", "#9c9c9c").attr("stroke-dasharray", "4 3");
  svg.append("text").attr("x", M.l + 8).attr("y", y(rec[1]) - 6).attr("fill", "#9c9c9c").attr("font-size", 11)
    .text(`Lowest end-March, ${hist[0][0]}-${hist.at(-1)[0]}: ${pct(rec[1])} (${rec[0]})`);

  const xa = x(dates[0]);
  svg.append("line").attr("x1", xa).attr("x2", xa).attr("y1", M.t).attr("y2", H - M.b).attr("stroke", "#383838");
  svg.append("text").attr("x", xa + 6).attr("y", M.t + 10).attr("fill", "#9c9c9c").attr("font-size", 11).text("Forecast");

  g.line = d3.line().x(d => x(d[0])).y(d => y(d[1]));
  g.band = svg.append("path").attr("fill", "#338ced").attr("fill-opacity", 0.22);
  svg.append("path").datum(D.last_winter.days.map((d, i) => [parse(d), D.last_winter.pct[i]]))
    .attr("d", g.line).attr("fill", "none").attr("stroke", "#e76624").attr("stroke-width", 2);
  svg.append("path").datum(D.this_winter.days.map((d, i) => [parse(d), D.this_winter.pct[i]]))
    .attr("d", g.line).attr("fill", "none").attr("stroke", "#efefef").attr("stroke-width", 2);
  g.sel = svg.append("path").attr("fill", "none").attr("stroke", "#00a888").attr("stroke-width", 1.5);
  g.med = svg.append("path").attr("fill", "none").attr("stroke", "#338ced").attr("stroke-width", 2.5);
  g.labels = svg.append("g").attr("class", "lbl");
  g.cross = svg.append("line").attr("y1", M.t).attr("y2", H - M.b).attr("stroke", "#9c9c9c").attr("visibility", "hidden");

  svg.append("rect").attr("x", M.l).attr("y", M.t).attr("width", W - M.r - M.l).attr("height", H - M.t - M.b)
    .attr("fill", "transparent")
    .on("mousemove", ev => hover(ev, svg.node()))
    .on("mouseleave", () => { tip.style.display = "none"; g.cross.attr("visibility", "hidden"); });
}

function labels(n, selEnd) {
  const q = state.q;
  const items = [
    {text: `Last winter ${pct(D.last_winter.pct.at(-1))}`, v: D.last_winter.pct.at(-1), color: "#e76624"},
    {text: `Mild (P90) ${pct(q.p90[n])}`, v: q.p90[n], color: "#338ced", dim: true},
    {text: `Median ${pct(q.p50[n])}`, v: q.p50[n], color: "#338ced"},
    {text: `Cold (P10) ${pct(q.p10[n])}`, v: q.p10[n], color: "#338ced", dim: true},
    {text: `Replay ${season(yearSel.value)} ${pct(selEnd)}`, v: selEnd, color: "#00a888"},
  ].map(d => ({...d, y: y(d.v)})).sort((a, b) => a.y - b.y);
  for (let i = 1; i < items.length; i++) items[i].y = Math.max(items[i].y, items[i - 1].y + 16);
  const x0 = x(dates[n]) + 10;
  g.labels.selectAll("g").data(items).join(enter => {
    const e = enter.append("g");
    e.append("line");
    e.append("text");
    return e;
  }).each(function (d) {
    const s = d3.select(this);
    s.select("line").attr("x1", x0).attr("x2", x0 + 12).attr("y1", d.y).attr("y2", d.y)
      .attr("stroke", d.color).attr("stroke-width", 2);
    s.select("text").attr("x", x0 + 18).attr("y", d.y + 4).attr("class", d.dim ? "dim" : null).text(d.text);
  });
}

function update() {
  const extra = +lngInput.value;
  const lng = D.lng + extra * CARGO_TWH / 7;
  document.getElementById("lng-out").textContent = `${extra > 0 ? "+" : ""}${extra} a week (${lng.toFixed(2)} TWh/d)`;
  state = compute(lng);
  const q = state.q, n = dates.length - 1, sel = state.paths[yearSel.value];
  g.band.attr("d", d3.area().x((d, i) => x(dates[i])).y0((d, i) => y(q.p10[i])).y1((d, i) => y(q.p90[i]))(dates));
  g.med.attr("d", g.line(dates.map((d, i) => [d, q.p50[i]])));
  g.sel.attr("d", g.line(dates.map((d, i) => [d, sel[i]])));
  kpi("k-med", q.p50[n]);
  kpi("k-p10", q.p10[n]);
  kpi("k-p90", q.p90[n]);
  kpi("k-sel", sel[n]);
  document.getElementById("k-sel-label").textContent = `Replay of ${season(yearSel.value)} weather`;
  labels(n, sel[n]);
  writeUrl();
}

function hover(ev, node) {
  const [mx] = d3.pointer(ev, node);
  const t = d3.utcDay.round(x.invert(mx));
  const k = key(t);
  const rows = [];
  if (g.thisMap.has(k)) rows.push(["Actual", g.thisMap.get(k)]);
  const i = g.idx.get(k);
  if (i !== undefined && i > 0) {
    rows.push(["Median", state.q.p50[i]], ["Cold (P10)", state.q.p10[i]], ["Mild (P90)", state.q.p90[i]],
      [`Replay ${season(yearSel.value)}`, state.paths[yearSel.value][i]]);
  }
  if (g.lastMap.has(k)) rows.push(["Last winter", g.lastMap.get(k)]);
  if (!rows.length) return;
  g.cross.attr("x1", x(t)).attr("x2", x(t)).attr("visibility", "visible");
  tip.innerHTML = `<div class="k">${fmtDate(t)}</div>` +
    rows.map(([a, v]) => `<div class="row"><span class="k">${a}</span><span>${pct(v)}</span></div>`).join("");
  tip.style.display = "block";
  tip.style.left = (ev.clientX > window.innerWidth - 240 ? ev.clientX - 216 : ev.clientX + 16) + "px";
  tip.style.top = ev.clientY + 16 + "px";
}

function backtestTable() {
  const rows = D.backtest;
  const mae = k => d3.mean(rows, r => Math.abs(r[k])).toFixed(0);
  const sign = v => (v > 0 ? "+" : "") + v;
  document.getElementById("bt").innerHTML =
    `<tr><th>Winter</th><th>Actual draw</th><th>Model</th><th>Average of prior winters</th><th>Persistence</th></tr>` +
    rows.map(r => `<tr><td>${r.winter}</td><td>${r.actual}</td><td class="hl">${sign(r.fair)}</td>` +
      `<td>${sign(r.prior_avg)}</td><td>${sign(r.persistence)}</td></tr>`).join("") +
    `<tr class="total"><td>Mean absolute error</td><td></td><td class="hl">${mae("fair")}</td>` +
    `<td>${mae("prior_avg")}</td><td>${mae("persistence")}</td></tr>`;
}

function readUrl(years) {
  const p = new URLSearchParams(location.search);
  if (p.has("lng")) lngInput.value = Math.max(-5, Math.min(5, Math.round(+p.get("lng") || 0)));
  if (years.includes(p.get("year"))) yearSel.value = p.get("year");
}

function writeUrl() {
  const p = new URLSearchParams();
  if (+lngInput.value !== 0) p.set("lng", lngInput.value);
  if (yearSel.value !== defaultYear) p.set("year", yearSel.value);
  history.replaceState(null, "", p.toString() ? "?" + p : location.pathname);
}

d3.json("data/model.json").then(data => {
  D = data;
  dates = [parse(D.as_of), ...D.days.map(parse)];
  g.idx = new Map(dates.map((d, i) => [key(d), i]));
  g.thisMap = new Map(D.this_winter.days.map((d, i) => [d, D.this_winter.pct[i]]));
  g.lastMap = new Map(D.last_winter.days.map((d, i) => [d, D.last_winter.pct[i]]));

  const years = Object.keys(D.weather_years);
  const base = compute(D.lng);
  const n = dates.length - 1, med = base.q.p50[n];
  defaultYear = years.reduce((a, b) => Math.abs(base.paths[b][n] - med) < Math.abs(base.paths[a][n] - med) ? b : a);
  yearSel.innerHTML = years.map(yr => `<option value="${yr}">${season(yr)}</option>`).join("");
  yearSel.value = defaultYear;
  readUrl(years);
  const up1 = compute(D.lng + CARGO_TWH / 7).q.p50[n] - med;
  const histYears = Object.keys(D.end_march_history);
  const rec = Math.min(...Object.values(D.end_march_history));
  document.getElementById("story-median").textContent =
    `On median weather, storage ends March at ${pct(med)}, ${med < rec ? "below" : "above"} the lowest end of March in ${histYears[0]}-${histYears.at(-1)} (${pct(rec)}).`;
  document.getElementById("story-lng").textContent =
    `LNG matters too: each extra cargo a week adds about ${up1.toFixed(1)} points by the end of March.`;
  document.getElementById("asof").textContent =
    `As of ${fmtDate(dates[0])}: ${Math.round(D.storage)} TWh in storage, ${pct(100 * D.storage / D.capacity)} of ` +
    `${Math.round(D.capacity)} TWh. The model runs live in your browser.`;

  setup();
  update();
  backtestTable();
  document.getElementById("bias").textContent = Math.round(d3.mean(D.backtest, r => r.fair));
  lngInput.addEventListener("input", update);
  yearSel.addEventListener("change", update);
  document.getElementById("reset").addEventListener("click", () => {
    lngInput.value = 0;
    yearSel.value = defaultYear;
    update();
  });
});