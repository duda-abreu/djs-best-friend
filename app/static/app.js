const form = document.getElementById("search-form");
const resultsEl = document.getElementById("results");
const resultsTitle = document.getElementById("results-title");
const resultLimitEl = document.getElementById("result-limit");

let currentView = { type: "trending" };

resultLimitEl.addEventListener("change", () => {
  if (currentView.type === "search") {
    form.dispatchEvent(new Event("submit", { cancelable: true }));
  } else if (currentView.type === "trending") {
    loadTrending();
  }
});

const nowArt = document.getElementById("now-art");
const nowTitle = document.getElementById("now-title");
const nowArtist = document.getElementById("now-artist");
const nowSource = document.getElementById("now-source");
const nowBpm = document.getElementById("now-bpm");
const nowFill = document.getElementById("now-fill");
const nowStatus = document.getElementById("now-status");
const footerMsg = document.getElementById("footer-msg");
const clockEl = document.getElementById("clock");

const statCount = document.getElementById("stat-count");
const statGb = document.getElementById("stat-gb");
const statWeek = document.getElementById("stat-week");

let currentPreviewMedia = null;
let currentPreviewBtn = null;

const spotifyAuthBtn = document.getElementById("spotify-auth-btn");
spotifyAuthBtn.addEventListener("click", () => {
  window.location.href = "/auth/login";
});

async function checkSpotifyAuth() {
  try {
    const res = await fetch("/auth/status");
    const data = await res.json();
    spotifyAuthBtn.style.display = data.authenticated ? "none" : "";
  } catch {
    // sem status, o botao de conectar continua visivel
  }
}
checkSpotifyAuth();

document.getElementById("home-link").addEventListener("click", () => {
  stopPreview();
  resetNowPanel();
  document.getElementById("query").value = "";
  loadTrending();
});

const BPM_CONCURRENCY = 3;
let bpmActive = 0;
const bpmPending = [];

function queueBpmTask(fn) {
  bpmPending.push(fn);
  drainBpmQueue();
}

function drainBpmQueue() {
  while (bpmActive < BPM_CONCURRENCY && bpmPending.length > 0) {
    const fn = bpmPending.shift();
    bpmActive++;
    Promise.resolve()
      .then(fn)
      .catch(() => {})
      .finally(() => {
        bpmActive--;
        drainBpmQueue();
      });
  }
}

const POLL_INTERVAL_MS = 1500;
const POLL_MAX_ATTEMPTS = 600; // o servidor cancela em 4 min, o resto e espera na fila

function tickClock() {
  clockEl.textContent = new Date().toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
}
tickClock();
setInterval(tickClock, 1000 * 30);

function formatDuration(ms) {
  const totalSec = Math.round((ms || 0) / 1000);
  const min = Math.floor(totalSec / 60);
  const sec = totalSec % 60;
  return `${min}:${String(sec).padStart(2, "0")}`;
}

let lastHistory = { entries: [] };

async function loadStats() {
  try {
    const res = await fetch("/api/history");
    if (!res.ok) return;
    const data = await res.json();
    lastHistory = data;
    statCount.textContent = data.total_songs;
    statGb.textContent = data.total_gb;
    statWeek.textContent = data.recent_week.length;
  } catch {
  }
}
loadStats();

const statsBar = document.getElementById("stats-bar");

statsBar.addEventListener("click", async () => {
  currentView = { type: "history" };
  await loadStats();
  renderHistoryList();
});

