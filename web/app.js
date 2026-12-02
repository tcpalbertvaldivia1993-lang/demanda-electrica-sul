/* Dashboard estático: lee web/data/*.json (generados por src/exportar_web.py) y dibuja con Chart.js.
   No hay conexión a la base de datos: todo son resultados ya calculados. */
"use strict";

const D = {};            // datos cargados
const graficos = {};     // instancias de Chart.js por id
const estado = {         // selección actual de los filtros
  conjunto: "test", metrica: "RMSE", modelo: "E6 seleccionado", periodo: "test",
  temp: "2025-2026", res: "E6 seleccionado",
};

/* ---------- utilidades ---------- */
const tok = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const nf = (nd) => new Intl.NumberFormat("es-ES", { minimumFractionDigits: nd, maximumFractionDigits: nd });
const fmt = (x, nd = 0) => (x == null || Number.isNaN(x) ? "—" : nf(nd).format(x));
const fmtSigno = (x, nd = 1) => (x > 0 ? "+" : "") + fmt(x, nd);
const conAlfa = (hex, a) => hex + Math.round(a * 255).toString(16).padStart(2, "0");
const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
const DIAS = ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"];
const fechaLarga = (s) => { const d = new Date(s + "T12:00:00"); return `${DIAS[d.getDay()]} ${d.getDate()} ${MESES[d.getMonth()]} ${d.getFullYear()}`; };
const fechaCorta = (s) => { const [a, m, d] = s.split("-"); return `${+d} ${MESES[+m - 1]}`; };
const nombreCorto = (m) => m.split(" ")[0];

function crear(id, config) {
  if (graficos[id]) graficos[id].destroy();
  graficos[id] = new Chart(document.getElementById(id), config);
}

/* ---------- plugins pequeños ---------- */
// Franjas verticales en un eje de categorías: [[iInicio, iFin], ...]
const pFranjas = {
  id: "franjas",
  beforeDatasetsDraw(c, _a, o) {
    if (!o.rangos) return;
    const { ctx, chartArea: ar, scales: { x } } = c;
    const ancho = x.getPixelForValue(1) - x.getPixelForValue(0);
    ctx.save(); ctx.fillStyle = o.color;
    for (const [i, f] of o.rangos) {
      const x0 = x.getPixelForValue(i) - ancho / 2, x1 = x.getPixelForValue(f) + ancho / 2;
      ctx.fillRect(Math.max(x0, ar.left), ar.top, Math.min(x1, ar.right) - Math.max(x0, ar.left), ar.bottom - ar.top);
    }
    ctx.restore();
  },
};
// Banda horizontal entre dos valores de y
const pBandaY = {
  id: "bandaY",
  beforeDatasetsDraw(c, _a, o) {
    if (o.desde == null) return;
    const { ctx, chartArea: ar, scales: { y } } = c;
    const y0 = y.getPixelForValue(o.hasta), y1 = y.getPixelForValue(o.desde);
    ctx.save(); ctx.fillStyle = o.color; ctx.fillRect(ar.left, y0, ar.right - ar.left, y1 - y0); ctx.restore();
  },
};
// Líneas verticales discontinuas con etiqueta (eje x lineal)
const pLineasV = {
  id: "lineasV",
  afterDatasetsDraw(c, _a, o) {
    if (!o.valores) return;
    const { ctx, chartArea: ar, scales: { x } } = c;
    ctx.save();
    ctx.strokeStyle = o.color; ctx.lineWidth = 1.5; ctx.setLineDash([5, 4]);
    ctx.fillStyle = o.colorTexto; ctx.font = "12px system-ui, sans-serif"; ctx.textAlign = "center";
    for (const v of o.valores) {
      const px = x.getPixelForValue(v);
      ctx.beginPath(); ctx.moveTo(px, ar.top + 16); ctx.lineTo(px, ar.bottom); ctx.stroke();
      ctx.fillText(`${v} °C`, px, ar.top + 10);
    }
    ctx.restore();
  },
};
// Línea vertical que sigue al cursor (crosshair) en gráficos de línea
const pCruceta = {
  id: "cruceta",
  afterDatasetsDraw(c, _a, o) {
    const act = c.tooltip?.getActiveElements?.();
    if (!o.activo || !act?.length) return;
    const { ctx, chartArea: ar } = c;
    const px = act[0].element.x;
    ctx.save(); ctx.strokeStyle = o.color; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(px, ar.top); ctx.lineTo(px, ar.bottom); ctx.stroke(); ctx.restore();
  },
};
// Valor al final de cada barra horizontal
const pValores = {
  id: "valores",
  afterDatasetsDraw(c, _a, o) {
    if (!o.activo) return;
    const { ctx } = c;
    ctx.save(); ctx.fillStyle = o.color; ctx.font = "12px system-ui, sans-serif"; ctx.textBaseline = "middle";
    c.getDatasetMeta(0).data.forEach((bar, i) => {
      const v = c.data.datasets[0].data[i];
      if (v == null) return;
      const neg = v < 0;
      ctx.textAlign = neg ? "right" : "left";
      ctx.fillText(o.formato(v), bar.x + (neg ? -6 : 6), bar.y);
    });
    ctx.restore();
  },
};

