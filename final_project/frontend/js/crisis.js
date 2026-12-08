import { api, el } from "./api.js";

const $ = (id) => document.getElementById(id);

if (new URLSearchParams(location.search).get("from") === "intake") {
  $("from-intake").classList.remove("hidden");
}

// Esta página no exige sesión: tiene que abrir siempre.
try {
  const resources = await api("/api/crisis-resources");
  $("resources").replaceChildren(
    ...resources.map((r) =>
      el("li", {},
        el("div", { class: "contact" }, r.contact),
        el("strong", {}, r.name),
        el("div", { class: "muted" }, r.detail))),
  );
} catch {
  // Sin conexión: queda el respaldo estático con el 911.
}