function renderHistoryList() {
  resultsTitle.textContent = "músicas baixadas";
  const entries = lastHistory.entries || [];

  if (entries.length === 0) {
    resultsEl.innerHTML = "<li class='empty-hint'>nenhuma música baixada ainda.</li>";
    return;
  }

  clearList();
  for (const e of entries) {
    const li = document.createElement("li");
    li.className = "result-card history-row";

    const date = new Date(e.downloaded_at * 1000).toLocaleString("pt-BR", {
      day: "2-digit",
      month: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    });
    const gb = (e.size_bytes / (1024 ** 3)).toFixed(3);

    li.innerHTML = `
      <div class="result-info">
        <div class="title">${escapeHtml(e.title || "(sem título)")}</div>
        <div class="artist">${escapeHtml(e.artist || "")}</div>
        <div class="meta">
          <span>${date}</span>
          <span>${e.source} · ${e.quality}</span>
          <span>${gb} GB</span>
          <span>${e.bpm ? `${e.bpm} bpm` : "bpm: --"}</span>
          ${e.camelot ? `<span>tom ~${escapeHtml(e.camelot)}</span>` : ""}
        </div>
      </div>
      <div class="result-actions">
        <button type="button" class="glossy-btn small delete-btn">excluir</button>
      </div>
    `;

    li._track = e;
    li._order = resultsEl.children.length;
    if (e.bpm) li.querySelector(".meta").append(createMatchButton(() => showMatches(e)));
    li.querySelector(".delete-btn").addEventListener("click", () => deleteHistoryEntry(e.id, li));
    resultsEl.appendChild(li);
  }
  arrangeResults();
}

async function deleteHistoryEntry(entryId, li) {
  try {
    const res = await fetch(`/api/history/${entryId}`, { method: "DELETE" });
    if (!res.ok) throw new Error();
    li.remove();
    await loadStats();
    if ((lastHistory.entries || []).length === 0) {
      resultsEl.innerHTML = "<li class='empty-hint'>nenhuma música baixada ainda.</li>";
    }
  } catch {
    footerMsg.textContent = "erro ao excluir música";
  }
}

async function loadTrending() {
  const view = (currentView = { type: "trending" });
  resultsTitle.textContent = "em alta essa semana";
  resultsEl.innerHTML = "<li class='empty-hint'>carregando sugestões...</li>";
  try {
    const res = await fetch(`/api/trending?limit=${resultLimitEl.value}`);
    if (!res.ok) throw new Error((await res.json()).detail || "erro ao carregar sugestões");
    const items = await res.json();
    if (currentView !== view) return; // a pessoa ja abriu outra tela
    renderResults(items);
  } catch (err) {
    if (currentView !== view) return;
    resultsEl.innerHTML = `<li class="empty-hint">não foi possível carregar sugestões: ${escapeHtml(err.message)}</li>`;
  }
}
loadTrending();

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const query = document.getElementById("query").value.trim();
  const source = document.getElementById("source").value;
  const limit = resultLimitEl.value;
  if (!query) return;

  const view = (currentView = { type: "search" });
  resultsTitle.textContent = `resultados para "${query}"`;
  resultsEl.innerHTML = "<li class='empty-hint'>buscando...</li>";
  footerMsg.textContent = "buscando...";

  try {
    const res = await fetch(`/api/search?q=${encodeURIComponent(query)}&source=${source}&limit=${limit}`);
    if (!res.ok) throw new Error((await res.json()).detail || "erro na busca");
    const items = await res.json();
    if (currentView !== view) return;
    renderResults(items);
    footerMsg.textContent = `${items.length} resultado(s)`;
  } catch (err) {
    if (currentView !== view) return;
    resultsEl.innerHTML = `<li class="empty-hint">erro: ${escapeHtml(err.message)}</li>`;
    footerMsg.textContent = "erro na busca";
  }
});

function clearList() {
  bpmPending.length = 0;
  stopPreview();
  resultsEl.innerHTML = "";
}

