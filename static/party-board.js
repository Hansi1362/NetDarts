const PARTY = { cricket: "Cricket", "121": "121 Checkout", around: "Around the World" };
const who = (p, i) => `<b class="pname">${esc(p.names[i])}</b>`;

function cricketBoard(p) {
  const symbol = ["", "╱", "╳", "Ⓧ"];
  const two = p.names.length === 2;
  const order = two ? [0, "n", 1] : ["n", ...p.names.map((_, i) => i)];
  const cls = i => i === p.current ? "on" : "";
  const row = (tag, cell, extra = "") => `<tr class="${extra}">${order.map(cell).join("")}</tr>`;
  return `<table class="cricket">
    ${row("tr", i => i === "n" ? "<th></th>" : `<th class="${cls(i)}">${who(p, i)}</th>`)}
    ${row("tr", i => i === "n" ? "<td class='label'>Punkte</td>" : `<td class="score ${cls(i)}">${p.score[i]}</td>`)}
    ${[20, 19, 18, 17, 16, 15, 25].map(n => row("tr", i => i === "n" ? `<td class="field">${n === 25 ? "Bull" : n}</td>`
      : `<td class="mark ${cls(i)}">${symbol[p.marks[i][n]]}</td>`, p.marks.every(m => m[n] === 3) ? "closed" : "")).join("")}
    ${row("tr", i => i === "n" ? "<td class='label'>Marks/Runde</td>" : `<td class="small">${fmt(p.mpr[i])}<br>${esc(p.last[i].at(-1) || "")}</td>`)}
  </table>`;
}

function board121(p, s) {
  return `<div class="cards">${p.names.map((_, i) => {
    const on = i === p.current;
    const way = on && s.preview ? s.preview.checkout : p.checkout[i];
    const typed = on && s.typing ? `${esc(s.typing)}<small>${s.preview ? s.preview.left : ""}</small>` : "";
    return `<div class="card ${on ? "on" : ""}">${who(p, i)}
      <span>Ziel ${p.target[i]} · Runde ${Math.min(p.done[i] + 1, p.rounds)}/${p.rounds}</span>
      <div class="big">${p.rest[i]}</div>
      <span>${9 - 3 * p.visits[i]} Darts übrig · bestes Finish ${p.best[i] || "–"}</span>
      <div class="way">${way ? way.map(esc).join(" · ") : "&nbsp;"}</div>
      <div class="typing">${typed || "&nbsp;"}</div>
      <span>${p.last[i].map(esc).join(" · ")}</span></div>`;
  }).join("")}</div>`;
}

function aroundBoard(p) {
  return `<div class="lanes">${p.names.map((_, i) => {
    const on = i === p.current;
    const darts = on && p.turnDarts.length ? p.turnDarts.join(", ") : p.last[i].at(-1) || "";
    return `<div class="lane ${on ? "on" : ""}"><div class="info">${who(p, i)}<span>${esc(darts) || "&nbsp;"}</span></div>
      <div class="track">${p.fields.map((f, n) => `<i class="${n < p.position[i] ? "done" : n === p.position[i] ? "now" : ""}">${f}</i>`).join("")}</div>
      <div class="goal">${p.fields[p.position[i]] || "🏆"}</div></div>`;
  }).join("")}</div>`;
}

function partyGame(s) {
  const p = s.party;
  const body = p.game === "cricket" ? cricketBoard(p) : p.game === "121" ? board121(p, s) : aroundBoard(p);
  return `<section class="party"><header>${PARTY[p.game]}<small>${esc(p.names[p.current])} ist am Wurf</small></header>${body}</section>`;
}

function partyStats(s) {
  const p = s.party;
  const columns = {
    cricket: [["Punkte", i => p.score[i]], ["Marks/Runde", i => fmt(p.mpr[i])]],
    "121": [["Erreichtes Ziel", i => p.target[i]], ["Checkouts", i => p.hits[i]], ["Bestes Finish", i => p.best[i] || "–"]],
    around: [["Feld", i => p.fields[p.position[i]] || "Fertig"], ["Treffer", i => p.hits[i]], ["Darts", i => p.darts[i]],
      ["Trefferquote", i => p.darts[i] ? Math.round(100 * p.hits[i] / p.darts[i]) + " %" : "–"]],
  }[p.game];
  const title = p.winners.length > 1 ? "Unentschieden" : "🏆 " + esc(p.names[p.winners[0]]);
  return `<section class="stats"><h1>${title}</h1><table>
    <tr><th></th>${p.names.map(n => `<th>${esc(n)}</th>`).join("")}</tr>
    ${columns.map(([label, value]) => `<tr><td>${label}</td>${p.names.map((_, i) => `<td>${value(i)}</td>`).join("")}</tr>`).join("")}
    </table></section>`;
}
