import { api, el, requireUser, ROLE_LABEL } from "./api.js";
import { drawReaction, drawSeries } from "./charts.js";
import { renderAlerts, renderQuality, renderScreenings } from "./dashboard-view.js";

const $ = (id) => document.getElementById(id);

async function loadStudent() {
  const d = await api("/api/dashboard/me");
  if (!d.intake.intake_done) {
    location.replace("/intake.html");
    return;
  }
  $("student").classList.remove("hidden");

  // Avisos
  const banners = [];
  if (d.alerts.some((a) => a.detector === "crisis")) {
    banners.push(el("div", { class: "banner danger" },
      el("h3", {}, "No estás solo/a"),
      el("p", {}, "Notamos una respuesta que nos preocupa. Hay ayuda disponible ahora mismo."),
      el("a", { class: "btn danger", href: "/crisis.html" }, "Ver recursos de ayuda")));
  } else if (d.show_support) {
    banners.push(el("div", { class: "banner warn" },
      el("h3", {}, "Recursos de apoyo"),
      el("p", {}, "Tus respuestas sugieren que estás pasando por un momento difícil. "
        + "Te recomendamos acercarte a Bienestar Estudiantil."),
      el("a", { class: "btn secondary", href: "/cards.html" }, "Ver apoyo")));
  }
  if (d.intake.fin_calibracion_due) {
    banners.push(el("div", { class: "banner info" },
      el("strong", {}, "Terminaste tus dos semanas de calibración. "),
      "Completa de nuevo el PHQ-9 y el GAD-7 para cerrar tu línea base. ",
      el("a", { href: "/intake.html" }, "Responder ahora")));
  }
  $("banners").replaceChildren(...banners);

  // Hoy
  const actions = [];
  if (d.checkin_today) {
    $("today-text").textContent = "Ya hiciste tu check-in de hoy. ¡Gracias!";
    actions.push(el("a", { class: "btn secondary", href: "/checkin.html" }, "Editar check-in"));
  } else {
    $("today-text").textContent = "Tu check-in de hoy toma 2 minutos.";
    actions.push(el("a", { class: "btn", href: "/checkin.html" }, "Hacer check-in"));
  }
  actions.push(el("a", { class: "btn secondary", href: "/game.html" }, "Juego de reacción"));
  if (d.intake.seguimiento_available) {
    actions.push(el("a", { class: "btn secondary", href: "/intake.html" }, "Cuestionario semanal"));
  }
  $("today-actions").replaceChildren(...actions);

  renderQuality(d.baseline);
  renderAlerts($("alerts"), d.alerts, async (a) => {
    await api(`/api/alerts/${a.id}/seen`, { method: "POST" });
    await loadStudent();
  });
  drawSeries(d.series);
  renderScreenings($("screenings"), d.intake.history);
  $("rt-empty").classList.toggle("hidden", d.cognitive.length > 0);
  if (d.cognitive.length) drawReaction(d.cognitive);

  $("interventions").replaceChildren(
    ...(d.interventions.length
      ? d.interventions.map((i) =>
        el("a", { class: "btn secondary", href: `/cards.html#${i.type}` }, i.title))
      : [el("a", { class: "btn secondary", href: "/cards.html" }, "Ejercicio de respiración")]),
  );
}

const me = await requireUser();
if (me) {
  $("hello").textContent = `Hola, ${me.email.split("@")[0]}`;
  $("role").textContent = ROLE_LABEL[me.role] ?? me.role;
  $("role").classList.add(me.role);
  $("pseudonym").textContent = me.pseudonym_id;
  if (me.role === "student") await loadStudent();
  $("professional").classList.toggle("hidden", me.role !== "professional");
  $("admin").classList.toggle("hidden", me.role !== "admin");
}
