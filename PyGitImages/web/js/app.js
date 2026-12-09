"use strict";

// ---------- i18n: EN по умолчанию, выбор хранится в localStorage ----------

const I18N = {
  en: {
    serverChecking: "Checking server…", serverOk: "Server OK", serverDown: "Server unavailable",
    fileLabel: "Image or GIF (JPEG / PNG / WebP / GIF)",
    dropTitle: "Choose or drag an image", pasteHint: "Paste",
    dropLimits: "Max 10MB • JPG, PNG, GIF, WebP",
    tokenLabel: "Access token", tokenPlaceholder: "Validation runs automatically",
    rememberLabel: "Remember session on this device",
    accessGranted: "Access granted.", logout: "Log out", uploadBtn: "Upload image",
    directLink: "Direct link", copy: "Copy", copied: "Copied ✓", apiLink: "API",
    checkingToken: "Checking token…", readyToUpload: "Access granted, ready to upload.",
    sessionEnded: "Session ended.", chooseFile: "Choose a file first.",
    enterToken: "Enter the token first.",
    badFileType: "Invalid file type. Only JPEG, PNG, WebP and GIF are accepted.",
    sending: "Uploading file to server…", inQueue: "Queued, waiting for a free slot…",
    uploadingImageServer: "Uploading…", preparingLink: "Preparing link…",
    waitTimeout: "Timed out, check the job later", badLink: "Server returned an invalid link",
    networkError: "Network error while uploading the file",
    done: "Done! File: ",
    apiTitle: "API documentation",
    apiIntro: "Upload images via curl using a Bearer access token.",
    apiUploadTitle: "1. Upload an image", apiJobTitle: "2. Poll the job status",
    apiOtherTitle: "Other endpoints",
    apiMeta: "server info (no auth)",
    apiAuth: 'cookie session: {"token": "...", "remember": true}',
    apiSession: "check remembered session", apiLogout: "end cookie session",
    apiNote: "Only JPEG, PNG, WebP and GIF are accepted (magic-byte check). Job statuses: queued → running → done | error.",
  },
  ru: {
    serverChecking: "Проверяем сервер…", serverOk: "Сервер ОК", serverDown: "Сервер недоступен",
    fileLabel: "Картинка или GIF (JPEG / PNG / WebP / GIF)",
    dropTitle: "Выберите или перетащите изображение", pasteHint: "Вставить",
    dropLimits: "Макс. 10 МБ • JPG, PNG, GIF, WebP",
    tokenLabel: "Токен доступа", tokenPlaceholder: "Проверка выполнится автоматически",
    rememberLabel: "Запомнить сессию на этом устройстве",
    accessGranted: "Доступ подтверждён.", logout: "Выйти", uploadBtn: "Загрузить картинку",
    directLink: "Прямая ссылка", copy: "Копировать", copied: "Скопировано ✓", apiLink: "API",
    checkingToken: "Проверяем токен…", readyToUpload: "Доступ подтверждён, можно загружать.",
    sessionEnded: "Сессия завершена.", chooseFile: "Выберите файл.",
    enterToken: "Сначала введите токен.",
    badFileType: "Недопустимый тип файла. Принимаются только JPEG, PNG, WebP и GIF.",
    sending: "Отправка файла на сервер…", inQueue: "В очереди, ждём свободный слот…",
    uploadingImageServer: "Загружаем…", preparingLink: "Подготовка ссылки…",
    waitTimeout: "Время ожидания истекло, проверьте задачу позже", badLink: "Сервер вернул некорректную ссылку",
    networkError: "Ошибка сети при отправке файла",
    done: "Готово! Файл: ",
    apiTitle: "Документация API",
    apiIntro: "Загрузка картинок через curl с Bearer-токеном доступа.",
    apiUploadTitle: "1. Загрузить картинку", apiJobTitle: "2. Узнать статус задачи",
    apiOtherTitle: "Остальные эндпоинты",
    apiMeta: "информация о сервере (без авторизации)",
    apiAuth: 'cookie-сессия: {"token": "...", "remember": true}',
    apiSession: "проверка запомненной сессии", apiLogout: "завершение cookie-сессии",
    apiNote: "Принимаются только JPEG, PNG, WebP и GIF (проверка по магическим байтам). Статусы задач: queued → running → done | error.",
  },
};

let lang = "en";
try { lang = localStorage.getItem("ghih_lang") === "ru" ? "ru" : "en"; } catch (_) {}
const t = (key) => (I18N[lang] && I18N[lang][key]) || I18N.en[key] || key;