// mostra o que da pra mixar com a faixa: em alta + baixadas, conforme cada uma e analisada
async function showMatches(base) {
  const view = (currentView = { type: "matches" });
  const target = { bpm: base.bpm, camelot: base.camelot };
  const sameTrack = (t) => t.title.toLowerCase() === base.title.toLowerCase() && (t.artist || "") === (base.artist || "");
  clearList();
  resultsTitle.textContent = `combina com "${base.title}" (${base.bpm} bpm${base.camelot ? `, tom ~${base.camelot}` : ""})`;
  resultsEl.innerHTML = "<li class='empty-hint'>procurando faixas que combinam...</li>";
  footerMsg.textContent = "procurando...";

  let trending = [];
  try {
    const [res] = await Promise.all([fetch("/api/trending?limit=50"), loadStats()]);
    if (res.ok) trending = await res.json();
  } catch {
    // sem em alta, ainda da pra comparar com as baixadas
  }
  if (currentView !== view) return;

  const local = (lastHistory.entries || []).map((e) => ({ ...e, source: "local", duration_ms: 0 }));
  const isLocal = (t) => local.some((l) => l.title === t.title && l.artist === t.artist);
  const pool = [...local, ...trending.filter((t) => !isLocal(t))].filter((t) => !sameTrack(t));

  resultsEl.innerHTML = "";
  let done = 0;
  let found = 0;
  const check = (item) => {
    if (currentView !== view) return;
    done++;
    const match = matchTracks(target, item);
    if (match) {
      found++;
      const li = createCard(item, match.score);
      li.querySelector(".result-info").append(createMatchLabel(match));
      resultsEl.append(li);
      arrangeResults();
    }
    const finished = done === pool.length;
    footerMsg.textContent = finished ? `${found} faixa(s) combinam` : `analisando ${done} de ${pool.length}...`;
    if (finished && !found) resultsEl.innerHTML = "<li class='empty-hint'>nenhuma faixa em alta ou baixada combina com essa.</li>";
  };

  if (!pool.length) {
    resultsEl.innerHTML = "<li class='empty-hint'>não foi possível carregar faixas pra comparar.</li>";
    footerMsg.textContent = "sem faixas pra comparar";
  }
  for (const item of pool) {
    if (item.source === "local") check(item);
    else queueBpmTask(() => fetchAnalysis(item).catch(() => {}).then(() => check(item)));
  }
}

function renderResults(items) {
  clearList();

  if (items.length === 0) {
    resultsEl.innerHTML = "<li class='empty-hint'>nenhum resultado encontrado.</li>";
    return;
  }

  items.forEach((item, i) => {
    const li = createCard(item, i);
    resultsEl.append(li);
    queueBpmTask(async () => {
      await fetchAnalysis(item).catch(() => {});
      showAnalysis(item, li);
      if (li.isConnected) arrangeResults();
    });
  });
  arrangeResults();
}

function createCard(item, order) {
  const li = document.createElement("li");
  li.className = "result-card";
  li._track = item;
  li._order = order;

  const qualityOptions =
    item.source === "spotify"
      ? [
          ["original", "m4a original"],
          ["320k", "mp3 320k (convertido)"],
        ]
      : [
          ["original", "m4a original"],
          ["mp3_320", "mp3 320k (convertido)"],
        ];

  li.innerHTML = `
    <img src="${item.thumbnail || ""}" alt="" onerror="this.style.visibility='hidden'" />
    <div class="result-info">
      <div class="title">${escapeHtml(item.title)}</div>
      <div class="artist">${escapeHtml(item.artist)}</div>
      <div class="meta">
        <span class="duration">${item.source === "local" ? "baixada" : formatDuration(item.duration_ms)}</span>
        <span class="bpm">bpm: calculando...</span>
      </div>
    </div>
    <div class="result-actions">
      <button type="button" class="glossy-btn round small preview-btn" title="ouvir prévia">▶</button>
      <select class="quality">
        ${qualityOptions.map(([v, label]) => `<option value="${v}">${label}</option>`).join("")}
      </select>
      <button class="glossy-btn small download-btn">baixar</button>
    </div>
    <div class="status"></div>
  `;

  const btn = li.querySelector(".download-btn");
  const statusEl = li.querySelector(".status");
  const qualitySelect = li.querySelector(".quality");
  const previewBtn = li.querySelector(".preview-btn");

  btn.addEventListener("click", () => startDownload(item, qualitySelect.value, btn, statusEl));
  previewBtn.addEventListener("click", () => togglePreview(item, previewBtn));
  li.addEventListener("click", (evt) => {
    if (evt.target.closest(".result-actions")) return;
    setNowPanel(item, "selecionado");
  });

  if (item.source === "local") {
    // ja esta no computador, nao tem o que baixar
    btn.remove();
    qualitySelect.remove();
  }
  if (item.bpm) showAnalysis(item, li);
  return li;
}

