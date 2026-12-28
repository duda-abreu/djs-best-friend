// compatibilidade, filtro e ordem das faixas. docs/mix.js e uma copia deste arquivo.

const MAX_PITCH_PERCENT = 6; // o que da pra ajustar no pitch sem estragar o som

function parseCamelot(code) {
  const match = /^(\d{1,2})([AB])$/.exec(code || "");
  return match ? { number: Number(match[1]), letter: match[2] } : null;
}

// "igual", "combina", "choca" ou null quando falta o tom de uma das duas
function keyRelation(a, b) {
  const x = parseCamelot(a);
  const y = parseCamelot(b);
  if (!x || !y) return null;
  const gap = Math.abs(x.number - y.number);
  const distance = Math.min(gap, 12 - gap);
  if (distance === 0) return x.letter === y.letter ? "igual" : "combina";
  return distance === 1 && x.letter === y.letter ? "combina" : "choca";
}

// null se o bpm nao da pra casar. quanto menor o score, melhor.
// o tom so ajusta a ordem, nunca exclui, porque e estimado e muitas faixas nao tem.
function matchTracks(base, track) {
  if (!base.bpm || !track.bpm) return null;
  const pitch = (base.bpm / track.bpm - 1) * 100;
  if (Math.abs(pitch) > MAX_PITCH_PERCENT) return null;
  const key = keyRelation(base.camelot, track.camelot);
  const keyWeight = { igual: -3, combina: -2, choca: 3 }[key] || 0;
  return { pitch, key, score: Math.abs(pitch) + keyWeight };
}

function describeMatch(match) {
  const rounded = Math.round(match.pitch * 10) / 10;
  const pitch = rounded === 0 ? "mesmo bpm" : `pitch ${rounded > 0 ? "+" : ""}${rounded}%`;
  const key = { igual: "mesmo tom", combina: "tom combina", choca: "tom pode chocar" }[match.key];
  return key ? `${pitch} · ${key}` : pitch;
}

function camelotOrder(code) {
  const key = parseCamelot(code);
  return key ? key.number * 2 + (key.letter === "B" ? 1 : 0) : Infinity;
}

const SORTERS = {
  bpm_asc: (a, b) => (a.bpm || Infinity) - (b.bpm || Infinity),
  bpm_desc: (a, b) => (b.bpm || 0) - (a.bpm || 0),
  camelot: (a, b) => {
    const x = camelotOrder(a.camelot);
    const y = camelotOrder(b.camelot);
    return x === y ? 0 : x - y;
  },
};

function inBpmRange(track, min, max) {
  if (!min && !max) return true;
  return !!track.bpm && track.bpm >= (min || 0) && track.bpm <= (max || Infinity);
}

// cada <li> precisa de _track ({bpm, camelot}) e _order (posicao original, ou o score no "combina com")
function arrangeList(listEl, { sort, min, max }) {
  const cards = [...listEl.children].filter((li) => li._track);
  if (!cards.length) return;
  const sorter = SORTERS[sort];
  const sorted = [...cards].sort((a, b) => (sorter && sorter(a._track, b._track)) || a._order - b._order);
  if (sorted.some((li, i) => li !== cards[i])) listEl.append(...sorted);

  let visible = 0;
  for (const li of cards) {
    li.hidden = !inBpmRange(li._track, min, max);
    if (!li.hidden) visible++;
  }
  listEl.querySelector(".filter-hint")?.remove();
  if (!visible) {
    const hint = document.createElement("li");
    hint.className = "empty-hint filter-hint";
    hint.textContent = "nenhuma faixa nessa faixa de bpm.";
    listEl.append(hint);
  }
}

const viewSort = globalThis.document?.getElementById("view-sort");
const viewMin = globalThis.document?.getElementById("view-bpm-min");
const viewMax = globalThis.document?.getElementById("view-bpm-max");

function arrangeResults() {
  arrangeList(document.getElementById("results"), {
    sort: viewSort.value,
    min: Number(viewMin.value),
    max: Number(viewMax.value),
  });
}

if (viewSort) {
  for (const el of [viewSort, viewMin, viewMax]) el.addEventListener("input", arrangeResults);
}

function createMatchButton(onClick) {
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "match-btn";
  btn.textContent = "combina com";
  btn.title = "ver faixas que combinam com essa";
  btn.addEventListener("click", (e) => {
    e.stopPropagation();
    onClick();
  });
  return btn;
}

function createMatchLabel(match) {
  const el = document.createElement("div");
  el.className = `match-label ${match.key === "choca" ? "clash" : ""}`.trim();
  el.textContent = describeMatch(match);
  return el;
}

if (typeof module !== "undefined") {
  module.exports = { keyRelation, matchTracks, describeMatch, inBpmRange, SORTERS };
}