function applyLang() {
  document.documentElement.lang = lang;
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    el.textContent = t(el.dataset.i18n);          // только textContent — XSS исключён
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
    el.placeholder = t(el.dataset.i18nPlaceholder);
  });
  document.getElementById("lang-en").classList.toggle("active", lang === "en");
  document.getElementById("lang-ru").classList.toggle("active", lang === "ru");
}

function setLang(next) {
  lang = next;
  try { localStorage.setItem("ghih_lang", next); } catch (_) {}
  applyLang();
  // обновляем динамические надписи под новый язык
  if (state.serverOk !== null) setServerStatus(state.serverOk);
}

document.getElementById("lang-en").addEventListener("click", () => setLang("en"));
document.getElementById("lang-ru").addEventListener("click", () => setLang("ru"));

const state = { csrfToken: null, serverOk: null };
const $ = (id) => document.getElementById(id);
const els = {
  token: $("token"), remember: $("remember"),
  authBlock: $("auth-block"), authState: $("auth-state"), logoutBtn: $("logout-btn"),
  image: $("image"), uploadBtn: $("upload-btn"),
  serverStatus: $("server-status"),
  status: $("status"), result: $("result"), resultLink: $("result-link"),
  copyBtn: $("copy-btn"),
  progressWrap: $("progress-wrap"), progressBar: $("progress-bar"),
  progressLabel: $("progress-label"),
  dropzone: $("dropzone"), dropzoneFile: $("dropzone-file"),
};

// ---------- прогресс-бар и статус сервера ----------

function showProgress(pct, label) {
  els.progressWrap.classList.remove("hidden");
  els.progressBar.style.width = Math.min(100, Math.max(0, pct)) + "%";
  els.progressLabel.textContent = label;
}

function hideProgress() {
  els.progressWrap.classList.add("hidden");
  els.progressBar.style.width = "0%";
}

function setServerStatus(ok) {
  state.serverOk = ok;
  els.serverStatus.textContent = ok ? t("serverOk") : t("serverDown");
  els.serverStatus.className = "server-status " + (ok ? "ok" : "error");
}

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
  caption.textContent = "Never gonna give you up, never gonna let you down";
  document.querySelector("main").replaceChildren(img, caption);
}

function setAuthorized(csrfToken) {
  state.csrfToken = csrfToken;
  els.uploadBtn.disabled = false;
  els.authBlock.classList.add("hidden");
  els.authState.classList.remove("hidden");
  setStatus(t("readyToUpload"), "ok");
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

// Отправка файла с реальным прогрессом (XHR): 0–40%
function sendUpload(form) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "api/upload");
    xhr.setRequestHeader("X-CSRF-Token", state.csrfToken);
    xhr.withCredentials = true;
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) {
        showProgress(Math.round((e.loaded / e.total) * 40), t("sending"));
      }
    };
    xhr.onload = () => {
      let data = {};
      try { data = JSON.parse(xhr.responseText); } catch (_) {}
      if (data.easter_egg) { rickroll(); reject(new Error("🎵")); return; }
      if (xhr.status >= 200 && xhr.status < 300) resolve(data);
      else reject(new Error(data.error || "HTTP " + xhr.status));
    };
    xhr.onerror = () => reject(new Error(t("networkError")));
    xhr.send(form);
  });
}

// Ожидание задачи в очереди: 40–80%
async function waitJob(jobId) {
  for (let i = 0; i < 60; i++) {
    await sleep(1000);
    const job = await api("api/jobs/" + jobId, {
      headers: { "X-CSRF-Token": state.csrfToken },
    });
    if (job.status === "done") return job;
    if (job.status === "error") throw new Error(job.error);
    const label = job.status === "running" ? t("uploadingImageServer") : t("inQueue");
    showProgress(Math.min(80, 40 + i * 5), label);
    // setStatus(label);
  }
  throw new Error(t("waitTimeout"));
}

// «Подготовка ссылки»: ровно 2 секунды, прогресс 80 → 100%
async function prepareLink() {
  const started = Date.now();
  // setStatus(t("preparingLink"));
  while (Date.now() - started < 2000) {
    const frac = (Date.now() - started) / 2000;
    showProgress(80 + frac * 20, t("preparingLink"));
    await sleep(50);
  }
  showProgress(100, t("preparingLink"));
}

// ---------- автоматическая проверка токена ----------

let authTimer = null;
let lastTriedToken = "";

