// Pit Brain Garage medals: every medal is drawn here as SVG (no image files to store).
"use strict";
const MEDAL_METALS = {
  bronze:  ["#f3c29a", "#c27a45", "#6e3a19", "#3a1e0c"],
  silver:  ["#ffffff", "#c9d2d8", "#7d8a93", "#2f383e"],
  gold:    ["#fff3b8", "#f2c94c", "#a8741a", "#4a3006"],
  ember:   ["#ffd6b8", "#ff8a4c", "#b84a17", "#4a1a05"],
  emerald: ["#c9ffe0", "#3ccf7a", "#1d7a45", "#08301a"],
  violet:  ["#ecd9ff", "#b07cff", "#6a35c2", "#260a52"],
  ice:     ["#e6fbff", "#7fdcff", "#2b8fc2", "#0a3550"],
  obsidian:["#9aa3ad", "#3b434b", "#191d21", "#050607"],
};
const MEDAL_RIBBONS = {
  orange: ["#ff8a4c", "#2a1b12"], green: ["#3ccf7a", "#0f2a1a"], gold: ["#f2c94c", "#3a2a08"],
  violet: ["#b07cff", "#1f0d3d"], blue: ["#5aa8ff", "#0d1f3d"], red: ["#ff5a5a", "#3d0d0d"], white: ["#eef2ee", "#2a302c"],
};
// id -> look and rules. group: drive (anyone, earned by the car), crew (Pit Crew members), award (given by Pit Brain)
const MEDALS = [
  { id: "first_lift", name: "First Lift", how: "Your car sends its first wheelie.", group: "drive", rarity: "Common", metal: "bronze", ribbon: "orange", shape: "circle", emblem: "wheelie" },
  { id: "five_sec", name: "Balance Master", how: "Hold a 5 second wheelie.", group: "drive", rarity: "Rare", metal: "silver", ribbon: "blue", shape: "hex", emblem: "five" },
  { id: "ten_sec", name: "10 Second Club", how: "Hold a 10 second wheelie.", group: "drive", rarity: "Epic", metal: "gold", ribbon: "gold", shape: "burst", emblem: "ten" },
  { id: "century", name: "Century", how: "100 wheelies sent by your car.", group: "drive", rarity: "Rare", metal: "ember", ribbon: "orange", shape: "shield", emblem: "hundred" },
  { id: "road_warrior", name: "Road Warrior", how: "10 hours of drive time.", group: "drive", rarity: "Rare", metal: "emerald", ribbon: "green", shape: "octo", emblem: "wheel" },
  { id: "crown", name: "Crown Taker", how: "Take 1st place on any leaderboard.", group: "drive", rarity: "Epic", metal: "gold", ribbon: "red", shape: "circle", emblem: "crown" },
  { id: "big_air", name: "Big Air", how: "Land a 1 second jump (boards that sense jumps).", group: "drive", rarity: "Rare", metal: "ice", ribbon: "blue", shape: "diamond", emblem: "jump" },
  { id: "weekly_champ", name: "Weekly Champion", how: "Finish a week at #1. Pit Crew members.", group: "crew", rarity: "Epic", metal: "gold", ribbon: "green", shape: "laurel", emblem: "w" },
  { id: "challenge", name: "Challenge Finisher", how: "Complete a monthly Pit Crew challenge.", group: "crew", rarity: "Rare", metal: "violet", ribbon: "violet", shape: "hex", emblem: "flag" },
  { id: "pit_crew", name: "Pit Crew", how: "Member of the Pit Crew. A new year bar each year.", group: "crew", rarity: "Rare", metal: "ember", ribbon: "orange", shape: "gear", emblem: "wrench" },
  { id: "founder", name: "Founder", how: "One of the first Pit Brain backers.", group: "award", rarity: "Legendary", metal: "violet", ribbon: "gold", shape: "star", emblem: "f" },
  { id: "champion", name: "Event Champion", how: "Win a Pit Brain race or event.", group: "award", rarity: "Legendary", metal: "obsidian", ribbon: "gold", shape: "burst", emblem: "trophy" },
];
let _medalN = 0;
function medalSvg(m, size = 120, locked = false) {
  const u = "m" + (++_medalN), [hi, mid, lo, dk] = MEDAL_METALS[m.metal], [rb, rbd] = MEDAL_RIBBONS[m.ribbon];
  const cx = 60, cy = 92;
  const poly = (n, r, rot = -90, r2) => Array.from({ length: n * (r2 ? 2 : 1) }, (_, i) => {
    const a = (rot + i * 360 / (n * (r2 ? 2 : 1))) * Math.PI / 180, rr = r2 && i % 2 ? r2 : r;
    return (cx + rr * Math.cos(a)).toFixed(1) + "," + (cy + rr * Math.sin(a)).toFixed(1);
  }).join(" ");
  const shapes = {
    circle: (r) => `<circle cx="${cx}" cy="${cy}" r="${r}"/>`,
    hex: (r) => `<polygon points="${poly(6, r + 3, -90)}"/>`,
    octo: (r) => `<polygon points="${poly(8, r + 2, -67.5)}"/>`,
    burst: (r) => `<polygon points="${poly(12, r + 6, -90, r - 3)}"/>`,
    star: (r) => `<polygon points="${poly(5, r + 9, -90, r - 9)}"/>`,
    diamond: (r) => `<polygon points="${poly(4, r + 8, -90)}"/>`,
    gear: (r) => `<polygon points="${poly(10, r + 5, -90, r - 2)}"/>`,
    shield: (r) => `<path d="M${cx} ${cy - r - 4} L${cx + r} ${cy - r + 8} V${cy + 2} C${cx + r} ${cy + r - 8} ${cx + 14} ${cy + r} ${cx} ${cy + r + 6} C${cx - 14} ${cy + r} ${cx - r} ${cy + r - 8} ${cx - r} ${cy + 2} V${cy - r + 8}Z"/>`,
    laurel: (r) => `<circle cx="${cx}" cy="${cy}" r="${r}"/>`,
  };
  const S = shapes[m.shape] || shapes.circle;
  const E = {
    wheelie: `<g transform="rotate(-24 60 94)"><path d="M41 98h38l-4-9H55l-4-5h-8z" fill="${dk}"/><circle cx="47" cy="100" r="6" fill="${dk}"/><circle cx="73" cy="100" r="6" fill="${dk}"/><circle cx="47" cy="100" r="2.4" fill="${hi}"/><circle cx="73" cy="100" r="2.4" fill="${hi}"/></g><path d="M34 112h52" stroke="${dk}" stroke-width="3" stroke-linecap="round" opacity=".6"/>`,
    five: txt("5", 40, dk, hi) + `<text x="60" y="114" text-anchor="middle" font-family="Chakra Petch,Arial Narrow,sans-serif" font-weight="700" font-size="10" fill="${dk}" letter-spacing="2">SEC</text>`,
    ten: txt("10", 34, dk, hi) + `<text x="60" y="114" text-anchor="middle" font-family="Chakra Petch,Arial Narrow,sans-serif" font-weight="700" font-size="9" fill="${dk}" letter-spacing="2">CLUB</text>`,
    hundred: txt("100", 26, dk, hi),
    wheel: `<circle cx="60" cy="92" r="17" fill="none" stroke="${dk}" stroke-width="5"/><circle cx="60" cy="92" r="4.5" fill="${dk}"/><path d="M60 92 L60 75 M60 92 L45 100 M60 92 L75 100" stroke="${dk}" stroke-width="4.5"/>`,
    crown: `<path d="M40 104 L37 80 L50 91 L60 74 L70 91 L83 80 L80 104 Z" fill="${dk}"/><rect x="40" y="106" width="40" height="5" rx="1.5" fill="${dk}"/><circle cx="60" cy="72" r="3" fill="${dk}"/><circle cx="37" cy="78" r="2.5" fill="${dk}"/><circle cx="83" cy="78" r="2.5" fill="${dk}"/>`,
    jump: `<path d="M34 108 Q60 62 86 108" fill="none" stroke="${dk}" stroke-width="3" stroke-dasharray="4 4"/><g transform="translate(60 80) rotate(-10)"><path d="M-12 2h24l-3-7h-12l-3-3h-6z" fill="${dk}"/><circle cx="-8" cy="4" r="4" fill="${dk}"/><circle cx="8" cy="4" r="4" fill="${dk}"/></g><path d="M30 110h12M78 110h12" stroke="${dk}" stroke-width="3" stroke-linecap="round"/>`,
    w: txt("W", 36, dk, hi),
    flag: `<path d="M46 112 V72" stroke="${dk}" stroke-width="3.5" stroke-linecap="round"/><path d="M47 73 h28 v20 h-28z" fill="${dk}"/><path d="M47 73h7v5h-7zM61 73h7v5h-7zM54 78h7v5h-7zM68 78h7v5h-7zM47 83h7v5h-7zM61 83h7v5h-7zM54 88h7v5h-7zM68 88h7v5h-7z" fill="${hi}" opacity=".85"/>`,
    wrench: `<g transform="rotate(45 60 92)"><path d="M56 70a10 10 0 1 0 8 0v8h-8z" fill="${dk}"/><rect x="56" y="86" width="8" height="28" rx="3" fill="${dk}"/></g>`,
    f: txt("F", 34, dk, hi),
    trophy: `<path d="M47 74h26v10a13 13 0 0 1-26 0z" fill="${dk}"/><path d="M47 77h-6a7 7 0 0 0 8 9M73 77h6a7 7 0 0 1-8 9" fill="none" stroke="${dk}" stroke-width="3"/><path d="M57 96h6v8h-6z" fill="${dk}"/><rect x="49" y="104" width="22" height="6" rx="1.5" fill="${dk}"/><path d="M60 78l2 4 4 .5-3 3 .8 4-3.8-2-3.8 2 .8-4-3-3 4-.5z" fill="${hi}"/>`,
  };
  function txt(t, fs, fill, glow) {
    return `<text x="60" y="${92 + fs * 0.36}" text-anchor="middle" font-family="Chakra Petch,Arial Narrow,sans-serif" font-weight="700" font-size="${fs}" fill="${fill}" stroke="${glow}" stroke-width=".6" paint-order="stroke">${t}</text>`;
  }
  const laurel = m.shape === "laurel" ? [...Array(7).keys()].flatMap(i => [118 + i * 21, 62 - i * 21]).map(deg => {
    const a = deg * Math.PI / 180, R = 41, x = (cx + R * Math.cos(a)).toFixed(1), y = (cy + R * Math.sin(a)).toFixed(1);
    const tilt = deg > 90 ? deg + 90 + 35 : deg + 90 - 35;
    return `<ellipse cx="${x}" cy="${y}" rx="8" ry="3.6" transform="rotate(${tilt} ${x} ${y})" fill="url(#${u}g)" stroke="${dk}" stroke-opacity=".3" stroke-width=".6"/>`;
  }).join("") : "";
  const body = m.shape === "laurel" ? 30 : 34;
  const filt = locked ? ` filter="url(#${u}gray)" opacity=".38"` : "";
  return `<svg width="${size}" height="${size * 1.25}" viewBox="0 0 120 150" role="img" aria-label="${m.name} medal${locked ? " (locked)" : ""}" xmlns="http://www.w3.org/2000/svg">
<defs>
 <linearGradient id="${u}g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${hi}"/><stop offset=".45" stop-color="${mid}"/><stop offset="1" stop-color="${lo}"/></linearGradient>
 <linearGradient id="${u}r" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="${lo}"/><stop offset=".5" stop-color="${hi}"/><stop offset="1" stop-color="${mid}"/></linearGradient>
 <radialGradient id="${u}s" cx=".35" cy=".3" r=".8"><stop offset="0" stop-color="#fff" stop-opacity=".55"/><stop offset=".4" stop-color="#fff" stop-opacity="0"/></radialGradient>
 <filter id="${u}gray"><feColorMatrix type="saturate" values="0"/></filter>
 <filter id="${u}sh" x="-30%" y="-30%" width="160%" height="160%"><feDropShadow dx="0" dy="3" stdDeviation="3" flood-color="#000" flood-opacity=".5"/></filter>
</defs>
<g${filt}>
 <path d="M38 4 L58 58 L46 62 L24 10Z" fill="${rb}"/><path d="M82 4 L62 58 L74 62 L96 10Z" fill="${rb}"/>
 <path d="M31 7 L51 60 M89 7 L69 60" stroke="${rbd}" stroke-width="4" opacity=".7"/>
 <rect x="44" y="52" width="32" height="10" rx="3" fill="url(#${u}g)"/>
 <g filter="url(#${u}sh)">
  ${laurel}
  <g fill="url(#${u}r)">${S(body + 4)}</g>
  <g fill="url(#${u}g)">${S(body)}</g>
  <g fill="none" stroke="${dk}" stroke-opacity=".35" stroke-width="1.2">${S(body - 5)}</g>
  ${E[m.emblem] || ""}
  <g fill="url(#${u}s)">${S(body)}</g>
 </g>
</g>
${locked ? `<g transform="translate(60 92)"><circle r="13" fill="#0d110f" stroke="#8e9a93" stroke-width="1.5"/><rect x="-6" y="-2" width="12" height="9" rx="2" fill="#8e9a93"/><path d="M-3.5 -2v-3a3.5 3.5 0 0 1 7 0v3" fill="none" stroke="#8e9a93" stroke-width="2"/></g>` : ""}
</svg>`;
}
