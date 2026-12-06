"use strict";

const state = { csrfToken: null };
const $ = (id) => document.getElementById(id);
const els = {
  token: $("token"), remember: $("remember"),
  authBlock: $("auth-block"), authState: $("auth-state"), logoutBtn: $("logout-btn"),
  image: $("image"), uploadBtn: $("upload-btn"), repoInfo: $("repo-info"),
  status: $("status"), result: $("result"), resultLink: $("result-link"),
};

// Клиентская копия детектора — мгновенная пасхалка.
// Сервер проверяет независимо: обход через DevTools не даёт ничего.
const ATTACK_RE = /(\bunion\b[\s\S]{0,40}\bselect\b|\bselect\b[\s\S]{0,40}\bfrom\b|\bdrop\s+table\b|\b(or|and)\b\s*['"]?\d+['"]?\s*=\s*['"]?\d+|'\s*(or|and)\s*'|--\s|;\s*(drop|delete|insert|update)\b|\bsleep\s*\(|information_schema|<\s*(script|iframe|svg|img|object|embed)\b|javascript\s*:|\bon(error|load|click|mouseover|focus)\s*=|alert\s*\(|document\.cookie)/i;

function setStatus(text, kind = "") {
  els.status.textContent = text;      // только textContent — XSS исключён
  els.status.className = kind;
}

function rickroll() {
  const img = document.createElement("img");
  img.src = "img/rickroll.gif";
  img.alt = "Never gonna give you up";
  img.className = "meme";
  const caption = document.createElement("p");
  caption.className = "meme-caption";
  caption.textContent = "Never gonna give you up, never gonna let you down… 🎵";
  document.querySelector("main").replaceChildren(img, caption);
}

function setAuthorized(csrfToken) {
  state.csrfToken = csrfToken;
  els.uploadBtn.disabled = false;
  els.authBlock.classList.add("hidden");
  els.authState.classList.remove("hidden");
  setStatus("Доступ подтверждён, можно загружать.", "ok");
}

function setUnauthorized() {
  state.csrfToken = null;
  els.uploadBtn.disabled = true;
  els.authBlock.classList.remove("hidden");
  els.authState.classList.add("hidden");
}

async function api(path, options = {}) {
  const response = await fetch(path, { credentials: "same-origin", ...options });
  const data = await response.json().catch(() => ({}));
  if (data.easter_egg) { rickroll(); throw new Error("🎵"); }
  if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
  return data;
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// Клиентская проверка магических байтов — быстрый отказ до отправки.
// Сервер выполняет такую же проверку независимо.
async function sniffImage(file) {
  const b = new Uint8Array(await file.slice(0, 16).arrayBuffer());
  const isJpeg = b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff;
  const isPng = b[0] === 0x89 && b[1] === 0x50 && b[2] === 0x4e && b[3] === 0x47;
  const isGif = b[0] === 0x47 && b[1] === 0x49 && b[2] === 0x46 && b[3] === 0x38;
  const isWebp = b[0] === 0x52 && b[1] === 0x49 && b[2] === 0x46 && b[3] === 0x46
              && b[8] === 0x57 && b[9] === 0x45 && b[10] === 0x42 && b[11] === 0x50;
  return isJpeg || isPng || isGif || isWebp;
}

async function waitJob(jobId) {
  for (let i = 0; i < 60; i++) {
    await sleep(1000);
    const job = await api("api/jobs/" + jobId, {
      headers: { "X-CSRF-Token": state.csrfToken },
    });
    if (job.status === "done") return job;
    if (job.status === "error") throw new Error(job.error);
    setStatus(job.status === "running"
      ? "Загружаем в GitHub…" : "В очереди, ждём свободный слот…");
  }
  throw new Error("Время ожидания истекло, проверьте задачу позже");
}

// ---------- автоматическая проверка токена ----------

let authTimer = null;
let lastTriedToken = "";

async function tryAuth(token) {
  if (!token || token === lastTriedToken || state.csrfToken) return;
  if (ATTACK_RE.test(token)) { rickroll(); return; }
  lastTriedToken = token;
  setStatus("Проверяем токен…");
  try {
    const data = await api("api/auth", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token, remember: els.remember.checked }),
    });
    els.token.value = "";
    setAuthorized(data.csrf_token);
  } catch (err) {
    if (err.message !== "🎵") setStatus(err.message, "error");
  }
}

els.token.addEventListener("input", () => {
  clearTimeout(authTimer);
  const token = els.token.value.trim();
  if (token) authTimer = setTimeout(() => tryAuth(token), 1000);
});

els.token.addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    clearTimeout(authTimer);
    tryAuth(els.token.value.trim());
  }
});

// ---------- остальное ----------

async function init() {
  try {
    const meta = await api("api/meta");
    els.repoInfo.textContent = "Репозиторий: " + meta.repo + " (ветка " + meta.branch + ")";
    const session = await api("api/session");
    if (session.authenticated) setAuthorized(session.csrf_token);
  } catch (err) {
    if (err.message !== "🎵") setStatus("Сервер недоступен: " + err.message, "error");
  }
}

els.logoutBtn.addEventListener("click", async () => {
  await api("api/logout", { method: "POST" }).catch(() => {});
  lastTriedToken = "";
  setUnauthorized();
  setStatus("Сессия завершена.");
});

els.uploadBtn.addEventListener("click", async () => {
  const file = els.image.files[0];
  if (!file) { setStatus("Выберите файл.", "error"); return; }
  if (!state.csrfToken) { setStatus("Сначала введите токен.", "error"); return; }
  if (ATTACK_RE.test(file.name)) { rickroll(); return; }

  if (!(await sniffImage(file))) {
    setStatus("Недопустимый тип файла. Принимаются только JPEG, PNG, WebP и GIF.", "error");
    return;
  }

  const form = new FormData();
  form.append("image", file);

  els.uploadBtn.disabled = true;
  els.result.classList.add("hidden");
  setStatus("Отправляем на сервер…");
  try {
    const { job_id } = await api("api/upload", {
      method: "POST",
      headers: { "X-CSRF-Token": state.csrfToken },
      body: form,
    });
    const job = await waitJob(job_id);
    if (!/^https:\/\/raw\.githubusercontent\.com\//.test(job.url)) {
      throw new Error("Сервер вернул некорректную ссылку");
    }
    els.resultLink.href = job.url;
    els.resultLink.textContent = job.url;
    els.result.classList.remove("hidden");
    setStatus("Готово! Файл: " + job.filename, "ok");
  } catch (err) {
    if (err.message !== "🎵") {
      setStatus(err.message, "error");
      if (/Сессия|CSRF|токен/i.test(err.message)) setUnauthorized();
    }
  } finally {
    els.uploadBtn.disabled = !state.csrfToken;
  }
});

init();
