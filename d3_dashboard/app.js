const DATASETS = [
  { label: "Dataset 1 - BAU", tag: "Dataset_1___BAU" },
  { label: "Dataset 2 - BAU + emergencia", tag: "Dataset_2___BAU___emergencia" }
];

const state = {
  activeTab: "summary",
  datasetTag: DATASETS[0].tag,
  excludeDay27: false,
  topCells: 50,
  cache: new Map(),
  data: null
};

const colors = {
  blue: "#2662d9",
  teal: "#00857a",
  amber: "#c77800",
  violet: "#7357c8",
  red: "#c24141",
  ink: "#1d2228",
  grid: "#d8ddd8",
  muted: "#66717e"
};

const statusEl = d3.select("#status");
const tooltip = d3.select("#tooltip");

init();

async function init() {
  d3.select("#dataset-select")
    .selectAll("option")
    .data(DATASETS)
    .join("option")
    .attr("value", d => d.tag)
    .text(d => d.label);

  d3.select("#dataset-select").on("change", async event => {
    state.datasetTag = event.target.value;
    await loadCurrentDataset();
  });

  d3.select("#exclude-day-27").on("change", event => {
    state.excludeDay27 = event.target.checked;
    renderActiveTab();
  });

  d3.select("#top-cells").on("input", event => {
    state.topCells = Number(event.target.value);
    d3.select("#top-cells-value").text(state.topCells);
    if (state.activeTab === "spatial" || state.activeTab === "poi") {
      renderActiveTab();
    }
  });

  d3.selectAll(".tab").on("click", event => {
    state.activeTab = event.currentTarget.dataset.tab;
    d3.selectAll(".tab").classed("active", false);
    d3.select(event.currentTarget).classed("active", true);
    d3.selectAll(".panel").classed("active", false);
    d3.select(`#panel-${state.activeTab}`).classed("active", true);
    renderActiveTab();
  });

  window.addEventListener("resize", debounce(renderActiveTab, 150));
  await loadCurrentDataset();
}

async function loadCurrentDataset() {
  statusEl.text("Cargando datos agregados...");
  state.data = await loadDataset(state.datasetTag);
  statusEl.text("");
  renderActiveTab();
}

async function loadDataset(tag) {
  if (state.cache.has(tag)) {
    return state.cache.get(tag);
  }

  const base = `../cache_yjmob/${tag}`;
  const [
    summary,
    daily,
    timeslot,
    dayTimeslot,
    cellCounts,
    userCounts,
    userCells,
    homeRatio,
    rg,
    poiCells,
    poiCategories
  ] = await Promise.all([
    d3.json(`${base}_summary.json`),
    d3.csv(`${base}_daily.csv`, d3.autoType),
    d3.csv(`${base}_timeslot.csv`, d3.autoType),
    d3.csv(`${base}_day_timeslot.csv`, d3.autoType),
    d3.csv(`${base}_cell_counts.csv`, d3.autoType),
    d3.csv(`${base}_user_counts.csv`, d3.autoType),
    d3.csv(`${base}_user_cells.csv`, d3.autoType),
    d3.csv(`${base}_home_ratio.csv`, d3.autoType),
    d3.csv(`${base}_rg.csv`, d3.autoType),
    optionalCsv("../cache_yjmob/poi_cells.csv"),
    optionalCsv("../cache_yjmob/poi_categories.csv")
  ]);

  const loaded = {
    summary,
    daily,
    timeslot,
    dayTimeslot,
    cellCounts,
    userCounts,
    userCells,
    homeRatio,
    rg,
    poiCells,
    poiCategories
  };
  state.cache.set(tag, loaded);
  return loaded;
}

async function optionalCsv(path) {
  try {
    return await d3.csv(path, d3.autoType);
  } catch {
    return [];
  }
}

function renderActiveTab() {
  if (!state.data) {
    return;
  }
  const renderers = {
    summary: renderSummary,
    temporal: renderTemporal,
    spatial: renderSpatial,
    poi: renderPoi,
    user: renderUser,
    emergency: renderEmergency,
    hypothesis: renderHypotheses
  };
  renderers[state.activeTab]();
}

