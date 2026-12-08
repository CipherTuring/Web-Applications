import { api, el, requireUser } from "./api.js";

const $ = (id) => document.getElementById(id);

// Versiones en español del PHQ-9 (Kroenke et al., 2001) y del GAD-7 (Spitzer et al., 2006).
const PHQ9 = [
  "Poco interés o placer en hacer cosas",
  "Se ha sentido decaído(a), deprimido(a) o sin esperanzas",
  "Ha tenido dificultad para quedarse o permanecer dormido(a), o ha dormido demasiado",
  "Se ha sentido cansado(a) o con poca energía",
  "Sin apetito o ha comido en exceso",
  "Se ha sentido mal con usted mismo(a), o que es un fracaso, o que ha quedado mal con usted mismo(a) o con su familia",
  "Ha tenido dificultad para concentrarse en ciertas actividades, como leer o ver televisión",
  "¿Se ha movido o hablado tan lento que otras personas podrían haberlo notado? O lo contrario: muy inquieto(a) o agitado(a)",
  "Pensamientos de que estaría mejor muerto(a) o de lastimarse de alguna manera",
];
const GAD7 = [
  "Se ha sentido nervioso(a), ansioso(a) o con los nervios de punta",
  "No ha sido capaz de parar o controlar su preocupación",
  "Se ha preocupado demasiado por motivos diferentes",
  "Ha tenido dificultad para relajarse",
  "Se ha sentido tan inquieto(a) que no ha podido quedarse quieto(a)",
  "Se ha molestado o irritado fácilmente",
  "Ha tenido miedo de que algo terrible fuera a pasar",
];
const OPTIONS = ["Ningún día", "Varios días", "Más de la mitad de los días", "Casi todos los días"];

function renderQuestions(fieldset, items, prefix) {
  items.forEach((text, i) => {
    const name = `${prefix}${i}`;
    fieldset.append(
      el("div", { class: "question" },
        el("p", {}, `${i + 1}. ${text}`),
        el("div", { class: "options", role: "radiogroup" },
          ...OPTIONS.map((label, v) =>
            el("label", {},
              el("input", { type: "radio", name, value: String(v), required: "" }),
              el("span", {}, label))))),
    );
  });
}

function collect(prefix, n) {
  const out = [];
  for (let i = 0; i < n; i++) {
    const checked = document.querySelector(`input[name="${prefix}${i}"]:checked`);
    if (!checked) return null;
    out.push(Number(checked.value));
  }
  return out;
}

const me = await requireUser(["student", "professional", "admin"]);
if (me) {
  const status = await api("/api/intake/status");
  if (status.next_phase === "fin_calibracion") {
    $("title").textContent = "Cierre de la calibración";
    $("intro").textContent = "Llevas dos semanas registrando tu bienestar. Responde de nuevo "
      + "estas preguntas para que el sistema sepa en qué estado se formó tu línea base.";
  } else if (status.intake_done) {
    $("title").textContent = "Cuestionario semanal (opcional)";
    $("intro").textContent = "Repetir estas preguntas cada semana ayuda a detectar cambios a tiempo.";
  }
  renderQuestions($("phq"), PHQ9, "phq");
  renderQuestions($("gad"), GAD7, "gad");
}

$("form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const phq9_items = collect("phq", 9);
  const gad7_items = collect("gad", 7);
  if (!phq9_items || !gad7_items) {
    $("msg").textContent = "Responde todas las preguntas, por favor.";
    $("msg").className = "msg error";
    return;
  }
  const btn = ev.submitter;
  btn.disabled = true;
  try {
    const r = await api("/api/intake", { method: "POST", body: { phq9_items, gad7_items } });
    if (r.crisis) {
      location.href = "/crisis.html?from=intake";
      return;
    }
    $("form").classList.add("hidden");
    $("result").classList.remove("hidden");
    $("r-phq").textContent = `${r.phq9} (${r.phq9_severity})`;
    $("r-gad").textContent = `${r.gad7} (${r.gad7_severity})`;
    $("r-text").textContent = r.phq9 >= 10 || r.gad7 >= 10
      ? "Tus respuestas indican que estás pasando por un momento difícil. Te mostraremos recursos "
        + "de apoyo y te sugerimos hablar con Bienestar Estudiantil."
      : "Gracias por responder. Ahora registra tu bienestar con un check-in breve cada día.";
    if (r.phase !== "intake") $("r-next").textContent = "Ir al check-in";
    window.scrollTo({ top: 0 });
  } catch (e) {
    $("msg").textContent = e.message;
    $("msg").className = "msg error";
  } finally {
    btn.disabled = false;
  }
});
