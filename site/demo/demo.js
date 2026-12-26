"use strict";
/* whipgg.com/demo: the real Whip screen (app.js) fed with made-up data. Nothing here talks to Riot, a PC or our server.
   Loaded before app.js; it answers every /api/ call itself. */
(() => {
  // the page is sandboxed (no access to the site's cookies or storage), so app.js gets a throw-away localStorage
  const mem = {};
  Object.defineProperty(window, "localStorage", { configurable: true, value: {
    getItem: k => (k in mem ? mem[k] : null), setItem: (k, v) => { mem[k] = String(v); }, removeItem: k => { delete mem[k]; } } });

  const realFetch = window.fetch.bind(window);
  const V = "https://valorant-api.com/v1/";
  const list = u => realFetch(V + u).then(r => r.json()).then(j => j.data || []).catch(() => []);
  const DAY = 86400000, now = Date.now();
  let stage = "val-lobby";

  // ---- game data looked up by English name, so no ids are written down here
  const G = { agent: {}, map: {}, skin: {}, cards: [], owned: [] };
  const ready = Promise.all([list("agents?isPlayableCharacter=true"), list("maps"), list("weapons"), list("playercards"),
    list("sprays"), list("flex"), list("bundles"), list("seasons")]).then(([agents, maps, weapons, cards, sprays, flex, bundles, seasons]) => {
    for (const a of agents) G.agent[a.displayName] = a.uuid;
    for (const m of maps) G.map[m.displayName] = m.mapUrl;
    for (const w of weapons) for (const s of w.skins) G.skin[s.displayName] = { weapon: w.uuid, id: s.uuid, level: s.levels[0]?.uuid, chroma: s.chromas[0]?.uuid, tier: s.contentTierUuid };
    G.weapons = weapons;
    G.cards = cards.filter(c => c.largeArt).slice(20, 45).map(c => c.uuid);
    G.sprays = sprays.slice(0, 24).map(s => s.uuid);
    G.flex = flex.slice(0, 8).map(s => s.uuid);
    G.bundle = (bundles.find(b => /Prime/i.test(b.displayName)) || bundles[0] || {}).uuid;
    G.act = [...seasons].reverse().find(s => /ACT/i.test(s.displayName))?.uuid;
    buildLoadout();
  });
  const ag = n => G.agent[n] || "";
  const mp = n => G.map[n] || "/Game/Maps/Ascent/Ascent";
  const skin = n => G.skin[n] || {};

  // ---- VALORANT players
  //        name            agent      tier rr peak lvl games wins  hs  kd    skin                   extra
  const RAW = [
    ["Whip체험#KR1", "Jett", 21, 62, 24, 187, 74, 43, 31, 1.34, "Prime Vandal", {}],
    ["하늘고래#0412", "Sova", 22, 41, 23, 142, 58, 32, 24, 1.12, "Reaver Vandal", { party: 2 }],
    ["민트초코#KR2", "Killjoy", 23, 5, 24, 210, 91, 55, 27, 1.28, "Champions 2023 Vandal", { party: 2 }],
    ["새벽감성#7777", "Sage", 21, 18, 23, 98, 40, 20, 19, 0.95, "Glitchpop Vandal", {}],
    ["구름빵#1004", "Omen", 20, 77, 22, 76, 33, 16, 22, 1.02, "Ion Vandal", {}],
    ["Reyz#0001", "Reyna", 26, 33, 27, 305, 112, 69, 29, 1.51, "Elderflame Vandal", { met: { with: 1, against: 2 } }],
    ["Blaze#EUW", "Raze", 23, 60, 24, 133, 66, 35, 25, 1.08, "RGX 11z Pro Vandal", {}],
    ["Ghost#666", "Cypher", 21, 12, 22, 89, 30, 14, 18, 0.88, "Araxys Vandal", {}],
    ["Ari#KR7", "Phoenix", 24, 90, 25, 167, 80, 45, 26, 1.19, "Neo Frontier Vandal", {}],
    ["Storm#9999", "Breach", 19, 44, 20, 31, 16, 13, 33, 1.74, "Standard Vandal", {}],
  ];
  const TAGS = [
    ["엔트리", "good", "라운드 첫 교전에 자주 나서요"], ["A 앵커", "pos", "A 사이트를 지키는 편이에요"], ["클러치", "good", "마지막까지 남아 이긴 라운드가 많아요"],
    ["B 앵커", "pos", "B 사이트를 지키는 편이에요"], ["미드 담당", "pos", "중앙 지역에서 자주 교전해요"], ["트레이더", "good", "팀원이 죽으면 바로 갚아줘요"],
    ["러커", "neutral", "팀과 떨어져 움직이는 편이에요"], ["밴달 선호", "weapon", "킬의 대부분을 밴달로 해요"], ["먼저 죽음", "bad", "라운드에서 먼저 쓰러지는 일이 많아요"], ["B 공격", "pos", "공격 때 B로 자주 가요"],
  ];
  const SCORES = [["S", 781, 80, 78, 265, 31], ["A", 642, 60, 74, 231, 14], ["A", 688, 60, 76, 244, 19], ["B", 512, 50, 71, 212, 2], ["B", 476, 40, 72, 204, -6]];
  const score = i => { const [grade, value, win, kast, acs, dd] = SCORES[i % SCORES.length]; return { grade, value, win, kast, acs, dd }; };
  const style = i => ({ head: "최근 경기로 본 플레이 스타일", matches: 9, score: score(i), tags: [TAGS[i % TAGS.length], TAGS[(i + 3) % TAGS.length]].map(([label, tone, tip]) => ({ label, tone, tip, map: "" })) });
  const AGENTS_PLAYED = ["Jett", "Sova", "Killjoy", "Sage", "Omen", "Reyna", "Raze", "Cypher", "Phoenix", "Breach"];
  const recent = i => {
    const games = [0, 1, 2, 3, 4].map(k => (i * 7 + k * 3) % 5 !== 0);
    const agents = games.map((_, k) => ag(AGENTS_PLAYED[(i + (k % 2)) % 10]));
    const wins = games.filter(Boolean).length;
    return { agents, games, wins, losses: 5 - wins, hs: RAW[i][8], kd: RAW[i][9], acs: Math.round(RAW[i][9] * 190) };
  };
  const player = (i, extra = {}) => {
    const [name, agent, tier, rr, peak, level, games, wins, , , vandal, more] = RAW[i];
    return { puuid: "demo-" + i, team: i < 5 ? "ally" : "enemy", name, agent: ag(agent), tier, rr, peak, peakAct: G.act, level, games, wins,
      locked: "locked", vandal: skin(vandal).chroma, card: G.cards[i], ...more, ...extra };
  };

  // ---- agent select
  let picked = "", lockedMe = false, dodgeArmed = false, selectAt = now;
  const pregame = () => ({
    state: "PREGAME", me: "demo-0", matchId: "demo-match", map: mp("Ascent"), queue: "competitive", side: "Red",
    phaseLeft: 75 - ((Date.now() - selectAt) / 1000) % 75, dodgeArmed,
    players: [0, 1, 2, 3, 4].map(i => player(i,
      i === 0 ? { agent: picked, locked: lockedMe ? "locked" : picked ? "selected" : "" }
        : i === 3 ? { locked: "selected" } : i === 4 ? { agent: "", locked: "" } : {}))
      .concat([5, 6, 7, 8, 9].map(i => player(i, i === 8 ? { locked: "selected" } : i === 9 ? { agent: "", locked: "" } : {}))),
  });
  const ingame = () => ({
    state: "INGAME", me: "demo-0", matchId: "demo-match", map: mp("Ascent"), queue: "competitive",
    players: RAW.map((_, i) => player(i, { recent: recent(i), style: style(i) })),
  });

  // ---- lobby
  let queueId = "competitive", searching = false, partyReady = true, partyOpen = false;
  const members = () => [0, 1, 2].map(i => ({ ...player(i), owner: i === 0 }));
  const party = () => ({ members: members(), queue: queueId, queues: ["competitive", "unrated", "swiftplay", "spikerush", "deathmatch"],
    state: searching ? "MATCHMAKING" : "DEFAULT", owner: true, ready: partyReady, open: partyOpen });

  // ---- history and match analysis
  const MATCHES = [["Ascent", "Jett", true, 13, 8, 24, 14, 5, 281, 22], ["Bind", "Reyna", true, 13, 11, 21, 17, 3, 246, 18], ["Haven", "Jett", false, 9, 13, 15, 18, 4, 198, -16],
    ["Lotus", "Raze", true, 13, 6, 19, 11, 7, 262, 21], ["Split", "Jett", false, 11, 13, 22, 19, 2, 239, -14], ["Sunset", "Phoenix", true, 14, 12, 18, 16, 8, 214, 19]];
  const history = () => MATCHES.map(([map, a, won, s0, s1, k, d, as, acs, rr], i) => ({ id: "m" + i, map: mp(map), agent: ag(a), won, score: [s0, s1], queue: "competitive",
    kills: k, deaths: d, assists: as, acs, start: now - (i + 1) * 3600000 * 3, length: (s0 + s1) * 100000, comp: { rr } }));
  function analysis(id) {
    const n = Math.max(0, +String(id || "").replace(/\D/g, "") || 0) % MATCHES.length;
    const [map, , won, s0, s1, k, d, as, acs, ] = MATCHES[n];
    const players = RAW.map(([name, agent, tier], i) => {
      const me = i === 0;
      const kills = me ? k : 8 + ((i * 7 + n) % 15), deaths = me ? d : 10 + ((i * 5 + n) % 10), assists = me ? as : 2 + ((i * 3) % 8);
      const score = me ? acs : 120 + ((i * 47 + n * 13) % 170);
      return { puuid: "demo-" + i, team: i < 5 ? "Red" : "Blue", agent: ag(agent), name, tier, kills, deaths, assists, acs: score, kd: kills / deaths,
        adr: Math.round(score * 0.66), hs: RAW[i][8] + 0.0, kast: 62 + (i * 5) % 23, fk: (i * 2 + n) % 5, fd: (i * 3 + n) % 4, multi: { 3: me ? 2 : i % 2, 4: me ? 1 : 0, 5: 0 }, econ: 48 + (i * 9) % 40 };
    });
    const avg = key => players.reduce((s, p) => s + p[key], 0) / players.length;
    const order = [...players].sort((a, b) => b.acs - a.acs);
    for (const p of players) { p.vsLobby = Math.round(100 * (p.acs / avg("acs") - 1)); p.place = order.indexOf(p) + 1; p.matchMvp = order[0] === p; p.teamMvp = order.find(x => x.team === p.team) === p; }
    const total = s0 + s1, rounds = [];
    let a = 0, b = 0;
    for (let i = 0; i < total; i++) {
      const win = a < s0 && (b >= s1 || (i * 5 + n) % 7 > 2) && !(!won && i === total - 1) || b >= s1;
      win ? a++ : b++;
      rounds.push({ n: i, half: i < 12 ? 0 : i < 24 ? 1 : 2, winner: win ? "Red" : "Blue", side: i < 12 ? "attack" : "defense", score: [a, b],
        result: ["Eliminated", "Bomb detonated", "Bomb defused", "Eliminated"][(i + n) % 4], myKills: (i * 3 + n) % 4, died: (i + n) % 3 === 0,
        buy: [i % 12 === 0 ? "Pistol" : i % 5 === 1 ? "Eco" : "Full Buy", i % 12 === 0 ? "Pistol" : "Full Buy"], planter: i % 6 === 2, defuser: false,
        ceremony: i === 7 ? "CeremonyClutch" : "CeremonyDefault" });
    }
    return { id, me: "demo-0", map: mp(map), queue: "competitive", start: now - (n + 1) * 3600000 * 3, length: total * 100000, players,
      teams: [{ teamId: "Red", won, roundsWon: s0 }, { teamId: "Blue", won: !won, roundsWon: s1 }],
      lobby: { kd: avg("kd"), acs: Math.round(avg("acs")), adr: Math.round(avg("adr")), hs: avg("hs"), kast: Math.round(avg("kast")) },
      highlights: [{ kind: "clutch", text: "8라운드 1대2 클러치" }, { kind: "4k", text: "4킬 라운드 1번" }, { kind: "fk", text: "첫 킬로 연 라운드 4번" }],
      sides: { attack: [7, 12], defense: [s0 - 7, total - 12] }, buys: { "Pistol": [1, 2], "Eco": [1, 3], "Full Buy": [s0 - 2, total - 5] }, rounds };
  }

  // ---- shop, loadout, presets
  const SHOP = ["Prime Vandal", "Reaver Operator", "Ion Sheriff", "Oni Phantom"];
  const store = () => ({ wallet: { vp: 3250, kc: 4800, rad: 90 }, dailyLeft: 51240, night: [], nightLeft: 0,
    daily: SHOP.map((n, i) => ({ id: skin(n).level, cost: [1775, 1775, 1775, 1775][i] })),
    bundles: [{ id: G.bundle, left: 540000, base: 8700, total: 7100, items: ["Prime Vandal", "Prime Guardian", "Prime Spectre", "Prime Classic"].map((n, i) => ({ id: skin(n).level, cost: [1775, 1775, 1775, 1775][i], amount: 1 })) }] });
  let loadout = null;
  const WORN = ["Prime Vandal", "Oni Phantom", "Reaver Operator", "Ion Sheriff", "Prime Spectre", "Reaver Knife"];
  function buildLoadout() {
    const worn = {};
    for (const n of WORN) if (skin(n).id) worn[skin(n).weapon] = skin(n);
    const guns = (G.weapons || []).map(w => {
      const s = worn[w.uuid], def = w.skins.find(x => x.uuid === w.defaultSkinUuid) || w.skins[0];
      return { ID: w.uuid, SkinID: s ? s.id : def.uuid, ChromaID: s ? s.chroma : def.chromas[0]?.uuid };
    });
    G.owned = [...WORN, "Glitchpop Vandal", "Elderflame Vandal", "Ion Vandal", "Champions 2023 Vandal", "Prime Guardian", "Prime Classic", "Reaver Vandal", "Ion Phantom"].map(skin).filter(s => s.id);
    loadout = { Guns: guns, Identity: { PlayerCardID: G.cards[0], AccountLevel: 187 },
      ActiveExpressions: G.sprays.slice(0, 4).map(id => ({ TypeID: "d5f120f8-ff8c-4aac-92ea-f2b5acbe9475", AssetID: id })) };
  }
  let presets = ["경쟁전", "기분 전환"];
  function equip(b) {
    if (b.gun) Object.assign(loadout.Guns.find(g => g.ID === b.gun) || {}, { SkinID: b.skin, ChromaID: b.chroma });
    if (b.card) loadout.Identity.PlayerCardID = b.card;
    if (b.slot !== undefined) loadout.ActiveExpressions[b.slot] = { TypeID: b.kind === "flex" ? "03a572de-4234-31ed-d344-ababa488f981" : "d5f120f8-ff8c-4aac-92ea-f2b5acbe9475", AssetID: b.asset };
    return JSON.parse(JSON.stringify(loadout));
  }

  const session = () => {
    const games = history().slice(0, 4).map(m => ({ id: m.id, result: m.won ? "W" : "L", agent: m.agent, map: m.map, queue: m.queue, score: m.score, k: m.kills, d: m.deaths, a: m.assists, rr: m.comp.rr }));
    return { games, wins: 3, losses: 1, rr: 45, hasRR: true, streak: { kind: "W", n: 2 }, since: now - 4 * 3600000 };
  };
  function tracker(n) {
    const p = profile("demo-0", n), me = RAW[0];
    const matches = p.matches.map((m, i) => ({ ...m, kast: 64 + (i * 7) % 20, dd: [31, 12, -18, 24, 6, -9][i % 6], fk: i % 4, place: 1 + (i * 3) % 9,
      multi: { 3: i % 3 ? 0 : 1, 4: i === 1 ? 1 : 0, 5: 0 }, clutches: i % 4 === 0 ? [2] : [], grade: score(i) }));
    return { ...p, totals: { ...p.totals, wins: matches.filter(m => m.won).length, losses: matches.filter(m => !m.won).length }, matches, total: matches.length, count: matches.length, counted: matches.length, n, level: me[5], card: G.cards[0], name: me[0],
      rank: { tier: me[2], rr: me[3], peak: me[4], peakAct: G.act, games: me[6], wins: me[7], leaderboard: 0 },
      arms: [[skin(me[10]).weapon, 61], [(G.weapons || [])[1]?.uuid, 24]].filter(x => x[0]),
      detail: { kast: 74.2, dd: 14, flawless: 9, aces: 1, head: 182, body: 371, legs: 34 }, grade: score(1) };
  }
  function profile(puuid, n) {
    const i = +String(puuid).replace(/\D/g, "") || 0, me = RAW[i] || RAW[0];
    const maps = ["Ascent", "Bind", "Haven"].map(mp), pts = [];
    maps.forEach((m, j) => { for (let k = 0; k < 24; k++) pts.push({ map: m, kind: ["first", "death", "kill", "kill"][k % 4], side: k % 2 ? "attack" : "defense",
      x: ((k * 977 + j * 311) % 9000) - 2000, y: ((k * 613 + j * 877) % 9000) - 6000 }); });
    return { puuid, n, count: n, counted: n, econRounds: 210,
      totals: { k: 182, d: 141, a: 47, wins: 6, losses: 4, rounds: 228, fk: 34, multi: 17, plants: 12, defuses: 5 },
      flow: { hs: me[8], kd: me[9], kda: +(me[9] + 0.35).toFixed(2), adr: 154, acs: 238 },
      style: { firstDuel: 24, firstDuelWin: 57, firstDeath: 14, tradedDeath: 31, tradeKill: 19, clutchWins: 4, clutchTries: 13, killsPerRound: 0.8 },
      pistol: { rounds: 20, weaponCount: 13, shield: 45, weapon: null }, points: pts,
      plants: maps.flatMap(m => [{ map: m, site: "A" }, { map: m, site: "A" }, { map: m, site: "B" }]),
      rr: [18, -16, 21, 19, -14, 22, 17, -18, 20].reduce((acc, e) => [...acc, { tier: me[2], rr: Math.max(2, Math.min(98, (acc.at(-1)?.rr ?? 20) + e)), earned: e, map: maps[acc.length % 3] }], []),
      weapons: [{ name: "밴달", kill: 58, buy: 52, buyRounds: 109 }, { name: "팬텀", kill: 17, buy: 19, buyRounds: 40 }, { name: "오퍼레이터", kill: 9, buy: 7, buyRounds: 15 }],
      matches: history().map(m => ({ id: m.id, map: m.map, start: m.start, won: m.won, score: m.score, queue: m.queue, k: m.kills, d: m.deaths, a: m.assists,
        adr: Math.round(m.acs * 0.65), hs: me[8], acs: m.acs, rounds: m.score[0] + m.score[1], tier: me[2], agent: m.agent, rr: m.comp.rr })) };
  }

  // ---- League
  const rank = (tier, div, lp) => ({ RANKED_SOLO_5x5: { tier, div, lp, wins: 74, losses: 61 }, RANKED_FLEX_SR: { tier: "PLATINUM", div: "II", lp: 31, wins: 20, losses: 17 } });
  //        champ id, alias, korean, pos, name, k d a cs
  const LOL = [
    [86, "Garen", "가렌", "TOP", "탑신병자#KR1", 4, 2, 3, 142], [64, "LeeSin", "리 신", "JUNGLE", "Whip체험#KR1", 6, 3, 9, 118],
    [103, "Ahri", "아리", "MIDDLE", "구미호#0103", 5, 1, 6, 167], [222, "Jinx", "징크스", "BOTTOM", "로켓발사#222", 8, 3, 4, 183], [412, "Thresh", "쓰레쉬", "UTILITY", "사슬장인#412", 1, 4, 14, 24],
    [122, "Darius", "다리우스", "TOP", "도끼왕#9", 3, 4, 2, 136], [254, "Vi", "바이", "JUNGLE", "주먹#254", 2, 5, 7, 104],
    [238, "Zed", "제드", "MIDDLE", "그림자#238", 6, 5, 2, 151], [51, "Caitlyn", "케이틀린", "BOTTOM", "헤드샷#51", 4, 5, 3, 176], [111, "Nautilus", "노틸러스", "UTILITY", "닻#111", 1, 5, 8, 31],
  ];
  const lolRanks = [["PLATINUM", "I", 62], ["EMERALD", "IV", 18], ["EMERALD", "III", 44], ["PLATINUM", "II", 75], ["EMERALD", "IV", 3]];
  let lolQueue = 420, lanes = ["JUNGLE", "MIDDLE"], lolSearching = false;
  const QUEUES_LOL = [{ id: 420, name: "솔로 랭크", positions: true }, { id: 440, name: "자유 랭크", positions: true }, { id: 400, name: "일반", positions: true }, { id: 450, name: "칼바람 나락", positions: false }];
  function lolView() {
    const base = { gameId: 0, champSelect: null, game: null, lobby: null, search: null };
    if (stage === "lol-lobby") return { ...base, phase: lolSearching ? "Matchmaking" : "Lobby", search: lolSearching ? { time: 12, estimate: 45 } : null,
      lobby: { queue: lolQueue, positions: lolQueue !== 450, mine: lanes, max: 5, members: [
        { name: "Whip체험#KR1", champ: 64, me: true, leader: true, pos: lanes, rank: rank(...lolRanks[1]) },
        { name: "로켓발사#222", champ: 222, pos: ["BOTTOM", "UTILITY"], rank: rank(...lolRanks[3]) },
        { name: "사슬장인#412", champ: 412, pos: ["UTILITY", "FILL"], rank: rank(...lolRanks[0]) }] } };
    if (stage === "lol-select") return { ...base, phase: "ChampSelect", champSelect: {
      me: { champ: 64, pos: "jungle", locked: true }, current: null, othersTurn: true, timer: { phase: "BAN_PICK", left: 30 - ((Date.now() - selectAt) / 1000) % 30 },
      team: LOL.slice(0, 5).map(([champ, , , pos, name], i) => ({ name, champ: i === 4 ? 0 : champ, locked: i !== 3, pos: pos.toLowerCase(), me: i === 1, rank: rank(...lolRanks[i]) })),
      enemies: [122, 254, 238, 0, 0].map((champ, i) => ({ champ, pos: ["top", "jungle", "middle", "", ""][i] })), myBans: [157, 99, 89, 266, 81], theirBans: [145, 141, 360, 517, 875], opponentGuess: 254 } };
    if (stage === "lol-end") return { ...base, phase: "EndOfGame" };
    return { ...base, phase: "InProgress", gameId: 1, game: { mode: "소환사의 협곡", time: 845, active: "Whip체험#KR1",
      players: LOL.map(([, alias, champ, pos, name, k, d, a, cs], i) => ({ team: i < 5 ? "ORDER" : "CHAOS", alias, champ, name, pos, level: 9 + (i % 4), k, d, a, cs })),
      ranks: LOL.map(([champId], i) => ({ champId, rank: rank(...lolRanks[(i + 2) % 5]), met: i === 7 ? { with: 0, against: 2 } : null })) } };
  }
  function lolBuild(b) {
    const name = id => (LOL.find(x => x[0] === id) || [])[2] || "전체";
    const v = (win, play, core) => ({ win, play, rune: { primary: 8000, secondary: 8300, primaryIds: [8010, 9111, 9104, 8014], secondaryIds: [8347, 8304], shards: [5005, 5008, 5001] },
      spells: [4, 11], spellNames: ["점멸", "강타"], mastery: ["Q", "W", "E"], skills: ["Q", "W", "E"], start: [1102, 2003], boots: [3047], core, situational: [3053, 3026, 3814, 3156] });
    return { me: name(b.champ), opponent: b.opponent ? name(b.opponent) : "전체", vs: b.opponent ? { win: 51.8, play: 4213 } : null,
      popular: v(50.4, 38210, [6692, 3071, 6333]), best: v(53.1, 6120, [6692, 6610, 3071]), tip: "",
      extra: { tier: 2, win: 50.4, pick: 12.3, ban: 9.8, kda: 2.9, play: 98213, skillOrder: "QWEQQRQEQERWEWW".split(""), skillWin: 52.6, skillPlay: 21044,
        core: { ids: [6692, 3071, 6333], win: 55.2, pick: 14.6, play: 3120 }, item4: [{ ids: [3053], win: 57.1, pick: 24, play: 1210 }, { ids: [3026], win: 54.3, pick: 19, play: 980 }],
        item5: [{ ids: [3026], win: 56.8, pick: 22, play: 511 }], item6: [{ ids: [3156], win: 52.0, pick: 17, play: 120 }],
        strong: [{ champ: 238, name: "제드", win: 54.2, play: 3120 }, { champ: 254, name: "바이", win: 52.9, play: 2880 }], weak: [{ champ: 111, name: "노틸러스", win: 46.1, play: 640 }, { champ: 122, name: "다리우스", win: 47.0, play: 910 }] } };
  }
  const lolGames = () => [64, 64, 254, 64, 103, 64].map((champ, i) => ({ id: i + 1, champ, win: i !== 2 && i !== 4, queue: 420, time: now - (i + 1) * DAY / 4,
    k: 7 - (i % 3), d: 3 + (i % 4), a: 9 + i, cs: 160 + i * 7, gold: 12400 + i * 310, vision: 24 + i, length: 1680 + i * 90 }));
  function lolMatch() {
    const players = LOL.map(([champ, , , pos, name, k, d, a, cs], i) => ({ pid: i + 1, team: i < 5 ? 100 : 200, champ, pos: pos.toLowerCase(), name, k: k * 2 - (i % 3), d: d + 1, a, cs: cs + 40,
      level: 14 + (i % 4), gold: 9000 + k * 700 + cs * 8, dmg: 9000 + ((i * 3719) % 19000), dmgShare: 14 + (i * 3) % 17, taken: 14000 + (i * 977) % 12000, vision: 14 + (i * 5) % 40,
      kp: 40 + (i * 7) % 35, multi: i === 1 ? 3 : 1, items: [6692, 3071, 3047, 3053, 1055, 0, 3364], vsLobby: [4, 22, 15, 27, -6, -9, -18, 3, -5, -24][i] }));
    const order = [...players].sort((a, b) => b.vsLobby - a.vsLobby);
    for (const p of players) { p.place = order.indexOf(p) + 1; p.matchMvp = order[0] === p; p.teamMvp = order.find(x => x.team === p.team) === p; p.kda = ((p.k + p.a) / Math.max(1, p.d)).toFixed(2); }
    const minutes = Array.from({ length: 29 }, (_, m) => ({ m, diff: Math.round(Math.sin(m / 5) * 900 + m * 170), gold: 500 + m * 410, cs: m * 6, level: Math.min(18, 1 + Math.floor(m / 1.8)),
      kda: [Math.floor(m / 4), Math.floor(m / 9), Math.floor(m / 3)], events: m === 9 ? ["kill", "our_dragon"] : m === 17 ? ["death"] : m === 23 ? ["kill", "our_baron_nashor"] : [] }));
    return { me: 2, myTeam: 100, won: true, start: now - DAY / 4, duration: 1740, map: "소환사의 협곡", queue: "솔로 랭크", score: [31, 22], riotGrade: "S-", players, minutes,
      perMin: { dmg: 612, gold: 438, cs: 6.4 }, highlights: [{ kind: "mvp", text: "팀에서 가장 높은 점수" }, { kind: "ace", text: "23분 에이스" }],
      objectives: { ours: { tower: 9, dragon: 3, baron: 1, herald: 1, grubs: 4, inhib: 2 }, theirs: { tower: 3, dragon: 1, baron: 0, herald: 0, grubs: 2, inhib: 0 } } };
  }

  // ---- settings (kept in memory only)
  const cfg = {
    instalock: { enabled: false, agents: [], favorites: [], delay: 11, lock: true, random: false, acknowledged: false },
    lol: { autoAccept: true, autoBan: true, autoPick: true, autoBuild: false, delay: 0,
      roles: { top: { pick: [86], ban: [122] }, jungle: { pick: [64, 254], ban: [238] }, middle: { pick: [103], ban: [238] }, bottom: { pick: [222], ban: [51] }, utility: { pick: [412], ban: [111] }, default: { pick: [], ban: [] } } },
    ui: { sound: false }, overlay: { enabled: true, pregame: true, table: true, postmatch: true, key: "TAB", side: "right", scale: 1, callouts: {} },
    translator: { enabled: false, target: "ko", overlay: true, dm: false }, phone: { enabled: false }, chatfx: { enabled: false, speed: "normal" },
  };
  function merge(to, from) {
    for (const [k, v] of Object.entries(from || {}))
      if (v && typeof v === "object" && !Array.isArray(v) && to[k] && typeof to[k] === "object") merge(to[k], v); else to[k] = v;
  }
  const copy = x => JSON.parse(JSON.stringify(x));
  class Refuse extends Error {}
  const refuse = () => { throw new Refuse("체험판에서는 쓸 수 없어요. 설치하면 내 PC에서 동작해요"); };

  function answer(path, q, body) {
    const league = stage.startsWith("lol-");
    if (path === "/api/status") return { riot: true, valorant: league ? "CLOSED" : "MENUS", league: league ? "Lobby" : null, puuid: "demo-0", version: "체험판" };
    if (path === "/api/config") { if (body) merge(cfg, body); return copy(cfg); }
    if (path === "/api/val/live") return stage === "val-select" ? pregame() : stage === "val-game" ? ingame() : { state: "MENUS", me: "demo-0" };
    if (path === "/api/val/party") return party();
    if (path === "/api/val/queue") {
      if (body.action === "join") searching = true; else if (body.action === "leave") searching = false;
      else if (body.action === "set") queueId = body.queue; else if (body.action === "ready") partyReady = body.value; else if (body.action === "access") partyOpen = body.value;
      return {};
    }
    if (path === "/api/val/select") { picked = body.agent; lockedMe = !!body.lock; return {}; }
    if (path === "/api/val/dodge/arm") { dodgeArmed = !!body.on; return {}; }
    if (path === "/api/val/dodge") { setTimeout(() => go("val-lobby"), 300); return {}; }
    if (path === "/api/val/agents") return { owned: Object.values(G.agent) };
    if (path.startsWith("/api/val/recent/")) {
      const r = recent(+path.replace(/\D/g, "") || 0);
      return { ...r, winRate: r.wins * 20, games: r.games.map((won, k) => ({ won, agent: r.agents[k] })) };
    }
    if (path.startsWith("/api/val/style/")) return style(+path.replace(/\D/g, "") || 0);
    if (path === "/api/val/history") return history();
    if (path === "/api/val/last") return { id: "m0" };
    if (path.startsWith("/api/val/match/")) return analysis(path.split("/").pop());
    if (path.startsWith("/api/val/profile/")) return profile(path.split("/").pop(), +q.get("n") || 10);
    if (path === "/api/val/lookup") { const id = (q.get("id") || "").trim(); return { puuid: "demo-0", name: id }; }
    if (path.startsWith("/api/val/tracker/")) return tracker(+q.get("n") || 10);
    if (path === "/api/val/session") return session();
    if (path === "/api/val/store") return store();
    if (path === "/api/val/loadout") return copy(loadout);
    if (path === "/api/val/equip") return equip(body);
    if (path === "/api/val/presets") {
      if (body?.action === "save" && !presets.includes(body.name)) presets.push(body.name);
      if (body?.action === "delete") presets = presets.filter(x => x !== body.name);
      return [...presets];
    }
    if (path === "/api/val/collection") return { name: "", levels: G.owned.map(s => s.level), chromas: G.owned.map(s => s.chroma), cards: G.cards.slice(0, 12), sprays: G.sprays, flex: G.flex };
    if (path === "/api/lol/view") return lolView();
    if (path === "/api/lol/queues") return QUEUES_LOL;
    if (path === "/api/lol/queue") { lolQueue = body.queueId; return {}; }
    if (path === "/api/lol/lobby") { lolSearching = body.action === "search"; return {}; }
    if (path === "/api/lol/positions") { lanes = [body.first, body.second]; return {}; }
    if (path === "/api/lol/lanes") return {};
    if (path === "/api/lol/build") return lolBuild(body);
    if (path === "/api/lol/build/apply") return { applied: ["룬", "아이템", "주문"] };
    if (path === "/api/lol/last") return { gameId: 1 };
    if (path.startsWith("/api/lol/match/")) return lolMatch();
    if (path === "/api/lol/profile") return { name: "Whip체험", tag: "KR1", level: 214, icon: 29, rank: rank(...lolRanks[1]), games: lolGames() };
    if (path === "/api/events") return [];
    if (path === "/api/overlay/status") return { running: true, admin: false };
    if (path === "/api/val/window") return { found: true, mode: 1 };
    if (path === "/api/val/minimap") return {};
    if (path === "/api/phone") return { enabled: false, devices: [], url: "http://내PC:7374" };
    if (path === "/api/relay") return {};
    if (path === "/api/info") return { version: "체험판", elevated: false, task: false, dataDir: "설치하면 내 PC에 저장돼요", port: 7373, phonePort: 7374 };
    if (path === "/api/update") return { enabled: false };
    if (path === "/api/chat/translations") return { items: [] };
    return refuse();
  }

  window.fetch = async (input, opt) => {
    const u = typeof input === "string" ? input : input.url;
    if (!u.startsWith("/api/")) return realFetch(input, opt);
    await ready;
    const [path, query] = u.split("?");
    const reply = (status, data) => new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json" } });
    try { return reply(200, answer(path, new URLSearchParams(query), opt?.body ? JSON.parse(opt.body) : undefined)); }
    catch (e) { if (!(e instanceof Refuse)) console.error(path, e); return reply(400, { error: e.message }); }
  };

  // ---- the stage menu on the left
  const STAGES = [["VALORANT", [["val-lobby", "로비"], ["val-select", "픽창"], ["val-game", "인게임"], ["val-end", "게임 오버"]]],
    ["LEAGUE OF LEGENDS", [["lol-lobby", "로비"], ["lol-select", "픽창"], ["lol-game", "인게임"], ["lol-end", "게임 오버"]]]];
  function go(id) {
    stage = id; selectAt = Date.now(); picked = ""; lockedMe = false; dodgeArmed = false; searching = false; lolSearching = false;
    document.querySelectorAll("#demo-nav button").forEach(b => b.classList.toggle("on", b.dataset.s === id));
    document.querySelector("#modal").classList.add("hidden");
    closePicker();
    const league = id.startsWith("lol-");
    status = answer("/api/status");
    liveSig = ""; lolSig = ""; lastIngameId = null; lolLastGame = null;
    postMatch = id === "val-end" ? { id: "m0", data: null } : null;
    lolPost = id === "lol-end" ? { id: 1, data: null } : null;
    syncMode();
    setMode(league ? "lol" : "val", true);
    document.querySelector(`#tabs button[data-tab="${league ? "lol" : "live"}"]`).click();
    window.scrollTo(0, 0);
  }
  addEventListener("DOMContentLoaded", () => {
    const nav = document.createElement("nav");
    nav.id = "demo-nav";
    nav.innerHTML = `<div class="dn-title"><i></i>Whip 체험</div><div class="dn-note">모두 가짜 데이터예요. 단계를 눌러 보세요.</div>`
      + STAGES.map(([game, items]) => `<div class="dn-game">${game}</div>${items.map(([id, t], i) => `<button data-s="${id}"><b>${i + 1}</b>${t}</button>`).join("")}`).join("")
      + `<a href="Whip-Setup.exe" target="_blank" rel="noopener">설치하기</a><a class="back" href="/" target="_top">← 홈으로</a>`;
    nav.addEventListener("click", e => { const b = e.target.closest("button"); if (b) { e.stopPropagation(); ready.then(() => go(b.dataset.s)); } });
    document.body.prepend(nav);
    ready.then(() => go("val-lobby"));
  });
})();