function renderSummary() {
  const s = state.data.summary;
  const metrics = [
    ["Archivo", s.file],
    ["Registros", formatInt(s.rows_read)],
    ["Usuarios únicos", formatInt(s.unique_users)],
    ["Chunksize", formatInt(s.chunksize)]
  ];

  d3.select("#summary-metrics")
    .selectAll(".metric")
    .data(metrics)
    .join("div")
    .attr("class", "metric")
    .html(d => `<div class="label">${d[0]}</div><div class="value">${d[1]}</div>`);

  d3.select("#day27-note").text(day27Diagnosis(state.data.daily));

  const rows = [
    ["dataset", s.dataset],
    ["archivo", s.file],
    ["registros leídos", formatInt(s.rows_read)],
    ["usuarios únicos", formatInt(s.unique_users)],
    ...Object.entries(s.nulls || {}).map(([k, v]) => [`nulos en ${k}`, formatInt(v)]),
    ...Object.entries(s.range_errors || {}).map(([k, v]) => [k, formatInt(v)]),
    ["modo", s.max_rows_mode == null ? "dataset completo" : `muestra de ${formatInt(s.max_rows_mode)} filas`]
  ];

  renderTable("#summary-table", ["métrica", "valor"], rows);
}

function renderTemporal() {
  const daily = filteredByDay(state.data.daily);
  const dayTimeslot = filteredByDay(state.data.dayTimeslot);
  renderDailyLine("#daily-line", daily);
  renderBar("#timeslot-bar", state.data.timeslot, {
    xKey: "hora",
    yKey: "pings",
    color: colors.blue,
    height: 330,
    xLabel: "hora",
    yLabel: "pings"
  });
  renderDayTimeslotHeatmap("#day-timeslot-heatmap", dayTimeslot);
}

function renderSpatial() {
  renderSpatialHeatmap("#spatial-heatmap", state.data.cellCounts);
  renderTopCells("#top-cells-bar", state.data.cellCounts, state.topCells);
}

function renderPoi() {
  if (!state.data.poiCells.length) {
    d3.select("#poi-scatter").html(`<div class="note">No hay datos POI cargados.</div>`);
    d3.select("#poi-categories-bar").html("");
    return;
  }
  renderPoiScatter("#poi-scatter", state.data.cellCounts, state.data.poiCells);
  renderBar("#poi-categories-bar", state.data.poiCategories.slice(0, 25).reverse(), {
    xKey: "total_poi",
    yKey: "category",
    color: colors.teal,
    height: 420,
    horizontal: true,
    xLabel: "recuento total de POI",
    yLabel: "categoría"
  });
}

function renderUser() {
  renderHistogram("#user-pings-hist", state.data.userCounts.map(d => d.pings), {
    height: 330,
    bins: 80,
    color: colors.blue,
    xLabel: "pings por usuario",
    yLabel: "usuarios",
    logY: true
  });
  renderHistogram("#user-cells-hist", state.data.userCells.map(d => d.unique_cells), {
    height: 330,
    bins: 80,
    color: colors.violet,
    xLabel: "celdas únicas",
    yLabel: "usuarios",
    logY: true
  });
  renderHistogram("#home-ratio-hist", state.data.homeRatio.map(d => d.home_ratio), {
    height: 330,
    bins: 60,
    color: colors.amber,
    xLabel: "pings en celda dominante / pings totales",
    yLabel: "usuarios"
  });
}

function renderEmergency() {
  const rg = state.data.rg.filter(d => d.pings >= 5);
  renderBoxPlot("#rg-box", rg);
  renderViolin("#rg-violin", rg);
}