function aplicarDefectos() {
  Chart.defaults.font.family = 'system-ui, -apple-system, "Segoe UI", sans-serif';
  Chart.defaults.font.size = 12;
  Chart.defaults.locale = "es-ES";
  Chart.defaults.color = tok("--texto-2");
  Chart.defaults.borderColor = tok("--rejilla");
  Chart.defaults.animation = false;
  Chart.defaults.maintainAspectRatio = false;
  Chart.defaults.plugins.legend.labels.usePointStyle = true;
  Chart.defaults.plugins.legend.labels.boxHeight = 8;
  Chart.defaults.plugins.legend.align = "start";
  const tt = Chart.defaults.plugins.tooltip;
  tt.backgroundColor = tok("--superficie"); tt.titleColor = tok("--texto"); tt.bodyColor = tok("--texto");
  tt.borderColor = tok("--borde"); tt.borderWidth = 1; tt.padding = 10; tt.boxPadding = 4;
  tt.usePointStyle = true; tt.titleFont = { weight: "600" };
}

const ejeY = (titulo, extra = {}) => ({
  title: { display: !!titulo, text: titulo },
  grid: { color: tok("--rejilla") }, border: { display: false }, ...extra,
});
const ejeXFechas = (labels) => ({
  type: "category", grid: { display: false }, border: { color: tok("--eje") },
  ticks: {
    autoSkip: true, maxTicksLimit: 8, maxRotation: 0,
    callback(v) { const s = labels[v]; const [a, m] = s.split("-"); return `${MESES[+m - 1]} ${a.slice(2)}`; },
  },
});

/* ---------- 1. KPIs ---------- */
function metrica(etapa, modelo, conjunto) {
  return D.resumen.metricas.find((m) => m.etapa === etapa && m.modelo === modelo && m.conjunto === conjunto);
}

function pintarKpis() {
  const [ex, p2, p3] = D.resumen.efecto_temperatura;
  // Sesgo de E6 en el test, desde las predicciones exportadas
  const s = D.series, pe = s.pred["E6 seleccionado"];
  let suma = 0, sumaPred = 0, n = 0;
  s.fecha.forEach((_, i) => { if (s.conjunto[i] === "test" && pe[i] != null) { suma += s.real[i] - pe[i]; sumaPred += pe[i]; n++; } });
  const sesgoMw = suma / n, sesgoPct = 100 * suma / sumaPred;

  document.getElementById("kpis").innerHTML = `
    <article class="kpi">
      <p class="etiqueta">Error al <strong>explicar</strong> la carga (RMSE, test)</p>
      <p class="valor">${fmt(ex.rmse_sin)} → ${fmt(ex.rmse_con)} MW</p>
      <p class="detalle"><span class="mejora">−${fmt(ex.reduccion_pct, 0)} %</span> al añadir la temperatura al calendario</p>
    </article>
    <article class="kpi">
      <p class="etiqueta">Varianza explicada (R², test)</p>
      <p class="valor">${fmt(ex.r2_sin, 2)} → ${fmt(ex.r2_con, 2)}</p>
      <p class="detalle">${nombreCorto(ex.sin)} solo calendario → ${nombreCorto(ex.con)} con temperatura</p>
    </article>
    <article class="kpi">
      <p class="etiqueta">Error al <strong>pronosticar</strong> a un día (RMSE, test)</p>
      <p class="valor">${fmt(p2.rmse_sin)} → ${fmt(p2.rmse_con)} MW</p>
      <p class="detalle">Solo −${fmt(p2.reduccion_pct, 1)} % (temperatura de ayer) o −${fmt(p3.reduccion_pct, 1)} % (del día, perfecta): la carga de ayer ya lleva el clima</p>
    </article>
    <article class="kpi">
      <p class="etiqueta">Sesgo de E6 en el test</p>
      <p class="valor">${fmtSigno(sesgoPct, 1)} %</p>
      <p class="detalle">Subestima ${fmt(sesgoMw)} MW de media: el nivel de la carga crece más deprisa que la tendencia</p>
    </article>`;
}

