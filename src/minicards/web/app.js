"use strict";
const $ = (id) => document.getElementById(id);
let decks = [], due = [], current = null;

async function api(method, path, body) {
  const res = await fetch(path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "erro inesperado");
  return data;
}

function say(text) { $("message").textContent = text; }

function showCard() {
  current = due[0] || null;
  $("due-count").textContent = due.length;
  $("back").hidden = true;
  $("grades").hidden = true;
  $("show").disabled = !current;
  $("front").textContent = current ? current.front : "Nada para revisar agora.";
  $("front").className = current ? "" : "muted";
  $("back").textContent = current ? current.back : "";
}

async function loadDue() {
  const id = $("deck-select").value;
  due = id ? await api("GET", `/api/decks/${id}/due`) : [];
  showCard();
}

async function loadDecks(selectId) {
  decks = await api("GET", "/api/decks");
  $("deck-select").replaceChildren(...decks.map((d) => {
    const option = document.createElement("option");
    option.value = d.id;
    option.textContent = d.name; // textContent evita injetar HTML pelo nome do deck
    return option;
  }));
  if (selectId) $("deck-select").value = selectId;
  await loadDue();
}

async function run(task) {
  try { say(""); await task(); } catch (err) { say(err.message); }
}

$("deck-form").addEventListener("submit", (e) => { e.preventDefault();
  run(async () => { const d = await api("POST", "/api/decks", { name: $("deck-name").value });
    $("deck-name").value = ""; await loadDecks(d.id); }); });

$("card-form").addEventListener("submit", (e) => { e.preventDefault();
  run(async () => { await api("POST", `/api/decks/${$("deck-select").value}/cards`,
    { front: $("card-front").value, back: $("card-back").value });
    $("card-front").value = ""; $("card-back").value = ""; say("Cartão adicionado."); await loadDue(); }); });

$("deck-select").addEventListener("change", () => run(loadDue));
$("show").addEventListener("click", () => { $("back").hidden = false; $("grades").hidden = false; });
$("grades").addEventListener("click", (e) => { const grade = e.target.dataset.grade; if (!grade || !current) return;
  run(async () => { await api("POST", `/api/cards/${current.id}/review`, { grade }); await loadDue(); }); });
$("undo").addEventListener("click", () => run(async () => { await api("POST", "/api/undo", {}); say("Revisão desfeita."); await loadDue(); }));

run(() => loadDecks());