function renderHypotheses() {
  const rows = [
    ["H1", "El día 27 es una anomalía negativa visible en el conteo de pings.", "Temporal -> línea de pings por día.", "z-score menor que -2."],
    ["H2", "La actividad no es uniforme durante el día; hay picos por timeslot.", "Temporal -> barras por timeslot y heatmap.", "Timeslots por encima de la mediana."],
    ["H3", "La movilidad espacial está sesgada: pocas celdas concentran muchos pings.", "Espacial -> mapa de calor y ranking.", "Alta concentración en primeras celdas."],
    ["H4", "Los usuarios no tienen la misma cantidad de registros.", "Usuario -> histograma logarítmico.", "Media mayor que mediana y cola derecha."],
    ["H5", "En Dataset 2 la emergencia reduce el radio de giro individual.", "Emergencia -> boxplot por periodo.", "Mediana de emergencia menor que BAU."],
    ["H6", "Muchos usuarios pasan una gran proporción de pings en su celda dominante.", "Usuario -> histograma de home ratio.", "Masa cerca de 0.5 o más."]
  ];
  renderTable("#hypothesis-table", ["id", "hipótesis", "cómo verla", "criterio simple"], rows);
}

function renderDailyLine(selector, data) {
  const { svg, g, width, height, margin } = createSvg(selector, 360);
  if (!data.length) return;

  const x = d3.scaleLinear().domain(d3.extent(data, d => d.day)).range([0, width]);
  const yPings = d3.scaleLinear().domain([0, d3.max(data, d => d.pings)]).nice().range([height, 0]);
  const yUsers = d3.scaleLinear().domain([0, d3.max(data, d => d.active_users)]).nice().range([height, 0]);

  g.append("g").attr("class", "axis").attr("transform", `translate(0,${height})`).call(d3.axisBottom(x).ticks(10).tickFormat(d3.format("d")));
  g.append("g").attr("class", "axis").call(d3.axisLeft(yPings).ticks(6).tickFormat(shortNumber));
  g.append("g").attr("class", "axis").attr("transform", `translate(${width},0)`).call(d3.axisRight(yUsers).ticks(6).tickFormat(shortNumber));

  g.append("path")
    .datum(data)
    .attr("fill", "none")
    .attr("stroke", colors.blue)
    .attr("stroke-width", 2)
    .attr("d", d3.line().x(d => x(d.day)).y(d => yPings(d.pings)).curve(d3.curveMonotoneX));

  g.append("path")
    .datum(data)
    .attr("fill", "none")
    .attr("stroke", colors.teal)
    .attr("stroke-width", 2)
    .attr("d", d3.line().x(d => x(d.day)).y(d => yUsers(d.active_users)).curve(d3.curveMonotoneX));

  if (!state.excludeDay27) {
    const d27 = data.find(d => d.day === 27);
    if (d27) {
      g.append("circle")
        .attr("cx", x(27))
        .attr("cy", yPings(d27.pings))
        .attr("r", 6)
        .attr("fill", colors.red);
    }
  }

  addAxisLabels(svg, margin, width, height, "día", "pings");
  addLegend(selector, [
    ["pings", colors.blue],
    ["usuarios activos", colors.teal],
    ["día 27", colors.red]
  ]);
}

function renderBar(selector, data, options) {
  const horizontal = options.horizontal || false;
  const { svg, g, width, height, margin } = createSvg(selector, options.height || 320);
  if (!data.length) return;

  if (horizontal) {
    const y = d3.scaleBand().domain(data.map(d => d[options.yKey])).range([0, height]).padding(0.18);
    const x = d3.scaleLinear().domain([0, d3.max(data, d => d[options.xKey])]).nice().range([0, width]);
    g.append("g").attr("class", "axis").call(d3.axisLeft(y).tickSize(0));
    g.append("g").attr("class", "axis").attr("transform", `translate(0,${height})`).call(d3.axisBottom(x).ticks(5).tickFormat(shortNumber));
    g.selectAll("rect")
      .data(data)
      .join("rect")
      .attr("x", 0)
      .attr("y", d => y(d[options.yKey]))
      .attr("width", d => x(d[options.xKey]))
      .attr("height", y.bandwidth())
      .attr("fill", options.color)
      .on("mousemove", (event, d) => showTooltip(`${d[options.yKey]}<br>${formatInt(d[options.xKey])}`, event))
      .on("mouseleave", hideTooltip);
  } else {
    const x = d3.scaleBand().domain(data.map(d => d[options.xKey])).range([0, width]).padding(0.12);
    const y = d3.scaleLinear().domain([0, d3.max(data, d => d[options.yKey])]).nice().range([height, 0]);
    g.append("g").attr("class", "axis").attr("transform", `translate(0,${height})`).call(d3.axisBottom(x).tickValues(x.domain().filter((_, i) => i % 4 === 0)));
    g.append("g").attr("class", "axis").call(d3.axisLeft(y).ticks(6).tickFormat(shortNumber));
    g.selectAll("rect")
      .data(data)
      .join("rect")
      .attr("x", d => x(d[options.xKey]))
      .attr("y", d => y(d[options.yKey]))
      .attr("width", x.bandwidth())
      .attr("height", d => height - y(d[options.yKey]))
      .attr("fill", options.color)
      .on("mousemove", (event, d) => showTooltip(`${d[options.xKey]}<br>${formatInt(d[options.yKey])}`, event))
      .on("mouseleave", hideTooltip);
  }

  addAxisLabels(svg, margin, width, height, options.xLabel, options.yLabel);
}

