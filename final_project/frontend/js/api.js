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
