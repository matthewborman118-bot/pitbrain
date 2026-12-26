// Pit Brain Garage medals, drawn as detailed race-style medals in SVG (no image files to store).
// Each medal: printed lanyard, gold cut-out frame, enamel scene, hero piece, gems, name banner.
"use strict";
const MEDALS = [
  { id: "first_lift", name: "First Lift", sub: "FIRST WHEELIE", how: "Your car sends its first wheelie.", group: "drive", rarity: "Common",
    shape: "crest", rim: "bronze", sky: ["#ffb36b", "#ff6a3d", "#6b1f3a"], scene: "desert", hero: "wheelie", car: "#3ccf7a", gems: ["#ffd27a", "#ff8a4c"], banner: "#b4532a", strap: ["#ff8a4c", "#2a1b12"], pattern: "check" },
  { id: "five_sec", name: "Balance Master", sub: "5 SECOND WHEELIE", how: "Hold a 5 second wheelie.", group: "drive", rarity: "Rare",
    shape: "shield", rim: "silver", sky: ["#7fdcff", "#3a6bb8", "#0d1f3d"], scene: "stadium", hero: "wheelie", car: "#ff8a4c", gems: ["#7fdcff", "#ffffff"], banner: "#2b5fa8", strap: ["#3a6bb8", "#0d1f3d"], pattern: "stars", badge: "5" },
  { id: "ten_sec", name: "10 Second Club", sub: "THE LONG RIDE", how: "Hold a 10 second wheelie.", group: "drive", rarity: "Epic",
    shape: "burst", rim: "gold", sky: ["#ffe27a", "#ff8a4c", "#7a1f4a"], scene: "sunset", hero: "wheelie", car: "#eef2ee", gems: ["#ff5a5a", "#ffd27a"], banner: "#a8741a", strap: ["#f2c94c", "#3a2a08"], pattern: "flames", badge: "10" },
  { id: "century", name: "Century", sub: "100 WHEELIES", how: "100 wheelies sent by your car.", group: "drive", rarity: "Rare",
    shape: "gear", rim: "gold", sky: ["#ff9a6b", "#b84a17", "#2a0d05"], scene: "night", hero: "stack", car: "#ff8a4c", gems: ["#ff8a4c", "#ffd27a"], banner: "#b84a17", strap: ["#ff8a4c", "#1a0f08"], pattern: "carbon", badge: "100" },
  { id: "road_warrior", name: "Road Warrior", sub: "10 HOURS DRIVEN", how: "10 hours of drive time.", group: "drive", rarity: "Rare",
    shape: "octo", rim: "silver", sky: ["#9affc4", "#1d7a45", "#08301a"], scene: "oval", hero: "drive", car: "#ffcc66", gems: ["#3ccf7a", "#c9ffe0"], banner: "#1d7a45", strap: ["#3ccf7a", "#0f2a1a"], pattern: "tread" },
  { id: "crown", name: "Crown Taker", sub: "1ST PLACE", how: "Take 1st place on any leaderboard.", group: "drive", rarity: "Epic",
    shape: "crest", rim: "gold", sky: ["#ff8ab0", "#8b2a5a", "#1f0820"], scene: "spot", hero: "crown", car: "#ff8a4c", gems: ["#ff5a8a", "#ffd27a", "#7fdcff"], banner: "#b5304f", strap: ["#ff5a5a", "#3d0d0d"], pattern: "check" },
  { id: "big_air", name: "Big Air", sub: "1 SECOND JUMP", how: "Land a 1 second jump (boards that sense jumps).", group: "drive", rarity: "Rare",
    shape: "diamond", rim: "silver", sky: ["#e6fbff", "#5aa8ff", "#16306a"], scene: "ramp", hero: "jump", car: "#ff5a5a", gems: ["#7fdcff", "#ffffff"], banner: "#2b8fc2", strap: ["#5aa8ff", "#0d1f3d"], pattern: "stars" },
  { id: "weekly_champ", name: "Weekly Champion", sub: "#1 THIS WEEK", how: "Finish a week at #1 on any leaderboard. Given out every Monday.", group: "crew", rarity: "Epic",
    shape: "round", rim: "gold", wreath: true, sky: ["#b8ffd6", "#2f8a55", "#0a2414"], scene: "podium", hero: "trophy", car: "#ffcc66", gems: ["#3ccf7a", "#ffd27a"], banner: "#1d7a45", strap: ["#3ccf7a", "#0f2a1a"], pattern: "check" },
  { id: "challenge", name: "Challenge Finisher", sub: "MONTHLY CHALLENGE", how: "Finish any monthly challenge. Each one adds to your count.", group: "crew", rarity: "Rare",
    shape: "shield", rim: "gold", sky: ["#e0c4ff", "#7a3ec2", "#1c0a3d"], scene: "night", hero: "flag", car: "#eef2ee", gems: ["#b07cff", "#7fdcff"], banner: "#6a35c2", strap: ["#b07cff", "#1f0d3d"], pattern: "stars" },
  { id: "pit_crew", name: "Pit Crew", sub: "MEMBER 2026", how: "Member of the Pit Crew. A new year bar each year.", group: "crew", rarity: "Rare",
    shape: "gear", rim: "bronze", sky: ["#ffd0a8", "#ff8a4c", "#3a1408"], scene: "garage", hero: "tools", car: "#ff8a4c", gems: ["#ff8a4c", "#eef2ee"], banner: "#b84a17", strap: ["#ff8a4c", "#2a1b12"], pattern: "carbon" },
  { id: "founder", name: "Founder", sub: "PIT BRAIN BACKER", how: "One of the first Pit Brain backers.", group: "award", rarity: "Legendary",
    shape: "star", rim: "gold", wings: true, sky: ["#ffd6f0", "#9a5ad6", "#1a0b3a"], scene: "galaxy", hero: "brain", car: "#ff8a4c", gems: ["#ff9ad6", "#7fdcff", "#ffd27a"], banner: "#6a35c2", strap: ["#6a35c2", "#14072a"], pattern: "galaxy" },
  { id: "champion", name: "Event Champion", sub: "RACE WINNER", how: "Win a Pit Brain race or event.", group: "award", rarity: "Legendary",
    shape: "burst", rim: "gold", wings: true, sky: ["#ffe9a8", "#3a3f46", "#07090b"], scene: "spot", hero: "cup", car: "#ff8a4c", gems: ["#ffffff", "#ffd27a", "#ff5a5a"], banner: "#191d21", strap: ["#191d21", "#f2c94c"], pattern: "check" },
];
const RIMS = {
  gold: ["#fff6c4", "#f2c94c", "#b07d1c", "#5a3a08"],
  silver: ["#ffffff", "#d3dbe0", "#8a979f", "#3a444a"],
  bronze: ["#ffd9b8", "#d08a52", "#8a4a1f", "#3a1e0c"],
};
const SHAPES = {
  round: "M0 -84A84 84 0 1 1 0 84A84 84 0 1 1 0 -84Z",
  crest: "M-80 -64Q-80 -80 -64 -80H-28Q-14 -80 -8 -90H8Q14 -80 28 -80H64Q80 -80 80 -64V56Q80 84 52 84H22Q10 84 0 94Q-10 84 -22 84H-52Q-80 84 -80 56Z",
  shield: "M0 -92L78 -66V6C78 52 40 76 0 94C-40 76 -78 52 -78 6V-66Z",
  diamond: "M0 -100L92 0L0 100L-92 0Z",
};
function _poly(n, r1, r2, rot = -90) {
  const pts = [];
  for (let i = 0; i < n * 2; i++) {
    const a = (rot + i * 180 / n) * Math.PI / 180, r = i % 2 ? r2 : r1;
    pts.push((r * Math.cos(a)).toFixed(1) + " " + (r * Math.sin(a)).toFixed(1));
  }
  return "M" + pts.join("L") + "Z";
}
SHAPES.burst = _poly(16, 96, 80);
SHAPES.star = _poly(5, 104, 62);
SHAPES.octo = _poly(4, 92, 92, -67.5).replace(/Z$/, "Z"); // 8 corners
SHAPES.gear = (() => { // round gear with 12 square teeth
  let d = "";
  for (let i = 0; i < 12; i++) {
    const a = i * 30 * Math.PI / 180, w = 0.17;
    const p = (r, da) => (r * Math.cos(a + da)).toFixed(1) + " " + (r * Math.sin(a + da)).toFixed(1);
    d += (i ? "L" : "M") + p(80, -0.26 + 0.02) + "L" + p(80, -w) + "L" + p(95, -w + 0.05) + "L" + p(95, w - 0.05) + "L" + p(80, w) + "L" + p(80, 0.24);
  }
  return d + "Z";
})();