function renderDayTimeslotHeatmap(selector, data) {
  const { svg, g, width, height, margin } = createSvg(selector, 330);
  if (!data.length) return;

  const days = Array.from(new Set(data.map(d => d.day))).sort(d3.ascending);
  const slots = Array.from(new Set(data.map(d => d.timeslot))).sort(d3.ascending);
  const x = d3.scaleBand().domain(slots).range([0, width]);
  const y = d3.scaleBand().domain(days).range([0, height]);
  const color = d3.scaleSequential(d3.interpolateViridis).domain([0, d3.max(data, d => Math.log1p(d.pings))]);

  g.append("g").attr("class", "axis").attr("transform", `translate(0,${height})`).call(d3.axisBottom(x).tickValues(slots.filter(d => d % 4 === 0)));
  g.append("g").attr("class", "axis").call(d3.axisLeft(y).tickValues(days.filter(d => d % 5 === 0)));

  g.selectAll("rect")
    .data(data)
    .join("rect")
    .attr("x", d => x(d.timeslot))
    .attr("y", d => y(d.day))
    .attr("width", x.bandwidth())
    .attr("height", y.bandwidth())
    .attr("fill", d => color(Math.log1p(d.pings)))
    .on("mousemove", (event, d) => showTooltip(`día ${d.day}, timeslot ${d.timeslot}<br>${formatInt(d.pings)} pings`, event))
    .on("mouseleave", hideTooltip);

  addAxisLabels(svg, margin, width, height, "timeslot", "día");
}

function renderSpatialHeatmap(selector, data) {
  const host = d3.select(selector).html("");
  if (!data.length) return;

  const hostWidth = Math.max(320, host.node().clientWidth || 600);
  const size = Math.min(hostWidth, 620);
  const dpr = window.devicePixelRatio || 1;
  const canvas = host.append("canvas")
    .attr("width", size * dpr)
    .attr("height", size * dpr)
    .style("width", `${size}px`)
    .style("height", `${size}px`);
  const ctx = canvas.node().getContext("2d");
  ctx.scale(dpr, dpr);

  const cell = size / 200;
  const color = d3.scaleSequential(d3.interpolateTurbo).domain([0, d3.max(data, d => Math.log1p(d.pings))]);
  const lookup = new Map(data.map(d => [`${d.x},${d.y}`, d.pings]));

  ctx.fillStyle = "#f0f2ef";
  ctx.fillRect(0, 0, size, size);
  data.forEach(d => {
    ctx.fillStyle = color(Math.log1p(d.pings));
    ctx.fillRect((d.x - 1) * cell, (200 - d.y) * cell, Math.ceil(cell), Math.ceil(cell));
  });

  canvas
    .on("mousemove", event => {
      const rect = canvas.node().getBoundingClientRect();
      const x = Math.floor((event.clientX - rect.left) / cell) + 1;
      const y = 200 - Math.floor((event.clientY - rect.top) / cell);
      const pings = lookup.get(`${x},${y}`) || 0;
      showTooltip(`celda (${x}, ${y})<br>${formatInt(pings)} pings`, event);
    })
    .on("mouseleave", hideTooltip);

  host.append("div")
    .attr("class", "legend")
    .html(`<span><span class="legend-swatch" style="background:${d3.interpolateTurbo(0.15)}"></span>menor</span><span><span class="legend-swatch" style="background:${d3.interpolateTurbo(0.9)}"></span>mayor</span>`);
}

