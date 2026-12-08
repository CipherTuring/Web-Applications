import { api, el, requireUser, ROLE_LABEL } from "./api.js";

const $ = (id) => document.getElementById(id);
const fmt = (ts) => (ts ? new Date(ts + "Z").toLocaleString("es-EC") : "—");

function setMsg(text, kind = "error") {
  $("msg-allow").textContent = text;
  $("msg-allow").className = `msg ${kind}`;
}

async function loadAllowlist() {
  const rows = await api("/api/admin/allowlist");
  $("allow-body").replaceChildren(
    ...rows.map((r) =>
      el("tr", {},
        el("td", {}, r.email),
        el("td", {}, r.cargo ?? ""),
        el("td", {}, r.unidad ?? ""),
        el("td", {}, r.active ? "Activo" : "Inactivo"),
        el("td", {}, r.active
          ? el("button", {
              class: "small danger",
              type: "button",
              onclick: async () => {
                if (!confirm(`¿Quitar a ${r.email} de la lista?`)) return;
                await api(`/api/admin/allowlist/${encodeURIComponent(r.email)}`,
                  { method: "DELETE" });
                await refresh();
              },
            }, "Quitar")
          : ""),
      )),
  );
}

async function loadUsers() {
  const rows = await api("/api/admin/users");
  $("users-body").replaceChildren(
    ...rows.map((u) =>
      el("tr", {},
        el("td", {}, u.pseudonym_id),
        el("td", {}, u.email),
        el("td", {}, el("span", { class: `badge ${u.role}` }, ROLE_LABEL[u.role] ?? u.role)),
        el("td", {}, u.role_source),
        el("td", {}, fmt(u.last_login)),
        el("td", {}, u.role === "professional"
          ? el("button", {
              class: "small danger",
              type: "button",
              onclick: async () => {
                if (!confirm(`¿Revocar el rol profesional de ${u.email}?`)) return;
                await api(`/api/admin/users/${u.id}/revoke-professional`, { method: "POST" });
                await refresh();
              },
            }, "Revocar")
          : ""),
      )),
  );
}

async function loadAudit() {
  const rows = await api("/api/admin/audit?limit=50");
  $("audit-body").replaceChildren(
    ...rows.map((a) =>
      el("tr", {},
        el("td", {}, fmt(a.ts)),
        el("td", {}, a.action),
        el("td", {}, a.target ?? ""),
        el("td", {}, a.detail ? JSON.stringify(a.detail) : ""),
      )),
  );
}

const REQ_STATUS = { pending: "Pendiente", approved: "Aprobada", rejected: "Rechazada" };

function reqMsg(text, kind = "error") {
  $("msg-req").textContent = text;
  $("msg-req").className = `msg ${kind}`;
}

async function loadRequests() {
  const rows = await api("/api/admin/professional-requests");
  $("req-body").replaceChildren(
    ...(rows.length ? rows.map((r) =>
      el("tr", {},
        el("td", {}, fmt(r.created_at)),
        el("td", {}, r.email ?? ""),
        el("td", {}, r.senescyt_registro),
        el("td", {}, `${r.cargo} / ${r.unidad}`),
        el("td", {}, r.justificacion ?? ""),
        el("td", {}, REQ_STATUS[r.status] ?? r.status, r.motivo ? ` (${r.motivo})` : ""),
        el("td", {}, r.status === "pending"
          ? el("span", { class: "actions", style: "margin:0" },
            el("button", {
              class: "small", type: "button",
              onclick: async () => {
                if (!confirm(`¿Verificaste el registro SENESCYT de ${r.email}? Se aprobará el rol profesional.`)) return;
                try {
                  await api(`/api/admin/professional-requests/${r.id}/approve`, { method: "POST" });
                  reqMsg("Solicitud aprobada", "ok");
                  await refresh();
                } catch (e) { reqMsg(e.message); }
              },
            }, "Aprobar"),
            el("button", {
              class: "small danger", type: "button",
              onclick: async () => {
                const motivo = prompt("Motivo del rechazo:");
                if (!motivo) return;
                try {
                  await api(`/api/admin/professional-requests/${r.id}/reject`,
                    { method: "POST", body: { motivo } });
                  reqMsg("Solicitud rechazada", "ok");
                  await refresh();
                } catch (e) { reqMsg(e.message); }
              },
            }, "Rechazar"))
          : ""),
      )) : [el("tr", {}, el("td", { colspan: "7", class: "muted" }, "No hay solicitudes."))]),
  );
}

async function refresh() {
  await Promise.all([loadRequests(), loadAllowlist(), loadUsers(), loadAudit()]);
}

const me = await requireUser(["admin"]);
if (me) await refresh();

$("form-allow").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  try {
    await api("/api/admin/allowlist", {
      method: "POST",
      body: {
        email: $("a-email").value,
        cargo: $("a-cargo").value || null,
        unidad: $("a-unidad").value || null,
      },
    });
    ev.target.reset();
    setMsg("Agregado a la lista blanca", "ok");
    await refresh();
  } catch (e) {
    setMsg(e.message);
  }
});