let _medalN = 0;
function medalSvg(m, size = 160, locked = false) {
  const u = "md" + (++_medalN);
  const R = RIMS[m.rim];
  const shape = SHAPES[m.shape] || SHAPES.round;
  const [s0, s1, s2] = m.sky;
  const C = 100, Y = 196; // medal centre in a 200 x 300 box
  const rnd = (() => { let x = m.id.length * 9301 + m.name.length * 49297; return () => ((x = (x * 9301 + 49297) % 233280) / 233280); })();

  // ---- lanyard ----
  const pat = {
    check: `<pattern id="${u}p" width="16" height="16" patternUnits="userSpaceOnUse"><rect width="16" height="16" fill="${m.strap[1]}"/><rect width="8" height="8" fill="${m.strap[0]}" opacity=".55"/><rect x="8" y="8" width="8" height="8" fill="${m.strap[0]}" opacity=".55"/></pattern>`,
    stars: `<pattern id="${u}p" width="22" height="22" patternUnits="userSpaceOnUse"><rect width="22" height="22" fill="${m.strap[1]}"/><circle cx="4" cy="5" r="1.2" fill="#fff"/><circle cx="15" cy="12" r=".8" fill="#fff" opacity=".8"/><circle cx="9" cy="18" r="1" fill="${m.strap[0]}"/><path d="M17 2l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8z" fill="#fff"/></pattern>`,
    flames: `<pattern id="${u}p" width="24" height="30" patternUnits="userSpaceOnUse"><rect width="24" height="30" fill="#2a0d05"/><path d="M0 30C4 18 2 12 8 2C8 14 14 14 12 30ZM12 30C16 20 14 14 20 6C21 16 26 18 24 30Z" fill="#ff8a4c"/><path d="M4 30C6 22 6 18 9 12C10 20 12 22 10 30ZM16 30C18 24 18 20 21 15C22 22 23 24 22 30Z" fill="#ffd27a"/></pattern>`,
    carbon: `<pattern id="${u}p" width="8" height="8" patternUnits="userSpaceOnUse"><rect width="8" height="8" fill="#15181b"/><rect width="4" height="4" fill="#23282d"/><rect x="4" y="4" width="4" height="4" fill="#23282d"/><path d="M0 8L8 0" stroke="${m.strap[0]}" stroke-width=".6" opacity=".5"/></pattern>`,
    tread: `<pattern id="${u}p" width="20" height="14" patternUnits="userSpaceOnUse"><rect width="20" height="14" fill="${m.strap[1]}"/><path d="M0 0L10 7L20 0M0 7L10 14L20 7" fill="none" stroke="${m.strap[0]}" stroke-width="3" opacity=".6"/></pattern>`,
    galaxy: `<pattern id="${u}p" width="40" height="40" patternUnits="userSpaceOnUse"><rect width="40" height="40" fill="#14072a"/><circle cx="20" cy="20" r="18" fill="#6a35c2" opacity=".35"/><circle cx="6" cy="8" r="1" fill="#fff"/><circle cx="30" cy="30" r="1.3" fill="#fff"/><circle cx="33" cy="9" r=".7" fill="#ff9ad6"/><circle cx="12" cy="31" r=".8" fill="#7fdcff"/></pattern>`,
  }[m.pattern];
  const lanyard = `
    <path d="M58 0H142L128 96H72Z" fill="url(#${u}p)"/>
    <path d="M58 0H142L128 96H72Z" fill="url(#${u}fold)"/>
    <path d="M60 0L73 96M140 0L127 96" stroke="${m.strap[0]}" stroke-width="3"/>
    <text transform="translate(100 46) rotate(-90)" text-anchor="middle" dominant-baseline="middle" font-family="Chakra Petch,Arial Narrow,sans-serif" font-weight="700" font-size="11" letter-spacing="2" fill="#fff" opacity=".85">PIT BRAIN</text>
    <rect x="82" y="88" width="36" height="22" rx="5" fill="none" stroke="url(#${u}rim)" stroke-width="5"/>`;

  // ---- scene inside the medal (drawn in medal coords, centre 0,0) ----
  const stars = Array.from({ length: 26 }, () => {
    const x = (rnd() * 180 - 90).toFixed(1), y = (rnd() * 90 - 95).toFixed(1), r = (rnd() * 1.4 + .3).toFixed(1);
    return `<circle cx="${x}" cy="${y}" r="${r}" fill="#fff" opacity="${(.4 + rnd() * .6).toFixed(2)}"/>`;
  }).join("");
  const sparkle = (x, y, s, c = "#fff") => `<path transform="translate(${x} ${y}) scale(${s})" d="M0 -10L2 -2L10 0L2 2L0 10L-2 2L-10 0L-2 -2Z" fill="${c}"/>`;
  const scenes = {
    desert: `<circle cx="34" cy="-18" r="26" fill="#ffe7a8" opacity=".9"/><path d="M-100 20Q-50 -8 0 14T100 6V100H-100Z" fill="#c2622f"/><path d="M-100 40Q-30 18 30 36T100 30V100H-100Z" fill="#8a3a1c"/>${sparkle(-60, -50, .6)}`,
    stadium: `${stars}<g opacity=".9">${[-70, -40, 40, 70].map(x => `<path d="M${x} -70V-30" stroke="#cfe8ff" stroke-width="2"/><rect x="${x - 7}" y="-78" width="14" height="8" rx="2" fill="#fff"/><path d="M${x - 7} -70L${x - 40} 40H${x + 40}L${x + 7} -70Z" fill="#fff" opacity=".06"/>`).join("")}</g><path d="M-100 16H100V100H-100Z" fill="#1a3a2a"/><ellipse cx="0" cy="40" rx="96" ry="22" fill="none" stroke="#fff" stroke-width="1.5" opacity=".5"/><ellipse cx="0" cy="40" rx="70" ry="13" fill="none" stroke="#fff" stroke-width="1" stroke-dasharray="5 4" opacity=".5"/>`,
    sunset: `<circle cx="0" cy="8" r="46" fill="#ffd27a" opacity=".85"/>${[0, 1, 2, 3].map(i => `<rect x="-60" y="${-2 + i * 8}" width="120" height="${2 + i}" fill="${s1}" opacity=".7"/>`).join("")}<path d="M-100 26L-60 6L-30 22L10 2L50 24L100 8V100H-100Z" fill="${s2}"/><path d="M-100 44H100V100H-100Z" fill="#2a0d1a"/>${sparkle(-50, -50, .7)}${sparkle(54, -40, .5)}`,
    night: `${stars}<circle cx="-40" cy="-46" r="14" fill="#fff4d6"/><circle cx="-34" cy="-50" r="12" fill="${s2}" opacity=".9"/>${Array.from({ length: 9 }, (_, i) => `<rect x="${-96 + i * 22}" y="${-10 - ((i * 37) % 30)}" width="18" height="${110 + ((i * 37) % 30)}" fill="#0a0a12" opacity=".85"/>${[0, 1, 2].map(j => `<rect x="${-92 + i * 22 + (j % 2) * 7}" y="${-4 - ((i * 37) % 30) + j * 12}" width="4" height="4" fill="#ffd27a" opacity=".8"/>`).join("")}`).join("")}<path d="M-100 40H100V100H-100Z" fill="#161618"/><path d="M-100 52H100" stroke="#ffd27a" stroke-width="2" stroke-dasharray="10 8"/>`,
    oval: `${stars}<path d="M-100 0H100V100H-100Z" fill="#14321f"/><ellipse cx="0" cy="30" rx="104" ry="34" fill="#2b2b2b"/><ellipse cx="0" cy="30" rx="66" ry="14" fill="#1a3a24"/><ellipse cx="0" cy="30" rx="86" ry="24" fill="none" stroke="#fff" stroke-width="1.2" stroke-dasharray="6 5" opacity=".6"/><path d="M-6 4V18" stroke="#fff" stroke-width="3"/><path d="M-4 4h12v8h-12z" fill="#fff"/><path d="M-4 4h4v4h-4zM4 4h4v4h-4zM0 8h4v4h-4z" fill="#111"/>`,
    spot: `${stars}<path d="M-30 -100L-80 60H-10Z" fill="#fff" opacity=".08"/><path d="M30 -100L80 60H10Z" fill="#fff" opacity=".08"/><path d="M-100 34H100V100H-100Z" fill="${s2}"/><ellipse cx="0" cy="40" rx="62" ry="12" fill="#fff" opacity=".12"/>${sparkle(-56, -36, .9)}${sparkle(60, -54, .6)}${sparkle(48, -10, .4, "#ffd27a")}`,
    ramp: `${stars}<path d="M-100 40H100V100H-100Z" fill="#203a5a"/><path d="M-92 44L-40 18V44Z" fill="#c2a37a"/><path d="M40 44L92 18V44Z" fill="#c2a37a" transform="scale(-1 1) translate(0 0)"/><path d="M-70 -10Q0 -100 70 -10" fill="none" stroke="#fff" stroke-width="2" stroke-dasharray="4 5" opacity=".6"/>${[-30, 0, 30].map(x => `<circle cx="${x}" cy="60" r="8" fill="#fff" opacity=".15"/>`).join("")}`,
    podium: `${stars}${[-60, -20, 20, 60].map((x, i) => `<path d="M${x} -100L${x + (i < 2 ? -30 : 30)} 40" stroke="${s0}" stroke-width="10" opacity=".08"/>`).join("")}<path d="M-100 50H100V100H-100Z" fill="#0a2414"/><rect x="-22" y="20" width="44" height="34" fill="#f2c94c"/><rect x="-62" y="32" width="40" height="22" fill="#d3dbe0"/><rect x="22" y="38" width="40" height="16" fill="#d08a52"/><text x="0" y="44" text-anchor="middle" font-family="Chakra Petch,sans-serif" font-weight="700" font-size="16" fill="#5a3a08">1</text><text x="-42" y="49" text-anchor="middle" font-family="Chakra Petch,sans-serif" font-weight="700" font-size="12" fill="#3a444a">2</text><text x="42" y="51" text-anchor="middle" font-family="Chakra Petch,sans-serif" font-weight="700" font-size="11" fill="#3a1e0c">3</text>`,
    garage: `<path d="M-100 -100H100V100H-100Z" fill="#2a1408"/>${Array.from({ length: 8 }, (_, i) => `<path d="M-100 ${-90 + i * 12}H100" stroke="#000" stroke-width="2" opacity=".35"/>`).join("")}<path d="M-70 -60H70V-56H-70Z" fill="${s1}"/>${[-50, -30, -10, 10, 30, 50].map((x, i) => `<path d="M${x} -56V${-40 + (i % 3) * 4}" stroke="#d3dbe0" stroke-width="3"/>`).join("")}<path d="M-100 30H100V100H-100Z" fill="#3a2012"/><path d="M-100 30H100" stroke="#ffd27a" stroke-width="3" stroke-dasharray="14 8" opacity=".8"/>`,
    galaxy: `<circle cx="20" cy="-30" r="60" fill="#ff9ad6" opacity=".18"/><circle cx="-30" cy="0" r="50" fill="#7fdcff" opacity=".14"/>${stars}${stars}${sparkle(-50, -50, 1.1)}${sparkle(56, -20, .8)}${sparkle(-20, -70, .5, "#ffd27a")}${sparkle(40, 40, .6, "#ff9ad6")}`,
  };

  // ---- heroes ----
  const truck = (x, y, ang, s = 1) => `<g transform="translate(${x} ${y}) rotate(${ang}) scale(${s})">
      <ellipse cx="0" cy="30" rx="44" ry="5" fill="#000" opacity=".35" transform="rotate(${-ang})"/>
      <path d="M-40 6L-36 -6H-14L-6 -18H18L28 -6H42L44 6Z" fill="${m.car}" stroke="#000" stroke-opacity=".45" stroke-width="1.5"/>
      <path d="M-4 -15H16L23 -6H-10Z" fill="#9ad6ff" opacity=".85"/><path d="M-1 -14L4 -14L-2 -7H-7Z" fill="#fff" opacity=".6"/>
      <path d="M-34 0H40" stroke="#000" stroke-opacity=".3" stroke-width="2"/>
      <text x="-22" y="2" font-family="Chakra Petch,sans-serif" font-weight="700" font-size="9" fill="#111">PB</text>
      <path d="M-36 -6L-46 -12M-44 -14H-34" stroke="#111" stroke-width="2.5" stroke-linecap="round"/>
      ${[-26, 28].map(wx => `<g transform="translate(${wx} 12)"><circle r="12" fill="#151515"/><circle r="12" fill="none" stroke="#333" stroke-width="3" stroke-dasharray="3 2"/><circle r="6.5" fill="url(#${u}rim)"/>${[0, 72, 144, 216, 288].map(a => `<path d="M0 0L0 -6" transform="rotate(${a})" stroke="#5a3a08" stroke-width="1.6"/>`).join("")}<circle r="1.8" fill="#222"/></g>`).join("")}
    </g>`;
  const dust = (x, y) => `<g opacity=".75">${[[0, 0, 10], [-12, 4, 8], [-22, -2, 6], [-8, -8, 6]].map(([dx, dy, r]) => `<circle cx="${x + dx}" cy="${y + dy}" r="${r}" fill="#f1d7b0"/>`).join("")}</g>`;
  const speed = (y) => [0, 1, 2].map(i => `<path d="M-90 ${y + i * 9}H${-58 + i * 6}" stroke="#fff" stroke-width="2" stroke-linecap="round" opacity="${.6 - i * .15}"/>`).join("");
  const badge = m.badge ? `<g transform="translate(38 -40)"><circle r="21" fill="url(#${u}rim)" stroke="${R[3]}" stroke-width="1.5"/><circle r="16" fill="${s2}"/><text y="${m.badge.length > 2 ? 4 : 6}" text-anchor="middle" font-family="Chakra Petch,sans-serif" font-weight="700" font-size="${m.badge.length > 2 ? 12 : 17}" fill="#fff">${m.badge}</text><text y="${m.badge.length > 2 ? 13 : 15}" text-anchor="middle" font-family="Chakra Petch,sans-serif" font-weight="700" font-size="5" fill="#fff" opacity=".8">${m.badge === "100" ? "RUNS" : "SEC"}</text></g>` : "";
  const heroes = {
    wheelie: `${dust(-40, 34)}${speed(-4)}${truck(4, 10, -28)}${badge}`,
    stack: `${[-40, 0, 40].map((x, i) => `<g opacity="${.45 + i * .25}">${truck(x - 6, 22 - i * 4, -24, .55)}</g>`).join("")}${badge}`,
    drive: `${speed(10)}${truck(0, 8, 0, .95)}${dust(-50, 30)}`,
    jump: `${truck(0, -16, -14, .85)}<path d="M-30 30h60" stroke="#fff" stroke-width="2" opacity=".3"/>`,
    crown: `<g transform="translate(0 -6)"><path d="M-44 26L-50 -22L-22 4L0 -36L22 4L50 -22L44 26Z" fill="url(#${u}rim)" stroke="${R[3]}" stroke-width="2"/><rect x="-46" y="26" width="92" height="12" rx="3" fill="url(#${u}rim)" stroke="${R[3]}" stroke-width="2"/>${[[-50, -24, "#ff5a8a"], [0, -38, "#7fdcff"], [50, -24, "#ff5a8a"]].map(([x, y, c]) => `<circle cx="${x}" cy="${y}" r="6" fill="${c}" stroke="#fff" stroke-width="1.2"/>`).join("")}${[-28, 0, 28].map((x, i) => `<circle cx="${x}" cy="32" r="3.6" fill="${["#3ccf7a", "#ff5a5a", "#5aa8ff"][i]}"/>`).join("")}<path d="M-30 12L-26 0M0 6V-14" stroke="#fff" stroke-width="2" opacity=".5"/></g>`,
    trophy: `<g transform="translate(0 -10)"><path d="M-26 -34H26V-6A26 26 0 0 1 -26 -6Z" fill="url(#${u}rim)" stroke="${R[3]}" stroke-width="2"/><path d="M-26 -28H-38A12 14 0 0 0 -20 4M26 -28H38A12 14 0 0 1 20 4" fill="none" stroke="url(#${u}rim)" stroke-width="5"/><path d="M-6 18H6V30H-6Z" fill="url(#${u}rim)"/><rect x="-18" y="30" width="36" height="10" rx="2" fill="url(#${u}rim)" stroke="${R[3]}" stroke-width="1.5"/><path d="M0 -26l4 8 9 1-7 6 2 9-8-5-8 5 2-9-7-6 9-1z" fill="#fff" opacity=".9"/><path d="M-18 -30V-12" stroke="#fff" stroke-width="3" opacity=".45" stroke-linecap="round"/></g>`,
    flag: `<g transform="translate(-6 -6)"><path d="M-24 44V-44" stroke="url(#${u}rim)" stroke-width="5" stroke-linecap="round"/><circle cx="-24" cy="-46" r="4" fill="url(#${u}rim)"/><path d="M-22 -40C0 -50 12 -30 44 -40V2C12 12 0 -8 -22 2Z" fill="#fff"/>${Array.from({ length: 6 }, (_, i) => Array.from({ length: 4 }, (_, j) => (i + j) % 2 ? "" : `<rect x="${-22 + i * 11}" y="${-40 + j * 10.5 + Math.sin(i) * 3}" width="11" height="10.5" fill="#111"/>`).join("")).join("")}</g>${sparkle(52, 30, .8)}`,
    tools: `<g transform="rotate(-35)"><rect x="-6" y="-40" width="12" height="70" rx="5" fill="url(#${u}rim)" stroke="${R[3]}" stroke-width="1.5"/><path d="M-16 -48a16 16 0 1 0 32 0l-8 0v10h-16v-10z" fill="url(#${u}rim)" stroke="${R[3]}" stroke-width="1.5"/></g><g transform="rotate(35)"><rect x="-4" y="-44" width="8" height="46" rx="2" fill="#d3dbe0" stroke="#3a444a" stroke-width="1.5"/><rect x="-7" y="2" width="14" height="34" rx="5" fill="${m.car}" stroke="#000" stroke-opacity=".4" stroke-width="1.5"/></g><circle r="10" fill="${s2}" stroke="url(#${u}rim)" stroke-width="3"/>`,
    brain: `<g transform="translate(0 -6)"><circle r="40" fill="${s1}" opacity=".35"/><path d="M-8 -34C-26 -36 -38 -22 -34 -8C-44 0 -38 18 -24 20C-20 32 -6 34 0 26C6 34 20 32 24 20C38 18 44 0 34 -8C38 -22 26 -36 8 -34C4 -38 -4 -38 -8 -34Z" fill="#ffb6dc" stroke="#fff" stroke-width="2"/><path d="M0 -34V26M-20 -20C-12 -14 -18 -4 -10 2M20 -20C12 -14 18 -4 10 2M-28 4C-20 8 -18 16 -10 14M28 4C20 8 18 16 10 14" fill="none" stroke="#b5307a" stroke-width="2.2" stroke-linecap="round"/><circle cx="0" cy="-4" r="9" fill="none" stroke="#ff8a4c" stroke-width="3"/><circle cx="0" cy="-4" r="3" fill="#ff8a4c"/><path d="M0 -17v5M0 4v5M-13 -4h5M8 -4h5" stroke="#ff8a4c" stroke-width="3"/></g>`,
    cup: `<g transform="translate(0 -12)"><path d="M-30 -36H30L24 0A24 22 0 0 1 -24 0Z" fill="url(#${u}rim)" stroke="${R[3]}" stroke-width="2"/><path d="M-30 -30C-50 -30 -48 -4 -22 0M30 -30C50 -30 48 -4 22 0" fill="none" stroke="url(#${u}rim)" stroke-width="5"/><path d="M-5 20H5V34H-5Z" fill="url(#${u}rim)"/><path d="M-22 34H22L26 46H-26Z" fill="#191d21" stroke="url(#${u}rim)" stroke-width="2"/><text y="44" text-anchor="middle" font-family="Chakra Petch,sans-serif" font-weight="700" font-size="7" fill="#f2c94c">CHAMPION</text><path d="M-14 -28C-14 -12 -10 -4 -4 0" stroke="#fff" stroke-width="3" opacity=".5" fill="none" stroke-linecap="round"/><path d="M0 -26l4 8 9 1-7 6 2 9-8-5-8 5 2-9-7-6 9-1z" fill="#ff5a5a"/></g>${sparkle(-50, -50, .8, "#ffd27a")}${sparkle(52, -34, .6)}`,
  };

  // ---- gems around the frame ----
  const gemPts = { round: 12, crest: 10, shield: 9, diamond: 8, burst: 16, star: 5, octo: 8, gear: 12 }[m.shape] || 10;
  const gemR = { round: 90, crest: 88, shield: 82, diamond: 66, burst: 88, star: 66, octo: 88, gear: 88 }[m.shape] || 86;
  const gems = Array.from({ length: gemPts }, (_, i) => {
    let a = (-90 + i * 360 / gemPts) * Math.PI / 180;
    if (m.shape === "star") a = (-90 + i * 72) * Math.PI / 180;
    const rr = m.shape === "star" ? 80 : gemR;
    const x = (rr * Math.cos(a)).toFixed(1), y = (rr * Math.sin(a)).toFixed(1), c = m.gems[i % m.gems.length];
    if (+y > 34 && Math.abs(+x) < 80) return ""; // keep the name banner clear
    return `<g transform="translate(${x} ${y})"><circle r="5.2" fill="${R[3]}"/><circle r="4.2" fill="${c}"/><path d="M0 -4.2L3 -1H-3Z" fill="#fff" opacity=".7"/><circle cx="-1.3" cy="-1.4" r="1.2" fill="#fff"/></g>`;
  }).join("");

  // ---- wings / wreath behind the frame ----
  const feather = (side) => Array.from({ length: 9 }, (_, i) => {
    const ang = -78 + i * 13, len = 92 - i * 6, w = 9 - i * .3;
    return `<g transform="translate(${side * 52} 22) scale(${side} 1) rotate(${ang})"><path d="M0 0C${w} ${-len * .3} ${w * .9} ${-len * .75} 0 ${-len}C${-w * .9} ${-len * .75} ${-w} ${-len * .3} 0 0Z" transform="rotate(90)" fill="url(#${u}wing)" stroke="#b9a3c9" stroke-width=".8"/><path d="M0 0L${len - 6} 0" stroke="#cdb8dc" stroke-width=".8"/></g>`;
  }).reverse().join("");
  const wings = m.wings ? `<g>${feather(-1)}${feather(1)}</g>` : "";
  const wreath = m.wreath ? [-1, 1].map(sd => Array.from({ length: 9 }, (_, i) => {
    const a = (sd < 0 ? 100 + i * 18 : 80 - i * 18) * Math.PI / 180, r = 100;
    const x = (r * Math.cos(a)).toFixed(1), y = (r * Math.sin(a) * -1 * -1).toFixed(1);
    const yy = (r * Math.sin(a)).toFixed(1);
    return `<ellipse cx="${x}" cy="${yy}" rx="11" ry="4.6" transform="rotate(${(a * 180 / Math.PI + 90 + sd * 35).toFixed(0)} ${x} ${yy})" fill="url(#${u}rim)" stroke="${R[3]}" stroke-width=".8"/>`;
  }).join("")).join("") : "";

  // ---- banner with the medal name ----
  const nm = m.name.toUpperCase(), fs = nm.length > 14 ? 11 : nm.length > 11 ? 12.5 : 14;
  const banner = `<g transform="translate(0 ${m.shape === "diamond" ? 40 : 52})">
    <path d="M-86 -2L-70 -10V16L-86 22L-78 10Z" fill="${m.banner}" stroke="${R[2]}" stroke-width="1.5"/>
    <path d="M86 -2L70 -10V16L86 22L78 10Z" fill="${m.banner}" stroke="${R[2]}" stroke-width="1.5"/>
    <path d="M-70 -10L-62 -4V20L-70 16Z M70 -10L62 -4V20L70 16Z" fill="#000" opacity=".4"/>
    <path d="M-66 -14Q0 -24 66 -14V12Q0 2 -66 12Z" fill="${m.banner}" stroke="url(#${u}rim)" stroke-width="2.5"/>
    <text x="0" y="1" text-anchor="middle" dominant-baseline="middle" font-family="Chakra Petch,Arial Narrow,sans-serif" font-weight="700" font-size="${fs}" letter-spacing=".5" fill="#fff" stroke="#000" stroke-opacity=".35" stroke-width="2" paint-order="stroke">${nm}</text>
    <rect x="${-m.sub.length * 3.1 - 6}" y="17" width="${m.sub.length * 6.2 + 12}" height="10" rx="5" fill="#0d110f" opacity=".75"/>
    <text x="0" y="24.5" text-anchor="middle" font-family="Chakra Petch,Arial Narrow,sans-serif" font-weight="700" font-size="7.5" letter-spacing="1.5" fill="${R[0]}" stroke="#000" stroke-opacity=".5" stroke-width="1.5" paint-order="stroke">${m.sub}</text>
  </g>`;

  const filt = locked ? ` filter="url(#${u}gray)" opacity=".4"` : "";
  return `<svg width="${size}" height="${size * 1.5}" viewBox="0 0 200 300" role="img" aria-label="${m.name} medal${locked ? " (locked)" : ""}" xmlns="http://www.w3.org/2000/svg">
<defs>
  ${pat}
  <linearGradient id="${u}fold" x1="0" x2="1"><stop offset="0" stop-color="#000" stop-opacity=".45"/><stop offset=".2" stop-color="#000" stop-opacity="0"/><stop offset=".8" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".45"/></linearGradient>
  <linearGradient id="${u}rim" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${R[0]}"/><stop offset=".3" stop-color="${R[1]}"/><stop offset=".55" stop-color="${R[2]}"/><stop offset=".75" stop-color="${R[1]}"/><stop offset="1" stop-color="${R[3]}"/></linearGradient>
  <linearGradient id="${u}rim2" x1="1" y1="1" x2="0" y2="0"><stop offset="0" stop-color="${R[0]}"/><stop offset=".5" stop-color="${R[2]}"/><stop offset="1" stop-color="${R[3]}"/></linearGradient>
  <linearGradient id="${u}sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${s2}"/><stop offset=".55" stop-color="${s1}"/><stop offset="1" stop-color="${s0}"/></linearGradient>
  <linearGradient id="${u}wing" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset=".6" stop-color="#f1e4f5"/><stop offset="1" stop-color="#c9b2e0"/></linearGradient>
  <radialGradient id="${u}gloss" cx=".3" cy=".2" r=".9"><stop offset="0" stop-color="#fff" stop-opacity=".38"/><stop offset=".35" stop-color="#fff" stop-opacity=".05"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
  <clipPath id="${u}clip"><path d="${shape}" transform="scale(.84)"/></clipPath>
  <filter id="${u}sh" x="-30%" y="-30%" width="160%" height="160%"><feDropShadow dx="0" dy="5" stdDeviation="5" flood-color="#000" flood-opacity=".55"/></filter>
  <filter id="${u}gray"><feColorMatrix type="saturate" values="0"/></filter>
</defs>
<g${filt}>
  ${lanyard}
  <g transform="translate(${C} ${Y})" filter="url(#${u}sh)">
    ${wings}${wreath}
    <path d="${shape}" transform="scale(1.04)" fill="${R[3]}"/>
    <path d="${shape}" fill="url(#${u}rim)"/>
    <path d="${shape}" transform="scale(.9)" fill="url(#${u}rim2)"/>
    <g clip-path="url(#${u}clip)">
      <rect x="-110" y="-110" width="220" height="220" fill="url(#${u}sky)"/>
      ${scenes[m.scene] || ""}
      ${heroes[m.hero] || ""}
      <rect x="-110" y="-110" width="220" height="220" fill="url(#${u}gloss)"/>
    </g>
    <path d="${shape}" transform="scale(.84)" fill="none" stroke="${R[0]}" stroke-width="1.5" opacity=".8"/>
    ${gems}
    ${banner}
  </g>
</g>
${locked ? `<g transform="translate(100 196)"><circle r="20" fill="#0d110f" stroke="#8e9a93" stroke-width="2"/><rect x="-9" y="-3" width="18" height="14" rx="3" fill="#8e9a93"/><path d="M-5.5 -3v-5a5.5 5.5 0 0 1 11 0v5" fill="none" stroke="#8e9a93" stroke-width="3"/></g>` : ""}
</svg>`;
}