function renderTopCells(selector, data, topN) {
  const top = data.slice(0, topN).map(d => ({
    cell: `(${d.x},${d.y})`,
    pings: d.pings
  })).reverse();
  renderBar(selector, top, {
    xKey: "pings",
    yKey: "cell",
    color: colors.amber,
    height: Math.max(360, topN * 13),
    horizontal: true,
    xLabel: "pings",
    yLabel: "celda"
  });
}

function renderPoiScatter(selector, cells, poiCells) {
  const poiMap = new Map(poiCells.map(d => [`${d.x},${d.y}`, d.total_poi || 0]));
  let merged = cells.map(d => ({
    x: d.x,
    y: d.y,
    pings: d.pings,
    total_poi: poiMap.get(`${d.x},${d.y}`) || 0
  }));
  if (merged.length > 5000) {
    const step = Math.ceil(merged.length / 5000);
    merged = merged.filter((_, i) => i % step === 0).slice(0, 5000);
  }

  const { svg, g, width, height, margin } = createSvg(selector, 420);
  const x = d3.scaleLinear().domain([0, d3.max(merged, d => d.total_poi)]).nice().range([0, width]);
  const y = d3.scaleLog().domain([1, d3.max(merged, d => d.pings)]).nice().range([height, 0]);

  g.append("g").attr("class", "axis").attr("transform", `translate(0,${height})`).call(d3.axisBottom(x).ticks(6).tickFormat(shortNumber));
  g.append("g").attr("class", "axis").call(d3.axisLeft(y).ticks(6).tickFormat(shortNumber));

  g.selectAll("circle")
    .data(merged)
    .join("circle")
    .attr("cx", d => x(d.total_poi))
    .attr("cy", d => y(Math.max(d.pings, 1)))
    .attr("r", 3)
    .attr("fill", colors.blue)
    .attr("opacity", 0.45)
    .on("mousemove", (event, d) => showTooltip(`celda (${d.x}, ${d.y})<br>${formatInt(d.total_poi)} POI<br>${formatInt(d.pings)} pings`, event))
    .on("mouseleave", hideTooltip);

  addAxisLabels(svg, margin, width, height, "POI totales en la celda", "pings, escala log");
}

function renderHistogram(selector, values, options) {
  const clean = values.filter(v => Number.isFinite(v));
  const { svg, g, width, height, margin } = createSvg(selector, options.height || 320);
  if (!clean.length) return;

  const x = d3.scaleLinear().domain(d3.extent(clean)).nice().range([0, width]);
  const bins = d3.bin().domain(x.domain()).thresholds(options.bins || 50)(clean);
  const maxCount = d3.max(bins, d => d.length);
  const y = options.logY
    ? d3.scaleLog().domain([1, maxCount]).nice().range([height, 0])
    : d3.scaleLinear().domain([0, maxCount]).nice().range([height, 0]);
  const baseline = options.logY ? y(1) : y(0);

  g.append("g").attr("class", "axis").attr("transform", `translate(0,${height})`).call(d3.axisBottom(x).ticks(7).tickFormat(shortNumber));
  g.append("g").attr("class", "axis").call(d3.axisLeft(y).ticks(6).tickFormat(shortNumber));
  g.selectAll("rect")
    .data(bins)
    .join("rect")
    .attr("x", d => x(d.x0) + 1)
    .attr("y", d => d.length ? y(Math.max(d.length, 1)) : baseline)
    .attr("width", d => Math.max(0, x(d.x1) - x(d.x0) - 1))
    .attr("height", d => d.length ? baseline - y(Math.max(d.length, 1)) : 0)
    .attr("fill", options.color)
    .on("mousemove", (event, d) => showTooltip(`${shortNumber(d.x0)} - ${shortNumber(d.x1)}<br>${formatInt(d.length)} usuarios`, event))
    .on("mouseleave", hideTooltip);

  addAxisLabels(svg, margin, width, height, options.xLabel, options.yLabel);
}

