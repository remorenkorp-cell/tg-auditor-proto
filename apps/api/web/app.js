// Минимальный UI: QR-логин (включая 2FA) -> analyze. Без хранения в localStorage.
let sessionId = null;
let flowId = null;
let qrUrl = null;

const qrStartBtn = document.getElementById("qrStartBtn");
const logoutBtn = document.getElementById("logoutBtn");
const qrImg = document.getElementById("qrImg");
const authStatus = document.getElementById("authStatus");

const passwordBlock = document.getElementById("passwordBlock");
const passwordInput = document.getElementById("qrPassword");
const passwordBtn = document.getElementById("qrPasswordBtn");
const passwordHint = document.getElementById("passwordHint");

const channelInput = document.getElementById("channel");
const limitInput = document.getElementById("limit");
const analyzeBtn = document.getElementById("analyzeBtn");
const statusEl = document.getElementById("status");

const resultEl = document.getElementById("result");
const rawJsonEl = document.getElementById("rawJson");
const toggleRawBtn = document.getElementById("toggleRawBtn");

function setStatus(text, isError = false) {
  statusEl.textContent = text;
  statusEl.style.color = isError ? "#b42318" : "#1a3e8a";
}

function setAuthStatus(text) {
  authStatus.textContent = text;
}

function setButtons({ start, logout, password }) {
  qrStartBtn.disabled = !start;
  logoutBtn.disabled = !logout;
  passwordBtn.disabled = !password;
}

function showPasswordBlock(show) {
  passwordBlock.classList.toggle("hidden", !show);
  if (!show) {
    passwordInput.value = "";
    passwordHint.textContent = "";
  }
}

function setPasswordHint(text, isError = false) {
  passwordHint.textContent = text;
  passwordHint.style.color = isError ? "#b42318" : "#6b6b6b";
}

async function requestJson(url, body) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

  let payload = null;
  try {
    payload = await response.json();
  } catch (e) {
    // ignore
  }

  if (!response.ok) {
    const message = payload?.detail || payload?.message || response.statusText;
    const error = new Error(message);
    error.status = response.status;
    error.payload = payload;
    throw error;
  }

  return payload;
}

async function postJson(url, body, signal) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });

  let payload = null;
  try {
    payload = await response.json();
  } catch (e) {
    // ignore
  }

  return { response, payload };
}

function renderQr(url) {
  if (!url) return;
  // Используем QRious для генерации QR локально.
  if (typeof QRious === "undefined") {
    setStatus("QR библиотека не загрузилась", true);
    return;
  }
  const qr = new QRious({
    value: url,
    size: 220,
  });
  qrImg.src = qr.toDataURL();
}

function resetQrState() {
  flowId = null;
  qrUrl = null;
  qrImg.removeAttribute("src");
  showPasswordBlock(false);
}

async function finishQr(password, timeoutMs) {
  if (!flowId) {
    throw new Error("Нет активного QR потока");
  }

  const controller = new AbortController();
  const t = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const body = { flow_id: flowId };
    if (password) {
      body.password = password;
    }
    return await postJson("/tg/qr/finish", body, controller.signal);
  } finally {
    clearTimeout(t);
  }
}

async function handleFinish(password, timeoutMs) {
  try {
    const { response, payload } = await finishQr(password, timeoutMs);

    if (response.ok) {
      sessionId = payload.session_id;
      resetQrState();
      setAuthStatus("Авторизован");
      setButtons({ start: false, logout: true, password: false });
      setStatus("Вход выполнен");
      return;
    }

    if (response.status === 409 && payload?.detail === "PASSWORD_REQUIRED") {
      setAuthStatus("Требуется пароль");
      showPasswordBlock(true);
      setPasswordHint("Введите 2FA пароль и нажмите «Подтвердить».", false);
      setButtons({ start: true, logout: false, password: true });
      setStatus("Нужен облачный пароль", true);
      return;
    }

    if (response.status === 401 && payload?.detail === "INVALID_PASSWORD") {
      setAuthStatus("Требуется пароль");
      showPasswordBlock(true);
      setPasswordHint("Неверный пароль", true);
      setButtons({ start: true, logout: false, password: true });
      setStatus("Неверный пароль", true);
      return;
    }

    const message = payload?.detail || payload?.message || response.statusText;
    throw new Error(message);
  } catch (err) {
    const isAbort = err && err.name === "AbortError";
    const msg = isAbort
      ? "Не успели подтвердить вход. Нажмите «Получить QR» и сразу сканируйте."
      : `Ошибка: ${err.message || String(err)}`;

    setStatus(msg, true);
    setAuthStatus("Не авторизован");
    resetQrState();
    sessionId = null;
    setButtons({ start: true, logout: false, password: false });
  }
}

function isNonEmptyArray(value) {
  return Array.isArray(value) && value.length > 0;
}

function addSection(title, content) {
  const card = document.createElement("div");
  card.className = "result-card";

  const titleEl = document.createElement("div");
  titleEl.className = "section-title";
  titleEl.textContent = title;

  card.appendChild(titleEl);
  card.appendChild(content);
  resultEl.appendChild(card);
}

function renderList(items) {
  const list = document.createElement("ul");
  items.forEach((item) => {
    const li = document.createElement("li");
    li.textContent = item;
    list.appendChild(li);
  });
  return list;
}