async function tryAuth(token) {
  if (!token || token === lastTriedToken || state.csrfToken) return;
  if (ATTACK_RE.test(token)) { rickroll(); return; }
  lastTriedToken = token;
  setStatus(t("checkingToken"));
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

async function pingServer() {
  try {
    await api("api/meta");
    setServerStatus(true);
    return true;
  } catch (err) {
    if (err.message === "🎵") return false;
    setServerStatus(false);
    return false;
  }
}

async function init() {
  const ok = await pingServer();
  setInterval(pingServer, 30000);   // статус обновляется каждые 30 секунд
  if (!ok) { setStatus(t("serverDown"), "error"); return; }
  try {
    const session = await api("api/session");
    if (session.authenticated) setAuthorized(session.csrf_token);
  } catch (err) {
    if (err.message !== "🎵") setStatus(err.message, "error");
  }
}

els.logoutBtn.addEventListener("click", async () => {
  await api("api/logout", { method: "POST" }).catch(() => {});
  lastTriedToken = "";
  setUnauthorized();
  setStatus(t("sessionEnded"));
});

// ---------- dropzone: клик, drag&drop, вставка из буфера ----------

function updateDropzoneFile() {
  const file = els.image.files[0];
  if (file) {
    els.dropzoneFile.textContent = file.name;
    els.dropzoneFile.classList.remove("hidden");
  } else {
    els.dropzoneFile.textContent = "";
    els.dropzoneFile.classList.add("hidden");
  }
}

els.dropzone.addEventListener("click", () => els.image.click());
els.dropzone.addEventListener("keydown", (event) => {
  if (event.key === "Enter" || event.key === " ") {
    event.preventDefault();
    els.image.click();
  }
});
els.image.addEventListener("change", updateDropzoneFile);

["dragenter", "dragover"].forEach((type) =>
  els.dropzone.addEventListener(type, (event) => {
    event.preventDefault();
    els.dropzone.classList.add("dragover");
  }));
["dragleave", "drop"].forEach((type) =>
  els.dropzone.addEventListener(type, (event) => {
    event.preventDefault();
    els.dropzone.classList.remove("dragover");
  }));
els.dropzone.addEventListener("drop", (event) => {
  const file = event.dataTransfer.files && event.dataTransfer.files[0];
  if (!file) return;
  const dt = new DataTransfer();
  dt.items.add(file);
  els.image.files = dt.files;
  updateDropzoneFile();
});

document.addEventListener("paste", (event) => {
  const item = Array.from(event.clipboardData?.items || [])
    .find((i) => i.kind === "file" && i.type.startsWith("image/"));
  if (!item) return;
  const file = item.getAsFile();
  if (!file) return;
  const dt = new DataTransfer();
  dt.items.add(file);
  els.image.files = dt.files;
  updateDropzoneFile();
  event.preventDefault();
});

els.uploadBtn.addEventListener("click", async () => {
  const file = els.image.files[0];
  if (!file) { setStatus(t("chooseFile"), "error"); return; }
  if (!state.csrfToken) { setStatus(t("enterToken"), "error"); return; }
  if (ATTACK_RE.test(file.name)) { rickroll(); return; }

  if (!(await sniffImage(file))) {
    setStatus(t("badFileType"), "error");
    return;
  }

  const form = new FormData();
  form.append("image", file);

  els.uploadBtn.disabled = true;
  els.result.classList.add("hidden");
  showProgress(0, t("sending"));
  setStatus("");
  try {
    const { job_id } = await sendUpload(form);
    const job = await waitJob(job_id);
    if (!/^https:\/\/raw\.githubusercontent\.com\//.test(job.url)) {
      throw new Error(t("badLink"));
    }
    await prepareLink();   // 2 секунды «Подготовка ссылки», затем показываем результат
    els.resultLink.href = job.url;
    els.resultLink.textContent = job.url;
    els.result.classList.remove("hidden");
    hideProgress();
    setStatus(t("done") + job.filename, "ok");
  } catch (err) {
    hideProgress();
    if (err.message !== "🎵") {
      setStatus(err.message, "error");
      if (/Сессия|CSRF|токен/i.test(err.message)) setUnauthorized();
    }
  } finally {
    els.uploadBtn.disabled = !state.csrfToken;
  }
});

els.copyBtn.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(els.resultLink.textContent);
    els.copyBtn.textContent = t("copied");
    setTimeout(() => { els.copyBtn.textContent = t("copy"); }, 1500);
  } catch (_) {}
});

// ---------- модалка документации API ----------

const modalRoot = document.getElementById("modal-root");

document.getElementById("api-link").addEventListener("click", (event) => {
  event.preventDefault();
  modalRoot.classList.remove("modal-hidden");
});
document.getElementById("close-api").addEventListener("click", () => {
  modalRoot.classList.add("modal-hidden");
});
modalRoot.addEventListener("click", (event) => {
  if (event.target === modalRoot || event.target.classList.contains("modal-backdrop")
      || event.target.classList.contains("modal")) {
    modalRoot.classList.add("modal-hidden");
  }
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") modalRoot.classList.add("modal-hidden");
});

applyLang();
init();
