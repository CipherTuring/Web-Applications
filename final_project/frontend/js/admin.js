import { api, el, getMe, logout, ROLE_LABEL } from "./api.js";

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

async function refresh() {
  await Promise.all([loadAllowlist(), loadUsers(), loadAudit()]);
}

const me = await getMe();
if (!me) location.replace("/");
else if (me.role !== "admin") location.replace("/app.html");
else await refresh();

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

$("logout").addEventListener("click", logout);