/* ---------- 2. Modelos ---------- */
const ENFOQUES = { baseline: "Baseline", explicar: "Explicar", pronosticar: "Pronosticar" };
function colorEnfoque(e) { return { baseline: tok("--neutro"), explicar: tok("--serie-1"), pronosticar: tok("--serie-2") }[e]; }

function pintarModelos() {
  const etapa = estado.conjunto === "val" ? "seleccion" : "final";
  const filas = D.resumen.metricas.filter((m) => m.etapa === etapa && m.conjunto === estado.conjunto);
  const met = estado.metrica, nd = met === "R2" ? 3 : 0;
  const nombres = { RMSE: "RMSE (MW) · menor es mejor", MAE: "MAE (MW) · menor es mejor", R2: "R² · mayor es mejor" };
  const periodo = { test: "test (ene-2025 → oct-2026)", val: "validación (2023)", ajuste: "ajuste final (2016–2024)" }[estado.conjunto];
  document.getElementById("c-modelos").textContent = `${nombres[met]} en ${periodo}`;

  crear("g-modelos", {
    type: "bar",
    data: {
      labels: filas.map((f) => f.modelo),
      datasets: [{
        data: filas.map((f) => f[met]),
        backgroundColor: filas.map((f) => colorEnfoque(f.enfoque)),
        borderRadius: 4, borderSkipped: "start", barPercentage: 0.7, categoryPercentage: 0.9,
      }],
    },
    options: {
      indexAxis: "y",
      layout: { padding: { right: 48, left: 4 } },
      scales: {
        x: ejeY(null, { beginAtZero: true }),
        y: { grid: { display: false }, border: { color: tok("--eje") }, ticks: { color: tok("--texto"), autoSkip: false,
          callback(v) { const m = this.getLabelForValue(v); return this.chart.width < 560 ? nombreCorto(m) : m; } } },
      },
      plugins: {
        legend: {
          display: true,
          labels: {
            generateLabels: () => Object.entries(ENFOQUES).map(([k, t]) => ({
              text: t, fillStyle: colorEnfoque(k), strokeStyle: colorEnfoque(k), pointStyle: "rect", fontColor: tok("--texto-2"),
            })),
          },
          onClick: () => {},
        },
        tooltip: {
          callbacks: {
            title: (it) => it[0].label,
            label: (it) => { const f = filas[it.dataIndex]; return [`MAE ${fmt(f.MAE)} MW · RMSE ${fmt(f.RMSE)} MW`, `R² ${fmt(f.R2, 3)} · ${fmt(f.n)} días`]; },
          },
        },
        valores: { activo: true, color: tok("--texto"), formato: (v) => fmt(v, nd) },
      },
    },
    plugins: [pValores],
  });
  pintarTablaMetricas(filas);
}

function pintarTablaMetricas(filas) {
  const mejor = (k, asc) => filas.reduce((a, b) => ((asc ? b[k] < a[k] : b[k] > a[k]) ? b : a))[k];
  const mR = mejor("RMSE", true);
  document.getElementById("t-metricas").innerHTML = `
    <thead><tr><th>Enfoque</th><th>Modelo</th><th class="num">MAE (MW)</th><th class="num">RMSE (MW)</th><th class="num">R²</th><th class="num">Días</th></tr></thead>
    <tbody>${filas.map((f) => `<tr${f.RMSE === mR ? ' class="destacado"' : ""}>
      <td>${ENFOQUES[f.enfoque]}</td><td>${f.modelo}</td><td class="num">${fmt(f.MAE)}</td>
      <td class="num">${fmt(f.RMSE)}</td><td class="num">${fmt(f.R2, 3)}</td><td class="num">${fmt(f.n)}</td></tr>`).join("")}</tbody>`;
}

/* ---------- 3. Serie real vs predicha ---------- */
const PERIODOS = {
  test: ["2025-01-01", "2026-10-31"], 2025: ["2025-01-01", "2025-12-31"], 2026: ["2026-01-01", "2026-10-31"],
  verano: ["2025-12-01", "2026-02-28"], todo: ["2016-01-01", "2026-10-31"],
};

