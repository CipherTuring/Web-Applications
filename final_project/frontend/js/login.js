import { api, getMe } from "./api.js";

const DOMAIN = "yachaytech.edu.ec";
const $ = (id) => document.getElementById(id);
let currentEmail = "";

function show(step) {
  $("step-email").classList.toggle("hidden", step !== "email");
  $("step-code").classList.toggle("hidden", step !== "code");
  (step === "email" ? $("email") : $("code")).focus();
}

function setMsg(id, text, kind = "error") {
  const m = $(id);
  m.textContent = text;
  m.className = `msg ${kind}`;
}

// Si ya hay sesión, ir directo a la app.
getMe().then((me) => { if (me) location.replace("/app.html"); });

$("form-email").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const email = $("email").value.trim().toLowerCase();
  // Validación rápida en el cliente; la que cuenta es la del servidor.
  if (email.split("@")[1] !== DOMAIN) {
    setMsg("msg-email", `Usa tu correo @${DOMAIN}`);
    return;
  }
  const btn = ev.submitter;
  btn.disabled = true;
  setMsg("msg-email", "");
  try {
    const res = await api("/api/auth/otp/request", { method: "POST", body: { email } });
    currentEmail = email;
    $("sent-to").textContent =
      `Enviamos un código a ${email}. Vence en ${res.ttl_minutes} minutos. ` +
      "Si no lo ves, revisa la carpeta \"Correo no deseado\".";
    $("code").value = "";
    setMsg("msg-code", "");
    show("code");
  } catch (e) {
    setMsg("msg-email", e.message);
  } finally {
    btn.disabled = false;
  }
});

$("form-code").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const code = $("code").value.trim();
  if (!/^\d{6}$/.test(code)) {
    setMsg("msg-code", "El código tiene 6 dígitos");
    return;
  }
  const btn = ev.submitter;
  btn.disabled = true;
  try {
    await api("/api/auth/otp/verify", {
      method: "POST",
      body: { email: currentEmail, code },
    });
    location.replace("/app.html");
  } catch (e) {
    setMsg("msg-code", e.message);
    btn.disabled = false;
  }
});

$("back").addEventListener("click", () => show("email"));
