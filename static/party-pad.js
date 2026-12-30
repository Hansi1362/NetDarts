// Handy-Ansichten fuer die Party-Modi; benutzt die Helfer aus pad.js
const party = { game: "cricket", names: ["", ""], rounds: 10 };
const PARTY_NAMES = [["cricket", "Cricket"], ["121", "121"], ["around", "Around the World"]];

function partySetup() {
  return `${choice("pgame", PARTY_NAMES, party.game)}
    ${party.names.map((n, i) => `<label>Spieler ${i + 1}<input data-party="${i}" maxlength="16" autocomplete="off" value="${esc(n)}"></label>`).join("")}
    <div class="choice">${party.names.length > 1 ? button("premove", "− Spieler") : ""}${party.names.length < 8 ? button("padd", "+ Spieler") : ""}</div>
    ${party.game === "121" ? `<div class="stepper"><span>Runden</span>${button("rounds", "−", "", -1)}<b>${party.rounds}</b>${button("rounds", "+", "", 1)}</div>` : ""}
    ${button("party", "Weiter", "primary")}`;
}

function partyView() {
  const p = state.party, i = p.current;
  const undo = button("undo", "↶ Rückgängig");
  const thrown = `<div class="thrown">${[0, 1, 2].map(n => `<span>${esc(p.turnDarts[n] || "·")}</span>`).join("")}</div>`;
  const head = (small, value) => `<div class="who"><div><small>${small}</small><b>${esc(p.names[i])}</b></div><strong>${value}</strong></div>`;

  if (p.game === "cricket") {
    const hit = (n, m, label) => `<button data-act="dart" data-val="${n}:${m}" ${p.marks[i][n] === 3 && p.marks.every(x => x[n] === 3) ? "disabled" : ""}>${label}</button>`;
    return `${head("Am Wurf · Punkte", p.score[i])}${thrown}
      <div class="cpad">${[20, 19, 18, 17, 16, 15].map(n => hit(n, 1, n) + hit(n, 2, "D" + n) + hit(n, 3, "T" + n)).join("")}
      ${hit(25, 1, "25")}${hit(25, 2, "Bull")}${button("dart", "Daneben", "", "0:0")}</div>
      <div class="choice">${undo}${button("endTurn", "Weiter ▶")}</div>`;
  }
  if (p.game === "around") {
    return `${head("Am Wurf · Ziel", p.fields[p.position[i]])}${thrown}
      ${button("hit", "✓ Treffer", "primary huge")}${button("miss", "✗ Daneben", "huge")}
      <div class="choice">${undo}${button("endTurn", "Rest daneben ▶")}</div>`;
  }
  const key = (k, label = k, cls = "key", act = "key") => button(act, label, cls, k);
  return `${head(`Ziel ${p.target[i]} · ${9 - 3 * p.visits[i]} Darts`, p.rest[i])}
    <div class="hint">${p.checkout[i] ? p.checkout[i].map(esc).join(" · ") : "&nbsp;"}</div>
    <div class="display">${input || "&nbsp;"}</div>
    <div class="numpad">${[1, 2, 3, 4, 5, 6, 7, 8, 9].map(n => key(n)).join("")}
      ${key("del", "⌫")}${key(0)}${key("ok", "OK", "key primary")}</div>
    <div class="actions">${undo}
      <button class="checkout" data-act="pcheckout" ${p.checkout[i] ? "" : "disabled"}>✓ Checkout</button>
      ${button("noscore", "No Score")}</div>`;
}

function partyOver() {
  const p = state.party;
  return `<h1>${p.winners.length > 1 ? "Unentschieden" : "🏆 " + esc(p.names[p.winners[0]])}</h1>
    <p>Statistik läuft auf dem großen Bildschirm.</p>
    ${button("next", "Weiter", "primary")}${button("undo", "↶ Letzte Eingabe zurück")}`;
}

// Eingaben nacheinander schicken, damit schnelles Tippen nichts vertauscht
let queue = Promise.resolve();
const ordered = (type, data) => queue = queue.then(() => send(type, data));

async function visit121(data) {
  if (busy) return;
  busy = true;
  if (await send("visit", { ...data, turn: state.party.turn })) input = "";
  busy = false;
  render();
}

// true, wenn der Klick zu einem Party-Modus gehoert
function partyClick(act, v) {
  if (act === "kind") { players.kind = v; render(); }
  else if (act === "pgame") { party.game = v; render(); }
  else if (act === "padd") { party.names.push(""); render(); }
  else if (act === "premove") { party.names.pop(); render(); }
  else if (act === "rounds") { party.rounds = Math.min(30, Math.max(1, party.rounds + Number(v))); render(); }
  else if (act === "party") send("party", party);
  else if (act === "dart") { const [number, mult] = v.split(":").map(Number); ordered("dart", { number, mult }); }
  else if (act === "hit" || act === "miss") ordered("dart", { hit: act === "hit" });
  else if (act === "endTurn") ordered("endTurn");
  else if (act === "pcheckout") { input = ""; visit121({ score: state.party.rest[state.party.current] }); }
  else if (act === "noscore") visit121({ noScore: true });
  else if (act === "key" && state.party) {
    if (v === "ok") { if (input !== "") visit121({ score: +input }); }
    else if (v === "del") { input = input.slice(0, -1); typing(); }
    else if (+(input + v) <= 180) { input = String(+(input + v)); typing(); }
  }
  else return false;
  return true;
}