function pintarSerie() {
  const s = D.series, [ini, fin] = PERIODOS[estado.periodo];
  const idx = s.fecha.map((f, i) => i).filter((i) => s.fecha[i] >= ini && s.fecha[i] <= fin);
  const labels = idx.map((i) => s.fecha[i]);
  const real = idx.map((i) => s.real[i]), pred = idx.map((i) => s.pred[estado.modelo][i]);

  // Métricas del periodo visible (con los valores redondeados a 0,1 MW)
  let n = 0, sa = 0, s2 = 0, sr = 0, sp = 0;
  real.forEach((r, k) => { const p = pred[k]; if (p == null || r == null) return; const e = r - p; n++; sa += Math.abs(e); s2 += e * e; sr += e; sp += p; });
  const conjuntos = [...new Set(idx.map((i) => s.conjunto[i]).filter((c) => c !== "excluido"))].join(" + ");
  document.getElementById("kpis-serie").innerHTML = n ? `
    <span>MAE <strong>${fmt(sa / n)} MW</strong></span>
    <span>RMSE <strong>${fmt(Math.sqrt(s2 / n))} MW</strong></span>
    <span>Sesgo <strong>${fmtSigno(100 * sr / sp, 1)} %</strong></span>
    <span><strong>${fmt(n)}</strong> días · ${conjuntos}</span>` : "<span>Sin predicciones en este periodo</span>";

  const largo = labels.length > 800;
  crear("g-serie", {
    type: "line",
    data: {
      labels,
      datasets: [
        { label: "Real", data: real, borderColor: tok("--serie-1"), backgroundColor: tok("--serie-1"),
          borderWidth: largo ? 1 : 1.75, pointRadius: 0, pointHoverRadius: 4, spanGaps: false },
        { label: `Predicha (${nombreCorto(estado.modelo)})`, data: pred, borderColor: tok("--serie-2"), backgroundColor: tok("--serie-2"),
          borderWidth: largo ? 1 : 1.75, pointRadius: 0, pointHoverRadius: 4, spanGaps: false },
      ],
    },
    options: {
      interaction: { mode: "index", intersect: false },
      scales: { x: ejeXFechas(labels), y: ejeY(null) },
      plugins: {
        cruceta: { activo: true, color: tok("--eje") },
        tooltip: {
          callbacks: {
            title: (it) => fechaLarga(it[0].label) + (s.tipo[idx[it[0].dataIndex]] !== "Laborable" ? ` · ${s.tipo[idx[it[0].dataIndex]]}` : ""),
            label: (it) => `${it.dataset.label}: ${fmt(it.parsed.y)} MW`,
            afterBody: (it) => {
              const k = it[0].dataIndex, i = idx[k], r = real[k], p = pred[k];
              const lineas = [`Temperatura: ${fmt(s.temp[i], 1)} °C`];
              if (r != null && p != null) lineas.unshift(`Error: ${fmtSigno(100 * (r - p) / p, 1)} %`);
              return lineas;
            },
          },
        },
      },
    },
    plugins: [pCruceta],
  });
}

/* ---------- 4. Temperatura vs carga ---------- */
const TIPOS = ["Laborable", "Sábado", "Domingo o feriado"];
function pintarTemp() {
  const s = D.series, colores = [tok("--serie-1"), tok("--serie-2"), tok("--serie-3")];
  const [a0, a1] = estado.temp === "todo" ? [2016, 2026] : estado.temp.split("-").map(Number);
  const puntos = TIPOS.map(() => []);
  s.fecha.forEach((f, i) => {
    const a = +f.slice(0, 4);
    if (a < a0 || a > a1 || s.real[i] == null || s.temp[i] == null) return;
    puntos[TIPOS.indexOf(s.tipo[i])].push({ x: s.temp[i], y: s.real[i], f });
  });
  crear("g-temp", {
    type: "scatter",
    data: {
      datasets: TIPOS.map((t, k) => ({
        label: t, data: puntos[k], backgroundColor: conAlfa(colores[k], 0.6), borderColor: colores[k],
        borderWidth: 0, pointRadius: 2.5, pointHoverRadius: 6, pointHoverBorderWidth: 2, pointHoverBorderColor: tok("--superficie"),
      })),
    },
    options: {
      scales: {
        x: ejeY("Temperatura media ponderada (°C)", { type: "linear", min: D.limTemp[0], max: D.limTemp[1] }),
        y: ejeY("Carga (MW medios)", { min: D.limCarga[0], max: D.limCarga[1] }),
      },
      plugins: {
        lineasV: { valores: [D.resumen.seleccion.base_frio, D.resumen.seleccion.base_calor], color: tok("--texto-2"), colorTexto: tok("--texto-2") },
        tooltip: {
          callbacks: {
            title: (it) => fechaLarga(it[0].raw.f),
            label: (it) => `${it.dataset.label}: ${fmt(it.raw.y)} MW · ${fmt(it.raw.x, 1)} °C`,
          },
        },
      },
    },
    plugins: [pLineasV],
  });
}

