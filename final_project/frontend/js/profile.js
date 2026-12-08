import { api, el, fmtDate, requireUser, ROLE_LABEL } from "./api.js";

const $ = (id) => document.getElementById(id);
const STATUS = { pending: "Pendiente", approved: "Aprobada", rejected: "Rechazada" };

async function loadProfessionals() {
  const pros = await api("/api/professionals");
  $("pros-body").replaceChildren(
    ...(pros.length
      ? pros.map((p) =>
        el("tr", {},
          el("td", {}, p.email),
          el("td", {}, p.cargo ?? ""),
          el("td", {}, p.unidad ?? ""),
          el("td", {},
            el("button", {
              class: `small${p.consented ? " danger" : ""}`,
              type: "button",
              onclick: async () => {
                try {
                  await api("/api/consents", {
                    method: "POST",
                    body: { professional: p.pseudonym_id, granted: !p.consented },
                  });
                  $("msg-consent").textContent = p.consented
                    ? "Permiso retirado." : "Permiso concedido.";
                  $("msg-consent").className = "msg ok";
                  await loadProfessionals();
                } catch (e) {
                  $("msg-consent").textContent = e.message;
                  $("msg-consent").className = "msg error";
                }
              },
            }, p.consented ? "Retirar permiso" : "Autorizar")),
        ))
      : [el("tr", {}, el("td", { colspan: "4", class: "muted" }, "Aún no hay profesionales verificados."))]),
  );
}

async function loadRequests() {
  const reqs = await api("/api/professional-requests/me");
  $("my-requests").replaceChildren(
    ...reqs.map((r) =>
      el("div", { class: `banner ${r.status === "rejected" ? "warn" : "info"}` },
        el("strong", {}, `Solicitud ${STATUS[r.status] ?? r.status}`),
        ` · enviada el ${fmtDate(r.created_at)} · SENESCYT ${r.senescyt_registro}`,
        r.motivo ? el("p", { style: "margin:0.25rem 0 0" }, `Motivo: ${r.motivo}`) : "")),
  );
  $("form-request").classList.toggle("hidden", reqs.some((r) => r.status === "pending"));
}

const me = await requireUser();
if (me) {
  $("email").textContent = me.email;
  $("pseudonym").textContent = me.pseudonym_id;
  $("role").textContent = ROLE_LABEL[me.role] ?? me.role;
  if (me.role === "student") {
    $("consent-card").classList.remove("hidden");
    $("request-card").classList.remove("hidden");
    await Promise.all([loadProfessionals(), loadRequests()]);
  }
}

$("form-request").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  try {
    await api("/api/professional-requests", {
      method: "POST",
      body: {
        senescyt_registro: $("senescyt").value.trim(),
        cargo: $("cargo").value.trim(),
        unidad: $("unidad").value.trim(),
        justificacion: $("justif").value.trim() || null,
      },
    });
    ev.target.reset();
    $("msg-request").textContent = "Solicitud enviada. Un administrador la revisará.";
    $("msg-request").className = "msg ok";
    await loadRequests();
  } catch (e) {
    $("msg-request").textContent = e.message;
    $("msg-request").className = "msg error";
  }
});