async function fetchAnalysis(item) {
  const params = new URLSearchParams({
    source: item.source,
    id: item.id,
    title: item.title,
    artist: item.artist || "",
    isrc: item.isrc || "",
  });
  const res = await fetch(`/api/analyze?${params}`);
  if (!res.ok) throw new Error();
  const data = await res.json();
  item.bpm = data.bpm || item.bpm;
  item.camelot = data.camelot;
}

function showAnalysis(item, li) {
  const bpmEl = li.querySelector(".bpm");
  const meta = bpmEl.parentElement;
  bpmEl.textContent = item.bpm ? `${item.bpm} bpm` : "bpm: --";
  meta.querySelectorAll(".camelot, .match-btn").forEach((el) => el.remove());
  if (item.camelot) {
    const key = document.createElement("span");
    key.className = "camelot";
    key.textContent = `tom ~${item.camelot}`;
    key.title = "tom estimado (camelot), confira de ouvido";
    meta.append(key);
  }
  if (item.bpm) meta.append(createMatchButton(() => showMatches(item)));
}

async function resolveYoutubeMatch(item) {
  if (item._matchId) return item._matchId;
  const url = `/api/match?title=${encodeURIComponent(item.title)}&artist=${encodeURIComponent(item.artist)}`;
  for (let attempt = 0; attempt < 2; attempt++) {
    try {
      const res = await fetch(url);
      if (res.ok) {
        item._matchId = (await res.json()).id;
        return item._matchId;
      }
    } catch {
      // servidor ocupado ou reiniciando, tenta de novo
    }
    await new Promise((resolve) => setTimeout(resolve, 800));
  }
  return null;
}

async function togglePreview(item, btn) {
  if (currentPreviewBtn === btn) {
    stopPreview();
    return;
  }
  stopPreview();
  currentPreviewBtn = btn;
  btn.disabled = true;

  let youtubeId = null;
  if (item.source === "spotify" && item.preview_url) {
    const audio = new Audio(item.preview_url);
    audio.addEventListener("ended", stopPreview);
    audio.play();
    currentPreviewMedia = audio;
  } else if (item.source === "youtube") {
    youtubeId = item.id;
  } else {
    btn.textContent = "…";
    youtubeId = await resolveYoutubeMatch(item);
  }

  if (youtubeId) {
    const li = btn.closest(".result-card");
    const frame = document.createElement("iframe");
    frame.className = "yt-embed";
    frame.width = "0";
    frame.height = "0";
    frame.allow = "autoplay";
    frame.src = `https://www.youtube.com/embed/${youtubeId}?autoplay=1&controls=0`;
    li.appendChild(frame);
    currentPreviewMedia = frame;
  } else if (!currentPreviewMedia) {
    btn.textContent = "sem prévia";
    btn.disabled = false;
    currentPreviewBtn = null;
    return;
  }

  btn.disabled = false;
  btn.textContent = "■";
}

function stopPreview() {
  if (currentPreviewMedia) {
    if (currentPreviewMedia.tagName === "IFRAME") {
      currentPreviewMedia.remove();
    } else {
      currentPreviewMedia.pause();
    }
  }
  if (currentPreviewBtn) {
    currentPreviewBtn.textContent = "▶";
    currentPreviewBtn.disabled = false;
  }
  currentPreviewMedia = null;
  currentPreviewBtn = null;
}