function renderBoxPlot(selector, rows) {
  const stats = periodStats(rows);
  const { svg, g, width, height, margin } = createSvg(selector, 420);
  if (!stats.length) return;
  const x = d3.scaleBand().domain(stats.map(d => d.period)).range([0, width]).padding(0.35);
  const y = d3.scaleLinear().domain([0, d3.max(stats, d => d.max)]).nice().range([height, 0]);
  g.append("g").attr("class", "axis").attr("transform", `translate(0,${height})`).call(d3.axisBottom(x));
  g.append("g").attr("class", "axis").call(d3.axisLeft(y).ticks(6));

  const group = g.selectAll(".box").data(stats).join("g").attr("transform", d => `translate(${x(d.period)},0)`);
  group.append("line")
    .attr("x1", x.bandwidth() / 2)
    .attr("x2", x.bandwidth() / 2)
    .attr("y1", d => y(d.min))
    .attr("y2", d => y(d.max))
    .attr("stroke", colors.muted);
  group.append("rect")
    .attr("x", 0)
    .attr("y", d => y(d.q3))
    .attr("width", x.bandwidth())
    .attr("height", d => y(d.q1) - y(d.q3))
    .attr("fill", colors.violet)
    .attr("opacity", 0.72);
  group.append("line")
    .attr("x1", 0)
    .attr("x2", x.bandwidth())
    .attr("y1", d => y(d.median))
    .attr("y2", d => y(d.median))
    .attr("stroke", "#fff")
    .attr("stroke-width", 2);

  addAxisLabels(svg, margin, width, height, "periodo", "radio de giro aproximado (km)");
}

function renderViolin(selector, rows) {
  const stats = periodStats(rows);
  const { svg, g, width, height, margin } = createSvg(selector, 420);
  if (!stats.length) return;
  const x = d3.scaleBand().domain(stats.map(d => d.period)).range([0, width]).padding(0.22);
  const y = d3.scaleLinear().domain([0, d3.max(stats, d => d.max)]).nice().range([height, 0]);
  g.append("g").attr("class", "axis").attr("transform", `translate(0,${height})`).call(d3.axisBottom(x));
  g.append("g").attr("class", "axis").call(d3.axisLeft(y).ticks(6));

  const binsByPeriod = stats.map(stat => {
    const bins = d3.bin().domain(y.domain()).thresholds(40)(stat.values);
    return { ...stat, bins };
  });
  const maxBin = d3.max(binsByPeriod, d => d3.max(d.bins, b => b.length));
  const widthScale = d3.scaleLinear().domain([0, maxBin]).range([0, x.bandwidth() / 2]);

  const area = d3.area()
    .x0(d => -widthScale(d.length))
    .x1(d => widthScale(d.length))
    .y(d => y((d.x0 + d.x1) / 2))
    .curve(d3.curveCatmullRom);

  const group = g.selectAll(".violin").data(binsByPeriod).join("g")
    .attr("transform", d => `translate(${x(d.period) + x.bandwidth() / 2},0)`);
  group.append("path")
    .attr("d", d => area(d.bins))
    .attr("fill", colors.teal)
    .attr("opacity", 0.58);
  group.append("line")
    .attr("x1", d => -x.bandwidth() * 0.22)
    .attr("x2", d => x.bandwidth() * 0.22)
    .attr("y1", d => y(d.median))
    .attr("y2", d => y(d.median))
    .attr("stroke", colors.ink)
    .attr("stroke-width", 2);

  addAxisLabels(svg, margin, width, height, "periodo", "radio de giro aproximado (km)");
}

