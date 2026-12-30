const root = document.getElementById("root");
const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const fmt = n => n.toFixed(2).replace(".", ",");
let seenEvent = null, flashTimer;

function lobby(s) {
  return `<section class="lobby"><h1>DARTS</h1><img src="/qr.svg" alt="QR-Code">
    <p>Mit dem Handy scannen<br><small>${esc(s.url)}</small></p></section>`;
}

function waiting(s) {
  const titles = { players: "Spieler eingeben", format: "Spielmodus wählen", starter: "Wer beginnt?" };
  const f = s.format;
  const teams = s.phase === "players" ? "" :
    `<div class="versus">${s.teams.map(t => `<b>${esc(t.players.join(" / "))}</b>`).join("<i>vs</i>")}</div>`;
  const info = s.phase === "starter" && s.partyGame ? `<p>${PARTY[s.partyGame]}</p>` : s.phase === "starter" ?
    `<p>${f.start} · ${f.doubleOut ? "Double Out" : "Straight Out"} · First to ${f.sets} ${f.sets === 1 ? "Set" : "Sets"} · ${f.legs} ${f.legs === 1 ? "Leg" : "Legs"} pro Set</p>` : "";
  return `<section class="lobby"><h1>${titles[s.phase]}</h1>${teams}${info}<p><small>Eingabe am Handy</small></p></section>`;
}

function game(s) {
  const m = s.match;
  const rows = m.teams.map((t, i) => {
    const on = i === m.current;
    return `<div class="row ${on ? "on" : ""}">
      <div class="name"><span>${esc(t.name)}</span>
        ${on && t.players.length > 1 ? `<small>am Wurf: ${esc(m.thrower)}</small>` : ""}</div>
      <div class="num">${t.sets}</div><div class="num">${t.legs}</div>
      <div class="rest">${t.rest}</div></div>`;
  }).join("");
  const panels = m.teams.map((t, i) => {
    let left = t.rest + t.last.reduce((a, v) => a + v.points, 0);
    // Restpunkte je Aufnahme rueckwaerts aus den letzten Aufnahmen berechnen
    const visits = t.last.map(v => {
      left -= v.points;
      return `<li><b>${v.bust ? "NO SCORE" : v.points}</b><span>${left}</span></li>`;
    }).reverse().join("");
    const st = t.stats;
    return `<div class="panel ${i === m.current ? "on" : ""}">
      <h2>${esc(t.name)}</h2>
      <div class="avgs"><div><label>Average</label><b>${fmt(st.avg)}</b></div>
        <div><label>Leg-Avg</label><b>${fmt(st.legAvg)}</b></div>
        <div><label>Darts</label><b>${st.legDarts}</b></div></div>
      <label>Letzte Aufnahmen · Rest</label><ol>${visits || "<li class='none'>–</li>"}</ol></div>`;
  }).join("");
  const cur = m.teams[m.current];
  // Waehrend der Eingabe gilt der Weg fuer den neuen Rest; bei No Score und 0 bleibt der aktuelle
  const p = s.preview;
  const way = p && typeof p.left === "number" && p.left > 0 ? p.checkout : cur.checkout;
  const hint = way ? `<span>Checkout</span> ${way.map(esc).join(" · ")}` : "";
  const preview = p ? `${esc(s.typing)}<small>${p.left}</small>` : esc(s.typing);
  return `<section class="game">
    <header><div>Set ${m.setNo} · Leg ${m.legNo}<br><small>First to ${m.setsToWin} ${m.setsToWin === 1 ? "Set" : "Sets"} · ${m.legsToWin} ${m.legsToWin === 1 ? "Leg" : "Legs"} · ${m.doubleOut ? "Double Out" : "Straight Out"}</small></div>
      <div>SETS</div><div>LEGS</div><div>${m.start}</div></header>
    ${rows}
    <div class="strip"><div class="hint">${hint}</div><div class="typing">${preview}</div></div>
    <div class="panels">${panels}</div></section>`;
}

function stats(s) {
  const m = s.match;
  const lines = [["Sets", "sets"], ["Legs gewonnen", "legsWon"], ["3-Dart-Average", "avg"], ["First-9-Average", "first9"],
    ["Höchste Aufnahme", "high"], ["60+", "s60"], ["100+", "s100"], ["140+", "s140"], ["180er", "s180"],
    ["Höchstes Finish", "highFinish"], ["Bestes Leg (Darts)", "bestLeg"], ["Darts geworfen", "darts"]];
  const value = (t, k) => k === "sets" ? t.sets : (k === "avg" || k === "first9") ? fmt(t.stats[k]) : (t.stats[k] || (k === "bestLeg" || k === "highFinish" ? "–" : 0));
  return `<section class="stats"><h1>🏆 ${esc(m.teams[m.winner].name)}</h1>
    <table><tr><th></th>${m.teams.map(t => `<th>${esc(t.name)}</th>`).join("")}</tr>
    ${lines.map(([label, k]) => `<tr><td>${label}</td>${m.teams.map(t => `<td>${value(t, k)}</td>`).join("")}</tr>`).join("")}
    </table></section>`;
}

function flash(event) {
  const text = event.text ? esc(event.text) : event.type === "bust" ? "NO SCORE"
    : ["leg", "set", "match"].includes(event.type) ? "Game shot!"
    : event.points === 180 ? "180!" : null;
  if (!text) return;
  const el = document.getElementById("flash");
  el.innerHTML = `<div>${text}</div>`;
  el.className = "show";
  clearTimeout(flashTimer);
  flashTimer = setTimeout(() => el.className = "", 2500);
}

function ended() {
  events.close();
  document.getElementById("quit").remove();
  root.innerHTML = `<section class="lobby"><h1>Beendet</h1><p>Dieses Fenster kann geschlossen werden.</p></section>`;
  window.close(); // klappt nur, wenn der Browser es erlaubt
}

const quit = document.getElementById("quit");
quit.hidden = !["localhost", "127.0.0.1"].includes(location.hostname);
quit.onclick = () => {
  if (confirm("Dart-App komplett beenden?")) fetch("/api/action", { method: "POST",
    headers: { "Content-Type": "application/json" }, body: JSON.stringify({ type: "quit" }) });
};

const events = new EventSource("/events");
events.onopen = () => document.body.classList.remove("lost");
events.onerror = () => document.body.classList.add("lost");
events.onmessage = e => {
  const s = JSON.parse(e.data);
  if (s.phase === "ended") return ended();
  root.innerHTML = s.party && s.phase === "game" ? partyGame(s) : s.party && s.phase === "stats" ? partyStats(s)
    : s.phase === "lobby" ? lobby(s) : s.phase === "game" ? game(s)
    : s.phase === "stats" ? stats(s) : waiting(s);
  const ev = (s.match || s.party || {}).event;
  if (ev && ev.id !== seenEvent) { seenEvent = ev.id; flash(ev); }
};
