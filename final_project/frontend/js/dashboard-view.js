// Piezas del dashboard que comparten el estudiante y el profesional.
import { DETECTOR_LABEL, METRIC_LABEL, QUALITY_LABEL, el, fmtDate } from "./api.js";

const QUALITY_TEXT = {
  calibrando: "Estamos aprendiendo cómo es tu semana normal. Mientras tanto ya funcionan los umbrales absolutos.",
  confiable: "Tu línea base se formó en un buen estado: el sistema compara cada día con tu propio normal.",
  comprometida: "Tu línea base se formó en un momento difícil, así que no la tomamos como tu \"normal\": "
    + "comparamos también con valores de estudiantes sanos.",
  insuficiente: "Hubo pocos check-ins durante la calibración. La seguimos extendiendo; "
    + "por ahora solo funcionan los umbrales absolutos.",
};

// Misma explicación vista por el profesional (en tercera persona).
const QUALITY_TEXT_PRO = {
  calibrando: "El estudiante está en su período de calibración. Ya funcionan los umbrales absolutos.",
  confiable: "La línea base se formó en un buen estado: se compara cada día con el normal del propio estudiante.",
  comprometida: "La línea base se formó en un momento difícil, así que no se toma como su \"normal\": "
    + "también se compara con valores de estudiantes sanos (referencia híbrida).",
  insuficiente: "Hubo pocos check-ins en la calibración; por ahora solo funcionan los umbrales absolutos.",
};

export function renderQuality(b, ids = {}) {
  const $ = (id) => document.getElementById(id);
  const q = $(ids.quality ?? "quality");
  q.textContent = QUALITY_LABEL[b.quality] ?? b.quality;
  q.className = `badge ${b.quality}`;
  const texts = ids.professional ? QUALITY_TEXT_PRO : QUALITY_TEXT;
  $(ids.text ?? "quality-text").textContent = texts[b.quality] ?? "";
  const bar = $(ids.bar ?? "calib-bar");
  const txt = $(ids.calib ?? "calib-text");
  if (b.quality === "calibrando" || b.quality === "insuficiente") {
    const day = Math.min(b.calibration_day, b.calibration_days);
    bar.style.width = `${Math.round((100 * day) / b.calibration_days)}%`;
    txt.textContent = `Día ${day} de ${b.calibration_days} · ${b.checkins} check-ins `
      + `(mínimo ${b.min_checkins}).`;
  } else {
    bar.style.width = "100%";
    txt.textContent = b.calibrated_at ? `Calibrada el ${fmtDate(b.calibrated_at)}.` : "";
  }
}

export function alertNode(a, onSeen) {
  const metrics = a.metrics_triggered.map((m) => METRIC_LABEL[m] ?? m).join(", ");
  return el("div", { class: `banner ${a.detector === "crisis" || a.detector === "nivel" ? "danger" : "warn"}` },
    el("strong", {}, DETECTOR_LABEL[a.detector] ?? a.detector),
    el("span", { class: "muted" }, ` · ${fmtDate(a.ts)}`),
    el("p", { style: "margin:0.25rem 0 0" }, metrics ? `Métricas: ${metrics}` : ""),
    onSeen && a.status === "active"
      ? el("button", { class: "small", type: "button", style: "margin-top:0.5rem", onclick: () => onSeen(a) },
        "Entendido")
      : "",
  );
}

export function renderAlerts(container, alerts, onSeen) {
  container.replaceChildren(
    ...(alerts.length
      ? alerts.map((a) => alertNode(a, onSeen))
      : [el("p", { class: "muted" }, "No hay alertas activas.")]),
  );
}

const PHASE = { intake: "Inicial", fin_calibracion: "Fin de calibración", seguimiento: "Seguimiento" };

export function renderScreenings(tbody, history) {
  tbody.replaceChildren(
    ...history.slice().reverse().map((s) =>
      el("tr", {},
        el("td", {}, fmtDate(s.date)),
        el("td", {}, PHASE[s.phase] ?? s.phase),
        el("td", { class: s.phq9 >= 10 ? "muted" : "" }, String(s.phq9)),
        el("td", {}, String(s.gad7)),
      )),
  );
}
