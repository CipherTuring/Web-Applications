import { api, el, requireUser } from "./api.js";
import { alertNode } from "./dashboard-view.js";

const $ = (id) => document.getElementById(id);

const FIELDS = [
  { key: "mood", label: "Ánimo", min: 0, max: 10, step: 1, value: 5, lo: "Muy bajo", hi: "Excelente" },
  { key: "anxiety", label: "Ansiedad", min: 0, max: 10, step: 1, value: 3, lo: "Nada", hi: "Muchísima" },
  { key: "stress", label: "Estrés", min: 0, max: 10, step: 1, value: 4, lo: "Nada", hi: "Muchísimo" },
  { key: "social", label: "Interacción social", min: 0, max: 10, step: 1, value: 5, lo: "Ninguna", hi: "Mucha" },
  { key: "sleep_hours", label: "Horas de sueño anoche", min: 0, max: 12, step: 0.5, value: 7, lo: "0 h", hi: "12 h" },
];

function renderSliders(initial = {}) {
  $("sliders").replaceChildren(
    ...FIELDS.map((f) => {
      const value = initial[f.key] ?? f.value;
      const out = el("output", { id: `o-${f.key}` }, String(value));
      const input = el("input", {
        type: "range", id: f.key, min: f.min, max: f.max, step: f.step, value,
        oninput: (e) => { out.textContent = e.target.value; },
      });
      return el("div", { class: "slider" },
        el("label", { for: f.key }, f.label, out),
        input,
        el("div", { class: "scale-hint" }, el("span", {}, f.lo), el("span", {}, f.hi)));
    }),
  );
}

const me = await requireUser(["student"]);
if (me) {
  const st = await api("/api/intake/status");
  if (!st.intake_done) location.replace("/intake.html");
  // Si ya hizo el check-in hoy, se precarga para editarlo.
  const rows = await api("/api/checkins?days=1");
  const today = new Date().toLocaleDateString("en-CA");
  renderSliders(rows.find((r) => r.local_date === today) ?? {});
}

$("form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const body = Object.fromEntries(FIELDS.map((f) => [f.key, Number($(f.key).value)]));
  ev.submitter.disabled = true;
  try {
    const r = await api("/api/checkins", { method: "POST", body });
    $("form").classList.add("hidden");
    $("done").classList.remove("hidden");
    $("done-text").textContent = r.new_alerts.length
      ? "Guardado. Notamos algunos cambios; te dejamos recomendaciones en tu inicio."
      : "Guardado. Gracias por registrar tu día.";
    $("done-alerts").replaceChildren(...r.new_alerts.map((a) => alertNode(a)));
  } catch (e) {
    $("msg").textContent = e.message;
    $("msg").className = "msg error";
    ev.submitter.disabled = false;
  }
});