function periodStats(rows) {
  const order = ["BAU días 0-59", "Emergencia días 60-74"];
  return Array.from(d3.group(rows, d => d.period), ([period, values]) => {
    const sorted = values.map(d => d.rg_km).filter(Number.isFinite).sort(d3.ascending);
    return {
      period,
      values: sorted,
      min: d3.min(sorted),
      q1: d3.quantileSorted(sorted, 0.25),
      median: d3.quantileSorted(sorted, 0.5),
      q3: d3.quantileSorted(sorted, 0.75),
      max: d3.max(sorted)
    };
  }).sort((a, b) => order.indexOf(a.period) - order.indexOf(b.period));
}

function createSvg(selector, outerHeight) {
  const host = d3.select(selector).html("");
  const hostWidth = Math.max(320, host.node().clientWidth || 900);
  const margin = { top: 12, right: 54, bottom: 48, left: 64 };
  const outerWidth = hostWidth;
  const width = outerWidth - margin.left - margin.right;
  const height = outerHeight - margin.top - margin.bottom;
  const svg = host.append("svg")
    .attr("viewBox", `0 0 ${outerWidth} ${outerHeight}`)
    .attr("width", outerWidth)
    .attr("height", outerHeight);
  const g = svg.append("g").attr("transform", `translate(${margin.left},${margin.top})`);
  return { svg, g, width, height, margin, outerWidth, outerHeight };
}

function addAxisLabels(svg, margin, width, height, xLabel, yLabel) {
  svg.append("text")
    .attr("x", margin.left + width / 2)
    .attr("y", margin.top + height + 40)
    .attr("text-anchor", "middle")
    .attr("fill", colors.muted)
    .attr("font-size", 12)
    .text(xLabel);
  svg.append("text")
    .attr("transform", "rotate(-90)")
    .attr("x", -(margin.top + height / 2))
    .attr("y", 15)
    .attr("text-anchor", "middle")
    .attr("fill", colors.muted)
    .attr("font-size", 12)
    .text(yLabel);
}

function addLegend(selector, items) {
  d3.select(selector)
    .append("div")
    .attr("class", "legend")
    .selectAll("span")
    .data(items)
    .join("span")
    .html(d => `<span class="legend-swatch" style="background:${d[1]}"></span>${d[0]}`);
}

function renderTable(selector, headers, rows) {
  const wrap = d3.select(selector).html("").append("div").attr("class", "table-wrap");
  const table = wrap.append("table");
  table.append("thead").append("tr")
    .selectAll("th")
    .data(headers)
    .join("th")
    .text(d => d);
  table.append("tbody")
    .selectAll("tr")
    .data(rows)
    .join("tr")
    .selectAll("td")
    .data(d => d)
    .join("td")
    .text(d => d);
}

function filteredByDay(data) {
  return state.excludeDay27 ? data.filter(d => d.day !== 27) : data.slice();
}

function day27Diagnosis(daily) {
  const d27 = daily.find(d => d.day === 27);
  if (!d27) return "No hay día 27 disponible en este dataset.";
  const base = daily.filter(d => d.day !== 27).map(d => d.pings);
  if (base.length < 2) return "No hay suficientes días para calcular anomalía.";
  const mu = d3.mean(base);
  const sd = d3.deviation(base);
  const pct = 100 * (d27.pings - mu) / mu;
  const z = sd > 0 ? (d27.pings - mu) / sd : NaN;
  return `Día 27: ${formatInt(d27.pings)} pings. Promedio sin día 27: ${formatInt(mu)}. Diferencia: ${pct.toFixed(1)}%. z-score: ${z.toFixed(2)}.`;
}

function showTooltip(html, event) {
  tooltip
    .style("display", "block")
    .style("left", `${event.clientX + 14}px`)
    .style("top", `${event.clientY + 14}px`)
    .html(html);
}

function hideTooltip() {
  tooltip.style("display", "none");
}

function formatInt(value) {
  return d3.format(",.0f")(value || 0);
}

function shortNumber(value) {
  return d3.format("~s")(value);
}

function debounce(fn, wait) {
  let timeout;
  return (...args) => {
    clearTimeout(timeout);
    timeout = setTimeout(() => fn(...args), wait);
  };
}
