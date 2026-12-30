const root = document.getElementById("root");
const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const store = {
  get(k) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch {} },
};
// crypto.randomUUID gibt es ueber http im LAN nicht
const token = store.get("dartToken") || Math.random().toString(36).slice(2) + Date.now().toString(36);
store.set("dartToken", token);

let state = null, input = "", busy = false, needDarts = null, lastKey = "", formSeen = false;
let players = { kind: "x01", mode: "duel", names: ["", "", "", ""], level: 45 };
let format = { start: 501, sets: 1, legs: 3, doubleOut: true };

function toast(text) {
  const el = document.getElementById("toast");
  el.textContent = text; el.className = "show";
  clearTimeout(toast.t); toast.t = setTimeout(() => el.className = "", 2500);
}

async function send(type, data = {}) {
  try {
    const r = await fetch("/api/action", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ type, token, ...data }) });
    const body = await r.json();
    if (r.status === 403) { store.set("dartActive", ""); render(); }
    if (!r.ok) toast(body.error);
    return r.ok ? body : null;
  } catch { toast("Keine Verbindung zum Server"); return null; }
}

const active = () => state.claimed && store.get("dartActive") === "1";
const button = (act, label, cls = "", val = "") => `<button class="${cls}" data-act="${act}" data-val="${val}">${label}</button>`;
const choice = (act, options, selected) =>
  `<div class="choice">${options.map(([v, l]) => button(act, l, v === selected ? "sel" : "", v)).join("")}</div>`;
const stepper = (key, label) => `<div class="stepper"><span>${label}</span>
  ${button("step", "−", "", key + ":-1")}<b>${format[key]}</b>${button("step", "+", "", key + ":1")}</div>`;

function playersView() {
  const labels = { solo: ["Name"], duel: ["Spieler 1", "Spieler 2"], bot: ["Dein Name"],
    doubles: ["Team A – Spieler 1", "Team A – Spieler 2", "Team B – Spieler 1", "Team B – Spieler 2"] }[players.mode];
  const kind = choice("kind", [["x01", "X01"], ["party", "Party"]], players.kind);
  if (players.kind === "party") return `<h1>Party</h1>${kind}${partySetup()}`;
  return `<h1>Spieler</h1>${kind}
    ${choice("mode", [["solo", "Alleine"], ["duel", "Zu zweit"], ["doubles", "Doppel"], ["bot", "Gegen Bot"]], players.mode)}
    ${labels.map((l, i) => `<label>${l}<input data-name="${i}" maxlength="16" autocomplete="off" value="${esc(players.names[i])}"></label>`).join("")}
    ${players.mode === "bot" ? `<label>Bot-Stärke (ca. Average)</label>` +
      choice("level", [30, 45, 60, 75, 90].map(n => [n, n]), players.level) : ""}
    ${button("players", "Weiter", "primary")}`;
}

function formatView() {
  return `<h1>Spielmodus</h1><label>Punkte</label>
    ${choice("start", [301, 501, 701].map(n => [n, n]), format.start)}
    ${stepper("sets", "Sets zum Sieg")}${stepper("legs", "Legs pro Set")}
    <label>Finish</label>${choice("out", [[1, "Double Out"], [0, "Straight Out"]], format.doubleOut ? 1 : 0)}
    ${button("format", "Weiter", "primary")}${button("back", "Zurück")}`;
}

function gameView() {
  const m = state.match, cur = m.teams[m.current];
  const head = `<div class="who"><div><small>${cur.bot ? "Bot wirft …" : "Am Wurf"}</small><b>${esc(m.thrower)}</b></div>
    <strong>${cur.rest}</strong></div>
    <div class="hint">${cur.checkout ? cur.checkout.map(esc).join(" · ") : "&nbsp;"}</div>`;
  if (needDarts) {
    const options = [1, 2, 3].filter(n => n >= needDarts.min).map(n => button("darts", n, "key", n)).join("");
    return `${head}<h1>Ausgecheckt mit ${needDarts.score}!</h1><label>Wie viele Darts?</label>
      <div class="darts">${options}</div>${button("cancel", "Abbrechen")}`;
  }
  const off = cur.bot ? "disabled" : "";
  const key = (k, label = k, cls = "key", act = "key") => `<button class="${cls}" data-act="${act}" data-val="${k}" ${off}>${label}</button>`;
  return `${head}<div class="display">${input || "&nbsp;"}</div>
    <div class="quick">${[26, 41, 45, 60, 81, 85, 100, 140].map(n => key(n, n, "", "quick")).join("")}</div>
    <div class="numpad">${[1, 2, 3, 4, 5, 6, 7, 8, 9].map(n => key(n)).join("")}
      ${key("del", "⌫")}${key(0)}${key("ok", "OK", "key primary")}</div>
    <div class="actions">${button("undo", "↶ Rückgängig")}
      <button class="checkout" data-act="checkout" ${cur.checkout && !cur.bot ? "" : "disabled"}>✓ Checkout</button>
      ${key("", "No Score", "", "bust")}</div>
`;
}

