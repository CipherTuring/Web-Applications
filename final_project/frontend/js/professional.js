import { api, DETECTOR_LABEL, el, fmtDate, requireUser } from "./api.js";
import { drawSeries } from "./charts.js";
import { renderAlerts, renderQuality, renderScreenings } from "./dashboard-view.js";

const $ = (id) => document.getElementById(id);

async function openDetail(pseudo) {
  const d = await api(`/api/dashboard/patients/${encodeURIComponent(pseudo)}`);
  $("detail").classList.remove("hidden");
  $("d-pseudo").textContent = d.pseudonym_id;
  renderQuality(d.baseline, {
    quality: "d-quality", text: "d-quality-text", bar: "d-calib-bar", calib: "d-calib-text",
    professional: true,
  });
  renderAlerts($("d-alerts"), d.alerts);
  drawSeries(d.series, "pchart");
  renderScreenings($("d-screenings"), d.intake.history);
  $("detail").scrollIntoView({ behavior: "smooth" });
}

const me = await requireUser(["professional"]);
if (me) {
  const patients = await api("/api/dashboard/patients");
  $("patients").replaceChildren(
    ...(patients.length
      ? patients.map((p) =>
        el("tr", {},
          el("td", {}, el("strong", {}, p.pseudonym_id),
            p.crisis ? el("span", { class: "badge crisis", style: "margin-left:0.5rem" }, "Crisis") : ""),
          el("td", {}, String(p.open_alerts)),
          el("td", {}, ...p.detectors.map((d) =>
            el("span", { class: `badge ${d}`, style: "margin-right:0.25rem" }, DETECTOR_LABEL[d] ?? d))),
          el("td", {}, fmtDate(p.last_checkin)),
          el("td", {}, el("button", { class: "small", type: "button", onclick: () => openDetail(p.pseudonym_id) }, "Ver")),
        ))
      : [el("tr", {}, el("td", { colspan: "5", class: "muted" },
        "Ningún estudiante te ha dado consentimiento todavía."))]),
  );
}