/* ---------- 5. Inundaciones ---------- */
function pintarInundaciones() {
  const v = D.resumen.inundaciones, prin = v.find((x) => x.version === D.inund.version);
  const caida = v.map((x) => -x.caida_media_pct), peor = v.map((x) => -x.peor_dia_pct), gwh = v.map((x) => Math.round(x.energia_gwh / 10) * 10);
  document.getElementById("kpis-inund").innerHTML = `
    <article class="kpi"><p class="etiqueta">Caída media de la carga</p>
      <p class="valor">−${fmt(Math.min(...caida), 0)} a −${fmt(Math.max(...caida), 0)} %</p>
      <p class="detalle">Del ${fechaCorta(prin.inicio)} al ${fechaCorta(prin.ultimo_dia)} (${prin.dias} días, versión principal)</p></article>
    <article class="kpi"><p class="etiqueta">Peor día</p>
      <p class="valor">−${fmt(Math.min(...peor), 0)} a −${fmt(Math.max(...peor), 0)} %</p>
      <p class="detalle">${fechaLarga(prin.peor_dia)}</p></article>
    <article class="kpi"><p class="etiqueta">Energía no consumida o no suministrada</p>
      <p class="valor">≈ ${fmt(Math.min(...gwh))}–${fmt(Math.max(...gwh))} GWh</p>
      <p class="detalle">Rango según cómo se corrija el nivel del modelo (3 versiones)</p></article>`;

  const d = D.inund, labels = d.fecha;
  const iVent = d.en_ventana.map((b, i) => (b ? i : -1)).filter((i) => i >= 0);
  const franjas = { rangos: [[iVent[0], iVent[iVent.length - 1]]], color: tok("--franja") };
  const comun = (unidad, nd) => ({
    interaction: { mode: "index", intersect: false },
    scales: { x: ejeXFechas(labels), y: ejeY(null) },
    plugins: {
      franjas, cruceta: { activo: true, color: tok("--eje") },
      tooltip: { callbacks: { title: (it) => fechaLarga(it[0].label), label: (it) => `${it.dataset.label}: ${fmt(it.parsed.y, nd)}${unidad}` } },
    },
  });

  crear("g-inund", {
    type: "line",
    data: {
      labels,
      datasets: [
        { label: "Real", data: d.real, borderColor: tok("--serie-1"), backgroundColor: tok("--serie-1"), borderWidth: 1.75, pointRadius: 0, pointHoverRadius: 4 },
        { label: "Esperada sin inundación", data: d.esperada, borderColor: tok("--neutro"), backgroundColor: tok("--neutro"), borderWidth: 1.75, pointRadius: 0, pointHoverRadius: 4 },
      ],
    },
    options: comun(" MW", 0),
    plugins: [pFranjas, pCruceta],
  });

  const opc = comun(" %", 1);
  opc.plugins.bandaY = { desde: -d.banda7_pct, hasta: d.banda7_pct, color: tok("--sombra") };
  crear("g-inund-pct", {
    type: "line",
    data: {
      labels,
      datasets: [
        { label: "Media de 7 días", data: d.efecto_7d_pct, borderColor: tok("--serie-1-oscura"), backgroundColor: tok("--serie-1-oscura"), borderWidth: 2, pointRadius: 0, pointHoverRadius: 4 },
        { label: "Diario", data: d.efecto_pct, borderColor: conAlfa(tok("--serie-1"), 0.55), backgroundColor: tok("--serie-1"), borderWidth: 1, pointRadius: 0, pointHoverRadius: 4 },
      ],
    },
    options: opc,
    plugins: [pFranjas, pBandaY, pCruceta],
  });
}

