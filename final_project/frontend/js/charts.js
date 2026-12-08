// Gráficos del dashboard (Chart.js se carga como script global en la página).
import { METRIC_LABEL } from "./api.js";

const COLORS = {
  mood: "#1f7a5c",
  anxiety: "#b3261e",
  social: "#234c9a",
  stress: "#9a6400",
  sleep_hours: "#6a3fa0",
};

const charts = {};

function draw(id, config) {
  const canvas = document.getElementById(id);
  if (!canvas || !window.Chart) return;
  charts[id]?.destroy();
  charts[id] = new window.Chart(canvas, config);
}

function dataset(series, metric) {
  return {
    label: METRIC_LABEL[metric],
    data: series.map((d) => d[metric]),
    borderColor: COLORS[metric],
    backgroundColor: COLORS[metric],
    tension: 0.25,
    spanGaps: true,
    // Días excluidos de la línea base: punto hueco.
    pointBackgroundColor: series.map((d) => (d.excluded ? "#fff" : COLORS[metric])),
    pointRadius: series.map((d) => (d.excluded ? 5 : 3)),
  };
}

const base = (yMin, yMax) => ({
  responsive: true,
  maintainAspectRatio: false,
  interaction: { mode: "index", intersect: false },
  scales: { y: { min: yMin, max: yMax } },
  plugins: { legend: { position: "bottom" } },
});

export function drawSeries(series, prefix = "chart") {
  const labels = series.map((d) => d.date.slice(5));
  draw(`${prefix}-scales`, {
    type: "line",
    data: { labels, datasets: ["mood", "anxiety", "stress", "social"].map((m) => dataset(series, m)) },
    options: base(0, 10),
  });
  draw(`${prefix}-sleep`, {
    type: "line",
    data: { labels, datasets: [dataset(series, "sleep_hours")] },
    options: base(0, 12),
  });
}

export function drawReaction(results, id = "chart-rt") {
  draw(id, {
    type: "line",
    data: {
      labels: results.map((r) => new Date(r.ts + "Z").toLocaleDateString("es-EC")),
      datasets: [{
        label: "Tiempo de reacción medio (ms)",
        data: results.map((r) => Math.round(r.rt_mean)),
        borderColor: "#234c9a",
        backgroundColor: "#234c9a",
        tension: 0.25,
      }],
    },
    options: { ...base(undefined, undefined), scales: {} },
  });
}