function resetNowPanel() {
  nowArt.style.backgroundImage = "";
  nowTitle.textContent = "nenhum download ainda";
  nowArtist.textContent = "busque uma música ao lado pra começar";
  nowSource.textContent = " ";
  nowBpm.textContent = " ";
  nowStatus.textContent = "em espera";
  nowStatus.className = "now-status";
  setProgress(false, 0);
}

function setNowPanel(item, statusText, statusClass) {
  nowArt.style.backgroundImage = item.thumbnail ? `url("${item.thumbnail}")` : "";
  nowTitle.textContent = item.title;
  nowArtist.textContent = item.artist || "";
  nowSource.textContent = { spotify: "Spotify", youtube: "YouTube" }[item.source] || "baixada";
  nowBpm.textContent = "";
  nowStatus.textContent = statusText;
  nowStatus.className = `now-status ${statusClass || ""}`.trim();
}

function setProgress(indeterminate, percent) {
  nowFill.classList.toggle("indeterminate", !!indeterminate);
  nowFill.style.width = indeterminate ? "" : `${percent}%`;
}

async function startDownload(item, quality, btn, statusEl) {
  btn.disabled = true;
  statusEl.textContent = "iniciando...";
  statusEl.className = "status";
  setNowPanel(item, "iniciando download...");
  setProgress(true);
  footerMsg.textContent = "baixando...";

  try {
    const res = await fetch("/api/download", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        source: item.source,
        ref: item.url,
        quality,
        title: item.title,
        artist: item.artist,
      }),
    });
    if (!res.ok) throw new Error((await res.json()).detail || "erro ao iniciar download");
    const { job_id } = await res.json();
    pollStatus(job_id, btn, statusEl, item, 0);
  } catch (err) {
    statusEl.textContent = err.message;
    statusEl.className = "status error";
    setNowPanel(item, err.message, "error");
    setProgress(false, 0);
    footerMsg.textContent = "erro no download";
    btn.disabled = false;
  }
}

async function pollStatus(jobId, btn, statusEl, item, attempt) {
  if (attempt >= POLL_MAX_ATTEMPTS) {
    const msg = "download demorou demais e foi cancelado (verifique se o ffmpeg está instalado e no PATH)";
    statusEl.textContent = "tempo esgotado";
    statusEl.className = "status error";
    setNowPanel(item, msg, "error");
    setProgress(false, 0);
    footerMsg.textContent = "download demorou demais";
    btn.disabled = false;
    return;
  }

  let data;
  try {
    const res = await fetch(`/api/download/${jobId}/status`);
    data = await res.json();
  } catch {
    setTimeout(() => pollStatus(jobId, btn, statusEl, item, attempt + 1), POLL_INTERVAL_MS);
    return;
  }

  if (data.status === "done") {
    statusEl.textContent = "pronto";
    statusEl.className = "status done";
    setNowPanel(item, "pronto para baixar", "done");
    if (data.bpm) nowBpm.textContent = `${data.bpm} bpm${data.camelot ? ` · tom ~${data.camelot}` : ""}`;
    setProgress(false, 100);
    footerMsg.textContent = "download concluído";
    window.location.href = `/api/download/${jobId}/file`;
    btn.disabled = false;
    loadStats();
    return;
  }

  if (data.status === "error") {
    statusEl.textContent = data.error || "erro";
    statusEl.className = "status error";
    setNowPanel(item, data.error || "erro no download", "error");
    setProgress(false, 0);
    footerMsg.textContent = "erro no download";
    btn.disabled = false;
    return;
  }

  statusEl.textContent = data.status;
  setNowPanel(item, data.status === "downloading" ? "baixando..." : "na fila...");
  setTimeout(() => pollStatus(jobId, btn, statusEl, item, attempt + 1), POLL_INTERVAL_MS);
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str || "";
  return div.innerHTML;
}