/* ---------- 6. Residuos ---------- */
function pintarResiduos() {
  const r = D.residuos, est = r.estaciones;
  const valor = (conj, k) => est.map((e) => r.por_estacion.find((x) => x.modelo === estado.res && x.conjunto === conj && x.estacion === e)?.[k] ?? null);
  const conjuntos = [["ajuste", "Ajuste 2016–24", tok("--neutro")], ["test", "Test 2025–26", tok("--serie-1")]];
  const barras = (k, unidad, nd) => ({
    type: "bar",
    data: {
      labels: est,
      datasets: conjuntos.map(([c, t, col]) => ({
        label: t, data: valor(c, k), backgroundColor: col, borderRadius: 4, borderSkipped: "start",
        barPercentage: 0.8, categoryPercentage: 0.7,
      })),
    },
    options: {
      scales: { x: { grid: { display: false }, border: { color: tok("--eje") } }, y: ejeY(null, { beginAtZero: true }) },
      plugins: {
        tooltip: { callbacks: { label: (it) => {
          const x = r.por_estacion.find((z) => z.modelo === estado.res && z.conjunto === conjuntos[it.datasetIndex][0] && z.estacion === it.label);
          return `${it.dataset.label}: ${k === "sesgo_pct" ? fmtSigno(it.parsed.y, 1) : fmt(it.parsed.y, nd)}${unidad} · ${x.dias} días`;
        } } },
      },
    },
  });
  crear("g-estacion", barras("RMSE", " MW", 0));
  crear("g-sesgo", barras("sesgo_pct", " %", 1));

  document.getElementById("t-peores").innerHTML = `
    <thead><tr><th>Fecha</th><th>Día</th><th class="num">Real (MW)</th><th class="num">Predicha (MW)</th><th class="num">Error</th><th class="num">Temp. (°C)</th></tr></thead>
    <tbody>${r.peores_test_e6.map((p) => `<tr><td>${fechaLarga(p.fecha)}</td><td>${p.feriado ?? p.tipo}</td>
      <td class="num">${fmt(p.real)}</td><td class="num">${fmt(p.pred)}</td><td class="num">${fmtSigno(p.res_pct, 1)} %</td>
      <td class="num">${fmt(p.temp, 1)}</td></tr>`).join("")}</tbody>`;
}

/* ---------- filtros ---------- */
function segmentado(id, clave, repintar) {
  const g = document.getElementById(id);
  g.addEventListener("click", (e) => {
    const b = e.target.closest("button"); if (!b) return;
    g.querySelectorAll("button").forEach((x) => x.setAttribute("aria-checked", String(x === b)));
    estado[clave] = b.dataset.v; repintar();
  });
}

function pintarTodo() {
  aplicarDefectos();
  pintarKpis(); pintarModelos(); pintarSerie(); pintarTemp(); pintarInundaciones(); pintarResiduos();
}

async function iniciar() {
  const el = document.getElementById("estado");
  try {
    const nombres = ["resumen", "series", "residuos", "inundaciones"];
    const res = await Promise.all(nombres.map((n) => fetch(`data/${n}.json`).then((r) => { if (!r.ok) throw new Error(n); return r.json(); })));
    [D.resumen, D.series, D.residuos, D.inund] = res;
  } catch (e) {
    el.textContent = "No se pudieron cargar los datos. Si abres el archivo directamente, sírvelo con un servidor local (python -m http.server).";
    el.classList.add("error");
    return;
  }
  const vals = (a) => a.filter((x) => x != null);
  const t = vals(D.series.temp), c = vals(D.series.real);
  D.limTemp = [Math.floor(Math.min(...t) / 5) * 5, Math.ceil(Math.max(...t) / 5) * 5];
  D.limCarga = [Math.floor(Math.min(...c) / 500) * 500, Math.ceil(Math.max(...c) / 500) * 500];

  const sel = document.getElementById("f-modelo");
  sel.innerHTML = Object.keys(D.series.pred).map((m) => `<option${m === estado.modelo ? " selected" : ""}>${m}</option>`).join("");
  sel.addEventListener("change", () => { estado.modelo = sel.value; pintarSerie(); });
  segmentado("f-conjunto", "conjunto", pintarModelos);
  segmentado("f-metrica", "metrica", pintarModelos);
  segmentado("f-periodo", "periodo", pintarSerie);
  segmentado("f-temp", "temp", pintarTemp);
  segmentado("f-res", "res", pintarResiduos);

  document.getElementById("pie-generado").textContent =
    `Selección de modelo congelada el ${D.resumen.seleccion.congelado_en.slice(0, 10)}, antes de leer el test. Datos exportados el ${D.resumen.generado.slice(0, 10)}.`;
  el.remove();
  pintarTodo();
  // Repintar con los colores del tema si el sistema cambia entre claro y oscuro
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", pintarTodo);
}

document.addEventListener("DOMContentLoaded", iniciar);