function renderResult(data) {
  resultEl.innerHTML = "";

  const metrics = data?.metrics || {};
  const llm = data?.llm_analysis || {};

  // Итоговый score: берём из разных возможных мест.
  const score =
    llm?.scores?.deal_score ??
    data?.score?.deal_score ??
    metrics?.deal_score ??
    llm?.deal_score;

  if (Number.isFinite(score)) {
    const box = document.createElement("div");
    box.className = "score-box";
    box.textContent = String(score);
    addSection("Итоговый score", box);
  }

  // Summary, если есть.
  const summaryParts = [];
  if (typeof llm?.summary === "string" && llm.summary.trim()) {
    summaryParts.push(llm.summary.trim());
  } else {
    if (typeof llm?.content_strategy === "string" && llm.content_strategy.trim()) {
      summaryParts.push(`Контент: ${llm.content_strategy.trim()}`);
    }
    if (typeof llm?.audience_quality === "string" && llm.audience_quality.trim()) {
      summaryParts.push(`Аудитория: ${llm.audience_quality.trim()}`);
    }
    if (typeof llm?.growth_potential === "string" && llm.growth_potential.trim()) {
      summaryParts.push(`Рост: ${llm.growth_potential.trim()}`);
    }
  }

  if (summaryParts.length === 1) {
    const p = document.createElement("div");
    p.textContent = summaryParts[0];
    addSection("Summary", p);
  } else if (summaryParts.length > 1) {
    addSection("Summary", renderList(summaryParts));
  }

  // Сильные стороны (если есть массивы).
  const strengths =
    (isNonEmptyArray(llm?.strengths) && llm.strengths) ||
    (isNonEmptyArray(llm?.strong_sides) && llm.strong_sides) ||
    (isNonEmptyArray(llm?.pros) && llm.pros);

  if (strengths) {
    addSection("Сильные стороны", renderList(strengths));
  }

  // Слабые стороны (если есть массивы).
  const weaknesses =
    (isNonEmptyArray(llm?.weaknesses) && llm.weaknesses) ||
    (isNonEmptyArray(llm?.weak_sides) && llm.weak_sides) ||
    (isNonEmptyArray(llm?.cons) && llm.cons) ||
    (isNonEmptyArray(llm?.risk_flags) && llm.risk_flags);

  if (weaknesses) {
    addSection("Слабые стороны", renderList(weaknesses));
  }

  // Рекомендации.
  const recommendations = isNonEmptyArray(llm?.recommendations) ? llm.recommendations : null;
  if (recommendations) {
    addSection("Рекомендации", renderList(recommendations));
  }
}

qrStartBtn.addEventListener("click", async () => {
  setStatus("Получаем QR...");
  setButtons({ start: false, logout: false, password: false });
  showPasswordBlock(false);
  passwordInput.value = "";

  try {
    // 1) Стартуем QR-flow
    const data = await requestJson("/tg/qr/start", {});
    flowId = data.flow_id;
    qrUrl = data.url;

    // 2) Показываем QR
    renderQr(qrUrl);
    setAuthStatus("Ожидаю сканирование");
    setStatus("Жду подтверждение… (после скана просто подождите)");

    // 3) СРАЗУ запускаем finish и ждём подтверждение
    await handleFinish(null, 180000);
  } catch (err) {
    setStatus(`Ошибка: ${err.message || String(err)}`, true);
    setAuthStatus("Не авторизован");
    resetQrState();
    setButtons({ start: true, logout: false, password: false });
  }
});

passwordBtn.addEventListener("click", async () => {
  const password = passwordInput.value.trim();
  if (!password) {
    setPasswordHint("Введите пароль", true);
    return;
  }

  setStatus("Проверяем пароль...");
  setButtons({ start: false, logout: false, password: false });

  // При вводе 2FA пароля ждём не более 60 секунд.
  await handleFinish(password, 60000);
});

logoutBtn.addEventListener("click", async () => {
  if (!sessionId) {
    setStatus("Нет активной сессии", true);
    return;
  }

  setStatus("Выходим...");
  setButtons({ start: false, logout: false, password: false });

  try {
    await requestJson("/tg/logout", { session_id: sessionId });
    sessionId = null;
    resetQrState();
    setAuthStatus("Не авторизован");
    setButtons({ start: true, logout: false, password: false });
    setStatus("Вы вышли");
  } catch (err) {
    setStatus(`Ошибка ${err.status || ""}: ${err.message}`, true);
    setButtons({ start: true, logout: true, password: false });
  }
});

analyzeBtn.addEventListener("click", async () => {
  const channel = channelInput.value.trim();
  const limit = parseInt(limitInput.value, 10) || 50;

  if (!sessionId) {
    setStatus("Сначала войдите через QR", true);
    return;
  }
  if (!channel) {
    setStatus("Введите канал", true);
    return;
  }

  analyzeBtn.disabled = true;
  setStatus("Анализируем...");

  try {
    const data = await requestJson("/analyze/channel", {
      session_id: sessionId,
      channel,
      limit,
    });

    // Показываем только ключевые блоки, остальное скрываем в raw JSON.
    renderResult(data);

    rawJsonEl.textContent = JSON.stringify(data, null, 2);
    rawJsonEl.style.display = "none";
    toggleRawBtn.textContent = "Показать сырой JSON";

    setStatus("Готово");
  } catch (err) {
    setStatus(`Ошибка ${err.status || ""}: ${err.message}`, true);
    resultEl.innerHTML = "";
    rawJsonEl.textContent = "";
    rawJsonEl.style.display = "none";
    toggleRawBtn.textContent = "Показать сырой JSON";
  } finally {
    analyzeBtn.disabled = false;
  }
});

toggleRawBtn.addEventListener("click", () => {
  const isHidden = rawJsonEl.style.display === "none";
  rawJsonEl.style.display = isHidden ? "block" : "none";
  toggleRawBtn.textContent = isHidden ? "Скрыть сырой JSON" : "Показать сырой JSON";
});

// Начальное состояние UI
setButtons({ start: true, logout: false, password: false });
setAuthStatus("Не авторизован");
showPasswordBlock(false);
