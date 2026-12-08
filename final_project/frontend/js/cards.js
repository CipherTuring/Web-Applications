import { api, el, requireUser } from "./api.js";

const $ = (id) => document.getElementById(id);

// --- Respiración 4-4-6 -------------------------------------------------------
const PHASES = [["Inhala…", 4000], ["Sostén…", 4000], ["Exhala…", 6000]];
let timer = null;

function runPhase(i) {
  const [label, ms] = PHASES[i % PHASES.length];
  $("breath-label").textContent = label;
  timer = setTimeout(() => runPhase(i + 1), ms);
}

$("breath-btn").addEventListener("click", () => {
  const circle = $("breath");
  if (timer) {
    clearTimeout(timer);
    timer = null;
    circle.classList.remove("running");
    $("breath-label").textContent = "";
    $("breath-btn").textContent = "Empezar";
  } else {
    circle.classList.add("running");
    $("breath-btn").textContent = "Detener";
    runPhase(0);
  }
});

// --- Tarjetas ----------------------------------------------------------------
const me = await requireUser();
if (me) {
  const [cards, interventions] = await Promise.all([
    api("/api/cards"),
    me.role === "student" ? api("/api/interventions") : Promise.resolve([]),
  ]);
  const pending = new Map(
    interventions.filter((i) => !i.completed).map((i) => [i.type, i]),
  );
  const target = location.hash.slice(1);

  $("cards").replaceChildren(
    ...cards.map((c) => {
      const iv = pending.get(c.type);
      return el("article", { class: `card${c.type === target || iv ? " highlight" : ""}`, id: `card-${c.type}` },
        el("h3", {}, c.title),
        el("p", { class: "muted" }, c.summary),
        el("ul", {}, ...c.tips.map((t) => el("li", {}, t))),
        iv
          ? el("button", {
            class: "small", type: "button", style: "margin-top:0.75rem",
            onclick: async (e) => {
              await api(`/api/interventions/${iv.id}/complete`, { method: "POST" });
              e.target.replaceWith(el("p", { class: "msg ok" }, "¡Hecho!"));
            },
          }, "Lo intenté")
          : "");
    }),
  );
  document.getElementById(`card-${target}`)?.scrollIntoView({ behavior: "smooth" });
}
