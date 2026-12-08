// Cliente mínimo de la API. La sesión viaja en una cookie httpOnly,
// así que JS nunca ve el token.
export async function api(path, { method = "GET", body } = {}) {
  const opts = {
    method,
    credentials: "same-origin",
    headers: { "X-Requested-With": "fetch" },
  };
  if (body !== undefined) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  const res = await fetch(path, opts);
  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = Array.isArray(data.detail)
      ? "Datos inválidos"
      : data.detail || `Error ${res.status}`;
    const err = new Error(detail);
    err.status = res.status;
    throw err;
  }
  return data;
}

export async function getMe() {
  try {
    return await api("/api/auth/me");
  } catch (e) {
    if (e.status === 401) return null;
    throw e;
  }
}

export async function logout() {
  await api("/api/auth/logout", { method: "POST" });
  location.href = "/";
}

export const ROLE_LABEL = {
  student: "Estudiante",
  professional: "Profesional",
  admin: "Admin",
};

export function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v);
  }
  for (const c of children) node.append(c ?? "");
  return node;
}

export const METRIC_LABEL = {
  mood: "Ánimo",
  anxiety: "Ansiedad",
  sleep_hours: "Sueño (h)",
  social: "Interacción social",
  stress: "Estrés",
  phq9: "PHQ-9",
  gad7: "GAD-7",
  phq9_item9: "PHQ-9 ítem 9",
};

export const DETECTOR_LABEL = {
  nivel: "Nivel (umbral absoluto)",
  cambio: "Cambio respecto a la línea base",
  tendencia: "Tendencia sostenida",
  crisis: "Señal de crisis",
};

export const QUALITY_LABEL = {
  calibrando: "Calibrando",
  confiable: "Confiable",
  comprometida: "Comprometida",
  insuficiente: "Insuficiente",
};

export const fmtDate = (ts) =>
  ts ? new Date(ts.length > 10 ? ts + "Z" : ts + "T12:00:00").toLocaleDateString("es-EC") : "—";

/** Rellena <nav id="nav"> según el rol (el rol real lo valida el servidor). */
export function renderNav(me) {
  const nav = document.getElementById("nav");
  if (!nav) return;
  const links = [["/app.html", "Inicio"]];
  if (me.role === "student") {
    links.push(["/checkin.html", "Check-in"], ["/game.html", "Juego"], ["/cards.html", "Apoyo"]);
  }
  if (me.role === "professional") links.push(["/professional.html", "Panel profesional"]);
  if (me.role === "admin") links.push(["/admin.html", "Administración"]);
  links.push(["/profile.html", "Perfil"]);
  nav.replaceChildren(
    ...links.map(([href, text]) =>
      el("a", { href, class: location.pathname === href ? "active" : "" }, text)),
    el("a", { href: "/crisis.html", class: "crisis-link" }, "Ayuda urgente"),
    el("button", { class: "link", type: "button", onclick: logout }, "Salir"),
  );
}

/** Página protegida: devuelve el usuario o redirige al login. */
export async function requireUser(roles) {
  const me = await getMe();
  if (!me) {
    location.replace("/");
    return null;
  }
  if (roles && !roles.includes(me.role)) {
    location.replace("/app.html");
    return null;
  }
  renderNav(me);
  return me;
}

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/sw.js").catch(() => {});
}
