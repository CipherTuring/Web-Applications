// Juego de tiempo de reacción (Canvas). 10 intentos con espera aleatoria.
import { api, requireUser } from "./api.js";

const TRIALS = 10;
const canvas = document.getElementById("game-canvas");
const ctx = canvas.getContext("2d");
const $ = (id) => document.getElementById(id);

const COLORS = { idle: "#1f7a5c", wait: "#b3261e", go: "#2e9d5b", early: "#9a6400", done: "#234c9a" };

let state = "idle";
let times = [];
let errors = 0;
let goAt = 0;
let startedAt = 0;
let timer = null;

function paint(bg, title, subtitle = "") {
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.fillStyle = "#fff";
  ctx.textAlign = "center";
  ctx.font = "bold 56px system-ui, sans-serif";
  ctx.fillText(title, canvas.width / 2, canvas.height / 2);
  ctx.font = "28px system-ui, sans-serif";
  ctx.fillText(subtitle, canvas.width / 2, canvas.height / 2 + 56);
  ctx.font = "22px system-ui, sans-serif";
  if (state !== "idle" && state !== "done") {
    ctx.fillText(`Intento ${Math.min(times.length + 1, TRIALS)} de ${TRIALS} · errores: ${errors}`,
      canvas.width / 2, canvas.height - 32);
  }
}

function scheduleGo() {
  state = "wait";
  paint(COLORS.wait, "Espera…", "Toca cuando esté verde");
  const delay = 1200 + Math.random() * 2800;
  timer = setTimeout(() => {
    state = "go";
    goAt = performance.now();
    paint(COLORS.go, "¡AHORA!");
  }, delay);
}

async function finish() {
  state = "done";
  const mean = times.reduce((a, b) => a + b, 0) / times.length;
  const duration = (performance.now() - startedAt) / 1000;
  paint(COLORS.done, `${Math.round(mean)} ms`, `promedio · ${errors} error(es)`);
  $("after").classList.remove("hidden");
  try {
    await api("/api/cognitive", {
      method: "POST",
      body: { game: "reaction_time", rt_mean: mean, errors, duration },
    });
    $("msg").textContent = "Resultado guardado.";
    $("msg").className = "msg ok";
  } catch (e) {
    $("msg").textContent = `No se pudo guardar: ${e.message}`;
    $("msg").className = "msg error";
  }
}

function press() {
  if (state === "idle") {
    times = [];
    errors = 0;
    startedAt = performance.now();
    $("after").classList.add("hidden");
    $("msg").textContent = "";
    scheduleGo();
  } else if (state === "wait") {
    clearTimeout(timer);
    errors += 1;
    state = "early";
    paint(COLORS.early, "¡Muy pronto!", "Espera al verde");
    timer = setTimeout(scheduleGo, 1000);
  } else if (state === "go") {
    const rt = performance.now() - goAt;
    times.push(rt);
    if (times.length >= TRIALS) finish();
    else {
      state = "between";
      paint(COLORS.idle, `${Math.round(rt)} ms`);
      timer = setTimeout(scheduleGo, 800);
    }
  }
}

canvas.addEventListener("pointerdown", (e) => { e.preventDefault(); press(); });
canvas.addEventListener("keydown", (e) => {
  if (e.code === "Space" || e.code === "Enter") { e.preventDefault(); press(); }
});
$("again").addEventListener("click", () => {
  state = "idle";
  press();
  canvas.focus();
});

await requireUser(["student"]);
paint(COLORS.idle, "Toca para empezar", "o presiona la barra espaciadora");
canvas.focus();