function render() {
  if (!state) return;
  if (state.phase === "ended") {
    root.innerHTML = `<div class="claim"><h1>Beendet</h1><p>Du kannst diese Seite schließen.</p></div>`;
    return;
  }
  if (!active()) {
    root.innerHTML = `<div class="claim"><h1>DARTS</h1>
      ${state.claimed ? "<p>Gerade ist ein anderes Gerät für die Eingabe aktiv.</p>" : ""}
      ${button("claim", state.claimed ? "Eingabe übernehmen" : "Gerät für Eingabe nutzen", "primary")}</div>`;
    return;
  }
  const views = {
    players: playersView, format: formatView, game: () => state.party ? partyView() : gameView(),
    starter: () => `<h1>Wer beginnt?</h1>${state.teams.map((t, i) => button("starter", esc(t.players.join(" / ")), "big", i)).join("")}${button("back", "Zurück")}`,
    stats: () => state.party ? partyOver() : `<h1>🏆 ${esc(state.match.teams[state.match.winner].name)}</h1><p>Statistik läuft auf dem großen Bildschirm.</p>
      ${button("next", "Weiter", "primary")}${button("newPlayers", "Andere Spieler")}${button("undo", "↶ Letzte Aufnahme zurück")}`,
  };
  root.innerHTML = (views[state.phase] || (() => ""))() + `<div class="footer">
    ${state.phase === "game" ? button("abort", "Spiel abbrechen", "link") : ""}${button("quit", "⏻ App beenden", "link")}</div>`;
}

async function submit(data) {
  if (busy) return;
  busy = true;
  const result = await send("throw", { ...data, turn: turn() });
  busy = false;
  if (result && result.needDarts) needDarts = { score: data.score, min: result.minDarts };
  else if (result) { input = ""; needDarts = null; }
  render();
}

// Anzahl der bisherigen Aufnahmen, damit ein Doppeltipp nicht zweimal zaehlt
const turn = () => (state.match || state.party).turn;

function typing() { send("typing", { value: input }); render(); }

root.addEventListener("input", e => {
  if (e.target.dataset.party !== undefined) party.names[e.target.dataset.party] = e.target.value;
  if (e.target.dataset.name !== undefined) players.names[e.target.dataset.name] = e.target.value;
});

root.addEventListener("click", async e => {
  const b = e.target.closest("button");
  if (!b) return;
  const act = b.dataset.act, v = b.dataset.val;
  if (navigator.vibrate) navigator.vibrate(15);
  if (partyClick(act, v)) return;
  if (act === "claim") { if (await send("claim")) { store.set("dartActive", "1"); render(); } }
  else if (act === "mode") { players.mode = v; render(); }
  else if (act === "level") { players.level = +v; render(); }
  else if (act === "players") {
    const count = { solo: 1, duel: 2, doubles: 4, bot: 1 }[players.mode];
    send("players", { mode: players.mode, level: players.level, names: players.names.slice(0, count) });
  }
  else if (act === "start") { format.start = +v; render(); }
  else if (act === "out") { format.doubleOut = v === "1"; render(); }
  else if (act === "step") {
    const [k, d] = v.split(":");
    format[k] = Math.min(15, Math.max(1, format[k] + Number(d))); render();
  }
  else if (act === "format") send("format", format);
  else if (act === "starter") send("starter", { team: +v });
  else if (act === "key") {
    if (v === "ok") { if (input !== "") submit({ score: +input }); }
    else if (v === "del") { input = input.slice(0, -1); typing(); }
    else if (+(input + v) <= 180) { input = String(+(input + v)); typing(); }
  }
  else if (act === "quick") submit({ score: +v });
  else if (act === "checkout") { input = ""; submit({ score: state.match.teams[state.match.current].rest }); }
  else if (act === "bust") submit({ bust: true });
  else if (act === "darts") submit({ score: needDarts.score, darts: +v });
  else if (act === "cancel") { needDarts = null; input = ""; typing(); }
  else if (act === "undo") { input = ""; needDarts = null; send("undo"); }
  else if (act === "abort") { if (confirm("Laufendes Spiel wirklich abbrechen?")) send("newPlayers"); }
  else if (act === "quit") { if (confirm("Dart-App auf Laptop und Handy komplett beenden?")) send("quit"); }
  else send(act);
});

const events = new EventSource("/events");
events.onopen = () => document.body.classList.remove("lost");
events.onerror = () => document.body.classList.add("lost");
events.onmessage = e => {
  state = JSON.parse(e.data);
  if (state.phase === "ended") { events.close(); render(); window.close(); return; }
  const key = state.phase + (state.match || state.party ? turn() : "");
  if (key !== lastKey) { lastKey = key; input = ""; needDarts = null; }
  if (state.phase === "format" && !formSeen) { format = { ...state.format }; formSeen = true; }
  // Eingabefelder nicht neu aufbauen, waehrend getippt wird
  if (state.phase === "players" && root.querySelector("input") && active()) return;
  render();
};
