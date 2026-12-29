/* 启动封面：每次打开先显示封面，1.5 秒后淡出；点一下可提前跳过 */
(function () {
  var el = document.getElementById('launch');
  if (!el) return;
  var hidden = false;
  function hide() {
    if (hidden) return;
    hidden = true;
    el.classList.add('hide');
    setTimeout(function () { if (el && el.parentNode) el.parentNode.removeChild(el); }, 620);
  }
  el.addEventListener('click', hide);
  setTimeout(hide, 1500);
})();

/* 夜航 · 世界书 — Android 完整版 v2（离线优先，原生桥接可选） */
(function () {
  'use strict';

  var APP_VERSION = '2.4.0';
  var KEY = 'nightvoyage.android.v2';
  var OLD_KEY = 'nightvoyage.android.v1';
  var NAV = [
    { route: 'home', ico: '厅', label: '世界大厅' },
    { route: 'worlds', ico: '书', label: '世界书' },
    { route: 'chars', ico: '角', label: '角色' },
    { route: 'dialogue', ico: '话', label: '对话' },
    { route: 'create', ico: '创', label: '创作' },
    { route: 'tutorial', ico: '学', label: '新手教程' },
    { route: 'manual', ico: '典', label: '说明书' },
    { route: 'me', ico: '我', label: '我' }
  ];
  var COLORS = [
    { name: '金穗', value: '#e8c372' }, { name: '赤铜', value: '#b8734a' },
    { name: '炽红', value: '#d95a3e' }, { name: '茜纱', value: '#d98a86' },
    { name: '紫晶', value: '#9b7cc0' }, { name: '暮蓝', value: '#7a8bb8' },
    { name: '湖光', value: '#6b8fc4' }, { name: '青瓷', value: '#6fa39b' },
    { name: '苔径', value: '#7f9c6d' }, { name: '素绢', value: '#e9e2d0' }
  ];
  var D20 = [
    ['属性', '体质、理智、声望，各 1–10；建卡时按职业分配，之后靠事件增减。'],
    ['检定', 'd20 + 属性 ≥ 难度即成功。一般 10，困难 13，极难 16。'],
    ['顺势与逆势', '掷出 20 为「顺势」：不仅成功，还能多要一个信息；掷出 1 为「逆势」：失败，且留下一个把柄。'],
    ['代价', '受伤扣体质；目睹不可名状之物扣理智；当众许诺又反悔扣声望。'],
    ['归零', '属性归零不等于死亡：体质归零是「倒下」，由同伴决定救不救；理智归零是「被世界改写」。']
  ];
  var POVS = [
    { id: 'first', name: '第一人称' }, { id: 'second', name: '第二人称' },
    { id: 'third', name: '第三人称' }, { id: 'ttrpg', name: '跑团视角' }
  ];
  var LAYER_KINDS = [
    { id: 'terrain', name: '地形图' }, { id: 'climate', name: '气候图' },
    { id: 'region', name: '政区图' }, { id: 'route', name: '路线图' }
  ];
  var PLUGINS = [
    { id: 'inventory', icon: '🎒', name: '物品栏', desc: '把角色在旅途中捡到的物件、信物、钥匙记在案上，跨地点保留。', def: true },
    { id: 'map', icon: '🗺️', name: '地图', desc: '多层向量节点地图：地形、气候、政区、路线；走过的地点会被点亮，旅行沿路径推进。', def: true },
    { id: 'sheet', icon: '🛡️', name: '角色面板', desc: '体质、理智、声望三条状态；受伤会真的扣，倒下后可以休整。', def: true },
    { id: 'worldinput', icon: '📜', name: '世界输入', desc: '往世界书里投一条设定或事件，引擎会把它当事实记住，后续叙事会用。', def: true },
    { id: 'timeline', icon: '🕯️', name: '时线', desc: '按回合记录世界发生了什么，可回看每一回合的事件流水。', def: true },
    { id: 'sceneart', icon: '🌫️', name: '动态视觉', desc: '场景面板上一层会呼吸的氛围光，不依赖三方服务，离线也动。', def: true },
    { id: 'time', icon: '⌛', name: '时间', desc: '第 1 日 08:00 初秋开始；每回合 +10 分钟，旅行 +15 分钟，30 天换季。', def: true },
    { id: 'voice', icon: '💬', name: '人味语感', desc: '把模型写得像模板的句子润一遍：去翻译腔、去套话、长短句交错，句尾落在具体的动作或物件上。', def: false }
  ];
  var EXAMPLE = {
    name: '雾港纪事',
    background: '这是一座被潮汐与雾包围的自由港，船东、商会与守夜人轮流坐庄。低魔，规则只写世界的魔法浓度。潮汐决定哪一层城区可通行：退潮时露出第二层城区，涨潮时它重新沉入水下。',
    rules: '低魔：魔法稀有而昂贵，施法要付出记忆作代价。\n魔法等级：一至三星是街头术士，四星以上被教会登记。\n魔法观：教会视未被登记的力量为异端。',
    locations: [
      { name: '旧码头', desc: '木桩上挂着一排生锈的灯', hook: '守夜人说，昨晚有人从水里爬上来' },
      { name: '灯塔广场', desc: '雾里只有一盏灯亮着', hook: '灯油只剩最后一夜' },
      { name: '雾里石阶', desc: '石阶一直往下，消失在潮声里', hook: '台阶尽头有人放了一双湿鞋' }
    ],
    legends: ['三百年前，雾港的灯塔第一次没有亮。', '潮水退去时，沙滩上多了一排不是人的脚印。']
  };

  var S = null;
  var BUSY = false;
  var DRAFT = null;
  var STREAMS = {};
  var CB_SEQ = 0;
  var TOAST_TIMER = null;
  var LAST_ROUTE = '';
  var TRAVEL_LAYER = 'terrain';

  /* ---------- 基础工具 ---------- */
  function $(sel, root) { return (root || document).querySelector(sel); }
  function $$(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function esc(v) {
    return String(v == null ? '' : v).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function enc(v) { return encodeURIComponent(String(v == null ? '' : v)); }
  function uid(prefix) { return prefix + '-' + Math.random().toString(36).slice(2, 10); }
  function now() { return Date.now(); }
  function initial(name) { return String(name || '旅').trim().charAt(0) || '旅'; }
  function brief(text, n) { text = String(text == null ? '' : text).replace(/\s+/g, ' ').trim(); return text.length > n ? text.slice(0, n) + '…' : text; }
  function trimTo(text, n) { text = String(text == null ? '' : text); return text.length > n ? text.slice(0, n) + '…' : text; }
  function pad(n) { n = Number(n) || 0; return n < 10 ? '0' + n : String(n); }
  function hashStr(s) { var h = 0; s = String(s == null ? 'x' : s); for (var i = 0; i < s.length; i++) { h = (h * 31 + s.charCodeAt(i)) >>> 0; } return h; }
  function safeColor(c) { return /^#[0-9a-fA-F]{6}$/.test(String(c || '')) ? c : '#e8c372'; }
  function clampInt(v, min, max, dflt) { var n = parseInt(v, 10); if (isNaN(n)) n = dflt; return Math.max(min, Math.min(max, n)); }
  function uniqueBy(arr, keyFn) {
    var seen = {}; var out = [];
    (arr || []).forEach(function (x) { var k = keyFn(x); if (!seen[k]) { seen[k] = true; out.push(x); } });
    return out;
  }
  function splitLines(text) { return String(text == null ? '' : text).split(/\r?\n/).map(function (x) { return x.trim(); }).filter(Boolean); }
  function uniqText(arr) {
    var seen = {}; var out = [];
    (arr || []).forEach(function (x) { var t = String(x || '').trim(); if (t && !seen[t]) { seen[t] = true; out.push(t); } });
    return out;
  }

  function toast(msg) {
    var el = $('#toast'); if (!el) return;
    el.textContent = msg;
    el.classList.add('show');
    if (TOAST_TIMER) clearTimeout(TOAST_TIMER);
    TOAST_TIMER = setTimeout(function () { el.classList.remove('show'); }, 2800);
  }

  function placeholderLoc() {
    return { id: 'start', name: '未名之地', desc: '这本书还没有写下任何地点，故事从一片未命名的土地开始。', hook: '' };
  }

  /* ---------- 状态 ---------- */
  function blankState() {
    return {
      version: 2,
      worlds: {}, chars: [], conversations: {}, scripts: [], plugins: {},
      profile: { name: '旅人', color: '#e8c372' },
      settings: { apiKey: '', baseUrl: 'https://api.deepseek.com', model: 'deepseek-chat' },
      tutorial: { done: [] }, archives: [],
      currentWorldId: '', currentCharId: '',
      ui: { worldTab: '背景', sceneTab: '现场', theme: 'cream', font: 'normal', motion: 'full', memShowArchived: false, createKind: 'world', createParent: '', mapLayer: 'terrain' }
    };
  }
  function normWorld(w, id, fallbackAuthor) {
    if (!w || typeof w !== 'object') return null;
    w.id = String(w.id || id);
    var isDlc = !!(w.dlc_parent || w.kind === 'dlc');
    w.kind = isDlc ? 'dlc' : 'main';
    w.dlc_parent = isDlc ? String(w.dlc_parent || '') : '';
    w.name = String(w.name || '未命名世界').slice(0, 40);
    w.subtitle = String(w.subtitle || '').slice(0, 120);
    w.era = String(w.era || '').slice(0, 40);
    w.background = String(w.background || '').slice(0, 4000);
    w.rules = typeof w.rules === 'string' ? w.rules.slice(0, 2000) : (Array.isArray(w.rules) ? w.rules.join('\n').slice(0, 2000) : '');
    w.legends = Array.isArray(w.legends) ? w.legends.map(function (x) { return String(x).slice(0, 240); }).filter(Boolean) : [];
    w.history = Array.isArray(w.history) ? w.history.map(function (x) { return String(x).slice(0, 300); }).filter(Boolean) : [];
    w.factions = Array.isArray(w.factions) ? w.factions.map(function (x) { return String(x).slice(0, 300); }).filter(Boolean) : [];
    w.rumors = Array.isArray(w.rumors) ? w.rumors.map(function (x) { return String(x).slice(0, 300); }).filter(Boolean) : [];
    w.tags = Array.isArray(w.tags) ? w.tags.map(function (x) { return String(x).slice(0, 16); }).filter(Boolean).slice(0, 8) : [];
    w.difficulty = String(w.difficulty || '中').slice(0, 12);
    w.author = String(w.author || fallbackAuthor || '旅人').slice(0, 20);
    w.createdAt = Number(w.createdAt) || now();
    w.updatedAt = Number(w.updatedAt) || w.createdAt;
    w.review = (w.review && typeof w.review === 'object') ? w.review : { engine: 'local', flagged: false, issues: [] };
    w.facts = Array.isArray(w.facts) ? w.facts.map(function (x) { return String(x || '').trim().slice(0, 300); }).filter(Boolean).slice(-30) : [];
    w.locations = Array.isArray(w.locations) ? w.locations : [];
    w.locations = w.locations.map(function (l, i) {
      if (!l || typeof l !== 'object') l = {};
      return {
        id: String(l.id || uid('loc')),
        name: String(l.name || ('地点 ' + (i + 1))).slice(0, 30),
        desc: String(l.desc || '').slice(0, 200),
        hook: String(l.hook || '').slice(0, 200),
        x: (typeof l.x === 'number') ? Math.max(4, Math.min(96, l.x)) : 0,
        y: (typeof l.y === 'number') ? Math.max(4, Math.min(96, l.y)) : 0
      };
    });
    if (!w.locations.length) w.locations = [placeholderLoc()];
    w.map = normMap(w.map, w);
    return w;
  }
  function normMap(m, w) {
    if (!m || typeof m !== 'object') return { mode: 'vector', layers: [], discovered: [] };
    if (m.mode === 'image') {
      var data = String(m.data || '');
      if (/^data:image\/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+$/.test(data) && data.length <= 4000000) {
        return { mode: 'image', data: data, filename: String(m.filename || '手绘地图').slice(0, 80), discovered: Array.isArray(m.discovered) ? m.discovered : [] };
      }
      return { mode: 'vector', layers: [], discovered: [] };
    }
    if (m.mode === 'text') {
      var t = String(m.text || '').trim().slice(0, 1600);
      if (t) return { mode: 'text', text: t, discovered: Array.isArray(m.discovered) ? m.discovered : [] };
      return { mode: 'vector', layers: [], discovered: [] };
    }
    var layers = Array.isArray(m.layers) ? m.layers : [];
    layers = layers.map(function (L) {
      if (!L || typeof L !== 'object') return null;
      var nodes = Array.isArray(L.nodes) ? L.nodes.map(function (n) {
        if (!n || typeof n !== 'object') return null;
        return { id: String(n.id || uid('nd')), name: String(n.name || '节点').slice(0, 30), desc: String(n.desc || '').slice(0, 160), kind: String(n.kind || 'location'), locId: String(n.locId || ''), x: Math.max(2, Math.min(98, Number(n.x) || 50)), y: Math.max(2, Math.min(98, Number(n.y) || 50)), revealed: n.revealed !== false };
      }).filter(Boolean) : [];
      var edges = Array.isArray(L.edges) ? L.edges.map(function (e) {
        if (!e || typeof e !== 'object') return null;
        return { a: String(e.a || ''), b: String(e.b || ''), kind: String(e.kind || 'road'), steps: Math.max(1, Math.min(6, parseInt(e.steps, 10) || 1)) };
      }).filter(function (e) { return e && e.a && e.b; }) : [];
      return { kind: String(L.kind || 'terrain'), title: String(L.title || layerName(L.kind)), nodes: nodes, edges: edges };
    }).filter(Boolean);
    return { mode: 'vector', layers: layers, discovered: Array.isArray(m.discovered) ? m.discovered : [] };
  }
  function layerName(k) { for (var i = 0; i < LAYER_KINDS.length; i++) if (LAYER_KINDS[i].id === k) return LAYER_KINDS[i].name; return '自定义图'; }
  function normScript(m, s, i) {
    if (!m || typeof m !== 'object') return null;
    var perms = (m.permissions && typeof m.permissions === 'object') ? m.permissions : {};
    return {
      id: String(m.id || uid('scr')),
      worldId: String(m.worldId || m.world || ''),
      title: String(m.title || ('未命名剧本 ' + (i + 1))).slice(0, 40),
      level: String(m.level || '1–3 级').slice(0, 24),
      players: String(m.players || '1–4 人').slice(0, 24),
      length: String(m.length || '3 次聚会').slice(0, 24),
      pitch: String(m.pitch || '').slice(0, 600),
      scenes: Array.isArray(m.scenes) ? m.scenes.map(function (x) { return String(x || '').trim().slice(0, 200); }).filter(Boolean).slice(0, 6) : [],
      hooks: Array.isArray(m.hooks) ? m.hooks.map(function (x) { return String(x || '').trim().slice(0, 200); }).filter(Boolean).slice(0, 6) : [],
      reward: String(m.reward || '').slice(0, 160),
      permissions: { custom_opening: perms.custom_opening !== false, custom_characters: perms.custom_characters !== false, dlc_scripts: perms.dlc_scripts !== false, pov_switch: perms.pov_switch !== false },
      dlcWorlds: Array.isArray(m.dlcWorlds) ? m.dlcWorlds.map(String) : (Array.isArray(m.dlc_worlds) ? m.dlc_worlds.map(String) : []),
      aiCheck: !!m.aiCheck,
      author: String(m.author || (s.profile && s.profile.name) || '旅人').slice(0, 20),
      createdAt: Number(m.createdAt) || now()
    };
  }
  function normChar(c, i) {
    if (!c || typeof c !== 'object') return null;
    return {
      id: String(c.id || uid('c')),
      name: String(c.name || ('角色 ' + (i + 1))).slice(0, 20),
      role: String(c.role || '无籍旅人').slice(0, 24),
      desc: String(c.desc || '').slice(0, 200),
      gear: String(c.gear || '').slice(0, 160),
      body: clampInt(c.body, 1, 10, 8), sanity: clampInt(c.sanity, 1, 10, 8), fame: clampInt(c.fame, 1, 10, 2),
      quote: String(c.quote || '').slice(0, 120),
      color: safeColor(c.color)
    };
  }
  function normConv(sc, id, world, defaultStats) {
    if (!sc || typeof sc !== 'object') return null;
    var t = (sc.time && typeof sc.time === 'object') ? sc.time : { day: 1, hour: 8, minute: 0, season: '初秋' };
    sc.id = String(sc.id || id || uid('conv'));
    sc.title = String(sc.title || ((world ? world.name : '对话') + ' 001')).slice(0, 40);
    sc.worldId = String(sc.worldId || (world ? world.id : ''));
    sc.dlcIds = Array.isArray(sc.dlcIds) ? sc.dlcIds.map(String) : [];
    sc.scriptId = String(sc.scriptId || sc.moduleId || '');
    sc.dlcScriptIds = Array.isArray(sc.dlcScriptIds) ? sc.dlcScriptIds.map(String) : [];
    sc.characterId = String(sc.characterId || '');
    sc.pov = String(sc.pov || 'ttrpg');
    if (!POVS.some(function (p) { return p.id === sc.pov; })) sc.pov = 'ttrpg';
    sc.locId = String(sc.locId || '');
    sc.tick = Math.max(0, parseInt(sc.tick, 10) || 0);
    sc.time = { day: Math.max(1, parseInt(t.day, 10) || 1), hour: clampInt(t.hour, 0, 23, 8), minute: clampInt(t.minute, 0, 59, 0), season: String(t.season || '初秋') };
    sc.log = Array.isArray(sc.log) ? sc.log : [];
    sc.log.forEach(function (e) { if (!e.id) e.id = uid('e'); if (e.pending) { e.pending = false; if (!e.text) e.text = '（上次的旁白没有写完，已按本地规则继续。）'; } });
    sc.memories = Array.isArray(sc.memories) ? sc.memories.map(function (m, i) {
      if (!m || typeof m !== 'object') return null;
      return Object.assign({}, m, {
        id: String(m.id || uid('m')), text: String(m.text || '').slice(0, 500),
        tick: Math.max(0, parseInt(m.tick, 10) || 0), weight: typeof m.weight === 'number' ? m.weight : 0.35,
        kind: String(m.kind || 'note'), locId: String(m.locId || ''), recalls: Math.max(0, parseInt(m.recalls, 10) || 0),
        pinned: !!m.pinned, archived: !!m.archived
      });
    }).filter(Boolean) : [];
    sc.stats = (sc.stats && typeof sc.stats === 'object') ? sc.stats : (defaultStats || { body: 8, sanity: 8, fame: 2 });
    sc.stats.body = clampInt(sc.stats.body, 0, 10, 8); sc.stats.sanity = clampInt(sc.stats.sanity, 0, 10, 8); sc.stats.fame = clampInt(sc.stats.fame, 0, 10, 2);
    sc.started = !!sc.started; sc.downed = !!sc.downed;
    sc.inventory = Array.isArray(sc.inventory) ? sc.inventory.map(function (it, i) {
      if (!it || typeof it !== 'object') return null;
      return { id: String(it.id || uid('it')), name: String(it.name || ('物品 ' + (i + 1))).slice(0, 40), note: String(it.note || '').slice(0, 120), tick: Math.max(0, parseInt(it.tick, 10) || 0) };
    }).filter(Boolean).slice(-40) : [];
    sc.facts = Array.isArray(sc.facts) ? sc.facts.map(function (x) { return String(x || '').trim().slice(0, 300); }).filter(Boolean).slice(-30) : [];
    sc.plugins = (sc.plugins && typeof sc.plugins === 'object') ? sc.plugins : {};
    sc.travel = (sc.travel && typeof sc.travel === 'object' && sc.travel.to) ? { to: String(sc.travel.to), name: String(sc.travel.name || ''), progress: Math.max(1, parseInt(sc.travel.progress, 10) || 1), total: Math.max(1, parseInt(sc.travel.total, 10) || 1), via: String(sc.travel.via || '') } : null;
    sc.createdAt = Number(sc.createdAt) || now(); sc.updatedAt = Number(sc.updatedAt) || sc.createdAt;
    sc.act = Math.max(0, parseInt(sc.act, 10) || 0);
    return sc;
  }
  function normalizeState(raw) {
    var s = Object.assign(blankState(), raw || {});
    s.version = 2;
    s.worlds = (s.worlds && typeof s.worlds === 'object' && !Array.isArray(s.worlds)) ? s.worlds : {};
    var old = raw && (raw.scenes || raw.modules);
    Object.keys(s.worlds).forEach(function (id) {
      var w = normWorld(s.worlds[id], id, s.profile && s.profile.name);
      if (w) s.worlds[id] = w; else delete s.worlds[id];
    });
    s.chars = (Array.isArray(s.chars) ? s.chars : []).map(normChar).filter(Boolean);
    s.scripts = (Array.isArray(s.scripts) ? s.scripts : []).map(function (m, i) { return normScript(m, s, i); }).filter(function (m) { return m && s.worlds[m.worldId]; });
    if (old) {
      (Array.isArray(raw.modules) ? raw.modules : []).forEach(function (m) {
        if (m && s.worlds[String(m.worldId || '')]) s.scripts.push(normScript({ id: m.id, worldId: m.worldId, title: m.title, level: m.level, players: m.players, length: m.length, pitch: m.pitch, scenes: m.scenes, hooks: m.hooks, reward: m.reward, author: m.author, createdAt: m.createdAt }, s, 0));
      });
    }
    s.conversations = (s.conversations && typeof s.conversations === 'object' && !Array.isArray(s.conversations)) ? s.conversations : {};
    if (old && raw.scenes) {
      Object.keys(raw.scenes || {}).forEach(function (wid) {
        if (!s.worlds[wid]) return;
        var sc = raw.scenes[wid]; var cid = 'conv-' + wid;
        var conv = normConv(Object.assign({}, sc, { id: cid, worldId: wid, sceneId: wid }), cid, s.worlds[wid], s.chars.length ? null : null);
        conv.title = s.worlds[wid].name + ' 001';
        conv.scriptId = sc.moduleId || '';
        s.conversations[cid] = conv;
      });
    }
    Object.keys(s.conversations).forEach(function (cid) {
      var sc = normConv(s.conversations[cid], cid, s.worlds[s.conversations[cid].worldId]);
      if (sc && s.worlds[sc.worldId]) s.conversations[cid] = sc; else delete s.conversations[cid];
    });
    s.plugins = (s.plugins && typeof s.plugins === 'object' && !Array.isArray(s.plugins)) ? s.plugins : {};
    Object.keys(s.worlds).forEach(function (wid) {
      var pm = (s.plugins[wid] && typeof s.plugins[wid] === 'object') ? s.plugins[wid] : {};
      PLUGINS.forEach(function (p) { if (typeof pm[p.id] !== 'boolean') pm[p.id] = p.def; });
      s.plugins[wid] = pm;
    });
    Object.keys(s.plugins).forEach(function (id) { if (!s.worlds[id]) delete s.plugins[id]; });
    s.profile = Object.assign({ name: '旅人', color: '#e8c372' }, s.profile || {});
    s.profile.name = String(s.profile.name || '旅人').slice(0, 16) || '旅人';
    s.profile.color = safeColor(s.profile.color);
    s.settings = Object.assign({ apiKey: '', baseUrl: 'https://api.deepseek.com', model: 'deepseek-chat' }, s.settings || {});
    s.settings.apiKey = String(s.settings.apiKey || '');
    s.settings.baseUrl = String(s.settings.baseUrl || 'https://api.deepseek.com').trim() || 'https://api.deepseek.com';
    s.settings.model = String(s.settings.model || 'deepseek-chat').trim() || 'deepseek-chat';
    s.tutorial = Object.assign({ done: [] }, s.tutorial || {});
    if (!Array.isArray(s.tutorial.done)) s.tutorial.done = [];
    s.tutorial.done = s.tutorial.done.map(function (x) { return parseInt(x, 10); }).filter(function (x, i, a) { return x >= 0 && x < 8 && a.indexOf(x) === i; });
    s.archives = Array.isArray(s.archives) ? s.archives : [];
    s.ui = Object.assign({ worldTab: '背景', sceneTab: '现场', theme: 'cream', font: 'normal', motion: 'full', memShowArchived: false, createKind: 'world', createParent: '', mapLayer: 'terrain' }, s.ui || {});
    if (['背景', '传说', '历史', '势力', '地点', '地图', '规矩', '传闻'].indexOf(s.ui.worldTab) < 0) s.ui.worldTab = '背景';
    if (['现场', '记忆', '时线', '物品', '剧本', '设定'].indexOf(s.ui.sceneTab) < 0) s.ui.sceneTab = '现场';
    if (['cream', 'contrast'].indexOf(s.ui.theme) < 0) s.ui.theme = 'cream';
    if (['normal', 'large'].indexOf(s.ui.font) < 0) s.ui.font = 'normal';
    if (['full', 'reduce'].indexOf(s.ui.motion) < 0) s.ui.motion = 'full';
    if (['world', 'dlc', 'script', 'char'].indexOf(s.ui.createKind) < 0) s.ui.createKind = 'world';
    s.ui.memShowArchived = !!s.ui.memShowArchived;
    s.ui.createParent = String(s.ui.createParent || '');
    if (s.ui.createParent && !s.worlds[s.ui.createParent]) s.ui.createParent = '';
    if (s.ui.mapLayer && LAYER_KINDS.every(function (l) { return l.id !== s.ui.mapLayer; })) s.ui.mapLayer = 'terrain';
    if (s.currentWorldId && !s.worlds[s.currentWorldId]) s.currentWorldId = '';
    if (s.currentCharId && !s.chars.some(function (c) { return c.id === s.currentCharId; })) s.currentCharId = '';
    return s;
  }
  function loadState() {
    var raw = null;
    try { raw = JSON.parse(localStorage.getItem(KEY) || 'null'); } catch (e) { raw = null; }
    if (!raw) {
      try { raw = JSON.parse(localStorage.getItem(OLD_KEY) || 'null'); } catch (e2) { raw = null; }
    }
    return normalizeState(raw);
  }
  function save() {
    try { localStorage.setItem(KEY, JSON.stringify(S)); return true; }
    catch (e) { toast('保存失败：本机存档空间不足。可以换一张更小的地图图片，或先导出备份。'); return false; }
  }

  /* ---------- 世界 / DLC / 剧本 / 对话 数据访问 ---------- */
  function mainWorlds() { return worldList().filter(function (w) { return w.kind !== 'dlc'; }); }
  function dlcList() { return worldList().filter(function (w) { return w.kind === 'dlc'; }); }
  function dlcsOf(wid) { return worldList().filter(function (w) { return w.kind === 'dlc' && w.dlc_parent === wid; }).sort(function (a, b) { return (a.createdAt || 0) - (b.createdAt || 0); }); }
  function worldList() { return Object.keys(S.worlds).map(function (id) { return S.worlds[id]; }).sort(function (a, b) { return (b.updatedAt || b.createdAt || 0) - (a.updatedAt || a.createdAt || 0); }); }
  function locsOf(w) { if (!w.locations || !w.locations.length) w.locations = [placeholderLoc()]; return w.locations; }
  function scriptsFor(wid) { return (S.scripts || []).filter(function (s) { return s.worldId === wid; }).sort(function (a, b) { return (a.createdAt || 0) - (b.createdAt || 0); }); }
  function scriptById(id) { var out = null; (S.scripts || []).forEach(function (s) { if (s.id === id) out = s; }); return out; }
  function charById(id) { var out = null; S.chars.forEach(function (c) { if (c.id === id) out = c; }); return out; }
  function defaultChar() { return { id: '', name: S.profile.name || '旅人', role: '无籍旅人', desc: '', gear: '', body: 8, sanity: 8, fame: 2, quote: '', color: safeColor(S.profile.color) }; }
  function activeChar() { return charById(S.currentCharId) || defaultChar(); }
  function charForConv(conv) { return charById(conv && conv.characterId) || defaultChar(); }
  function convList() { return Object.keys(S.conversations).map(function (id) { return S.conversations[id]; }).sort(function (a, b) { return (b.updatedAt || b.createdAt || 0) - (a.updatedAt || a.createdAt || 0); }); }
  function convsOfWorld(wid) { return convList().filter(function (c) { return c.worldId === wid || (c.dlcIds || []).indexOf(wid) >= 0; }); }
  function pairs(wid, pid) {
    if (!S.plugins) S.plugins = {};
    if (!S.plugins[wid] || typeof S.plugins[wid] !== 'object') S.plugins[wid] = {};
    var pm = S.plugins[wid];
    PLUGINS.forEach(function (p) { if (typeof pm[p.id] !== 'boolean') pm[p.id] = p.def; });
    return pm;
  }
  function pluginOn(wid, pid) { return pairs(wid, pid)[pid] !== false; }
  function pluginDef(pid) { for (var i = 0; i < PLUGINS.length; i++) if (PLUGINS[i].id === pid) return PLUGINS[i]; return null; }
  function stats() {
    var st = { worlds: mainWorlds().length, dlc: dlcList().length, locs: 0, memories: 0, convs: 0, chars: S.chars.length, scripts: (S.scripts || []).length };
    Object.keys(S.worlds).forEach(function (id) { st.locs += locsOf(S.worlds[id]).length; });
    Object.keys(S.conversations).forEach(function (id) { var c = S.conversations[id]; st.memories += (c.memories || []).length; if (c.started) st.convs += 1; });
    return st;
  }
  function povName(id) { for (var i = 0; i < POVS.length; i++) if (POVS[i].id === id) return POVS[i].name; return '跑团视角'; }
  function coverFor(w) { return COVERS[hashStr(w.id || w.name) % COVERS.length]; }

  /* ---------- 地图：多层向量节点图 ---------- */
  function ensureLocCoords(w) {
    var locs = locsOf(w); var n = locs.length;
    locs.forEach(function (l, i) {
      if (!l.x || !l.y) {
        var ang = (Math.PI * 2 * i / Math.max(1, n)) - Math.PI / 2;
        var r = n <= 2 ? 22 : (n <= 4 ? 30 : 34);
        l.x = Math.round((50 + Math.cos(ang) * r + (hashStr(l.id || l.name) % 7) - 3) * 10) / 10;
        l.y = Math.round((50 + Math.sin(ang) * r + (hashStr(l.name) % 7) - 3) * 10) / 10;
      }
    });
    return locs;
  }
  function distLocs(a, b) { var dx = (a.x || 50) - (b.x || 50), dy = (a.y || 50) - (b.y || 50); return Math.sqrt(dx * dx + dy * dy); }
  function stepsForDistance(d) { return d < 26 ? 1 : (d < 54 ? 2 : 3); }
  function terrainNodesFor(w) {
    var locs = ensureLocCoords(w); var out = [];
    var h = hashStr(w.id || w.name);
    var feats = [
      { name: '北面山脊', kind: 'terrain', desc: '起伏的石脊，把风挡在南边。' },
      { name: '潮汐浅滩', kind: 'water', desc: '退潮时会露出旧路的痕迹。' },
      { name: '雾中林地', kind: 'terrain', desc: '树影之间有一条不算路的走法。' },
      { name: '断桥旧道', kind: 'waypoint', desc: '旧驿道从桥墩下穿过。' }
    ];
    for (var i = 0; i < 3; i++) {
      var f = feats[(h + i) % feats.length];
      out.push({ id: 'terr-' + i, name: f.name, desc: f.desc, kind: f.kind, locId: '', x: 18 + ((h >> (i * 2)) % 60), y: 16 + ((h >> (i * 3)) % 60), revealed: false });
    }
    return out;
  }
  function nodeKindColor(kind) {
    var map = { location: '#d95a3e', town: '#d95a3e', landmark: '#b08a4f', terrain: '#b08a4f', water: '#6b8fc4', faction: '#9b7cc0', region: '#7f9c6d', waypoint: '#8a7e6e', unknown: '#a89b88' };
    return map[kind] || '#d95a3e';
  }
  function buildLayer(w, kind) {
    var locs = ensureLocCoords(w);
    var nodes = locs.map(function (l) {
      return { id: 'n-' + l.id, name: l.name, desc: l.desc || '', kind: (kind === 'terrain' ? 'location' : kind === 'climate' ? 'terrain' : kind === 'region' ? 'region' : 'waypoint'), locId: l.id, x: l.x, y: l.y, revealed: false };
    });
    var edges = [];
    for (var i = 0; i < locs.length; i++) {
      var a = locs[i];
      var b = locs[(i + 1) % locs.length];
      if (locs.length < 2) break;
      var d = distLocs(a, b);
      edges.push({ a: 'n-' + a.id, b: 'n-' + b.id, kind: kind === 'route' ? 'road' : 'near', steps: kind === 'route' ? stepsForDistance(d) : 1 });
      if (locs.length > 3 && i % 2 === 0) {
        var c = locs[(i + 2) % locs.length];
        edges.push({ a: 'n-' + a.id, b: 'n-' + c.id, kind: 'trail', steps: 1 });
      }
    }
    if (kind === 'terrain' || kind === 'route') {
      terrainNodesFor(w).forEach(function (n) { nodes.push(Object.assign({}, n, { id: kind + '-' + n.id })); });
    }
    if (kind === 'climate') {
      nodes.push({ id: 'clim-0', name: '常年雾带', desc: '雾从水面漫上来，能见度只有几步。', kind: 'terrain', locId: '', x: 30, y: 30, revealed: false });
      nodes.push({ id: 'clim-1', name: '干冷风口', desc: '风里有铁锈味，夜里更冷。', kind: 'terrain', locId: '', x: 72, y: 64, revealed: false });
    }
    if (kind === 'region') {
      nodes.push({ id: 'reg-0', name: '旧城区', desc: '老墙、窄巷和收不齐的灯税。', kind: 'region', locId: '', x: 34, y: 38, revealed: false });
      nodes.push({ id: 'reg-1', name: '外港区', desc: '仓库、栈桥与轮班的守夜人。', kind: 'region', locId: '', x: 68, y: 62, revealed: false });
    }
    return { kind: kind, title: layerName(kind), nodes: nodes, edges: edges };
  }
  function buildVectorMap(w, discovered) {
    var layers = LAYER_KINDS.map(function (k) { return buildLayer(w, k.id); });
    var locs = locsOf(w);
    var disc = uniqText(discovered || []);
    if (!disc.length && locs.length) disc = [locs[0].id];
    return { mode: 'vector', layers: layers, discovered: disc };
  }
  function ensureWorldMap(w) {
    if (!w.map || w.map.mode !== 'vector' || !Array.isArray(w.map.layers) || !w.map.layers.length) {
      w.map = buildVectorMap(w, (w.map && w.map.discovered) || []);
    } else {
      LAYER_KINDS.forEach(function (k) {
        if (!w.map.layers.some(function (L) { return L.kind === k.id; })) w.map.layers.push(buildLayer(w, k.id));
      });
    }
    return w.map;
  }
  function layerOf(w, kind) {
    ensureWorldMap(w);
    for (var i = 0; i < w.map.layers.length; i++) if (w.map.layers[i].kind === kind) return w.map.layers[i];
    return w.map.layers[0];
  }
  function isDiscovered(w, id) { return !!(w.map && w.map.discovered && w.map.discovered.indexOf(id) >= 0); }
  function revealNode(w, id) {
    ensureWorldMap(w);
    if (!id) return;
    if (w.map.discovered.indexOf(id) < 0) w.map.discovered.push(id);
  }
  function revealForText(w, text) {
    ensureWorldMap(w);
    var t = String(text || '');
    locsOf(w).forEach(function (l) { if (l.name && t.indexOf(l.name) >= 0) revealNode(w, l.id); });
  }
  function revealAround(w, locId) {
    ensureWorldMap(w);
    revealNode(w, locId);
    var route = layerOf(w, 'route');
    var loc = null; locsOf(w).forEach(function (l) { if (l.id === locId) loc = l; });
    if (!loc) return;
    route.edges.forEach(function (e) {
      if (e.a === 'n-' + loc.id) { var o = e.b.replace(/^n-/, ''); revealNode(w, o); }
      if (e.b === 'n-' + loc.id) { var o2 = e.a.replace(/^n-/, ''); revealNode(w, o2); }
    });
  }
  function travelOptions(w, conv) {
    ensureWorldMap(w);
    var out = [];
    locsOf(w).forEach(function (l) { if (l.id !== conv.locId && isDiscovered(w, l.id)) out.push(l); });
    return out.slice(0, 8);
  }
  function travelPlan(w, fromId, toId) {
    ensureWorldMap(w);
    var from = null, to = null;
    locsOf(w).forEach(function (l) { if (l.id === fromId) from = l; if (l.id === toId) to = l; });
    if (!from || !to) return null;
    var steps = stepsForDistance(distLocs(from, to));
    var via = '';
    var route = layerOf(w, 'route');
    route.edges.forEach(function (e) {
      if ((e.a === 'n-' + from.id && e.b === 'n-' + to.id) || (e.a === 'n-' + to.id && e.b === 'n-' + from.id)) steps = e.steps || steps;
    });
    if (steps > 1) {
      var terr = layerOf(w, 'terrain');
      var mids = terr.nodes.filter(function (n) { return !n.locId; });
      if (mids.length) via = mids[hashStr(from.id + to.id) % mids.length].name;
      if (!via) via = '城外的过渡地形';
    }
    return { steps: steps, via: via, from: from, to: to };
  }
  function mapSvg(w, conv, layerKind) {
    ensureWorldMap(w);
    var L = layerOf(w, layerKind || 'terrain');
    var W = 440, H = 300, PAD = 22;
    function px(v) { return PAD + (Math.max(0, Math.min(100, v)) / 100) * (W - PAD * 2); }
    function py(v) { return PAD + (Math.max(0, Math.min(100, v)) / 100) * (H - PAD * 2); }
    var byId = {}; L.nodes.forEach(function (n) { byId[n.id] = n; });
    var svg = '<svg viewBox="0 0 ' + W + ' ' + H + '" class="vmap" role="img" aria-label="' + esc(layerName(L.kind)) + '">';
    svg += '<defs><pattern id="gridp" width="24" height="24" patternUnits="userSpaceOnUse"><path d="M 24 0 L 0 0 0 24" fill="none" stroke="rgba(176,138,79,.18)" stroke-width="1"/></pattern></defs>';
    svg += '<rect x="0" y="0" width="' + W + '" height="' + H + '" fill="url(#gridp)"/>';
    L.edges.forEach(function (e) {
      var a = byId[e.a], b = byId[e.b]; if (!a || !b) return;
      var da = a.locId ? isDiscovered(w, a.locId) : a.revealed;
      var db = b.locId ? isDiscovered(w, b.locId) : b.revealed;
      var op = (da && db) ? 0.75 : 0.22;
      var dash = (da && db) ? '' : ' stroke-dasharray="4 5"';
      svg += '<line x1="' + px(a.x) + '" y1="' + py(a.y) + '" x2="' + px(b.x) + '" y2="' + py(b.y) + '" stroke="rgba(176,138,79,' + op + ')" stroke-width="' + (e.kind === 'road' ? 2.4 : 1.6) + '"' + dash + '/>';
      if (e.kind === 'road' && e.steps > 1) {
        svg += '<text x="' + ((px(a.x) + px(b.x)) / 2) + '" y="' + ((py(a.y) + py(b.y)) / 2 - 4) + '" text-anchor="middle" font-size="11" fill="#a89b88">' + e.steps + ' 程</text>';
      }
    });
    L.nodes.forEach(function (n) {
      var shown = n.locId ? isDiscovered(w, n.locId) : (n.revealed || isDiscovered(w, n.id));
      var cur = (conv && n.locId && n.locId === conv.locId);
      var X = px(n.x), Y = py(n.y);
      var col = nodeKindColor(n.kind);
      if (shown) {
        if (cur) svg += '<circle cx="' + X + '" cy="' + Y + '" r="12" fill="none" stroke="#d95a3e" stroke-width="2" opacity=".55"/>';
        svg += '<circle cx="' + X + '" cy="' + Y + '" r="' + (cur ? 8 : 6.5) + '" fill="' + col + '" stroke="#fffaf0" stroke-width="2"/>';
        var label = brief(n.name, 9);
        svg += '<text x="' + (X + 10) + '" y="' + (Y + 3.5) + '" font-size="15" fill="#3A322A" font-family="serif" paint-order="stroke" stroke="rgba(255,250,240,.92)" stroke-width="4">' + esc(label) + '</text>';
      } else {
        svg += '<circle cx="' + X + '" cy="' + Y + '" r="3.2" fill="none" stroke="rgba(140,120,90,.45)" stroke-width="1.2" stroke-dasharray="2 3"/>';
      }
    });
    svg += '<text x="' + (W - 12) + '" y="20" text-anchor="end" font-size="13" fill="#B08A4F" font-family="serif">N ↑</text>';
    svg += '</svg>';
    return svg;
  }
  function mapBlock(w, conv) {
    ensureWorldMap(w);
    var kind = (S.ui && S.ui.mapLayer) || 'terrain';
    if (w.map.mode === 'image') {
      return '<div class="map-box"><img class="map-image" src="' + esc(w.map.data) + '" alt="手绘地图"></div>';
    }
    if (w.map.mode === 'text') {
      return '<div class="map-box"><div class="map-text"><div class="map-k">作家写的地图</div><div class="map-tx">' + esc(w.map.text).replace(/\n/g, '<br>') + '</div></div></div>';
    }
    var tabs = LAYER_KINDS.map(function (l) { return '<button type="button" class="tab' + (kind === l.id ? ' active' : '') + '" data-act="map-layer" data-layer="' + l.id + '">' + l.name + '</button>'; }).join('');
    var total = locsOf(w).length; var known = locsOf(w).filter(function (l) { return isDiscovered(w, l.id); }).length;
    return '<div class="map-box v2map"><div class="tabs map-tabs">' + tabs + '</div>' + mapSvg(w, conv, kind) + '<div class="vmap-note">' + layerName(kind) + ' · 已点亮 ' + known + ' / ' + total + ' 个地点 · 探索与抵达会解锁新节点</div></div>';
  }

  /* ---------- 组合世界（主书 + DLC 增量补丁） ---------- */
  function mergeRuleText(a, b) {
    var out = []; var seen = {};
    String(a || '').concat('\n' + String(b || '')).split(/\r?\n/).forEach(function (line) {
      var t = line.trim(); if (!t) return;
      var k = t.split(/[：:]/)[0]; if (!k) k = t;
      if (seen[k]) return; seen[k] = true; out.push(t);
    });
    return out.join('\n');
  }
  function composeWorld(conv) {
    var base = S.worlds[conv && conv.worldId]; if (!base) return null;
    var out = JSON.parse(JSON.stringify(base));
    var dlcs = (conv.dlcIds || []).map(function (id) { return S.worlds[id]; }).filter(function (d) { return d && d.kind === 'dlc'; });
    out.dlcs = [];
    dlcs.forEach(function (d) {
      out.dlcs.push(d);
      out.background += '\n\n【DLC · ' + d.name + '】\n' + d.background;
      out.rules = mergeRuleText(out.rules, d.rules);
      out.legends = uniqText(out.legends.concat(d.legends || []));
      out.history = uniqText(out.history.concat(d.history || []));
      out.factions = uniqText(out.factions.concat(d.factions || []));
      out.rumors = uniqText(out.rumors.concat(d.rumors || []));
      out.tags = uniqText(out.tags.concat(d.tags || [])).slice(0, 10);
    });
    var locs = [];
    var seenNames = {};
    [base].concat(dlcs).forEach(function (w) {
      locsOf(w).forEach(function (l) { if (!seenNames[l.name]) { seenNames[l.name] = true; locs.push(JSON.parse(JSON.stringify(l))); } });
    });
    out.locations = locs;
    var discovered = (base.map && base.map.discovered) || [];
    dlcs.forEach(function (d) { if (d.map && d.map.discovered) discovered = discovered.concat(d.map.discovered); });
    if (out.map && out.map.mode === 'vector' && !dlcs.length) {
      ensureWorldMap(out);
    } else {
      out.map = buildVectorMap(out, discovered.length ? discovered : (locs[0] ? [locs[0].id] : []));
    }
    return out;
  }
  function convScripts(conv) {
    var out = { main: null, extra: [] };
    if (!conv) return out;
    if (conv.scriptId) out.main = scriptById(conv.scriptId) || null;
    (conv.dlcScriptIds || []).forEach(function (id) { var s = scriptById(id); if (s) out.extra.push(s); });
    return out;
  }
  function convScript(conv) { var cs = convScripts(conv); return cs.main || cs.extra[0] || null; }

  /* ---------- 时间 ---------- */
  var SEASONS = ['初秋', '深冬', '初春', '盛夏'];
  function timeLabel(conv) {
    var t = conv.time || { day: 1, hour: 8, minute: 0, season: '初秋' };
    return '第 ' + t.day + ' 日 · ' + pad(t.hour) + ':' + pad(t.minute) + ' · ' + t.season;
  }
  function advanceTime(conv, minutes) {
    if (!conv.time) conv.time = { day: 1, hour: 8, minute: 0, season: '初秋' };
    var t = conv.time;
    var total = t.hour * 60 + t.minute + (minutes || 0);
    var addDays = Math.floor(total / 1440); total = ((total % 1440) + 1440) % 1440;
    t.day += addDays; t.hour = Math.floor(total / 60); t.minute = total % 60;
    t.season = SEASONS[Math.floor((t.day - 1) / 30) % 4];
    return t;
  }

  /* ---------- 记忆 ---------- */
  function addMemory(sc, m) {
    var mem = {
      id: m.id || uid('m'), text: String(m.text || '').slice(0, 500),
      tick: typeof m.tick === 'number' ? m.tick : (sc.tick || 1),
      weight: typeof m.weight === 'number' ? m.weight : 0.35,
      kind: m.kind || 'note', locId: m.locId || sc.locId || '', recalls: 0, pinned: !!m.pinned, archived: false
    };
    if (!sc.memories) sc.memories = [];
    sc.memories.push(mem);
    if (sc.memories.length > 80) sc.memories = sc.memories.slice(sc.memories.length - 80);
    return mem;
  }
  function tokenize(text) {
    var out = {}; var s = String(text || '').toLowerCase();
    var seg = s.match(/[a-z0-9]{2,}|[\u4e00-\u9fff]+/g) || [];
    seg.forEach(function (part) {
      if (/^[a-z0-9]+$/.test(part)) { out[part] = true; return; }
      if (part.length === 1) { out[part] = true; return; }
      for (var i = 0; i < part.length - 1; i++) out[part.slice(i, i + 2)] = true;
    });
    return out;
  }
  function overlapSets(a, b) {
    var keys = Object.keys(a), hit = 0;
    keys.forEach(function (k) { if (b[k]) hit++; });
    return keys.length ? hit / keys.length : 0;
  }
  function recallMemories(sc, query, n, beforeTick) {
    var q = tokenize(query);
    var out = (sc.memories || []).filter(function (m) { return !m.archived; }).map(function (m) {
      var ov = overlapSets(q, tokenize(m.text));
      var wt = Number(m.weight || 0.3);
      var rec = m.pinned ? 1 : Math.pow(0.9, Math.max(0, (beforeTick || sc.tick || 1) - (m.tick || 0)) / 3);
      var score = ov * 0.72 + wt * 0.2 + rec * 0.08;
      return { m: m, ov: ov, score: score, rec: rec, pinned: !!m.pinned };
    }).filter(function (x) { return x.ov > 0.05 || x.pinned || x.score > 0.3; });
    out.sort(function (a, b) { return b.score - a.score; });
    return out.slice(0, n || 3).map(function (x) { x.m._score = x.score; x.m._rec = x.rec; return x.m; });
  }
  function memoryScore(sc, m) {
    var rec = m.pinned ? 1 : Math.pow(0.9, Math.max(0, (sc.tick || 1) - (m.tick || 0)) / 3);
    return Math.min(1, Number(m.weight || 0.3) * 0.65 + rec * 0.25 + Math.min(0.1, (m.recalls || 0) * 0.02));
  }
  function kindLabel(kind) { return { action: '行动', note: '旁白', place: '地点', hook: '线索', dice: '检定', fact: '设定', bond: '关系' }[kind] || '记忆'; }
  function findMemory(sc, mid) { var out = null; (sc.memories || []).forEach(function (m) { if (m.id === mid) out = m; }); return out; }
  function editMemory(sc, mid, text) { var m = findMemory(sc, mid); if (!m) return false; var t = String(text || '').trim().slice(0, 400); if (!t) return false; m.text = t; return true; }
  function setMemoryFlag(sc, mid, flag, on) { var m = findMemory(sc, mid); if (!m) return false; if (flag === 'pinned') m.pinned = !!on; else if (flag === 'archived') m.archived = !!on; return true; }

  /* ---------- 场景辅助 ---------- */
  function pushLog(sc, e) { e.id = e.id || uid('e'); e.ts = e.ts || now(); if (!sc.log) sc.log = []; sc.log.push(e); if (sc.log.length > 300) sc.log = sc.log.slice(sc.log.length - 300); return e; }
  function povNarrate(pov, ch, text) {
    var name = ch.name || S.profile.name || '旅人';
    if (pov === 'first') return text.replace(/你/g, '我');
    if (pov === 'third') return text.replace(/你/g, name);
    return text;
  }
  function locById(w, id) { var out = null; locsOf(w).forEach(function (l) { if (l.id === id) out = l; }); return out; }
  function scriptActiveLine(conv) {
    var s = convScript(conv); if (!s) return '';
    var act = Math.min(conv.act || 0, Math.max(0, (s.scenes || []).length - 1));
    return (s.scenes && s.scenes[act]) ? s.scenes[act] : '';
  }
  function ensureConvStarted(conv, w) {
    if (conv.started) { if (!conv.locId) conv.locId = locsOf(w)[0].id; return; }
    conv.started = true; conv.tick = 1;
    var locs = locsOf(w);
    conv.locId = locs[0].id;
    revealAround(w, conv.locId);
    var loc = locs[0];
    var ch = charForConv(conv);
    conv.stats = { body: ch.body, sanity: ch.sanity, fame: ch.fame };
    var script = convScript(conv);
    var opening = script && script.pitch ? script.pitch : (w.background || '').split(/[\n。]/)[0];
    pushLog(conv, { kind: 'system', tick: 1, text: '故事从这里开始。' + (opening ? ' ' + brief(opening, 80) : '') });
    pushLog(conv, { kind: 'narr', tick: 1, text: povNarrate(conv.pov, ch, '来到' + loc.name + '。' + (loc.desc || '') + (loc.hook ? (' ' + loc.hook + '。') : '')) });
    addMemory(conv, { text: '来到' + loc.name + '：' + (loc.desc || '') + (loc.hook ? ('。' + loc.hook) : ''), weight: 0.45, kind: 'place', tick: 1, locId: loc.id });
    if (loc.hook) addMemory(conv, { text: loc.name + '的线索：' + loc.hook, weight: 0.35, kind: 'hook', tick: 1, locId: loc.id });
    if (script && script.scenes && script.scenes.length) addMemory(conv, { text: '当前剧本《' + script.title + '》第一幕：' + script.scenes[0], weight: 0.4, kind: 'fact', tick: 1, locId: loc.id });
    conv.createdAt = conv.createdAt || now(); conv.updatedAt = now();
  }
  function enterLocation(conv, w, loc) {
    conv.tick++;
    conv.locId = loc.id;
    revealAround(w, loc.id);
    var ch = charForConv(conv);
    pushLog(conv, { kind: 'narr', tick: conv.tick, text: povNarrate(conv.pov, ch, '来到' + loc.name + '。' + (loc.desc || '') + (loc.hook ? (' ' + loc.hook + '。') : '')) });
    addMemory(conv, { text: '来到' + loc.name + '：' + (loc.desc || '') + (loc.hook ? ('。' + loc.hook) : ''), weight: 0.4, kind: 'place', tick: conv.tick, locId: loc.id });
    if (loc.hook) addMemory(conv, { text: loc.name + '的线索：' + loc.hook, weight: 0.32, kind: 'hook', tick: conv.tick, locId: loc.id });
    conv.updatedAt = now();
  }
  function attemptTravel(conv, w, target) {
    if (BUSY) return false;
    if (!pluginOnConv(conv, 'map')) { toast('地图插件已关闭，不能按地点旅行。'); return false; }
    var from = locById(w, conv.locId) || locsOf(w)[0];
    var to = target; if (typeof target === 'string') to = locById(w, target) || locByName(w, target);
    if (!to) return false;
    if (!isDiscovered(w, to.id)) { toast('还没有人带你去过' + to.name + '。先在四周探索，或向人打听。'); return false; }
    if (to.id === from.id) { toast('你已经在' + to.name + '。'); return false; }
    var plan = travelPlan(w, from.id, to.id);
    if (!plan) return false;
    conv.aiOptions = null;
    var prog = 1;
    if (conv.travel && conv.travel.to === to.id) prog = conv.travel.progress + 1;
    if (prog < plan.steps) {
      conv.travel = { to: to.id, name: to.name, progress: prog, total: plan.steps, via: plan.via };
      conv.tick++; if (pluginOnConv(conv, 'time')) advanceTime(conv, 15);
      var ch = charForConv(conv);
      pushLog(conv, { kind: 'player', tick: conv.tick, text: '前往' + to.name });
      pushLog(conv, { kind: 'system', tick: conv.tick, text: '行进中：前往' + to.name + '（' + prog + '/' + plan.steps + '）。' + (plan.via ? '途经' + plan.via + '。' : '') });
      pushLog(conv, { kind: 'narr', tick: conv.tick, text: povNarrate(conv.pov, ch, '你离开' + from.name + '，沿路走向' + to.name + '。' + (plan.via ? ('路过' + plan.via + '，风里换了一种气味。') : '路比想象中更长。') + '再走一程就能到。') });
      addMemory(conv, { text: '正在前往' + to.name + '：' + (plan.via || '途中'), weight: 0.3, kind: 'place', tick: conv.tick, locId: from.id });
      conv.updatedAt = now(); save(); toast('行进中：' + prog + '/' + plan.steps); render(); return true;
    }
    conv.travel = null;
    conv.locId = to.id;
    conv.tick++;
    if (pluginOnConv(conv, 'time')) advanceTime(conv, 15);
    revealAround(w, to.id);
    var ch2 = charForConv(conv);
    pushLog(conv, { kind: 'player', tick: conv.tick, text: '前往' + to.name });
    pushLog(conv, { kind: 'system', tick: conv.tick, text: '抵达：' + to.name + '。' });
    pushLog(conv, { kind: 'narr', tick: conv.tick, text: '抵达：' + to.name + '。' + (to.desc || '') + (to.hook ? (' ' + to.hook + '。') : '') });
    addMemory(conv, { text: '来到' + to.name + '：' + (to.desc || '') + (to.hook ? ('。' + to.hook) : ''), weight: 0.4, kind: 'place', tick: conv.tick, locId: to.id });
    if (to.hook) addMemory(conv, { text: to.name + '的线索：' + to.hook, weight: 0.32, kind: 'hook', tick: conv.tick, locId: to.id });
    conv.updatedAt = now(); save(); toast('抵达：' + to.name); render(); return true;
  }
  function locByName(w, name) {
    var n = String(name || '').trim(); if (!n) return null; var out = null;
    locsOf(w).forEach(function (l) { if (!out && (l.name === n || n.indexOf(l.name) >= 0)) out = l; });
    return out;
  }
  function pluginOnConv(conv, pid) {
    if (conv.plugins && typeof conv.plugins[pid] === 'boolean') return conv.plugins[pid];
    return pluginOn(conv.worldId, pid);
  }
  function setConvPlugin(conv, pid, on) { if (!conv.plugins) conv.plugins = {}; conv.plugins[pid] = !!on; }

  /* ---------- 检定与回合 ---------- */
  function detectRule(text) {
    var t = String(text || '');
    if (/(攻击|动手|拔剑|砍|刺|踢|推倒|拽|跳|爬|撬|追|冲|闯|搬|抬|游|砸|挡|打|抓|躲|跑|翻|举|扛)/.test(t)) return { stat: 'body', name: '体质' };
    if (/(调查|检查|搜查|辨认|分析|回忆|破解|潜行|观察|端详|研究|细看|痕迹|看看|查看|窥|听|嗅|读|找)/.test(t)) return { stat: 'sanity', name: '理智' };
    if (/(说服|交涉|威胁|骗|撒谎|劝|质问|求|谈判|打听|询问|谈|问|请求|命令|招呼|喊)/.test(t)) return { stat: 'fame', name: '声望' };
    if (/(d20|检定|掷骰)/i.test(t)) return { stat: 'body', name: '体质' };
    return null;
  }
  function detectMode(text) {
    var t = String(text || '');
    if (/(优势|有利|占优|把握很大)/.test(t)) return 'advantage';
    if (/(劣势|不利|被压制|处于下风)/.test(t)) return 'disadvantage';
    return 'normal';
  }
  function localNarration(w, loc, action, check, used, conv, ch) {
    var t = '';
    if (check) {
      var modeTag = check.mode === 'advantage' ? '（优势取高）' : check.mode === 'disadvantage' ? '（劣势取低）' : '';
      t += '骰子落定：d20 ' + check.roll + (check.rolls && check.rolls.length > 1 ? ('／' + check.rolls.join('／') + modeTag) : '') + ' + ' + check.modName + ' ' + check.mod + ' = ' + check.total + '，难度 ' + check.dc + '，' + (check.ok ? '成功。' : '失败。') + ' ';
    }
    var line = scriptActiveLine(conv);
    if (line) t += '【' + brief(line, 50) + '】';
    var locs = locsOf(w);
    if (check) {
      var okLines = [
        '你把' + (loc.desc || loc.name) + '的细节重新看了一遍。' + (loc.hook || '有些东西在动。'),
        '事情比预想中顺一些。' + (loc.hook || '你握住了一个可以往下追的线头。'),
        '手比念头快半步，这一手接住了。' + (loc.hook || '')
      ];
      var failLines = [
        '事情没那么顺。' + (loc.desc || loc.name) + '里起了新的动静，你退了一步。',
        '你试着把局面拢住，但' + (loc.hook || '有什么在背后看着你') + '。',
        '迟了一拍。' + (loc.hook || '你没能抓住那点变化。')
      ];
      var arr = check.ok ? okLines : failLines;
      t += arr[hashStr(action + conv.tick) % arr.length] + ' ';
    } else {
      var neutral = [
        '你按自己的节奏行事。' + (loc.desc || loc.name) + '没有立刻回应，但风、光与人的目光都在动。',
        '你停了半步，' + (loc.hook || loc.name) + ' —— 这句话落在空气里，谁先动，谁就得多想一层。',
        '你把这句话说出口。' + (loc.desc || '') + '。周围暂时没有别的变化，但线索已经记下了。'
      ];
      t += neutral[hashStr(action + conv.tick) % neutral.length] + ' ';
    }
    if (used) t += '旧事浮上来：' + brief(used.text, 42) + '。';
    return povNarrate(conv.pov, ch, t.trim());
  }
  function buildPrompt(w, loc, conv, action, check, used, ch) {
    var voiceOn = pluginOnConv(conv, 'voice');
    var sys = [
      '你是《夜航 · 世界书》的旁白，用中文写一段沉浸式的桌面跑团旁白，只写旁白正文。',
      '遵守世界书设定与规则，不替玩家做决定，不编造与已检索记忆冲突的事实。',
      '旁白长度 80 到 180 字，句子具体，落在动作、物件和人的反应上。',
      '当前地点、时间、在场人物与检定结果都要自然融入，不要列出小说式的标题或标签。'
    ];
    if (voiceOn) sys.push('人味语感已开启：避免翻译腔、套话与排比；长短句交错，句尾落在具体的动作或物件上。');
    var script = convScript(conv);
    var bg = '【世界书】' + w.name + '\n' + w.background;
    if (w.rules) bg += '\n【世界规则】' + w.rules;
    var facts = (w.facts || []).concat(conv.facts || []);
    if (facts.length) bg += '\n【已知事实】' + facts.slice(-8).join('；');
    if (script) {
      bg += '\n【当前剧本】《' + script.title + '》' + (script.pitch ? '：' + script.pitch : '');
      var line = scriptActiveLine(conv); if (line) bg += '\n【当前一幕】' + line;
      if (script.hooks && script.hooks.length) bg += '\n【钩子】' + script.hooks.join('；');
    }
    var inv = (conv.inventory || []).map(function (it) { return it.name + (it.note ? '（' + it.note + '）' : ''); });
    var body = '【地点】' + loc.name + (loc.desc ? '：' + loc.desc : '') + (loc.hook ? '；钩子：' + loc.hook : '');
    if (pluginOnConv(conv, 'time')) body += '\n【时间】' + timeLabel(conv);
    body += '\n【叙述视角】' + povName(conv.pov);
    body += '\n【角色】' + ch.name + '（' + ch.role + '），体质 ' + conv.stats.body + '／理智 ' + conv.stats.sanity + '／声望 ' + conv.stats.fame;
    if (inv.length) body += '\n【物品】' + inv.join('、');
    var recent = (conv.memories || []).filter(function (m) { return !m.archived; }).slice(-6).map(function (m) { return '· ' + m.text; });
    if (recent.length) body += '\n【最近记忆】\n' + recent.join('\n');
    var user = '【玩家行动】' + action;
    if (check) {
      user += '\n【检定】' + check.label + (check.mode === 'advantage' ? '（优势）' : check.mode === 'disadvantage' ? '（劣势）' : '') + '：d20=' + check.roll + (check.rolls && check.rolls.length > 1 ? '（骰面 ' + check.rolls.join('、') + '）' : '') + ' + ' + check.modName + '=' + check.mod + '，合计 ' + check.total + '，难度 ' + check.dc + '，' + (check.ok ? '成功' : '失败') + (check.nat20 ? '（自然 20）' : check.nat1 ? '（自然 1）' : '');
    }
    if (used) user += '\n【可能被想起的旧事】' + used.text;
    user += '\n请只写旁白正文，80 到 180 字。';
    return { system: sys.join('\n') + '\n' + bg, user: body + '\n\n' + user };
  }
  function humanizeText(text) {
    var t = String(text || '').trim(); if (!t) return '';
    t = t.replace(/仿佛/g, '像').replace(/不禁/g, '').replace(/这一刻/g, '此时').replace(/似乎/g, '像是').replace(/缓缓/g, '慢慢');
    t = t.replace(/总而言之[，,]?/g, '').replace(/综上所述[，,]?/g, '').replace(/不难发现[，,]?/g, '');
    t = t.replace(/[ \t]+\n/g, '\n').replace(/\n{3,}/g, '\n\n').replace(/[，,]\s*([。！？])/g, '$1').trim();
    if (t.length > 0 && !/[。！？…」』”]$/.test(t)) t += '。';
    return t;
  }
  function onlineReady() { return !!(S.settings && S.settings.apiKey && window.NightNative && typeof window.NightNative.chat === 'function'); }
  function streamChat(opts) {
    var id = 'cb-' + (++CB_SEQ) + '-' + Date.now();
    STREAMS[id] = { onDelta: opts.onDelta, onDone: opts.onDone };
    try { window.NightNative.chat(opts.apiKey, opts.baseUrl, opts.model, opts.system, opts.user, id); }
    catch (e) { delete STREAMS[id]; if (opts.onDone) opts.onDone(false, ''); }
  }
  window.__nvDelta = function (id, piece) { var s = STREAMS[id]; if (s && s.onDelta) s.onDelta(String(piece == null ? '' : piece)); };
  window.__nvDone = function (id, ok, text) { var s = STREAMS[id]; if (!s) return; delete STREAMS[id]; if (s.onDone) s.onDone(!!ok, String(text == null ? '' : text)); };

  function advanceScriptIfNeeded(conv, text) {
    var s = convScript(conv); if (!s || !s.scenes || s.scenes.length < 2) return;
    var cur = s.scenes[Math.min(conv.act || 0, s.scenes.length - 1)];
    var m = String(cur).match(/^([^：:]+)[：:]/);
    var loc = locById(composeWorld(conv), conv.locId);
    if ((m && loc && loc.name && m[1] === loc.name) || conv.tick >= ((conv.act || 0) + 1) * 4) {
      if ((conv.act || 0) < s.scenes.length - 1) { conv.act = (conv.act || 0) + 1; }
    }
  }
  function runTurn(convId, text) {
    if (BUSY) return;
    text = String(text || '').trim(); if (!text) { toast('先写下你要做什么。'); return; }
    var conv = S.conversations[convId]; if (!conv) return;
    var w = composeWorld(conv); if (!w) return;
    ensureConvStarted(conv, w);
    conv.aiOptions = null;
    revealForText(w, text);
    var loc = locById(w, conv.locId) || locsOf(w)[0];
    var ch = charForConv(conv);
    if (!conv.stats) conv.stats = { body: ch.body, sanity: ch.sanity, fame: ch.fame };
    var travel = parseTravelIntent(text);
    if (travel) {
      var target = locByName(w, travel);
      if (target) {
        var okTravel = attemptTravel(conv, w, target);
        if (okTravel) return;
      }
    }
    var turn = ++conv.tick;
    if (pluginOnConv(conv, 'time')) advanceTime(conv, 10);
    advanceScriptIfNeeded(conv, text);
    pushLog(conv, { kind: 'player', text: text, tick: turn });
    addMemory(conv, { text: '在' + loc.name + '，你说：' + brief(text, 60), weight: 0.35, kind: 'action', tick: turn, locId: loc.id });
    var recalled = recallMemories(conv, text, 3, turn);
    var rule = detectRule(text), mode = detectMode(text), check = null;
    if (rule) {
      var dc = /(极难|不可能)/.test(text) ? 16 : /(困难|危险|强行|硬闯|拼命|冒险)/.test(text) ? 13 : 10;
      var rolls = [1 + Math.floor(Math.random() * 20)];
      if (mode !== 'normal') rolls.push(1 + Math.floor(Math.random() * 20));
      var roll = mode === 'advantage' ? Math.max.apply(null, rolls) : mode === 'disadvantage' ? Math.min.apply(null, rolls) : rolls[0];
      var mod = Number(conv.stats[rule.stat] || 0); var total = roll + mod;
      var nat20 = roll === 20, nat1 = roll === 1; var ok = total >= dc; if (nat20) ok = true; if (nat1) ok = false;
      check = { label: rule.name + '检定', stat: rule.stat, modName: rule.name, mod: mod, dc: dc, roll: roll, rolls: rolls, mode: mode, total: total, ok: ok, nat20: nat20, nat1: nat1 };
      pushLog(conv, { kind: 'dice', tick: turn, roll: roll, rolls: rolls, mode: mode, mod: mod, modName: rule.name, dc: dc, total: total, ok: ok, nat20: nat20, nat1: nat1 });
      conv.rollView = { value: roll, label: rule.name + '检定 · ' + (ok ? '成功' : '失败'), formula: 'd20 ' + roll + ' + ' + rule.name + ' ' + mod + ' = ' + total + ' · 难度 ' + dc, note: mode === 'advantage' ? '优势：取两次中的高值' : mode === 'disadvantage' ? '劣势：取两次中的低值' : '' };
      conv.rollSeq = (conv.rollSeq || 0) + 1;
      addMemory(conv, { text: rule.name + '检定' + (mode === 'advantage' ? '（优势）' : mode === 'disadvantage' ? '（劣势）' : '') + '：d20=' + roll + '，' + rule.name + '=' + mod + '，合计 ' + total + '，难度 ' + dc + '，' + (ok ? '成功' : '失败'), weight: 0.26, kind: 'dice', tick: turn, locId: loc.id });
      if (!ok) {
        conv.stats[rule.stat] = Math.max(0, Number(conv.stats[rule.stat] || 0) - 1);
        if (rule.stat === 'body' && conv.stats.body <= 0) { conv.downed = true; pushLog(conv, { kind: 'system', tick: turn, text: '体质归零：你倒下了。先休整，再继续。' }); }
        if (nat1) conv.stats.fame = Math.max(0, Number(conv.stats.fame || 0) - 1);
      } else if (nat20) { conv.stats[rule.stat] = Math.min(10, Number(conv.stats[rule.stat] || 0) + 1); }
    }
    var used = recalled.length ? recalled[0] : null;
    if (used) { var wt = Number(used.weight || 0.3); used.weight = Math.min(1, wt + 0.08 * (1 - wt)); used.recalls = (used.recalls || 0) + 1; used.lastRecalled = turn; }
    var fallback = localNarration(w, loc, text, check, used, conv, ch);
    conv.updatedAt = now(); save();
    if (onlineReady()) {
      BUSY = true;
      var entry = pushLog(conv, { kind: 'narr', text: '', pending: true, tick: turn });
      save(); render();
      var prompt = buildPrompt(w, loc, conv, text, check, used, ch);
      var acc = '';
      streamChat({
        apiKey: S.settings.apiKey, baseUrl: S.settings.baseUrl, model: S.settings.model,
        system: prompt.system, user: prompt.user,
        onDelta: function (piece) { acc += piece; var node = document.querySelector('[data-eid="' + entry.id + '"] .narr-text'); if (node) { node.textContent = acc; var lg = $('#log'); if (lg) lg.scrollTop = lg.scrollHeight; } },
        onDone: function (ok, full) {
          var got = String(full || acc || '').trim();
          if (ok && got && pluginOnConv(conv, 'voice')) { try { var polished = humanizeText(got); if (polished && polished.length >= Math.min(20, got.length)) got = polished; } catch (e) {} }
          entry.text = (ok && got) ? got : fallback; entry.pending = false;
          addMemory(conv, { text: entry.text, weight: 0.3, kind: 'note', tick: turn, locId: loc.id });
          conv.updatedAt = now(); save(); BUSY = false;
          if (!ok || !got) toast('在线叙事没有返回，已按本地规则继续。');
          render();
          generateSceneOptions(conv, w, loc, ch);
        }
      });
      return;
    }
    pushLog(conv, { kind: 'narr', text: fallback, tick: turn });
    addMemory(conv, { text: fallback, weight: 0.3, kind: 'note', tick: turn, locId: loc.id });
    conv.updatedAt = now();
    save(); render();
  }
  function parseTravelIntent(text) {
    var t = String(text || '').trim();
    var m = t.match(/(?:前往|去往|走向|走向|走向|动身去|动身前往|去|赶往|走到|回到)\s*([^，。；！？\s]{2,12})/);
    if (!m) return '';
    return m[1].replace(/[吧啊呀。！？]+$/, '');
  }
  function submitAction(convId) {
    if (BUSY) return;
    var input = $('#action-input'); if (!input) return;
    var text = input.value.trim(); if (!text) { toast('先写下你要做什么。'); input.focus(); return; }
    input.value = ''; S.ui.sceneTab = '现场'; runTurn(convId, text);
  }
  function restScene(convId) {
    var conv = S.conversations[convId]; if (!conv) return;
    if (!conv.downed) { toast('只有倒下后才需要休整：不会凭空恢复属性。'); return; }
    conv.stats.body = Math.min(10, conv.stats.body + 3); conv.stats.sanity = Math.min(10, conv.stats.sanity + 1);
    conv.downed = false;
    conv.tick++; if (pluginOnConv(conv, 'time')) advanceTime(conv, 30);
    pushLog(conv, { kind: 'system', tick: conv.tick, text: '你停下来休整了一阵：体质 ' + conv.stats.body + '，理智 ' + conv.stats.sanity + '。' });
    pushLog(conv, { kind: 'narr', tick: conv.tick, text: '你把呼吸放缓，检查了身上的伤。又过了一会儿，才重新站起来。' });
    conv.updatedAt = now(); save(); render();
  }

  /* ---------- 单框创作：AI 拆分 + 本地兜底 ---------- */
  function cleanJsonText(s) {
    var t = String(s || '').trim();
    t = t.replace(/^```(?:json)?\s*/i, '').replace(/```\s*$/i, '').trim();
    var a = t.indexOf('{'), b = t.lastIndexOf('}');
    if (a >= 0 && b > a) t = t.slice(a, b + 1);
    try { return JSON.parse(t); } catch (e) { return null; }
  }
  function aiSplit(kind, text, cb) {
    if (!onlineReady()) { cb(null); return; }
    var schema = kind === 'script'
      ? '{"title":"剧本名","level":"1–3 级","players":"1–4 人","length":"3 次聚会","pitch":"一段梗概","scenes":["第一幕：...","第二幕：..."],"hooks":["钩子1","钩子2"],"reward":"报酬"}'
      : kind === 'char'
        ? '{"name":"姓名","role":"身份","desc":"一句话简介","gear":"装备","quote":"口头禅","body":8,"sanity":8,"fame":2}'
        : '{"name":"世界书名","background":"背景与氛围","rules":"世界的魔法浓度、法则与禁忌，每条一行","locations":["地名|描述|钩子"],"legends":["传说或历史一条","..."]}';
    var kindName = kind === 'world' ? '主世界书' : kind === 'dlc' ? 'DLC 世界书（只追加新地点、新规则、新传说，不重写主书）' : kind === 'script' ? '剧本' : '角色';
    var system = '你是《夜航 · 世界书》的内容拆分助手。把用户写的一段中文原文拆成' + kindName + '的字段，只输出一个严格合法的 JSON 对象，不要 markdown 代码块，不要多余解释。字段结构：' + schema + '。原文里没有的内容可以留空或用合理的简短补全，但不要丢掉原文的事实。';
    var user = '请拆分下面这段原文：\n' + String(text || '').slice(0, 4000);
    var acc = '';
    streamChat({ apiKey: S.settings.apiKey, baseUrl: S.settings.baseUrl, model: S.settings.model, system: system, user: user,
      onDelta: function (piece) { acc += piece; },
      onDone: function (ok, full) {
        var got = String(full || acc || '').trim();
        var data = ok ? cleanJsonText(got) : null;
        if (data) { try { cb(data); return; } catch (e) {} }
        cb(null);
      }
    });
  }
  function parseLocLine(line) {
    var t = String(line || '').trim().replace(/^[-·•*]\s*/, '').replace(/^\d+[.、]\s*/, '');
    if (!t) return null;
    var parts = t.split(/[|｜]/).map(function (x) { return x.trim(); });
    if (parts.length >= 2) return { name: parts[0].slice(0, 30), desc: (parts[1] || '').slice(0, 200), hook: (parts[2] || '').slice(0, 200) };
    var m = t.match(/^([^：:]{2,16})[：:](.+)$/);
    if (m) {
      var rest = m[2]; var hook = ''; var hm = rest.split(/[；;]/);
      var desc = hm[0]; if (hm[1]) hook = hm[1];
      return { name: m[1].slice(0, 30), desc: desc.slice(0, 200), hook: hook.slice(0, 200) };
    }
    return null;
  }
  function parseWorldDraft(text, fallbackName) {
    var lines = splitLines(text);
    var d = { kind: 'world', name: '', background: '', rules: '', locations: [], legends: [], history: [], rumors: [], mapText: '' };
    if (!lines.length) return d;
    var first = lines[0];
    var mName = String(text).match(/《([^》]{1,30})》/);
    var idx = 0;
    if (mName) d.name = mName[1];
    else if (first.length <= 24 && !/[。！？；]/.test(first) && !/^[【\[]/.test(first)) { d.name = first; idx = 1; }
    if (!d.name) d.name = fallbackName || brief(lines[0], 14);
    var sec = 'bg'; var bg = []; var rules = []; var legends = []; var history = []; var rumors = [];
    for (var i = idx; i < lines.length; i++) {
      var line = lines[i];
      var clean = line.replace(/^[【\[]([^】\]]+)[】\]]\s*/, function (_, k) { sec = ''; return '@@' + k; });
      if (clean.charAt(0) === '@@') { var key = clean.slice(2); sec = /规则|法则|魔法/.test(key) ? 'rules' : /地点|地图/.test(key) ? 'loc' : /传说|历史/.test(key) ? 'legend' : /传闻/.test(key) ? 'rumor' : 'bg'; line = ''; continue; }
      if (/^(世界书|世界名称|书名|标题)[：:]/.test(line)) { if (!d.name || d.name === fallbackName) d.name = line.replace(/^[^：:]+[：:]/, '').trim().slice(0, 40); continue; }
      if (/^(背景|简介|世界观)[：:]/.test(line)) { sec = 'bg'; bg.push(line.replace(/^[^：:]+[：:]/, '').trim()); continue; }
      if (/^(规则|法则|规律)[：:]/.test(line)) { sec = 'rules'; rules.push(line.replace(/^[^：:]+[：:]/, '').trim()); continue; }
      if (/^(地点|地点列表)[：:]/.test(line)) { sec = 'loc'; line = line.replace(/^[^：:]+[：:]/, '').trim(); if (!line) continue; }
      if (/^(传说|历史)[：:]/.test(line)) { sec = 'legend'; legends.push(line.replace(/^[^：:]+[：:]/, '').trim()); continue; }
      if (/^(传闻|流言)[：:]/.test(line)) { sec = 'rumor'; rumors.push(line.replace(/^[^：:]+[：:]/, '').trim()); continue; }
      if (/^(地图)[：:]/.test(line)) { d.mapText = line.replace(/^[^：:]+[：:]/, '').trim(); continue; }
      if (sec === 'loc' || /[|｜]/.test(line)) { var loc = parseLocLine(line); if (loc) { d.locations.push(loc); continue; } }
      if (sec === 'rules') { rules.push(line); continue; }
      if (sec === 'legend') { legends.push(line); continue; }
      if (sec === 'rumor') { rumors.push(line); continue; }
      bg.push(line);
    }
    if (!bg.length && !rules.length && !d.locations.length) bg = lines.slice(idx);
    d.background = bg.join('\n').trim(); d.rules = rules.join('\n').trim();
    d.legends = legends.filter(Boolean); d.history = history; d.rumors = rumors.filter(Boolean);
    d.locations = uniqueBy(d.locations, function (l) { return l.name; });
    return d;
  }
  function parseScriptDraft(text, worldId) {
    var lines = splitLines(text);
    var d = { title: '', level: '1–3 级', players: '1–4 人', length: '3 次聚会', pitch: '', scenes: [], hooks: [], reward: '' };
    if (!lines.length) { d.title = '未命名剧本'; return d; }
    var m = String(text).match(/《([^》]{1,30})》/);
    var start = 0;
    if (m) d.title = m[1];
    else if (lines[0].length <= 26 && !/[。！？]/.test(lines[0])) { d.title = lines[0]; start = 1; }
    var sec = 'pitch'; var pitch = [];
    for (var i = start; i < lines.length; i++) {
      var line = lines[i];
      if (/^(第?[0-9一二三四五六七八九十]+[幕场章节]|场景[：:]|幕[：:])/.test(line)) { sec = 'scenes'; if (!/^第?[0-9一二三四五六七八九十]+[幕场章节]/.test(line)) line = line.replace(/^[^：:]+[：:]/, ''); d.scenes.push(line); continue; }
      if (/^(钩子|线索|引子)[：:]/.test(line)) { sec = 'hooks'; line = line.replace(/^[^：:]+[：:]/, ''); if (line) d.hooks.push(line); continue; }
      if (/^(报酬|奖励|结局)[：:]/.test(line)) { sec = 'reward'; d.reward = line.replace(/^[^：:]+[：:]/, '').trim(); continue; }
      if (/^(梗概|简介|引言)[：:]/.test(line)) { sec = 'pitch'; pitch.push(line.replace(/^[^：:]+[：:]/, '').trim()); continue; }
      if (sec === 'scenes' && /^[-·•*]/.test(line)) { d.scenes.push(line.replace(/^[-·•*]\s*/, '')); continue; }
      if (sec === 'hooks' && /^[-·•*]/.test(line)) { d.hooks.push(line.replace(/^[-·•*]\s*/, '')); continue; }
      if (sec === 'scenes') { d.scenes.push(line); continue; }
      if (sec === 'hooks') { d.hooks.push(line); continue; }
      if (sec === 'reward') { d.reward += ' ' + line; continue; }
      pitch.push(line);
    }
    if (!d.title) d.title = brief(pitch[0] || '未命名剧本', 14);
    d.pitch = pitch.join('\n').trim().slice(0, 600);
    d.scenes = uniqText(d.scenes).slice(0, 6); d.hooks = uniqText(d.hooks).slice(0, 6);
    var ml = String(text).match(/(\d+\s*[–\-~至]\s*\d+\s*级)/); if (ml) d.level = ml[1];
    var mp = String(text).match(/(\d+\s*[–\-~至]\s*\d+\s*人)/); if (mp) d.players = mp[1];
    return d;
  }
  function parseCharDraft(text) {
    var lines = splitLines(text);
    var c = { name: '', role: '无籍旅人', desc: '', gear: '', quote: '', body: 8, sanity: 8, fame: 2 };
    if (!lines.length) { c.name = '无名旅人'; return c; }
    var used = {};
    lines.forEach(function (line, i) {
      var m;
      if ((m = line.match(/^(?:姓名|名字|名称)[：:]\s*(.+)$/))) { c.name = m[1].trim(); used[i] = true; return; }
      if ((m = line.match(/^(?:身份|职业|角色|定位)[：:]\s*(.+)$/))) { c.role = m[1].trim(); used[i] = true; return; }
      if ((m = line.match(/^(?:简介|描述|背景|一句话)[：:]\s*(.+)$/))) { c.desc = m[1].trim(); used[i] = true; return; }
      if ((m = line.match(/^(?:装备|携带|物品|武器)[：:]\s*(.+)$/))) { c.gear = m[1].trim(); used[i] = true; return; }
      if ((m = line.match(/^(?:口头禅|名言|台词)[：:]\s*(.+)$/))) { c.quote = m[1].trim(); used[i] = true; return; }
      if ((m = line.match(/体质[：:]?\s*(\d+)/))) { c.body = clampInt(m[1], 1, 10, 8); used[i] = true; }
      if ((m = line.match(/理智[：:]?\s*(\d+)/))) { c.sanity = clampInt(m[1], 1, 10, 8); used[i] = true; }
      if ((m = line.match(/声望[：:]?\s*(\d+)/))) { c.fame = clampInt(m[1], 1, 10, 2); used[i] = true; }
    });
    var rest = lines.filter(function (l, i) { return !used[i] && l; });
    if (!c.name) {
      var first = rest.shift() || '';
      if (first.length <= 16) c.name = first;
      else { c.desc = c.desc || first; c.name = '无名旅人'; }
    }
    if (!c.desc && rest.length) c.desc = rest.slice(0, 2).join(' ');
    var qm = String(text).match(/[「『“"]([^」』”"]{2,60})[」』”"]/); if (qm && !c.quote) c.quote = qm[1];
    if (!c.name) c.name = '无名旅人';
    return c;
  }
  function draftFromAI(kind, data, fallbackText) {
    if (!data) return null;
    if (kind === 'world' || kind === 'dlc') {
      var d = parseWorldDraft(fallbackText || '', '');
      var locs = [];
      if (Array.isArray(data.locations)) {
        data.locations.forEach(function (x) {
          if (typeof x === 'string') { var l = parseLocLine(x); if (l) locs.push(l); }
          else if (x && typeof x === 'object') locs.push({ name: String(x.name || '地点').slice(0, 30), desc: String(x.desc || x.description || '').slice(0, 200), hook: String(x.hook || '').slice(0, 200) });
        });
      }
      return { kind: kind, name: String(data.name || d.name || '未命名世界').slice(0, 40), background: String(data.background || d.background || '').slice(0, 4000), rules: typeof data.rules === 'string' ? data.rules.slice(0, 2000) : Array.isArray(data.rules) ? data.rules.join('\n') : (d.rules || ''), locations: locs.length ? locs : d.locations, legends: Array.isArray(data.legends) ? data.legends.map(String) : d.legends, mapText: String(data.mapText || data.map || d.mapText || '') };
    }
    if (kind === 'script') {
      var sd = parseScriptDraft(fallbackText || '', '');
      return { title: String(data.title || sd.title || '未命名剧本').slice(0, 40), level: String(data.level || sd.level).slice(0, 24), players: String(data.players || sd.players).slice(0, 24), length: String(data.length || sd.length).slice(0, 24), pitch: String(data.pitch || sd.pitch || '').slice(0, 600), scenes: Array.isArray(data.scenes) ? uniqText(data.scenes.map(String)).slice(0, 6) : sd.scenes, hooks: Array.isArray(data.hooks) ? uniqText(data.hooks.map(String)).slice(0, 6) : sd.hooks, reward: String(data.reward || sd.reward || '').slice(0, 160), permissions: { custom_opening: true, custom_characters: true, dlc_scripts: true, pov_switch: true } };
    }
    var cd = parseCharDraft(fallbackText || '');
    var col = COLORS[hashStr(String(data.name || cd.name)) % COLORS.length];
    return { name: String(data.name || cd.name || '无名旅人').slice(0, 20), role: String(data.role || cd.role).slice(0, 24), desc: String(data.desc || cd.desc || '').slice(0, 200), gear: String(data.gear || cd.gear || '').slice(0, 160), quote: String(data.quote || cd.quote || '').slice(0, 120), body: clampInt(data.body, 1, 10, cd.body), sanity: clampInt(data.sanity, 1, 10, cd.sanity), fame: clampInt(data.fame, 1, 10, cd.fame), color: safeColor(data.color || cd.color || col.value) };
  }
  function splitDraft(kind, text, fallbackName, done) {
    DRAFT = null;
    if (onlineReady()) {
      BUSY = true; toast('AI 正在拆分，请稍候…');
      aiSplit(kind, text, function (data) {
        BUSY = false;
        var d = data ? draftFromAI(kind, data, text) : null;
        var usedAI = !!d;
        if (!d) { d = kind === 'script' ? parseScriptDraft(text) : kind === 'char' ? parseCharDraft(text) : parseWorldDraft(text, fallbackName); d.kind = kind; }
        DRAFT = d; S.ui._aiDraft = usedAI; save(); done(usedAI);
      });
      return;
    }
    var d2 = kind === 'script' ? parseScriptDraft(text) : kind === 'char' ? parseCharDraft(text) : parseWorldDraft(text, fallbackName);
    d2.kind = kind; DRAFT = d2; S.ui._aiDraft = false; save(); done(false);
  }
  function auditWorld(w) {
    var issues = [];
    if (!w.name || w.name.length < 2) issues.push({ level: 'high', title: '缺少书名', detail: '世界书至少要有一个名字。' });
    if (!w.background || w.background.length < 20) issues.push({ level: 'medium', title: '背景太短', detail: '补几句时代、地貌、谁在掌权，让引擎知道这是个什么地方。' });
    if (!w.rules) issues.push({ level: 'low', title: '没写规则', detail: '可以空着用核心 D20；写上魔法浓度与禁忌，场景里的判定会更有依据。' });
    var locNames = {}; var dup = [];
    locsOf(w).forEach(function (l) { if (locNames[l.name]) dup.push(l.name); locNames[l.name] = true; });
    if (dup.length) issues.push({ level: 'medium', title: '地点重名', detail: '重复的地点：' + dup.join('、') + '。' });
    if (locsOf(w).length === 1 && locsOf(w)[0].id === 'start') issues.push({ level: 'low', title: '还没有地点', detail: '地点可以留空，第一回合会由叙事 AI 替你定下第一处地名。' });
    return issues;
  }
  function buildWorldFromDraft(d, kind, parentId) {
    var w = normWorld({
      id: kind === 'dlc' ? uid('dlc') : uid('wo'),
      kind: kind === 'dlc' ? 'dlc' : 'main', dlc_parent: kind === 'dlc' ? parentId : '',
      name: d.name || '未命名世界', background: d.background || '', rules: d.rules || '',
      locations: (d.locations || []).map(function (l) { return { id: uid('loc'), name: l.name, desc: l.desc, hook: l.hook }; }),
      legends: d.legends || [], history: d.history || [], factions: d.factions || [], rumors: d.rumors || [],
      tags: [], difficulty: '中', author: S.profile.name || '旅人', createdAt: now(), updatedAt: now(),
      review: { engine: 'local', flagged: false, issues: [] }
    }, '');
    if (!w.locations.length) w.locations = [placeholderLoc()];
    w.map = buildVectorMap(w, [locsOf(w)[0].id]);
    return w;
  }
  function publishWorldDraft(d, kind, parentId) {
    if (kind === 'dlc' && (!parentId || !S.worlds[parentId])) { toast('先选一本主世界书，DLC 必须挂在主书下面。'); return null; }
    var w = buildWorldFromDraft(d, kind, parentId);
    var issues = auditWorld(w);
    var high = issues.filter(function (i) { return i.level === 'high'; });
    if (high.length) { toast(high[0].title + '：' + high[0].detail); return null; }
    w.review = { engine: S.ui._aiDraft ? 'ai' : 'local', flagged: issues.some(function (i) { return i.level === 'high' || i.level === 'medium'; }), issues: issues };
    S.worlds[w.id] = w; pairs(w.id); save();
    DRAFT = null; S.ui._aiDraft = false;
    toast('已发布《' + w.name + '》' + (kind === 'dlc' ? '（DLC 世界书）' : ''));
    return w;
  }
  function saveScriptDraft(d, worldId, aiCheck) {
    if (!worldId || !S.worlds[worldId]) { toast('先选一本父世界书。'); return null; }
    var s = normScript({
      id: uid('scr'), worldId: worldId, title: d.title || '未命名剧本', level: d.level, players: d.players, length: d.length,
      pitch: d.pitch, scenes: d.scenes, hooks: d.hooks, reward: d.reward, permissions: d.permissions,
      dlcWorlds: d.dlcWorlds || [], aiCheck: !!aiCheck, author: S.profile.name || '旅人', createdAt: now()
    }, S, 0);
    S.scripts.push(s); save(); DRAFT = null; toast('已保存剧本《' + s.title + '》'); return s;
  }
  function saveCharDraft(d) {
    var c = normChar(d, S.chars.length); S.chars.push(c); S.currentCharId = c.id; save(); DRAFT = null; toast('已保存角色「' + c.name + '」'); return c;
  }
  function defaultScriptPermissions() { return { custom_opening: true, custom_characters: true, dlc_scripts: true, pov_switch: true }; }

  /* ---------- 通用渲染辅助 ---------- */
  function worldCard(w) {
    var isDlc = w.kind === 'dlc';
    var dlcs = isDlc ? [] : dlcsOf(w.id);
    var scripts = scriptsFor(w.id);
    var convs = convsOfWorld(w.id);
    var parent = isDlc && S.worlds[w.dlc_parent] ? S.worlds[w.dlc_parent] : null;
    var chips = '';
    if (isDlc) chips += '<span class="chip coral">DLC · ' + esc(parent ? parent.name : '世界书补丁') + '</span>';
    chips += '<span class="chip">' + locsOf(w).length + ' 地点</span>';
    if (scripts.length) chips += '<span class="chip">' + scripts.length + ' 剧本</span>';
    if (dlcs.length) chips += '<span class="chip">' + dlcs.length + ' DLC</span>';
    if (convs.length) chips += '<span class="chip">' + convs.length + ' 对话</span>';
    chips += '<span class="chip">难度 ' + esc(w.difficulty || '中') + '</span>';
    return '<article class="panel world-card">' +
      '<div class="brief">' +
        '<div class="eyebrow">' + (isDlc ? 'WORLD DLC / 世界书补丁' : 'WORLD FILE / 世界书') + ' · ' + esc(w.author || '旅人') + '</div>' +
        '<h3>' + esc(w.name) + '</h3>' +
        '<p>' + esc(brief(w.subtitle || w.background, 110)) + '</p>' +
        '<div class="chips">' + chips + '</div>' +
        '<div class="btn-row"><a class="btn primary" href="#/world/' + enc(w.id) + '">翻开这本书 →</a>' +
        (isDlc ? '' : '<a class="btn" href="#/dialogue/' + enc(w.id) + '">开启对话</a>') + '</div>' +
      '</div></article>';
  }

  function emptyShelfHtml() {
    return '<div class="panel empty"><div class="eyebrow">THE FIRST SHELF / 第一本书</div>' +
      '<h3>书架上还没有书，正好由你来写第一本。</h3>' +
      '<p>引擎已经装好：主世界书、DLC 世界书、剧本、D20 判定、角色卡与事件记忆都在。写一个地方，带一个人走进去；关掉程序再回来，他们仍然记得。</p>' +
      '<div class="btn-row"><a class="btn primary big cta" href="#/create"><span class="cta-zh">写第一本世界书</span><span class="cta-en">Create a World</span></a><a class="btn cta" href="#/tutorial"><span class="cta-zh">打开新手教程</span><span class="cta-en">First Steps</span></a></div></div>';
  }

  function pageHome() {
    var mains = mainWorlds(); var st = stats();
    var hero = '<section class="panel hero">' +
      '<div class="hero-copy">' +
        '<div class="kicker-row"><span class="eyebrow">A LIBRARY OF IMAGINED WORLDS</span></div>' +
        '<h1 class="display">挑一本书，<span class="coral">再走进去。</span><span class="underline"></span></h1>' +
        '<p class="lead">这不是一间聊天室，而是一座有年表、有势力、有规矩的藏书楼。每一本书都是一个能走进去的世界：主世界书、DLC 补丁、剧本与角色，最后写进每一场互不干扰的对话存档。</p>' +
        '<div class="btn-row">' + (mains.length ? '<a class="btn primary big cta" href="#/dialogue"><span class="cta-zh">继续一场对话</span><span class="cta-en">Continue the Story</span></a><a class="btn big cta" href="#/worlds"><span class="cta-zh">逛逛书架</span><span class="cta-en">Browse the Shelves</span></a>' : '<a class="btn primary big cta" href="#/create"><span class="cta-zh">写第一本世界书</span><span class="cta-en">Create a World</span></a><a class="btn big cta" href="#/tutorial"><span class="cta-zh">打开新手教程</span><span class="cta-en">First Steps</span></a>') + '</div>' +
      '</div>' +
      '<div class="hero-art ledger">' +
        '<div class="stat-box">' +
          '<div class="stat-row"><span class="k">WORLDS / 世界</span><span class="v">' + pad(st.worlds) + '</span></div>' +
          '<div class="stat-row"><span class="k">DLC / 世界书补丁</span><span class="v">' + pad(st.dlc) + '</span></div>' +
          '<div class="stat-row"><span class="k">DIALOGUES / 对话</span><span class="v">' + pad(st.convs) + '</span></div>' +
          '<div class="stat-row"><span class="k">PLUGINS / 插件</span><span class="v">' + pad(PLUGINS.length) + '</span></div>' +
          '<div class="stat-row"><span class="k">ENGINE / 引擎</span><span class="v">V' + APP_VERSION + '</span></div>' +
          '<div class="stat-note">先挑世界，再挑身份。每一本书都从第一页开始，你写下的每一句，都会留在书脊里。</div>' +
        '</div>' +
      '</div></section>';
    var steps = '<div class="steps-strip"><span class="lbl">怎么开始</span><span><b>01</b>写一本主世界书</span><span><b>02</b>做一张角色卡</span><span><b>03</b>开一场对话，走进去</span></div>';
    var html = hero + steps;
    if (mains.length) {
      html += '<div class="section-head"><div class="left"><span class="section-title">01 — WORLD SELECT / 书架</span><span>' + st.worlds + ' 本已开放</span></div><a class="btn small" href="#/worlds">查看全部 →</a></div>';
      html += '<div class="world-list">' + mains.slice(0, 3).map(worldCard).join('') + '</div>';
      var convs = convList().slice(0, 4);
      if (convs.length) {
        html += '<div class="section-head"><div class="left"><span class="section-title">RECENT DIALOGUES / 最近对话</span></div><a class="btn small" href="#/dialogue">全部对话 →</a></div>';
        html += '<div class="panel panel-pad">' + convs.map(function (c) {
          var w = S.worlds[c.worldId];
          return '<div class="review-details" style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;padding:8px 0;border-bottom:1px dashed rgba(176,138,79,.25)"><div><b>' + esc(c.title) + '</b><div class="hint">' + esc(w ? w.name : '世界') + ' · 第 ' + c.tick + ' 回合 · ' + esc(timeLabel(c)) + '</div></div><a class="btn small" href="#/scene/' + enc(c.id) + '">继续 →</a></div>';
        }).join('') + '</div>';
      }
    } else {
      html += '<div class="section-head"><div class="left"><span class="section-title">THE FIRST SHELF / 第一本书</span></div></div>' + emptyShelfHtml();
    }
    html += '<div class="features">' +
      '<article class="panel feature"><div class="body"><h4>主世界书 + DLC</h4><p>主书写舞台，DLC 是增量补丁：只追加新地点、新规则、新传说，主书优先。</p></div></article>' +
      '<article class="panel feature"><div class="body"><h4>剧本与对话</h4><p>剧本给开局、三幕与钩子；每场对话独立存档，同一本书可以开任意多场。</p></div></article>' +
      '<article class="panel feature"><div class="body"><h4>多层地图与时间</h4><p>地形、气候、政区、路线四层向量图；每回合 +10 分钟，旅行 +15 分钟，30 天换季。</p></div></article>' +
      '</div>';
    return html;
  }

  function pageWorlds() {
    var mains = mainWorlds(); var dlcs = dlcList();
    var html = '<div class="section-head"><div class="left"><span class="section-title">WORLD SHELF / 书架</span><h2>挑一本书，走进去</h2></div><a class="btn primary" href="#/create">＋ 写一本世界书</a></div>';
    html += '<div class="hint" style="margin-bottom:12px">主世界书是舞台；DLC 世界书挂在主书下面，以增量补丁的方式补地点、规则与传说。规则不是独立的页面，它写在每本世界书的「规矩」里。</div>';
    if (!mains.length) html += emptyShelfHtml();
    else html += '<div class="world-list">' + mains.map(worldCard).join('') + '</div>';
    if (dlcs.length) {
      html += '<div class="section-head"><div class="left"><span class="section-title">DLC / 世界书补丁</span><span>' + dlcs.length + ' 本</span></div></div>';
      html += '<div class="world-list">' + dlcs.map(worldCard).join('') + '</div>';
    }
    return html;
  }

  function scriptPermText(s) {
    var p = s.permissions || {};
    var arr = [];
    arr.push(p.custom_opening === false ? '固定开局' : '可自定义开局');
    arr.push(p.custom_characters === false ? '固定人物' : '可自建人物');
    arr.push(p.dlc_scripts === false ? '不可加 DLC 剧本' : '可加 DLC 剧本');
    arr.push(p.pov_switch === false ? '锁定视角' : '可切视角');
    return arr.join(' · ');
  }
  function scriptCard(s) {
    return '<div class="scr-card panel" style="padding:13px 15px;margin-bottom:10px">' +
      '<div style="display:flex;justify-content:space-between;gap:8px;align-items:flex-start"><div><b>' + esc(s.title) + '</b><div class="hint">' + esc(s.level) + ' · ' + esc(s.players) + ' · ' + esc(s.length) + '</div></div><button type="button" class="link-btn" data-act="del-script" data-id="' + enc(s.id) + '">删除</button></div>' +
      (s.pitch ? '<p style="font-size:12.5px;line-height:1.8;margin:6px 0 0">' + esc(brief(s.pitch, 120)) + '</p>' : '') +
      '<div class="hint" style="margin-top:6px">' + esc(scriptPermText(s)) + (s.aiCheck ? ' · AI 校验' : '') + '</div></div>';
  }

  function pageWorld(id) {
    var w = S.worlds[id];
    if (!w) return '<div class="panel empty"><h3>没有找到这本世界书</h3><p>它可能已经被删除了。</p><a class="btn primary" href="#/worlds">回到书架 →</a></div>';
    ensureWorldMap(w);
    var tabs = [];
    tabs.push(['背景', '背景']);
    if (w.legends.length) tabs.push(['传说', '传说']);
    if (w.history.length) tabs.push(['历史', '历史']);
    if (w.factions.length) tabs.push(['势力', '势力']);
    tabs.push(['地点', '地点']);
    tabs.push(['地图', '地图']);
    if (w.rules) tabs.push(['规矩', '规矩']);
    if (w.rumors.length) tabs.push(['传闻', '传闻']);
    var cur = tabs.some(function (t) { return t[0] === S.ui.worldTab; }) ? S.ui.worldTab : '背景';
    var body = '';
    if (cur === '背景') body = '<div class="book-text">' + (w.background ? w.background.split(/\n+/).map(function (p) { return '<p>' + esc(p) + '</p>'; }).join('') : '<p class="hint">这本书还没有写背景。</p>') + '</div>';
    else if (cur === '传说') body = '<ul class="legend-list">' + w.legends.map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') + '</ul>';
    else if (cur === '历史') body = '<ul class="rule-list">' + w.history.map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') + '</ul>';
    else if (cur === '势力') body = '<ul class="rule-list">' + w.factions.map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') + '</ul>';
    else if (cur === '传闻') body = '<ul class="legend-list">' + w.rumors.map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') + '</ul>';
    else if (cur === '地点') {
      body = '<div class="loc-list">' + locsOf(w).map(function (l) {
        return '<div class="loc-card"><h4>' + esc(l.name) + '</h4><p class="desc">' + esc(l.desc || '（还没有描述）') + '</p>' + (l.hook ? '<p class="hook">钩子：' + esc(l.hook) + '</p>' : '') + '</div>';
      }).join('') + '</div>';
    } else if (cur === '地图') {
      body = mapBlock(w, null) + '<div class="hint" style="margin-top:10px">这是这本书当前的地图。在对话里，地图会按探索与提及逐步点亮节点；旅行沿路线推进，一程走不完就会停在中途的过渡地形。</div>';
    } else if (cur === '规矩') {
      body = '<ul class="rule-list">' + String(w.rules || '').split(/\n+/).filter(Boolean).map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') + '</ul><div class="hint" style="margin-top:10px">规则书决定怎么判定成败；世界的规矩写在这本书里，与世界书一起保存。</div>';
    }
    var parent = w.kind === 'dlc' && S.worlds[w.dlc_parent] ? S.worlds[w.dlc_parent] : null;
    var scripts = scriptsFor(w.id);
    var dlcs = w.kind === 'dlc' ? [] : dlcsOf(w.id);
    var convs = convsOfWorld(w.id);
    var html = '<div class="banner">' +
      '<div class="banner-actions"><a class="btn small" href="#/worlds">← 世界书广场</a></div>' +
      '<div class="eyebrow">' + (w.kind === 'dlc' ? 'DLC WORLD FILE / 世界书补丁' : 'WORLD FILE / 世界书') + ' · ' + esc(w.era || '未记年') + '</div>' +
      '<h2>' + esc(w.name) + '</h2>' +
      '<div class="sub">' + esc(w.subtitle || brief(w.background, 100)) + '</div>' +
      '<div class="chips"><span class="chip dark">' + locsOf(w).length + ' 个地点</span>' + (w.legends.length ? '<span class="chip dark">' + w.legends.length + ' 条传说</span>' : '') + '<span class="chip dark">难度 ' + esc(w.difficulty || '中') + '</span>' + (w.kind === 'dlc' && parent ? '<span class="chip dark">DLC · ' + esc(parent.name) + '</span>' : '') + (w.review && w.review.flagged ? '<span class="chip dark">本地检查 · 有疑点</span>' : '') + '</div></div>';
    html += '<div class="world-layout"><div><div class="panel"><div class="tabs">' + tabs.map(function (t) { return '<button type="button" class="tab' + (cur === t[0] ? ' active' : '') + '" data-act="world-tab" data-tab="' + enc(t[0]) + '">' + esc(t[1]) + '</button>'; }).join('') + '</div><div class="tab-panel">' + body + '</div></div>' +
      (w.kind === 'dlc' && parent ? '<div class="hint" style="margin-top:8px"><a href="#/world/' + enc(parent.id) + '">← 回到主书《' + esc(parent.name) + '》</a></div>' : '') +
      '<div class="danger-zone"><span class="hint">删除后，这本书的地图、地点、剧本与进行中的对话都会消失。</span><button type="button" class="btn danger small" data-act="del-world" data-id="' + enc(w.id) + '">删除这本书</button></div></div>';
    html += '<aside class="side-stack">';
    html += '<div class="panel panel-pad"><div class="section-title">DIALOGUE / 开启一场对话</div><p class="hint" style="margin:6px 0 10px">对话会先选这本书的 DLC、剧本、出场人物与叙述视角，再进入场景。每场对话有独立的事件、记忆与地图解锁。</p><a class="btn primary" style="width:100%" href="#/dialogue/' + enc(w.id) + '">开启一场对话 →</a>' + (convs.length ? '<div class="hint" style="margin-top:8px">这本书已经有 ' + convs.length + ' 场对话；到「对话」页可以继续或删除。</div>' : '') + '</div>';
    html += '<div class="panel panel-pad"><div class="section-title">SCRIPTS / 剧本</div>' + (scripts.length ? '<div style="margin-top:8px">' + scripts.map(scriptCard).join('') + '</div>' : '<p class="hint" style="margin:6px 0 10px">这本书还没有剧本。没有剧本也能开对话，只是叙事会更自由。</p>') +
      '<button type="button" class="btn small" data-act="toggle-script-form" style="width:100%">＋ 写一个剧本</button>' +
      '<div id="script-studio" class="hidden" style="margin-top:12px">' + scriptForm(w) + '</div></div>';
    if (w.kind !== 'dlc') {
      html += '<div class="panel panel-pad"><div class="section-title">DLC / 世界书补丁</div>' +
        (dlcs.length ? '<div style="margin-top:8px">' + dlcs.map(function (d) { return '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:7px 0;border-bottom:1px dashed rgba(176,138,79,.25)"><span><b>DLC · ' + esc(d.name) + '</b><div class="hint">' + locsOf(d).length + ' 地点 · ' + d.legends.length + ' 传说</div></span><a class="btn small" href="#/world/' + enc(d.id) + '">翻开</a></div>'; }).join('') + '</div>' : '<p class="hint" style="margin:6px 0 10px">DLC 是增量补丁：只追加新地点、新人物、新规则，不重写主书；主书优先。</p>') +
        '<a class="btn small" style="width:100%;margin-top:8px" href="#/create/dlc/' + enc(w.id) + '">＋ 写一本 DLC 世界书</a></div>';
    }
    html += '<div class="panel panel-pad"><div class="section-title">RULESET / 规则</div><p class="hint" style="margin:6px 0 8px">当前规则书 · 核心 D20：三属性、一条难度线，掷骰决定成败。</p><div class="hint" style="line-height:1.8">规则只决定怎么判定成败；世界自己的魔法浓度与法则写在上面「规矩」里。</div><a class="btn small" style="width:100%;margin-top:10px" href="#/chars">去看角色库 →</a></div>';
    html += '</aside></div>';
    return html;
  }

  function scriptForm(w) {
    return '<form id="script-form">' +
      '<div class="field"><label class="label">剧本名 <span class="req">必填</span></label><input class="input" name="title" placeholder="例如：雾港的第七盏灯"></div>' +
      '<div class="form-grid-2"><div class="field"><label class="label">等级</label><input class="input" name="level" value="1–3 级"></div><div class="field"><label class="label">人数</label><input class="input" name="players" value="1–4 人"></div></div>' +
      '<div class="field"><label class="label">长度</label><input class="input" name="length" value="3 次聚会"></div>' +
      '<div class="field"><label class="label">梗概</label><textarea class="textarea short" name="pitch" placeholder="这一场故事从哪里开始，谁想要什么。"></textarea></div>' +
      '<div class="field"><label class="label">三幕 / 场景（每行一幕）</label><textarea class="textarea" name="scenes" placeholder="旧码头：守夜人拦路，先弄清他在守灯，还是在守别的东西&#10;灯塔广场：雾里有人先开了枪&#10;王座厅：点亮一盏灯，代价是一个许诺"></textarea></div>' +
      '<div class="field"><label class="label">钩子（每行一条）</label><textarea class="textarea short" name="hooks"></textarea></div>' +
      '<div class="field"><label class="label">报酬</label><input class="input" name="reward" placeholder="一盏不灭的灯芯，以及一个名字。"></div>' +
      '<div class="field"><label class="label">剧本权限</label>' +
        '<label class="choice"><input type="checkbox" name="perm_custom_opening" checked> 开放自定义开局</label>' +
        '<label class="choice"><input type="checkbox" name="perm_custom_characters" checked> 允许自建人物</label>' +
        '<label class="choice"><input type="checkbox" name="perm_dlc_scripts" checked> 允许额外 DLC 剧本</label>' +
        '<label class="choice"><input type="checkbox" name="perm_pov_switch" checked> 允许切换叙述视角</label></div>' +
      (w.kind === 'main' && dlcsOf(w.id).length ? '<div class="field"><label class="label">兼容的 DLC 书（可选）</label>' + dlcsOf(w.id).map(function (d) { return '<label class="choice"><input type="checkbox" name="dlc_worlds" value="' + esc(d.id) + '"> ' + esc(d.name) + '</label>'; }).join('') + '</div>' : '') +
      '<label class="choice"><input type="checkbox" name="ai_check"> 发布前用 AI 检查与世界的兼容性（可选）</label>' +
      '<div class="btn-row" style="margin-top:12px"><button type="submit" class="btn primary">保存剧本</button><button type="button" class="btn" data-act="toggle-script-form">收起</button></div>' +
      '</form>';
  }

  /* ---------- 对话页：存档列表 + 7 步创建 ---------- */
  function ensureWizard(wid) {
    var wz = (S.ui && S.ui.dlgWizard) ? S.ui.dlgWizard : {};
    if (wid && wz.worldId !== wid) wz = { worldId: wid };
    var mains = mainWorlds();
    if (!wz.worldId || !S.worlds[wz.worldId] || S.worlds[wz.worldId].kind === 'dlc') wz.worldId = mains.length ? mains[0].id : '';
    if (!Array.isArray(wz.dlcIds)) wz.dlcIds = [];
    wz.dlcIds = wz.dlcIds.filter(function (id) { return S.worlds[id] && S.worlds[id].kind === 'dlc' && S.worlds[id].dlc_parent === wz.worldId; });
    wz.scriptId = String(wz.scriptId || '');
    if (wz.scriptId && (!scriptById(wz.scriptId) || scriptById(wz.scriptId).worldId !== wz.worldId)) wz.scriptId = '';
    if (!Array.isArray(wz.dlcScriptIds)) wz.dlcScriptIds = [];
    wz.dlcScriptIds = wz.dlcScriptIds.filter(function (id) { var s = scriptById(id); return s && wz.dlcIds.indexOf(s.worldId) >= 0; });
    wz.characterId = String(wz.characterId || '');
    if (wz.characterId && !charById(wz.characterId)) wz.characterId = '';
    wz.pov = String(wz.pov || 'ttrpg');
    wz.title = String(wz.title || '');
    S.ui.dlgWizard = wz;
    return wz;
  }

  function pageDialogue(wid) {
    var wz = ensureWizard(wid);
    var convs = convList();
    var html = '<div class="section-head"><div class="left"><span class="section-title">DIALOGUES / 对话</span></div><span class="hint">一场对话 = 主世界书 + 可选 DLC 世界书 + 可选剧本 + DLC 剧本 + 出场人物 + 叙述视角</span></div>';
    html += '<p class="hint" style="margin:0 0 14px">每场对话自动存档（如「雾港纪事 001」）；同一本世界书可以开任意多场互不干扰的对话，各自拥有独立的事件、记忆、时间与地图解锁。</p>';
    if (convs.length) {
      html += '<div class="section-head" style="margin-top:8px"><div class="left"><span class="section-title">SAVED DIALOGUES / 继续一场对话</span></div></div>';
      html += convs.map(function (c) {
        var w = S.worlds[c.worldId];
        var cs = convScripts(c);
        var chips = '';
        if (w) chips += '<span class="chip">' + esc(w.name) + '</span>';
        (c.dlcIds || []).forEach(function (id) { if (S.worlds[id]) chips += '<span class="chip">DLC: ' + esc(S.worlds[id].name) + '</span>'; });
        if (cs.main) chips += '<span class="chip">剧本: ' + esc(cs.main.title) + '</span>';
        cs.extra.forEach(function (s) { chips += '<span class="chip">DLC 剧本: ' + esc(s.title) + '</span>'; });
        var ch = charForConv(c);
        chips += '<span class="chip">人物: ' + esc(ch.name) + '</span>';
        chips += '<span class="chip">视角: ' + esc(povName(c.pov)) + '</span>';
        if (pluginOnConv(c, 'time')) chips += '<span class="chip">' + esc(timeLabel(c)) + '</span>';
        return '<article class="panel dlg-card" style="padding:16px 18px;margin-bottom:12px"><div class="eyebrow">DIALOGUE / ' + new Date(c.createdAt || now()).toLocaleDateString() + '</div>' +
          '<h3 style="margin:4px 0 3px">' + esc(c.title) + '</h3>' +
          '<div class="hint">' + esc(w ? w.name : '世界') + ' · 第 ' + c.tick + ' 回合待续</div>' +
          '<div class="chips" style="margin:9px 0 12px">' + chips + '</div>' +
          '<div class="btn-row"><a class="btn primary" href="#/scene/' + enc(c.id) + '">继续这场对话 →</a><button type="button" class="btn" data-act="del-conv" data-id="' + enc(c.id) + '">删除</button></div></article>';
      }).join('');
    } else {
      html += '<div class="panel empty" style="margin-bottom:16px"><div class="eyebrow">DIALOGUE / 还没有对话</div><h3>先开一场对话。</h3><p>挑一本主世界书，可以再夹 DLC 世界书、剧本、DLC 剧本与出场人物；选好叙述视角，夜航就替你建一场有独立存档的对话。没有剧本也能直接开。</p></div>';
    }
    var mains = mainWorlds();
    html += '<div class="section-head"><div class="left"><span class="section-title">NEW DIALOGUE / 开一场新对话</span></div></div>';
    if (!mains.length) {
      html += '<div class="panel panel-pad"><p class="hint" style="margin:0 0 10px">书架还是空的。先写一本主世界书，才能开对话。</p><a class="btn primary" href="#/create">去写世界书 →</a></div>';
      return html;
    }
    var main = S.worlds[wz.worldId] || mains[0];
    var dlcs = dlcsOf(main.id);
    var scripts = scriptsFor(main.id);
    var mainScript = scriptById(wz.scriptId) || null;
    var dlcScriptsAll = [];
    wz.dlcIds.forEach(function (did) { scriptsFor(did).forEach(function (s) { dlcScriptsAll.push(s); }); });
    var customChars = !mainScript || (mainScript.permissions && mainScript.permissions.custom_characters !== false);
    var povSwitch = !mainScript || (mainScript.permissions && mainScript.permissions.pov_switch !== false);
    var dlcScriptsOk = !mainScript || (mainScript.permissions && mainScript.permissions.dlc_scripts !== false);
    var defaultPov = (mainScript && mainScript.pov) || main.pov || 'ttrpg';
    if (!povSwitch) wz.pov = defaultPov;
    if (!wz.pov) wz.pov = defaultPov;

    html += '<form class="panel panel-pad dlg-wizard" id="dlg-form" style="padding:20px 22px">';
    html += '<div class="dlg-step"><div class="eyebrow">01 · 主世界书</div><select class="select" id="dlg-world">' + mains.map(function (w) { return '<option value="' + esc(w.id) + '"' + (w.id === main.id ? ' selected' : '') + '>' + esc(w.name) + '</option>'; }).join('') + '</select></div>';
    html += '<div class="dlg-step"><div class="eyebrow">02 · DLC 世界书（可选）</div>';
    if (dlcs.length) html += '<div class="choice-row" style="margin-top:8px">' + dlcs.map(function (d) { return '<label class="choice"><input type="checkbox" data-dlg-dlc="' + esc(d.id) + '"' + (wz.dlcIds.indexOf(d.id) >= 0 ? ' checked' : '') + '> ' + esc(d.name) + '</label>'; }).join('') + '</div>';
    else html += '<div class="hint">这本书还没有 DLC。可以在世界书详情右栏「写一本 DLC 世界书」新增一份增量补丁。</div>';
    html += '</div>';
    html += '<div class="dlg-step"><div class="eyebrow">03 · 剧本（可选）</div>' + (scripts.length ? '<select class="select" id="dlg-script"><option value="">自由开局（无剧本）</option>' + scripts.map(function (s) { return '<option value="' + esc(s.id) + '"' + (wz.scriptId === s.id ? ' selected' : '') + '>' + esc(s.title) + ' · ' + esc(s.level) + '</option>'; }).join('') + '</select>' : '<div class="hint">这本书下还没有剧本。可以自由开局，或去世界书详情右栏写一个。</div>') + '</div>';
    html += '<div class="dlg-step"><div class="eyebrow">04 · DLC 剧本（可选，进对话）</div>';
    if (dlcScriptsAll.length) {
      if (dlcScriptsOk) html += '<div class="choice-row" style="margin-top:8px">' + dlcScriptsAll.map(function (s) { return '<label class="choice"><input type="checkbox" data-dlg-dscript="' + esc(s.id) + '"' + (wz.dlcScriptIds.indexOf(s.id) >= 0 ? ' checked' : '') + '> ' + esc(s.title) + '（' + esc((S.worlds[s.worldId] || {}).name || 'DLC') + '）</label>'; }).join('') + '</div>';
      else html += '<div class="hint">当前主剧本的权限不允许额外 DLC 剧本。</div>';
    } else html += '<div class="hint">没有可插入的 DLC 剧本；先在所选的 DLC 世界书下写一个。</div>';
    html += '</div>';
    html += '<div class="dlg-step"><div class="eyebrow">05 · 出场人物</div><select class="select" id="dlg-char"' + (customChars ? '' : ' disabled') + '><option value="">默认旅人（8 / 8 / 2）</option>' + S.chars.map(function (c) { return '<option value="' + esc(c.id) + '"' + (wz.characterId === c.id ? ' selected' : '') + '>' + esc(c.name) + '（' + c.body + ' / ' + c.sanity + ' / ' + c.fame + '）</option>'; }).join('') + '</select>' + (!customChars ? '<div class="hint">当前剧本的权限不允许自建人物，只能使用默认旅人。</div>' : '<div class="hint">也可以先在「角色」页做一张新卡，再回来选。</div>') + '</div>';
    html += '<div class="dlg-step"><div class="eyebrow">06 · 叙述视角' + (povSwitch ? '' : '（剧本已锁定）') + '</div><div class="choice-row" style="margin-top:8px">' + POVS.map(function (p) { return '<label class="choice"><input type="radio" name="dlg-pov" value="' + p.id + '"' + (wz.pov === p.id ? ' checked' : '') + (povSwitch ? '' : ' disabled') + '> ' + p.name + '</label>'; }).join('') + '</div>' + (!povSwitch ? '<div class="hint">当前剧本的权限锁定了叙述视角：' + povName(defaultPov) + '。</div>' : '') + '</div>';
    var autoTitle = main.name + ' ' + (function () { var n = convs.filter(function (c) { return c.worldId === main.id; }).length + 1; return n < 10 ? '00' + n : n < 100 ? '0' + n : String(n); })();
    html += '<div class="dlg-step"><div class="eyebrow">07 · 对话存档名</div><input class="input" id="dlg-title" value="' + esc(wz.title || '') + '" placeholder="' + esc(autoTitle) + '（留空自动编号）"></div>';
    html += '<div class="dlg-summary panel" style="padding:12px 14px;margin:12px 0;background:rgba(255,248,236,.8)"><div class="eyebrow">SUMMARY / 即将开始</div><div id="dlg-summary-text" class="hint" style="margin-top:4px"></div></div>';
    html += '<div class="btn-row"><button type="submit" class="btn primary big" id="dlg-start">开始这场对话 →</button><button type="button" class="btn" data-act="dlg-reset">重置选项</button></div>';
    html += '</form>';
    return html;
  }

  function dialogueSummary() {
    var wz = ensureWizard();
    var main = S.worlds[wz.worldId]; if (!main) return '';
    var script = scriptById(wz.scriptId);
    var ch = charById(wz.characterId) || defaultChar();
    var parts = ['主书《' + main.name + '》'];
    if (wz.dlcIds.length) parts.push('DLC：' + wz.dlcIds.map(function (id) { return S.worlds[id] ? S.worlds[id].name : ''; }).filter(Boolean).join('、'));
    parts.push(script ? ('剧本《' + script.title + '》') : '无剧本自由开局');
    if (wz.dlcScriptIds.length) parts.push('DLC 剧本 ' + wz.dlcScriptIds.length + ' 个');
    parts.push('人物：' + ch.name);
    parts.push('视角：' + povName(wz.pov));
    var n = convList().filter(function (c) { return c.worldId === main.id; }).length + 1;
    parts.push('存档名：' + (wz.title.trim() || (main.name + ' ' + (n < 10 ? '00' + n : n < 100 ? '0' + n : n))));
    return parts.join(' · ');
  }


  /* ---------- 场景 ---------- */
  function statBars(body, sanity, fame) {
    var rows = [['体质', body], ['理智', sanity], ['声望', fame]].map(function (r) {
      var v = clampInt(r[1], 0, 10, 0);
      var bad = v <= 2 ? ' bad' : '';
      return '<div class="bar-row"><span class="bn">' + r[0] + '</span><span class="bar' + bad + '"><i style="width:' + (v * 10) + '%"></i></span><span class="bv">' + v + '/10</span></div>';
    }).join('');
    return '<div class="bars">' + rows + '</div>';
  }

  /* ---------- v2.1 书页对话页：角色状态 / 日志 / 骰子 / 选项 ---------- */
  var NV_FIGHT_RE = /(攻击|动手|拔剑|砍|刺|踢|推倒|拽|撬|开枪|射|杀|搏斗|格斗|厮杀|砸|挡|打|抓|挥刀|出拳)/;
  var NV_FIGHT_WORD = /(攻击|拔剑|砍|刺|开枪|射|杀|搏斗|格斗|厮杀|砸|挡|打|抓|挥刀|出拳|刀光|剑|枪|血|伤|守卫|躲|闪|格挡|倒地|负伤|击中|枪声)/;
  function sceneInCombat(conv) {
    var ps = (conv.log || []).filter(function (e) { return e.kind === 'player'; }).slice(-3);
    for (var i = 0; i < ps.length; i++) if (NV_FIGHT_RE.test(ps[i].text || '')) return true;
    return false;
  }
  function sceneJournal(conv) {
    var log = conv.log || [];
    var combat = sceneInCombat(conv);
    var rows;
    if (combat) {
      rows = log.filter(function (e) {
        if (e.kind === 'dice') return true;
        if (e.kind === 'player') return NV_FIGHT_RE.test(e.text || '');
        return (e.kind === 'narr' || e.kind === 'system') && NV_FIGHT_WORD.test(e.text || '');
      }).slice(-9);
      if (!rows.length) rows = log.slice(-7);
    } else {
      rows = log.filter(function (e) { return e.kind !== 'dice'; }).slice(-7);
    }
    return { combat: combat, rows: rows };
  }
  function sceneJournalText(e) {
    if (e.kind === 'dice') return 'd20 ' + e.roll + ' + ' + (e.modName || '') + ' ' + e.mod + ' = ' + e.total + ' · 难度 ' + e.dc + ' · ' + (e.ok ? '成功' : '失败');
    if (e.kind === 'player') return '你：' + (e.text || '');
    return brief(e.text || (e.pending ? '正在落笔…' : ''), 64);
  }
  function sceneJournalHtml(conv) {
    var j = sceneJournal(conv);
    var rows = j.rows.map(function (e) {
      var tag = e.kind === 'dice' ? '检定' : e.kind === 'player' ? '你' : e.kind === 'narr' ? '旁白' : e.kind === 'system' ? '系统' : e.kind === 'travel' ? '移动' : '记录';
      return '<div class="jrow j-' + esc(e.kind || '') + '"><span class="jtag">' + tag + '</span><span class="jtxt">' + esc(sceneJournalText(e)) + '</span></div>';
    }).join('');
    return '<section class="dk-box dk-log"><div class="dk-head"><span class="eyebrow">TIME / 时间与日志</span><span class="dk-meta"><span class="jmode' + (j.combat ? ' combat' : '') + '">' + (j.combat ? '战斗' : '日常') + '</span></span></div>' +
      '<div class="dk-sub">' + esc(timeLabel(conv)) + ' · ' + (j.combat ? '战斗日志' : '日常日志') + '</div>' +
      '<div class="jlist">' + (rows || '<p class="hint">还没有日志。</p>') + '</div></section>';
  }
  function sceneStatusHtml(conv, w, ch, loc) {
    var html = '<section class="dk-box dk-status"><div class="dk-head"><span class="eyebrow">CHARACTER / 角色状态</span><span class="dk-meta">玩家</span></div>';
    html += '<div class="dk-who"><span class="avatar" style="background:' + safeColor(ch.color) + '">' + esc(initial(ch.name)) + '</span><div><b>' + esc(ch.name) + '</b><div class="hint">' + esc(w.name) + ' · ' + esc(loc.name) + '</div></div></div>';
    html += statBars(conv.stats.body, conv.stats.sanity, conv.stats.fame);
    html += '<div class="st-state">状态：' + (conv.downed ? '倒地 · 需要休整' : '正常') + ' · 只能从剧情里获得物品与成长</div>';
    html += '<div class="dk-sec">物品 / INVENTORY</div>';
    if ((conv.inventory || []).length) {
      html += '<ul class="dk-inv">' + conv.inventory.slice(-6).map(function (it) { return '<li><b>' + esc(it.name) + '</b>' + (it.note ? '<span>' + esc(brief(it.note, 18)) + '</span>' : '') + '</li>'; }).join('') + '</ul>';
    } else html += '<div class="hint">还空着。捡到东西会记在这里。</div>';
    html += '<div class="dk-sec">队伍 / PARTY</div><div class="hint">目前独行。同行者与可招募的人会出现在剧情里。</div>';
    html += '</section>';
    return html;
  }
  function latestRollView(conv) {
    if (conv.rollView) return conv.rollView;
    var last = null;
    (conv.log || []).forEach(function (e) { if (e.kind === 'dice') last = e; });
    if (!last) return null;
    return { value: last.roll, label: (last.modName || '') + '检定 · ' + (last.ok ? '成功' : '失败'), formula: 'd20 ' + last.roll + ' + ' + (last.modName || '') + ' ' + last.mod + ' = ' + last.total + ' · 难度 ' + last.dc, note: last.mode === 'advantage' ? '优势：取两次中的高值' : last.mode === 'disadvantage' ? '劣势：取两次中的低值' : '' };
  }
  function sceneDiceHtml(conv) {
    var rv = latestRollView(conv);
    var num = rv ? rv.value : '—';
    var label = rv ? rv.label : '等待第一枚骰子';
    var formula = rv ? rv.formula : '检定、战斗或命运骰的结果会落在这里。';
    var note = rv && rv.note ? rv.note : '骰子只决定当下；它不替你写下一句话。';
    return '<section class="dk-box dk-dice" id="deck-roll" data-seq="' + esc(String(conv.rollSeq || 0)) + '" data-val="' + esc(String(rv ? rv.value : '')) + '">' +
      '<div class="dice-wrap"><div class="die-ring"><div class="die-num">' + esc(String(num)) + '</div><div class="die-cap">D20</div></div>' +
      '<div class="dice-copy"><div class="eyebrow">DICE / 投骰</div><b class="dice-label">' + esc(label) + '</b><div class="dice-formula">' + esc(formula) + '</div><div class="dice-note">' + esc(note) + '</div></div></div>' +
      '<button type="button" class="btn small dice-btn" data-act="roll" data-id="' + esc(conv.id) + '"' + (BUSY ? ' disabled' : '') + '>投一次 d20 · 命运骰（不计入判定）</button></section>';
  }
  function sceneFallbackOptions(w, loc, conv) {
    var out = [];
    function add(t) { t = String(t || '').trim(); if (t && out.indexOf(t) < 0 && out.length < 5) out.push(t); }
    if (loc) {
      add('先看四周，再决定碰什么');
      add('检查' + brief(loc.name, 8) + '的痕迹');
      if (loc.hook) add('顺着线索查下去');
      var opts = travelOptions(w, conv);
      if (opts.length) add('前往' + opts[0].name + '看看');
    }
    add('回想一下最近的线索'); add('原地等一会儿，听听动静'); add('找个安全的地方整理思绪'); add('检查一下自己身上的物品');
    return out.slice(0, 5);
  }
  function parseSceneOptions(text, fallback) {
    var out = [];
    function add(t) { t = String(t || '').replace(/^["“”'‘’\s]+|["“”'‘’\s]+$/g, '').replace(/\s+/g, ' ').trim(); if (t.length >= 2 && t.length <= 36 && out.indexOf(t) < 0 && out.length < 5) out.push(t); }
    String(text || '').replace(/```/g, '').split(/\r?\n/).forEach(function (line) {
      var t = line.replace(/^\s*(?:[-*•·]+|\d+\s*[.、)）:：]|[①②③④⑤⑥]|选项\s*\d*\s*[:：])\s*/, '').trim();
      if (t) add(t);
    });
    (fallback || []).forEach(add);
    return out.slice(0, 5);
  }
  function generateSceneOptions(conv, w, loc, ch) {
    if (!conv || !w || !loc || !onlineReady()) return;
    if (BUSY) return;
    var tick = conv.tick || 1;
    var tok = tick + '|' + (conv.locId || '') + '|' + Date.now() + '|' + Math.random();
    if (conv._optPending && conv._optPending.tick === tick && conv._optPending.loc === conv.locId) return;
    conv._optPending = { tick: tick, loc: conv.locId, tok: tok };
    var fallback = sceneFallbackOptions(w, loc, conv);
    var recent = (conv.log || []).filter(function (e) { return e.kind === 'narr' || e.kind === 'player' || e.kind === 'dice'; }).slice(-6).map(function (e) {
      return (e.kind === 'player' ? '玩家：' : e.kind === 'dice' ? '检定：' : '旁白：') + brief(sceneJournalText(e).replace(/^你：/, ''), 90);
    }).join('\n');
    var script = convScript(conv);
    var system = '你是《夜航 · 世界书》的跑团主持人助手。根据世界书与最近剧情，为玩家写出接下来可以采取的 5 个行动选项。要求：只输出 5 行中文，每行一个选项，不超过 20 字；不加编号、不加解释；每个选项都要具体、能直接输入执行，覆盖观察、交谈、移动或冒险等不同方向；不要替玩家直接决定结果。';
    var user = '世界书：' + w.name + '\n地点：' + loc.name + '（' + brief(loc.desc || '', 60) + '）';
    if (script) { var line = scriptActiveLine(conv); if (line) user += '\n当前幕：' + brief(line, 80); }
    user += '\n最近剧情：\n' + recent + '\n\n请给出接下来的 5 个行动选项。';
    streamChat({ apiKey: S.settings.apiKey, baseUrl: S.settings.baseUrl, model: S.settings.model, system: system, user: user,
      onDelta: function () {},
      onDone: function (ok, full) {
        if (conv._optPending && conv._optPending.tok === tok) conv._optPending = null;
        var items = parseSceneOptions(ok ? full : '', fallback);
        conv.aiOptions = { tick: tick, locId: conv.locId, items: items };
        conv.updatedAt = now(); save();
        var r = parseHash();
        if (r.page === 'scene' && r.args[0] === conv.id) render();
      }
    });
  }
  function sceneOptionsHtml(conv, w, loc) {
    var html = '<section class="dk-box dk-choices"><div class="dk-head"><span class="eyebrow">CHOICES / 行动选项</span><span class="dk-meta">每轮 5 个</span></div>';
    if (!onlineReady()) return html + '<p class="hint">填入 API Key 后，每轮结束会由模型按剧情给出 5 个行动选项；现在可以直接在对话框里输入行动。</p></section>';
    var o = conv.aiOptions;
    if (o && o.tick === conv.tick && o.locId === conv.locId && o.items && o.items.length) {
      html += o.items.slice(0, 5).map(function (t, i) {
        return '<button type="button" class="choice-opt" data-act="choice" data-text="' + esc(t) + '"' + (BUSY ? ' disabled' : '') + '><span class="opt-num">' + ['一', '二', '三', '四', '五'][i] + '</span>' + esc(t) + '</button>';
      }).join('');
    } else {
      html += '<p class="hint">' + (BUSY ? '旁白落定后，会生成 5 个行动选项…' : '正在为下一回合想 5 个选项…') + '</p>';
    }
    return html + '</section>';
  }
  function sceneMapHtml(w, conv) {
    var opts = travelOptions(w, conv);
    var tlist = opts.map(function (l) { return '<button type="button" class="btn small" data-act="travel" data-id="' + esc(conv.id) + '" data-loc="' + esc(l.id) + '">→ ' + esc(l.name) + '</button>'; }).join('');
    if (!tlist) tlist = '<span class="hint">附近还没有被点亮的地点。</span>';
    return '<section class="dk-box dk-map"><div class="dk-head"><span class="eyebrow">MAP / 地图</span><span class="dk-meta">探索点亮</span></div>' + mapBlock(w, conv) + '<div class="travel-list">' + tlist + '</div><div class="hint">' + (conv.travel ? '当前行进：' + esc(conv.travel.name) + '（' + conv.travel.progress + '/' + conv.travel.total + '）' : '走到已点亮的地点需要回合；未到时会停在途中。') + '</div></section>';
  }
  function sceneComposerHtml(conv) {
    if (conv.downed) return '<div class="downed-box"><span>你倒下了。先休整一下，再继续。</span><button type="button" class="btn primary small" data-act="rest" data-id="' + esc(conv.id) + '">休整（体质 +3）</button></div>';
    return '<div class="composer"><textarea class="composer-input" id="action-input" rows="2" maxlength="500" placeholder="' + (BUSY ? '正在落笔，请稍候…' : '你要做什么？说，或者做。') + '"' + (BUSY ? ' disabled' : '') + '></textarea><button type="button" class="btn primary" id="btn-send"' + (BUSY ? ' disabled' : '') + '>' + (BUSY ? '落笔中…' : '执行 →') + '</button></div>';
  }
  function animateDice(rollEl, finalVal) {
    if (!rollEl) return;
    var num = rollEl.querySelector('.die-num'); if (!num) return;
    if (document.body.classList.contains('motion-reduce') || isNaN(Number(finalVal))) { num.textContent = String(finalVal); return; }
    rollEl.classList.add('rolling');
    var n = 0;
    var iv = setInterval(function () {
      num.textContent = String(1 + Math.floor(Math.random() * 20));
      if (++n >= 13) {
        clearInterval(iv);
        num.textContent = String(finalVal);
        rollEl.classList.remove('rolling');
        num.classList.add('settled');
        setTimeout(function () { num.classList.remove('settled'); }, 450);
      }
    }, 55);
  }

  function logEntry(e, ch) {
    var idAttr = esc(e.id || '');
    if (e.kind === 'narr') {
      var txt = e.text ? esc(e.text) : (e.pending ? '正在落笔…' : '');
      return '<div class="narr" data-eid="' + idAttr + '"><div class="narr-cap">NARRATIVE / 旁白</div><div class="narr-text">' + txt + (e.pending ? '<span class="dots"> …</span>' : '') + '</div></div>';
    }
    if (e.kind === 'travel') return '<div class="narr travel-narr"><div class="narr-cap">MOVE / 移动</div><div class="narr-text">' + esc(e.text || '') + '</div></div>';
    if (e.kind === 'player') {
      return '<div class="bubble-row right"><div class="bubble player"><div class="bubble-meta">' + esc(ch.name) + ' · 你 · T' + esc(String(e.tick || '')) + '</div>' + esc(e.text || '') + '</div><div class="avatar sm" style="background:' + safeColor(ch.color) + '">' + esc(initial(ch.name)) + '</div></div>';
    }
    if (e.kind === 'dice') {
      var extra = e.nat20 ? '掷出自然 20（顺势）：不仅成功，还能多要一个信息。' : e.nat1 ? '掷出自然 1（逆势）：失败，且留下一个把柄。' : '';
      var modeName = e.mode === 'advantage' ? '优势' : e.mode === 'disadvantage' ? '劣势' : '';
      var d20Part = (e.rolls && e.rolls.length > 1)
        ? 'd20 ' + esc(e.rolls.join(' / ')) + '（' + (e.mode === 'advantage' ? '取高' : '取低') + '）'
        : 'd20 ' + esc(String(e.roll));
      return '<div class="dice-card ' + (e.ok ? 'ok' : 'fail') + '"><div class="die">' + esc(String(e.roll)) + '</div><div class="dice-line"><span class="dice-title">' + esc(e.modName || '') + '检定' + (modeName ? ' · ' + modeName : '') + '</span> · ' + d20Part + ' + ' + esc(String(e.mod)) + ' = <b>' + esc(String(e.total)) + '</b> / 难度 ' + esc(String(e.dc)) + '</div><span class="dice-verdict">' + (e.ok ? '成功' : '失败') + '</span>' + (extra ? '<div class="dice-extra">' + extra + '</div>' : '') + '</div>';
    }
    if (e.kind === 'system') return '<div class="system-card">' + esc(e.text || '') + '</div>';
    return '';
  }

  function quickSuggestions(w, loc) {
    var arr = ['在' + loc.name + '四处看看', '检查' + loc.name + '的痕迹'];
    if (loc.hook) arr.push('顺着线索查下去'); else arr.push('向四周的人打听');
    return arr;
  }

  function sceneTabBody(conv, w, loc, ch, tab, onTime, onInv, onSheet) {
    if (tab === '现场') {
      var quick = quickSuggestions(w, loc).map(function (q) {
        return '<button type="button" class="btn" data-act="quick" data-text="' + esc(q) + '">' + esc(q) + '</button>';
      }).join('');
      var composer;
      if (conv.downed) {
        composer = '<div class="downed-box"><span>你倒下了。先休整一下，再继续。</span><button type="button" class="btn primary small" data-act="rest" data-id="' + esc(conv.id) + '">休整（体质 +3）</button></div>';
      } else {
        composer = '<div class="composer"><textarea class="composer-input" id="action-input" rows="2" maxlength="500" placeholder="' + (BUSY ? '正在落笔，请稍候…' : '你要做什么？说，或者做。') + '"' + (BUSY ? ' disabled' : '') + '></textarea><button type="button" class="btn primary" id="btn-send"' + (BUSY ? ' disabled' : '') + '>' + (BUSY ? '落笔中…' : '执行 →') + '</button></div>';
      }
      var ribbon = '';
      var script = convScript(conv);
      if (script && script.scenes && script.scenes.length) {
        var actText = scriptActiveLine(conv);
        ribbon = '<div class="module-ribbon"><div class="ribbon-copy"><span class="eyebrow">SCRIPT · 第 ' + esc(String((conv.act || 0) + 1)) + ' / ' + esc(String(script.scenes.length || 1)) + ' 幕</span><b>《' + esc(script.title) + '》</b>' + (actText ? '<span>' + esc(actText) + '</span>' : '') + '</div><button type="button" class="btn small" data-act="scene-tab" data-tab="剧本">看剧本</button></div>';
      }
      var mapHtml = '';
      if (pluginOnConv(conv, 'map')) {
        var opts = travelOptions(w, conv);
        var tlist = opts.map(function (l) { return '<button type="button" class="btn" data-act="travel" data-id="' + esc(conv.id) + '" data-loc="' + esc(l.id) + '">' + esc(l.name) + '</button>'; }).join('');
        if (!tlist) tlist = '<span class="hint">附近还没有被点亮的地点。先在四周看看，或直接说出地名前往。</span>';
        mapHtml = '<details class="map-details"><summary>地图 / MAP · 已点亮 ' + locsOf(w).filter(function (l) { return isDiscovered(w, l.id); }).length + ' / ' + locsOf(w).length + ' 个地点</summary><div class="map-details-body">' + mapBlock(w, conv) + '<div class="travel-list">' + tlist + '</div><div class="hint">在下方输入「前往某地」或点这里，走完路径需要回合；未到时会停在途中的过渡地形。' + (conv.travel ? ' <b>当前行进：' + esc(conv.travel.name) + '（' + conv.travel.progress + '/' + conv.travel.total + '）。</b>' : '') + '</div></div></details>';
      } else {
        var opts2 = travelOptions(w, conv);
        var tlist2 = opts2.map(function (l) { return '<button type="button" class="btn small" data-act="travel" data-id="' + esc(conv.id) + '" data-loc="' + esc(l.id) + '">前往' + esc(l.name) + '</button>'; }).join('');
        mapHtml = '<div class="hint" style="margin-bottom:8px">地图插件已关闭；仍可移动：' + (tlist2 || '无') + '</div>';
      }
      return ribbon + mapHtml + '<div id="log" class="log">' + conv.log.map(function (e) { return logEntry(e, ch); }).join('') + '</div>' +
        (conv.downed ? '' : '<div class="quick-actions">' + quick + '</div>') + composer +
        '<div class="composer-note">Enter 发送 · Shift+Enter 换行 · ' + (onlineReady() ? '在线叙事已接入（流式）' : '离线规则叙事；到「我」页填 API Key 可接入在线模型') + '</div>';
    }
    if (tab === '记忆') {
      var allMems = (conv.memories || []).slice();
      var activeCount = allMems.filter(function (m) { return !m.archived; }).length;
      var archivedCount = allMems.length - activeCount;
      var mems = allMems.filter(function (m) { return !m.archived; }).map(function (m) { return { m: m, score: memoryScore(conv, m) }; }).sort(function (a, b) { return b.score - a.score; });
      var locs = locsOf(w);
      var memItems = mems.map(function (x) {
        var m = x.m;
        var locName = (locs.filter(function (l) { return l.id === m.locId; })[0] || {}).name || '';
        return '<div class="memory-item"><div class="memory-score">' + x.score.toFixed(3) + '</div><div class="memory-body">' + esc(m.text) + '<div class="memory-meta">' + (m.pinned ? '<span class="mem-flag">固定</span> ' : '') + 'T' + esc(String(m.tick || '')) + ' · 权重 ' + Number(m.weight || 0).toFixed(2) + ' · ' + kindLabel(m.kind) + (locName ? ' · ' + esc(locName) : '') + '</div></div></div>';
      }).join('');
      var wbMems = allMems.filter(function (m) { return S.ui.memShowArchived || !m.archived; });
      wbMems.sort(function (a, b) { return (b.tick || 0) - (a.tick || 0); });
      var wbHtml = wbMems.map(function (m) {
        var mid = esc(String(m.id));
        return '<details class="mem-wb-item"><summary><span class="mem-wb-sum">' + (m.pinned ? '<span class="mem-flag">固定</span> ' : '') + (m.archived ? '<span class="mem-flag archived">已归档</span> ' : '') + 'T' + esc(String(m.tick || '')) + ' · ' + kindLabel(m.kind) + '</span></summary>' +
          '<textarea class="textarea mem-wb-text" id="mem-edit-' + mid + '" maxlength="400" rows="3">' + esc(m.text) + '</textarea>' +
          '<div class="btn-row"><button type="button" class="btn small primary" data-act="mem-save" data-id="' + esc(conv.id) + '" data-mem="' + mid + '">保存修改</button>' +
          '<button type="button" class="btn small" data-act="mem-pin" data-id="' + esc(conv.id) + '" data-mem="' + mid + '" data-on="' + (m.pinned ? '0' : '1') + '">' + (m.pinned ? '取消固定' : '固定') + '</button>' +
          '<button type="button" class="btn small" data-act="mem-archive" data-id="' + esc(conv.id) + '" data-mem="' + mid + '" data-on="' + (m.archived ? '0' : '1') + '">' + (m.archived ? '恢复' : '归档') + '</button></div></details>';
      }).join('');
      var workbench = '<div class="mem-wb"><div class="memory-head" style="margin-top:16px"><span class="eyebrow">MEMORY WORKBENCH / 记忆工作台</span><span class="muted small">共 ' + activeCount + ' 条 · 已归档 ' + archivedCount + ' 条</span></div>' +
        '<p class="muted small" style="margin:0 0 8px;line-height:1.7">固定：不再随时间衰减，也不会被门槛滤掉；归档：默认不进入检索，可随时恢复；改写只动正文，不改事件流水。</p>' +
        '<label class="mem-check"><input type="checkbox" id="mem-show-archived"' + (S.ui.memShowArchived ? ' checked' : '') + '> 显示已归档的记忆</label>' +
        (wbHtml ? '<div class="mem-wb-list">' + wbHtml + '</div>' : '<p class="muted">还没有记忆。在「现场」里做点什么，或换一个地点，它就会开始生长。</p>') + '</div>';
      return '<div class="memory-head"><span class="eyebrow">MEMORY TREE / 记忆树</span><span class="muted small">共 ' + activeCount + ' 条 · 被召回的旧事会变重，太久没提起的会变轻</span></div>' + (mems.length ? '<div class="memory-list">' + memItems + '</div>' : '<p class="muted">还没有可用的记忆。在「现场」里做点什么，它就会开始生长。</p>') + workbench;
    }
    if (tab === '时线') {
      var entries = conv.log.slice().reverse();
      var tl = entries.map(function (e) {
        var text = '';
        if (e.kind === 'dice') text = 'd20=' + ((e.rolls && e.rolls.length > 1) ? e.rolls.join('/') + '（' + (e.mode === 'advantage' ? '取高' : '取低') + '）' : e.roll) + ' + ' + (e.modName || '') + ' ' + e.mod + ' = ' + e.total + ' / 难度 ' + e.dc + ' → ' + (e.ok ? '成功' : '失败');
        else text = e.text || (e.pending ? '正在落笔…' : '');
        return '<div class="tl-item"><div class="tl-k">T' + esc(String(e.tick || '')) + ' · ' + ({ narr: '旁白', player: '行动', dice: '判定', travel: '移动', system: '系统' }[e.kind] || '记录') + '</div><div class="tl-t">' + esc(text) + '</div></div>';
      }).join('');
      return '<div class="memory-head"><span class="eyebrow">TIMELINE / 时线</span><span class="muted small">按回合倒序 · 共 ' + conv.log.length + ' 条</span></div>' + (entries.length ? '<div class="timeline">' + tl + '</div>' : '<p class="muted">还没有回合记录。</p>');
    }
    if (tab === '物品') {
      var invHtml = (conv.inventory || []).map(function (it) {
        return '<div class="inv-item"><div class="inv-main"><b>' + esc(it.name) + '</b>' + (it.note ? '<span>' + esc(it.note) + '</span>' : '') + '<em>T' + esc(String(it.tick || 0)) + '</em></div><button type="button" class="btn small" data-act="inv-remove" data-id="' + esc(conv.id) + '" data-item="' + esc(it.id) + '">移除</button></div>';
      }).join('');
      return '<div class="memory-head"><span class="eyebrow">INVENTORY / 物品栏</span><span class="muted small">共 ' + (conv.inventory || []).length + ' 件 · 跨地点保留</span></div>' +
        (invHtml ? '<div class="inv-list">' + invHtml + '</div>' : '<p class="muted">物品栏是空的。捡到东西、收到信物、拿到钥匙，都会记在这里；旁白也能看到它们。</p>') +
        '<p class="hint" style="margin-top:8px">物品只能从剧情里获得，不能手动添加。</p>';
    }
    if (tab === '剧本') {
      var cs = convScripts(conv);
      if (!cs.main && !cs.extra.length) {
        return '<div class="memory-head"><span class="eyebrow">SCRIPTS / 剧本</span></div><p class="muted">本场没有启用剧本，旁白会按世界书自由回应。想带剧本，回对话页新建一场，或去世界书详情右栏写一个。</p><a class="btn primary" href="#/dialogue">回对话页新建</a>';
      }
      var s = cs.main || cs.extra[0];
      var perms = s.permissions || {};
      var actList = (s.scenes || []).map(function (a, i) {
        return '<li class="act-row' + (i === (conv.act || 0) ? ' current' : '') + (i < (conv.act || 0) ? ' done' : '') + '"><span class="act-n">第 ' + (i + 1) + ' 幕</span><span class="act-t">' + esc(a) + '</span></li>';
      }).join('');
      var hookList = (s.hooks || []).map(function (h) { return '<li>' + esc(h) + '</li>'; }).join('');
      var extras = cs.extra.map(function (x) { return '<div class="hint">额外 DLC 剧本：《' + esc(x.title) + '》——' + esc(brief(x.pitch, 80)) + '</div>'; }).join('');
      return '<div class="memory-head"><span class="eyebrow">SCRIPT / 当前剧本</span><span class="muted small">' + esc(s.level) + ' · ' + esc(s.players) + ' · ' + esc(s.length) + '</span></div>' +
        '<h3 class="module-inline-title">《' + esc(s.title) + '》</h3>' +
        (s.pitch ? '<p class="module-pitch">' + esc(s.pitch) + '</p>' : '') +
        (actList ? '<ol class="act-list current-only">' + actList + '</ol>' : '<p class="muted">这个剧本没有写三幕，会按自由沙盒推进。</p>') +
        (hookList ? '<div class="module-hooks"><span class="act-k">钩子 / HOOKS</span><ul class="hook-list">' + hookList + '</ul></div>' : '') +
        (s.reward ? '<div class="module-reward"><span class="act-k">报酬 / REWARD</span><p>' + esc(s.reward) + '</p></div>' : '') +
        '<div class="hint" style="margin-top:8px">权限：' + esc(scriptPermText(s)) + '</div>' + extras +
        '<div class="hint">每一幕会随停留回合与抵达地点自动推进；旁白会带上当前这一幕。</div>';
    }
    /* 设定 */
    var pluginsHtml = PLUGINS.map(function (p) {
      var on = pluginOnConv(conv, p.id);
      return '<div class="plugin-row" style="display:flex;align-items:flex-start;justify-content:space-between;gap:10px;padding:9px 0;border-bottom:1px dashed rgba(176,138,79,.25)">' +
        '<div style="flex:1"><b>' + p.icon + ' ' + esc(p.name) + '</b><div class="hint" style="margin-top:2px">' + esc(p.desc) + '</div></div>' +
        '<label class="choice" style="flex:0 0 auto"><input type="checkbox" data-act="plugin-toggle" data-id="' + esc(conv.id) + '" data-pid="' + esc(p.id) + '"' + (on ? ' checked' : '') + '> ' + (on ? '启用' : '关闭') + '</label></div>';
    }).join('');
    var wfacts = (w.facts || []).map(function (f) { return '<li>' + esc(f) + '</li>'; }).join('');
    return '<div class="memory-head"><span class="eyebrow">SCENE SETTINGS / 设定</span><span class="muted small">' + esc(w.name) + '</span></div>' +
      '<div class="hint" style="margin-bottom:8px">这些插件只影响本场对话；世界书详情里的插件是这本书所有新对话的默认值。</div>' +
      '<div class="plugin-list" style="margin-bottom:14px">' + pluginsHtml + '</div>' +
      '<div class="section-title" style="margin-bottom:6px">WORLD LORE / 世界设定</div>' +
      '<p class="hint">世界设定属于世界书，进入对话后只读。想改设定，请到世界书页面修订；这里不能临时往世界里加设定。</p>' +
      (wfacts ? '<ul class="hook-list">' + wfacts + '</ul>' : '') +
      '<div class="divider"></div>' +
      '<div class="hint">当前时间：' + esc(timeLabel(conv)) + '（时间插件' + (pluginOnConv(conv, 'time') ? '已启用' : '已关闭') + '）</div>' +
      '<div class="hint">当前视角：' + esc(povName(conv.pov)) + ' · 角色：' + esc(ch.name) + '</div>' +
      '<div class="btn-row" style="margin-top:12px"><button type="button" class="btn small danger" data-act="del-conv" data-id="' + esc(conv.id) + '">删除这场对话</button></div>' +
      '<div class="hint" style="margin-top:6px">属性只在剧情检定、受伤与倒下后的休整里变化，不能手动恢复。</div>';
  }

  function pageScene(convId) {
    var conv = S.conversations[convId];
    if (!conv) return '<div class="panel empty"><h3>没有找到这场对话</h3><p class="muted">它可能已经被删除了。</p><a class="btn primary" href="#/dialogue">回到对话列表 →</a></div>';
    var w = composeWorld(conv);
    if (!w) return '<div class="panel empty"><h3>这场对话的世界书不见了</h3><p class="muted">主世界书可能已被删除。</p><a class="btn primary" href="#/dialogue">回到对话列表 →</a></div>';
    ensureConvStarted(conv, w);
    syncDiscovery(conv, w);
    save();
    var locs = locsOf(w);
    var loc = locById(w, conv.locId) || locs[0];
    if (loc.id !== conv.locId) conv.locId = loc.id;
    var ch = charForConv(conv);
    var onMap = pluginOnConv(conv, 'map');
    var onSheet = pluginOnConv(conv, 'sheet');
    var onInv = pluginOnConv(conv, 'inventory');
    var onTime = pluginOnConv(conv, 'timeline');
    var onClock = pluginOnConv(conv, 'time');
    var script = convScript(conv);

    var tabs = ['记忆'];
    if (onTime) tabs.push('时线');
    if (onInv) tabs.push('物品');
    if (script) tabs.push('剧本');
    tabs.push('设定');
    var tab = S.ui.sceneTab && tabs.indexOf(S.ui.sceneTab) >= 0 ? S.ui.sceneTab : '';
    var toolsHtml = '<div class="scene-tools"><span class="eyebrow">APPENDIX / 附录</span>' + tabs.map(function (t) {
      return '<button type="button" class="tab' + (t === tab ? ' active' : '') + '" data-act="scene-tab" data-tab="' + t + '">' + t + '</button>';
    }).join('') + (tab ? '<button type="button" class="tab active" data-act="scene-tab" data-tab="现场">收起 ×</button>' : '') + '</div>';

    var chips = ['<span class="chip dark">第 ' + esc(String(conv.tick || 1)) + ' 回合</span>'];
    if (onClock) chips.push('<span class="chip dark">' + esc(timeLabel(conv)) + '</span>');
    (conv.dlcIds || []).forEach(function (id) { if (S.worlds[id]) chips.push('<span class="chip dark">DLC: ' + esc(S.worlds[id].name) + '</span>'); });
    if (script) chips.push('<span class="chip dark">剧本: ' + esc(script.title) + '</span>');
    chips.push('<span class="chip dark">在场: ' + esc(ch.name) + '</span>');
    chips.push('<span class="chip dark">视角 · ' + esc(povName(conv.pov)) + '</span>');
    var banner = '<section class="banner scene-banner">' +
      '<div class="banner-actions"><a class="btn" href="#/dialogue">← 对话列表</a></div>' +
      '<div class="eyebrow">' + esc(w.name) + ' · 第 ' + esc(String(conv.tick || 1)) + ' 回合' + (script ? ' · 《' + esc(script.title) + '》' : '') + '</div>' +
      '<h2>' + esc(loc.name) + '</h2>' +
      '<div class="sub">' + esc(loc.desc || '') + (loc.hook ? ' ' + esc(loc.hook) + '。' : '') + '</div>' +
      '<div class="chips">' + chips.join('') + '</div>' +
      '</section>';

    var midTools = ['记忆'];
    if (script) midTools.push('剧本');
    midTools.push('设定');
    var midHead = '<div class="dk-dialog-head"><div><span class="eyebrow">DIALOGUE / 对话框</span><span class="dk-sub">' + (onlineReady() ? '在线 · 模型叙事' : '离线 · 本地规则') + ' · ' + esc(povName(conv.pov)) + ' · ' + esc(timeLabel(conv)) + '</span></div><div class="dk-dialog-tools">' +
      midTools.map(function (t) { return '<button type="button" class="tab' + (t === tab ? ' active' : '') + '" data-act="scene-tab" data-tab="' + t + '">' + t + '</button>'; }).join('') + '</div></div>';
    var logHtml = '<div id="log" class="log">' + conv.log.map(function (e) { return logEntry(e, ch); }).join('') + '</div>';
    var dialog = '<section class="dk-dialog log-panel">' + midHead + logHtml + sceneComposerHtml(conv) +
      '<div class="composer-note">Enter 发送 · Shift+Enter 换行 · ' + (onlineReady() ? '在线叙事已接入（流式）' : '离线规则叙事；到「我」页填 API Key 可接入在线模型') + '</div></section>';

    var statusBox = (onSheet ? sceneStatusHtml(conv, w, ch, loc) : '<section class="dk-box"><div class="hint">角色面板插件已关闭，属性仍会在后台记录。</div></section>') + sceneJournalHtml(conv);
    var mapHtml;
    if (onMap) mapHtml = sceneMapHtml(w, conv);
    else mapHtml = '<section class="dk-box dk-map"><div class="dk-head"><span class="eyebrow">MAP / 地图</span><span class="dk-meta">已关闭</span></div><div class="hint">地图插件已关闭。你仍可以输入「前往某地」尝试旅行，但只有被点亮的地点才能到达。</div></section>';
    var rightBox = mapHtml + sceneDiceHtml(conv) + sceneOptionsHtml(conv, w, loc);

    var deck = '<div class="scene-deck">' +
      '<div class="dk-col dk-col-status">' + statusBox + '</div>' +
      '<div class="dk-col dk-col-mid">' + dialog + '</div>' +
      '<div class="dk-col dk-col-right">' + rightBox + '</div>' +
      '</div>';
    var appendix = tab ? '<div class="panel log-panel appendix" id="scene-appendix"><div class="dk-dialog-head"><div><span class="eyebrow">APPENDIX / 附录</span><span class="dk-sub">' + esc(tab) + '</span></div><div class="dk-dialog-tools"><button type="button" class="tab active" data-act="scene-tab" data-tab="现场">收起 ×</button></div></div>' + sceneTabBody(conv, w, loc, ch, tab, onTime, onInv, onSheet) + '</div>' : '';
    return banner + toolsHtml + deck + appendix;
  }

  function syncDiscovery(conv, w) {
    if (!w || !w.map || !w.map.discovered) return;
    var disc = w.map.discovered;
    var base = S.worlds[conv.worldId];
    if (base) {
      if (!base.map || base.map.mode !== 'vector') { /* 文本/图片地图保持原样，但仍记录点亮 */ if (!base.map) base.map = { mode: 'vector', layers: [], discovered: [] }; if (!base.map.discovered) base.map.discovered = []; }
      if (base.map && base.map.discovered) disc.forEach(function (id) { if (base.map.discovered.indexOf(id) < 0) base.map.discovered.push(id); });
    }
    (conv.dlcIds || []).forEach(function (did) {
      var d = S.worlds[did]; if (!d || !d.map) return;
      if (d.map.mode === 'vector') { if (!d.map.discovered) d.map.discovered = []; disc.forEach(function (id) { if (d.map.discovered.indexOf(id) < 0) d.map.discovered.push(id); }); }
    });
    locsOf(w).forEach(function (l) { if (w.map.discovered.indexOf(l.id) >= 0) { return; } });
  }


  /* ---------- 角色页：单框拆分 + 角色库 ---------- */
  function charDraftForm(d) {
    return '<form id="char-form" class="panel panel-pad" style="margin-top:14px">' +
      '<div class="section-title" style="margin-bottom:10px">PREVIEW / 角色草稿 · 可修改后保存</div>' +
      '<div class="form-grid-2"><div class="field"><label class="label">姓名</label><input class="input" name="name" value="' + esc(d.name || '') + '"></div>' +
      '<div class="field"><label class="label">身份</label><input class="input" name="role" value="' + esc(d.role || '') + '"></div></div>' +
      '<div class="field"><label class="label">简介</label><textarea class="textarea short" name="desc">' + esc(d.desc || '') + '</textarea></div>' +
      '<div class="form-grid-2"><div class="field"><label class="label">装备</label><input class="input" name="gear" value="' + esc(d.gear || '') + '"></div>' +
      '<div class="field"><label class="label">口头禅</label><input class="input" name="quote" value="' + esc(d.quote || '') + '"></div></div>' +
      '<div class="stat-inputs"><div class="stat-input"><label>体质</label><input class="input" type="number" min="1" max="10" name="body" value="' + d.body + '"></div><div class="stat-input"><label>理智</label><input class="input" type="number" min="1" max="10" name="sanity" value="' + d.sanity + '"></div><div class="stat-input"><label>声望</label><input class="input" type="number" min="1" max="10" name="fame" value="' + d.fame + '"></div></div>' +
      '<div class="field" style="margin-top:12px"><label class="label">名字颜色</label><select class="select" name="color">' + COLORS.map(function (c) { return '<option value="' + c.value + '"' + (safeColor(d.color) === c.value ? ' selected' : '') + '>' + c.name + '</option>'; }).join('') + '</select></div>' +
      '<div class="btn-row"><button type="submit" class="btn primary">保存这张角色卡</button><button type="button" class="btn" data-act="draft-cancel">放弃草稿</button></div></form>';
  }

  function pageChars() {
    var html = '<div class="section-head"><div class="left"><span class="section-title">CHARACTERS / 角色库</span><h2>做一张能走进世界的角色卡</h2></div></div>';
    html += '<div class="hint" style="margin-bottom:12px">写一段话就行：姓名、身份、三属性（体质 / 理智 / 声望，各 1–10）、装备与一句口头禅。夜航会先拆成草稿，过目改完再保存；没有 API Key 也能用本地规则拆。</div>';
    html += '<div class="panel panel-pad"><div class="field"><label class="label">一句话写一个角色</label><textarea class="textarea" id="char-text" maxlength="2000" placeholder="例如：赛拉，旧码头的守夜人，体质 7、理智 8、声望 4。随身带一盏生锈的提灯和半张潮汐表。口头禅：「灯还亮着，就说明有人没回来。」"></textarea></div><button type="button" class="btn primary" id="char-split">拆成草稿 →</button></div>';
    if (DRAFT && DRAFT.kind === 'char') html += charDraftForm(DRAFT);
    html += '<div class="section-head"><div class="left"><span class="section-title">ROSTER / 已保存角色</span><span>' + S.chars.length + ' 张</span></div></div>';
    if (!S.chars.length) html += '<div class="empty panel"><h3>还没有角色卡</h3><p>不建卡也能用默认的「旅人」进场；建一张，三属性与装备会带进每一场选了 TA 的对话。</p></div>';
    else html += '<div class="char-list">' + S.chars.map(function (c) {
      var active = S.currentCharId === c.id;
      return '<article class="panel char-card" style="margin-bottom:10px"><div class="char-top"><span class="avatar" style="background:' + safeColor(c.color) + '">' + esc(initial(c.name)) + '</span><div><div class="char-name">' + esc(c.name) + (active ? ' <span class="chip coral">当前角色</span>' : '') + '</div><div class="char-role">' + esc(c.role) + ' · 体质 ' + c.body + ' / 理智 ' + c.sanity + ' / 声望 ' + c.fame + '</div></div></div>' +
        (c.desc ? '<p class="char-quote">' + esc(c.desc) + '</p>' : '') + (c.gear ? '<div class="hint">装备：' + esc(c.gear) + '</div>' : '') +
        '<div class="char-actions"><button type="button" class="btn small' + (active ? '' : ' primary') + '" data-act="set-char" data-id="' + esc(c.id) + '">' + (active ? '已是当前角色' : '设为当前角色') + '</button><button type="button" class="btn small danger" data-act="del-char" data-id="' + esc(c.id) + '">删除</button></div></article>';
    }).join('') + '</div>';
    return html;
  }

  /* ---------- 创作页：四类内容、单框拆字段 ---------- */
  function worldDraftForm(d, kind) {
    var locLines = (d.locations || []).map(function (l) { return l.name + '|' + (l.desc || '') + '|' + (l.hook || ''); }).join('\n');
    return '<form id="world-form" class="panel panel-pad" style="margin-top:14px">' +
      '<div class="section-title" style="margin-bottom:10px">PREVIEW / ' + (kind === 'dlc' ? 'DLC 世界书草稿' : '世界书草稿') + ' · 可修改后保存</div>' +
      '<div class="field"><label class="label">' + (kind === 'dlc' ? 'DLC 名称' : '世界书名称') + ' <span class="req">必填</span></label><input class="input" name="name" value="' + esc(d.name || '') + '"></div>' +
      '<div class="field"><label class="label">背景</label><textarea class="textarea tall" name="background">' + esc(d.background || '') + '</textarea></div>' +
      '<div class="field"><label class="label">规矩（魔法浓度 / 法则 / 禁忌，每行一条）<span class="opt">可选</span></label><textarea class="textarea" name="rules">' + esc(d.rules || '') + '</textarea></div>' +
      '<div class="field"><label class="label">地点（每行：名称|描述|钩子）<span class="opt">可选</span></label><textarea class="textarea" name="locations" placeholder="旧码头|木桩上挂着一排生锈的灯|守夜人说，昨晚有人从水里爬上来">' + esc(locLines) + '</textarea></div>' +
      '<div class="field"><label class="label">传说（每行一条）<span class="opt">可选</span></label><textarea class="textarea short" name="legends">' + esc((d.legends || []).join('\n')) + '</textarea></div>' +
      '<div class="btn-row"><button type="submit" class="btn primary">' + (kind === 'dlc' ? '保存这本 DLC 世界书' : '保存并发布世界书') + '</button><button type="button" class="btn" data-act="draft-cancel">返回更改</button></div></form>';
  }

  function scriptDraftForm(d) {
    return '<form id="script-form" class="panel panel-pad" style="margin-top:14px">' +
      '<div class="section-title" style="margin-bottom:10px">PREVIEW / 剧本草稿 · 可修改后保存</div>' +
      '<div class="field"><label class="label">剧本名 <span class="req">必填</span></label><input class="input" name="title" value="' + esc(d.title || '') + '"></div>' +
      '<div class="form-grid-3"><div class="field"><label class="label">等级</label><input class="input" name="level" value="' + esc(d.level || '1–3 级') + '"></div><div class="field"><label class="label">人数</label><input class="input" name="players" value="' + esc(d.players || '1–4 人') + '"></div><div class="field"><label class="label">长度</label><input class="input" name="length" value="' + esc(d.length || '3 次聚会') + '"></div></div>' +
      '<div class="field"><label class="label">梗概</label><textarea class="textarea short" name="pitch">' + esc(d.pitch || '') + '</textarea></div>' +
      '<div class="field"><label class="label">三幕 / 场景（每行一幕）</label><textarea class="textarea" name="scenes">' + esc((d.scenes || []).join('\n')) + '</textarea></div>' +
      '<div class="field"><label class="label">钩子（每行一条）</label><textarea class="textarea short" name="hooks">' + esc((d.hooks || []).join('\n')) + '</textarea></div>' +
      '<div class="field"><label class="label">报酬</label><input class="input" name="reward" value="' + esc(d.reward || '') + '"></div>' +
      '<div class="field"><label class="label">剧本权限</label>' +
        '<label class="choice"><input type="checkbox" name="perm_custom_opening" checked> 开放自定义开局</label>' +
        '<label class="choice"><input type="checkbox" name="perm_custom_characters" checked> 允许自建人物</label>' +
        '<label class="choice"><input type="checkbox" name="perm_dlc_scripts" checked> 允许额外 DLC 剧本</label>' +
        '<label class="choice"><input type="checkbox" name="perm_pov_switch" checked> 允许切换叙述视角</label></div>' +
      '<label class="choice"><input type="checkbox" name="ai_check"> 发布前用 AI 检查与世界的兼容性（可选）</label>' +
      '<div class="btn-row" style="margin-top:12px"><button type="submit" class="btn primary">保存剧本</button><button type="button" class="btn" data-act="draft-cancel">放弃草稿</button></div></form>';
  }

  function pageCreate(args) {
    args = args || [];
    if (args[0] && ['world', 'dlc', 'script', 'char'].indexOf(args[0]) >= 0) {
      if (S.ui.createKind !== args[0]) { S.ui.createKind = args[0]; DRAFT = null; }
      if (args[1]) S.ui.createParent = args[1];
    }
    var kind = S.ui.createKind || 'world';
    var kindLabel = { world: '主世界书', dlc: 'DLC 世界书', script: '剧本', char: '角色' };
    var parent = S.ui.createParent || '';
    var html = '<div class="section-head"><div class="left"><span class="section-title">CREATION STUDIO / 创作</span></div></div>';
    html += '<div class="hint" style="margin-bottom:10px">这里只写四样东西：主世界书、DLC 世界书、剧本、角色。规则是世界书里的条目；写一大段也可以，先拆成草稿，再逐栏修改、保存。所有内容只存在本机。</div>';
    html += '<div class="choice-row" style="margin-bottom:10px">' + [['world', '世界书'], ['dlc', 'DLC 世界书'], ['script', '剧本'], ['char', '角色']].map(function (k) { return '<button type="button" class="choice' + (kind === k[0] ? ' active' : '') + '" style="' + (kind === k[0] ? 'border-color:rgba(217,90,62,.55);background:#fbeadf;color:var(--coral2)' : '') + '" data-act="create-kind" data-kind="' + k[0] + '">' + k[1] + '</button>'; }).join('') + '</div>';
    if (kind === 'dlc') {
      var mains = mainWorlds();
      html += '<div class="field"><label class="label">挂在哪本主世界书下面 <span class="req">必填</span></label>' + (mains.length ? '<select class="select" id="create-parent">' + mains.map(function (w) { return '<option value="' + esc(w.id) + '"' + (parent === w.id ? ' selected' : '') + '>' + esc(w.name) + '</option>'; }).join('') + '</select>' : '<div class="err">还没有主世界书。先写一本主书，DLC 不能单独存在。</div>') + '<div class="hint">DLC 是增量补丁：只追加新地点、新规则、新传说，不重写主书；主书优先。</div></div>';
    }
    if (kind === 'script') {
      var ws = worldList();
      if (!parent || !S.worlds[parent]) parent = ws.length ? ws[0].id : '';
      html += '<div class="field"><label class="label">父世界书 <span class="req">必填</span></label>' + (ws.length ? '<select class="select" id="create-parent">' + ws.map(function (w) { return '<option value="' + esc(w.id) + '"' + (parent === w.id ? ' selected' : '') + '>' + esc(w.name) + (w.kind === 'dlc' ? '（DLC）' : '') + '</option>'; }).join('') + '</select>' : '<div class="err">还没有世界书。先写一本，剧本必须挂在世界书下面。</div>') + '</div>';
    }
    if (kind === 'char') {
      html += '<div class="panel panel-pad"><div class="field"><label class="label">一句话写一个角色</label><textarea class="textarea" id="create-text" maxlength="2000" placeholder="姓名、身份、体质/理智/声望、装备、口头禅……"></textarea></div><button type="button" class="btn primary" id="create-split">拆成草稿 →</button><div class="hint">也可以到「角色」页管理已有角色卡。</div></div>';
    } else {
      var ph = kind === 'script' ? '剧本名、梗概、三幕、钩子、报酬……' : kind === 'dlc' ? '写这一本 DLC 追加了什么：新的街区、新的规则、新的传说……' : '把世界设定、规则、地点、传说混在一段里也可以，点「拆成草稿」后会被整理成可逐栏修改的草稿。也可以只写一句构想，例如：一座退潮时才露出第二层城区的雾港。';
      html += '<div class="panel panel-pad"><div class="field"><label class="label">01 · 把想法写在这里</label><textarea class="textarea tall" id="create-text" maxlength="4000" placeholder="' + esc(ph) + '"></textarea></div>' +
        '<div class="btn-row"><button type="button" class="btn primary" id="create-split">拆成草稿 →</button>' + (kind === 'world' ? '<button type="button" class="btn" data-act="fill-example">填示例（雾港纪事）</button>' : '') + '</div>' +
        '<div class="hint">本地规则也能拆；在「我 → 在线叙事」填了 Key 后，会先用 AI 拆栏，再用本地规则兜底。' + (kind === 'script' ? ' 剧本发布在当前选中的父世界书下。' : '') + '</div></div>';
    }
    if (DRAFT && (DRAFT.kind === kind || (kind === 'dlc' && DRAFT.kind === 'world') || (kind === 'world' && DRAFT.kind === 'world'))) {
      if (kind === 'world' || kind === 'dlc') html += worldDraftForm(DRAFT, kind);
      else if (kind === 'script') html += scriptDraftForm(DRAFT);
      else if (kind === 'char') html += charDraftForm(DRAFT);
    }
    /* 我发布的 */
    var mine = [];
    worldList().forEach(function (w) { mine.push({ type: w.kind === 'dlc' ? 'DLC 世界书' : '世界书', title: w.name, at: w.createdAt, href: '#/world/' + enc(w.id) }); });
    (S.scripts || []).forEach(function (s) { mine.push({ type: '剧本', title: s.title, at: s.createdAt, href: '#/world/' + enc(s.worldId) }); });
    S.chars.forEach(function (c) { mine.push({ type: '角色', title: c.name, at: now(), href: '#/chars' }); });
    mine.sort(function (a, b) { return (b.at || 0) - (a.at || 0); });
    html += '<div class="section-head"><div class="left"><span class="section-title">MY PUBLISHED / 我发布的</span></div></div>';
    if (!mine.length) html += '<div class="empty panel"><p style="margin:0">还什么都没发布。先写一本世界书，或者一张只有一句话的角色卡。</p></div>';
    else html += '<div class="panel panel-pad">' + mine.slice(0, 12).map(function (m) { return '<div style="display:flex;justify-content:space-between;align-items:center;gap:10px;padding:7px 0;border-bottom:1px dashed rgba(176,138,79,.25)"><span><b>' + esc(m.type) + '</b> · ' + esc(m.title) + ' <span class="hint">' + new Date(m.at || now()).toLocaleString() + '</span></span><a class="btn small" href="' + m.href + '">查看</a></div>'; }).join('') + '</div>';
    return html;
  }

  /* ---------- 新手教程 ---------- */
  var TUTORIAL = [
    { title: '写第一本世界书', body: '打开「创作 → 世界书」，把想法写进大框，点「拆成草稿」，过目修改后保存。背景、规矩、地点、传说都在这一页。', link: '#/create', linkText: '去写世界书 →' },
    { title: '做一张角色卡', body: '到「角色」页用一段话写一个人，拆成草稿后保存。体质、理智、声望各 1–10；也可以直接不建卡，用默认的「旅人」进场。', link: '#/chars', linkText: '去做角色 →' },
    { title: '开一场对话', body: '到「对话」页，按 7 步挑主书、DLC、剧本、出场人物、叙述视角与存档名。同一本书可以开任意多场互不干扰的对话。', link: '#/dialogue', linkText: '去开对话 →' },
    { title: '走进场景，用时间与检定', body: '在「对话」里输入行动。D20 + 属性对抗难度；优势取高、劣势取低。时间从第 1 日 08:00 初秋开始，每回合 +10 分钟，旅行 +15 分钟，30 天换季。', link: '', linkText: '' },
    { title: '剧本与 DLC', body: '世界书详情右栏写剧本（三幕、钩子、报酬与四项权限）；主书下再写 DLC 世界书，只追加新地点、新规则、新传说，主书优先。', link: '#/worlds', linkText: '去世界书 →' },
    { title: '多层地图与旅行', body: '地图分地形、气候、政区、路线四层向量图，按探索与提及点亮节点。输入「前往某地」或点地图下的按钮，一程走不完会停在过渡地形。', link: '', linkText: '' },
    { title: '八个插件', body: '在场景「设定」页按场开关：物品栏、地图、角色面板、世界输入、时线、动态视觉、时间、人味语感。每个新对话继承世界书默认值。', link: '', linkText: '' },
    { title: '备份、离线与 API Key', body: '不填 Key 也能离线跑团。到「我」页可切换界面主题、字号与动效；填 API Key 后接在线叙事；导出存档会打包全部世界书、剧本、角色与对话。', link: '#/me', linkText: '去「我」页 →' }
  ];
  function pageTutorial() {
    var done = S.tutorial.done || [];
    var html = '<section class="panel hero"><div class="hero-copy"><div class="script tut-script">First Steps</div><div class="eyebrow">新手教程 · QUICK START</div><h1 class="display">第一次翻开夜航，<span class="coral">从这里开始。</span></h1><p class="lead">八步，从空书架走到第一回合。每一步都有一句该做什么、一个可以点的按钮；做完一步就勾一下，进度会留在这次会话里。也可以先跳到「说明书」查细节。</p><div class="btn-row"><a class="btn primary cta" href="#/create"><span class="cta-zh">写第一本世界书</span><span class="cta-en">Create a World</span></a><a class="btn cta" href="#/manual"><span class="cta-zh">翻说明书</span><span class="cta-en">Read the Manual</span></a></div></div></section>';
    html += '<div class="progress" style="margin:14px 2px"><span>教程进度 <b>' + done.length + ' / ' + TUTORIAL.length + '</b></span><div style="height:6px;background:rgba(176,138,79,.2);border-radius:99px;overflow:hidden;margin-top:6px"><div style="height:100%;width:' + Math.round(done.length / TUTORIAL.length * 100) + '%;background:linear-gradient(90deg,#e3654a,#cc4c33)"></div></div></div>';
    html += TUTORIAL.map(function (t, i) {
      var isDone = done.indexOf(i) >= 0;
      return '<section class="tut-step' + (isDone ? ' done' : '') + '"><div class="tut-head"><span class="num">第 ' + (i + 1) + ' 步</span><h3>' + esc(t.title) + '</h3><span class="tut-done-tag">已完成</span><label class="star-check" title="标记完成"><input type="checkbox" class="tut-check" data-tut="' + i + '"' + (isDone ? ' checked' : '') + '></label></div><div class="tut-body"><div><p>' + esc(t.body) + '</p>' + (t.link ? '<a class="btn small" href="' + t.link + '">' + esc(t.linkText) + '</a>' : '') + '</div></div></section>';
    }).join('');
    return html;
  }

  function refreshTutorial() {
    var done = S.tutorial.done || [];
    var p = $('#tut-progress'); if (p) p.textContent = '教程进度 ' + done.length + ' / ' + TUTORIAL.length;
    $$('.tut-step').forEach(function (el, i) { el.classList.toggle('done', done.indexOf(i) >= 0); var cb = $('.tut-check', el); if (cb) cb.checked = done.indexOf(i) >= 0; });
  }

  /* ---------- 说明书 / 我 ---------- */
  function pageManual() {
    return '<div class="panel panel-pad" style="margin-bottom:12px"><div class="eyebrow">A FIELD GUIDE TO NIGHTVOYAGE · 说明书</div><h2 style="margin:6px 0">把一本书，变成能走进去的世界。</h2><p class="hint" style="margin:0">这份说明书讲夜航 · 世界书 v' + APP_VERSION + ' 怎么用：主世界书、DLC、剧本、对话、书页四栏场景、投骰动画、多层地图、时间与八个插件。第一次使用可以先看「新手教程」。</p><div class="btn-row" style="margin-top:10px"><a class="btn primary small" href="#/tutorial">打开新手教程 →</a></div></div><iframe class="manual-frame" src="manual.html" title="夜航说明书"></iframe>';
  }

  function pageMe() {
    var p = S.profile;
    var html = '<div class="section-head"><div class="left"><span class="section-title">PROFILE / 我</span></div></div>';
    html += '<div class="panel panel-pad me-card"><div class="profile-card"><div class="profile-avatar" style="background:' + safeColor(p.color) + '">' + esc(initial(p.name)) + '</div><div style="flex:1"><div class="eyebrow">PROFILE / 旅人</div><div class="profile-name">' + esc(p.name) + '</div><div class="profile-sub">' + esc((charById(S.currentCharId) || {}).name || '未选角色卡') + ' · ' + esc(p.color) + '</div></div></div>' +
      '<div class="field" style="margin-top:12px"><label class="label">显示名</label><input class="input" id="me-name" maxlength="16" value="' + esc(p.name) + '"></div>' +
      '<div class="field"><label class="label">名字颜色（十色任选）</label><div class="color-grid">' + COLORS.map(function (c) { return '<button type="button" class="color-pick' + (safeColor(p.color) === c.value ? ' active' : '') + '" style="background:' + c.value + '" data-act="pick-color" data-color="' + c.value + '">' + c.name + '</button>'; }).join('') + '</div></div>' +
      '<div class="btn-row"><button type="button" class="btn primary" id="me-save-profile">保存身份</button></div></div>';
    html += '<div class="panel panel-pad me-card"><div class="section-title">INTERFACE / 界面</div><p class="hint" style="margin:6px 0 10px">主题、字号与动效只影响本机界面，不改存档。高对比会关掉纸纹与毛玻璃，把文字和边框压深。</p>' +
      '<div class="ui-grid"><div><div class="label">界面主题</div><div class="radio-row"><label class="choice"><input type="radio" name="me-theme" value="cream"' + (S.ui.theme === 'cream' ? ' checked' : '') + '> 奶油纸</label><label class="choice"><input type="radio" name="me-theme" value="contrast"' + (S.ui.theme === 'contrast' ? ' checked' : '') + '> 高对比</label></div></div>' +
      '<div><div class="label">字体大小</div><div class="radio-row"><label class="choice"><input type="radio" name="me-font" value="normal"' + (S.ui.font === 'normal' ? ' checked' : '') + '> 标准</label><label class="choice"><input type="radio" name="me-font" value="large"' + (S.ui.font === 'large' ? ' checked' : '') + '> 大号</label></div></div>' +
      '<div><div class="label">界面动效</div><div class="radio-row"><label class="choice"><input type="radio" name="me-motion" value="full"' + (S.ui.motion === 'full' ? ' checked' : '') + '> 完整</label><label class="choice"><input type="radio" name="me-motion" value="reduce"' + (S.ui.motion === 'reduce' ? ' checked' : '') + '> 减弱</label></div></div></div></div>';
    html += '<div class="panel panel-pad me-card"><div class="section-title">ACTIVE CHARACTER / 角色卡</div><p class="hint" style="margin:6px 0 8px">' + (S.chars.length ? '换卡只换属性与身份，不会改你上面挑的名字颜色，也不会追溯修改已经进行中的对话。' : '还没有角色卡。到「角色」页做一张，也可以直接用默认的「旅人」进场——属性与身份会在第一次进场景时自动建好。') + '</p><div class="btn-row"><select class="select" id="me-char" style="max-width:320px"><option value="">默认旅人（8 / 8 / 2）</option>' + S.chars.map(function (c) { return '<option value="' + esc(c.id) + '"' + (S.currentCharId === c.id ? ' selected' : '') + '>' + esc(c.name) + '（' + c.body + ' / ' + c.sanity + ' / ' + c.fame + '）</option>'; }).join('') + '</select><a class="btn" href="#/chars">去做一张角色卡 →</a></div></div>';
    html += '<div class="panel panel-pad me-card"><div class="section-title">MODEL / 在线叙事（可选）</div><p class="hint" style="margin:6px 0 10px">不填也能玩：本地规则写旁白、记忆、事件照常落盘。填了 Key，会把世界书、检索到的记忆与最近对话交给模型，句子更长，也更接得住你的话。Key 只留在这台设备的本机存储里，不进世界存档。</p>' +
      '<div class="field"><label class="label">API Key</label><input class="input" id="me-key" type="password" autocomplete="off" placeholder="sk-..." value="' + esc(S.settings.apiKey) + '"></div>' +
      '<div class="form-grid-2"><div class="field"><label class="label">Base URL</label><input class="input" id="me-base" value="' + esc(S.settings.baseUrl) + '"></div><div class="field"><label class="label">模型名</label><input class="input" id="me-model" value="' + esc(S.settings.model) + '"></div></div>' +
      '<div class="btn-row"><button type="button" class="btn primary" id="me-save-model">保存模型设置</button><span class="hint">' + (onlineReady() ? '已接入在线优先' : '未填 Key，离线优先') + '</span></div></div>';
    var st = stats();
    html += '<div class="panel panel-pad me-card"><div class="section-title">ARCHIVE / 存档</div><div class="kv-row"><span>世界书</span><b>' + st.worlds + ' 主 + ' + st.dlc + ' DLC</b></div><div class="kv-row"><span>地点</span><b>' + st.locs + '</b></div><div class="kv-row"><span>角色卡</span><b>' + st.chars + '</b></div><div class="kv-row"><span>剧本</span><b>' + st.scripts + '</b></div><div class="kv-row"><span>已启程对话</span><b>' + st.convs + '</b></div><div class="kv-row"><span>记忆</span><b>' + st.memories + '</b></div>' +
      '<div class="btn-row" style="margin-top:12px"><button type="button" class="btn primary" data-act="export-backup">导出存档 JSON</button><button type="button" class="btn" data-act="import-backup">导入存档</button><input type="file" id="me-import-file" accept="application/json,.json" class="hidden" style="display:none"><button type="button" class="btn danger" data-act="clear-all">清空所有数据</button></div>' +
      '<div class="hint" style="margin-top:8px">导出文件包含全部世界书、DLC、剧本、角色、对话与设置（包括 API Key）。请自己妥善保管，不要发给陌生人。导入会整份替换当前存档。</div></div>';
    html += '<div class="panel panel-pad me-card"><div class="section-title">ABOUT / 关于</div><div class="kv-row"><span>夜航 · 世界书</span><b>Android v' + APP_VERSION + '</b></div><div class="kv-row"><span>引擎</span><b>离线优先 · 事件溯源记忆</b></div><div class="kv-row"><span>插件</span><b>' + PLUGINS.length + ' 个</b></div><div class="hint" style="margin-top:8px">MIT License · 代码与文档开源在 GitHub nightvoyage。当前版本与桌面 v2.4 同步：八入口、对话存档、DLC 世界书、剧本、多层向量地图、时间与单框创作；场景为书页三栏（宽屏三栏 / 手机堆叠：对话、角色状态与日志、地图 / 选项投骰区），属性、物品与世界设定只读，不能手动加点或凭空添物。</div></div>';
    return html;
  }

  function exportBackup() {
    var data = JSON.stringify(Object.assign({}, S, { exportedAt: now(), appVersion: APP_VERSION }), null, 2);
    try {
      var blob = new Blob([data], { type: 'application/json' });
      var url = URL.createObjectURL(blob);
      var a = document.createElement('a');
      a.href = url; a.download = 'nightvoyage-backup-' + new Date().toISOString().slice(0, 10) + '.json';
      document.body.appendChild(a); a.click(); document.body.removeChild(a);
      setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
      toast('已导出存档 JSON');
    } catch (e) { toast('导出失败：当前 WebView 不支持文件下载。'); }
  }
  function importBackupFile(file) {
    if (!file) return;
    var reader = new FileReader();
    reader.onload = function () {
      try {
        var raw = JSON.parse(String(reader.result || 'null'));
        if (!raw || typeof raw !== 'object') throw new Error('bad');
        S = normalizeState(raw);
        save(); toast('存档已导入'); go('#/home');
      } catch (e) { toast('导入失败：这不是有效的夜航存档。'); }
    };
    reader.readAsText(file);
  }


  /* ---------- 表单读取 ---------- */
  function fv(form, name) { var el = form ? form.querySelector('[name="' + name + '"]') : null; return el ? String(el.value || '').trim() : ''; }
  function fc(form, name) { var el = form ? form.querySelector('[name="' + name + '"]') : null; return !!(el && el.checked); }
  function textLines(s) { return String(s || '').split(/\r?\n/).map(function (x) { return x.trim(); }).filter(Boolean); }
  function readScriptForm(form) {
    return {
      title: fv(form, 'title'), level: fv(form, 'level') || '1–3 级', players: fv(form, 'players') || '1–4 人', length: fv(form, 'length') || '3 次聚会',
      pitch: fv(form, 'pitch'), scenes: textLines(fv(form, 'scenes')), hooks: textLines(fv(form, 'hooks')), reward: fv(form, 'reward'),
      permissions: { custom_opening: fc(form, 'perm_custom_opening'), custom_characters: fc(form, 'perm_custom_characters'), dlc_scripts: fc(form, 'perm_dlc_scripts'), pov_switch: fc(form, 'perm_pov_switch') },
      dlcWorlds: $$('[name="dlc_worlds"]', form).filter(function (x) { return x.checked; }).map(function (x) { return x.value; }),
      aiCheck: fc(form, 'ai_check')
    };
  }
  function readWorldForm(form) {
    var locs = textLines(fv(form, 'locations')).map(parseLocLine).filter(Boolean);
    return Object.assign({}, DRAFT || {}, {
      name: fv(form, 'name'), background: fv(form, 'background'), rules: fv(form, 'rules'),
      locations: locs, legends: textLines(fv(form, 'legends'))
    });
  }
  function readCharForm(form) {
    return {
      name: fv(form, 'name'), role: fv(form, 'role') || '无籍旅人', desc: fv(form, 'desc'), gear: fv(form, 'gear'), quote: fv(form, 'quote'),
      body: clampInt(fv(form, 'body'), 1, 10, 8), sanity: clampInt(fv(form, 'sanity'), 1, 10, 8), fame: clampInt(fv(form, 'fame'), 1, 10, 2),
      color: fv(form, 'color') || '#e8c372'
    };
  }
  function exampleText() {
    var parts = [EXAMPLE.name, '背景：' + EXAMPLE.background, '规则：'];
    EXAMPLE.rules.split('\n').forEach(function (x) { if (x) parts.push(x); });
    parts.push('地点：');
    EXAMPLE.locations.forEach(function (l) { parts.push(l.name + '|' + l.desc + '|' + l.hook); });
    parts.push('传说：');
    EXAMPLE.legends.forEach(function (x) { if (x) parts.push(x); });
    return parts.join('\n');
  }

  /* ---------- 对话创建 ---------- */
  function autoConvTitle(main) {
    var n = convList().filter(function (c) { return c.worldId === main.id; }).length + 1;
    return main.name + ' ' + (n < 10 ? '00' + n : n < 100 ? '0' + n : String(n));
  }
  function createConversationFromWizard() {
    var wz = ensureWizard();
    var main = S.worlds[wz.worldId];
    if (!main) { toast('先写一本主世界书，才能开对话。'); return; }
    var auto = autoConvTitle(main);
    var title = String(wz.title || '').trim() || auto;
    if (title.length > 40) title = title.slice(0, 40);
    if (convList().some(function (c) { return c.title === title; })) title = auto;
    var ch = charById(wz.characterId) || defaultChar();
    var conv = normConv({
      id: uid('conv'), worldId: main.id, title: title,
      dlcIds: (wz.dlcIds || []).filter(function (id) { return S.worlds[id] && S.worlds[id].kind === 'dlc'; }),
      scriptId: wz.scriptId || '', dlcScriptIds: (wz.dlcScriptIds || []).slice(),
      characterId: wz.characterId || '', pov: wz.pov || 'ttrpg',
      createdAt: now(), updatedAt: now(), tick: 0, started: false,
      stats: { body: ch.body, sanity: ch.sanity, fame: ch.fame },
      log: [], memories: [], inventory: [], facts: [], plugins: {}
    }, null, main, { body: ch.body, sanity: ch.sanity, fame: ch.fame });
    if (!conv) { toast('对话创建失败，请再试一次。'); return; }
    S.conversations[conv.id] = conv;
    S.currentWorldId = main.id;
    S.currentCharId = conv.characterId || S.currentCharId;
    S.ui.dlgWizard = null;
    save();
    toast('对话已建好，正在进入…');
    go('#/scene/' + enc(conv.id));
  }
  function lastConvId() {
    var r = parseHash();
    return (r.page === 'scene' && r.args[0]) ? r.args[0] : '';
  }

  /* ---------- 世界书页接线 ---------- */
  function wireWorld(wid) {
    var form = $('#script-form');
    if (form) form.addEventListener('submit', function (e) {
      e.preventDefault();
      var wid0 = wid || parseHash().args[0] || '';
      var d = readScriptForm(form);
      var s = saveScriptDraft(d, wid0, d.aiCheck);
      if (s) { go('#/world/' + enc(wid0)); }
    });
  }

  /* ---------- 对话页接线 ---------- */
  function dlgSyncFromDom(renderAfter) {
    var wz = ensureWizard();
    var selW = $('#dlg-world'); if (selW) wz.worldId = selW.value;
    var dlcs = $$('[data-dlg-dlc]').filter(function (x) { return x.checked; }).map(function (x) { return x.getAttribute('data-dlg-dlc'); });
    wz.dlcIds = dlcs;
    var selS = $('#dlg-script'); if (selS) wz.scriptId = selS.value;
    wz.dlcScriptIds = $$('[data-dlg-dscript]').filter(function (x) { return x.checked; }).map(function (x) { return x.getAttribute('data-dlg-dscript'); });
    var selC = $('#dlg-char'); if (selC) wz.characterId = selC.value;
    var povEl = $('input[name="dlg-pov"]:checked'); if (povEl) wz.pov = povEl.value;
    var titleEl = $('#dlg-title'); if (titleEl) wz.title = titleEl.value;
    var wz2 = ensureWizard();
    save();
    var sum = $('#dlg-summary-text'); if (sum) sum.innerHTML = esc(dialogueSummary());
    if (renderAfter) render();
    return wz2;
  }
  function wireDialogue() {
    var form = $('#dlg-form'); if (!form) return;
    form.addEventListener('submit', function (e) { e.preventDefault(); dlgSyncFromDom(false); createConversationFromWizard(); });
    var w = $('#dlg-world'); if (w) w.addEventListener('change', function () { S.ui.dlgWizard = { worldId: w.value }; save(); render(); });
    $$('[data-dlg-dlc]').forEach(function (cb) { cb.addEventListener('change', function () { dlgSyncFromDom(true); }); });
    var sc = $('#dlg-script'); if (sc) sc.addEventListener('change', function () { dlgSyncFromDom(true); });
    $$('[data-dlg-dscript]').forEach(function (cb) { cb.addEventListener('change', function () { dlgSyncFromDom(false); }); });
    var ch = $('#dlg-char'); if (ch) ch.addEventListener('change', function () { dlgSyncFromDom(false); });
    $$('input[name="dlg-pov"]').forEach(function (r) { r.addEventListener('change', function () { dlgSyncFromDom(false); }); });
    var title = $('#dlg-title'); if (title) title.addEventListener('input', function () { dlgSyncFromDom(false); });
  }

  /* ---------- 场景页接线 ---------- */
  function wireScene() {
    var archived = $('#mem-show-archived');
    if (archived) archived.addEventListener('change', function () { S.ui.memShowArchived = archived.checked; save(); render(); });
    var send = $('#btn-send');
    var cid = lastConvId();
    if (send) send.addEventListener('click', function () { submitAction(cid); });
    var input = $('#action-input');
    if (input) {
      input.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); submitAction(cid); }
      });
    }
    var lg = $('#log'); if (lg) { lg.scrollTop = lg.scrollHeight; }
    var roll = $('#deck-roll');
    var conv = cid ? S.conversations[cid] : null;
    if (roll && conv) {
      var rv = latestRollView(conv);
      if (rv) {
        var mark = String(roll.getAttribute('data-seq') || '0') + '|' + String(rv.value);
        if (conv._animMark !== mark) {
          conv._animMark = mark;
          animateDice(roll, Number(rv.value));
        }
      }
    }
    if (onlineReady() && !BUSY && conv) {
      var cw = composeWorld(conv);
      var cl = cw ? (locById(cw, conv.locId) || locsOf(cw)[0]) : null;
      if (cw && cl && (!conv.aiOptions || conv.aiOptions.tick !== conv.tick || conv.aiOptions.locId !== conv.locId)) {
        var cch = charForConv(conv);
        setTimeout(function () {
          if (lastConvId() === conv.id && !BUSY) generateSceneOptions(conv, cw, cl, cch);
        }, 80);
      }
    }
  }

  /* ---------- 角色页接线 ---------- */
  function wireChars() {
    var btn = $('#char-split');
    if (btn) btn.addEventListener('click', function () {
      var ta = $('#char-text'); var text = ta ? ta.value.trim() : '';
      if (!text) { toast('先写一点角色内容，再拆成草稿。'); if (ta) ta.focus(); return; }
      toast('正在拆分角色…');
      splitDraft('char', text, '', function (usedAI) {
        render(); toast(usedAI ? 'AI 已拆成角色草稿，请过目后保存。' : '已按本地规则拆成角色草稿，请过目后保存。');
      });
    });
    var form = $('#char-form');
    if (form) form.addEventListener('submit', function (e) {
      e.preventDefault();
      var d = readCharForm(form);
      if (!d.name) { toast('角色需要一个名字。'); return; }
      saveCharDraft(d); render(); toast('已保存角色卡');
    });
  }

  /* ---------- 创作页接线 ---------- */
  function wireCreate() {
    var btn = $('#create-split');
    if (btn) btn.addEventListener('click', function () {
      var kind = S.ui.createKind || 'world';
      var ta = $('#create-text'); var text = ta ? ta.value.trim() : '';
      if (!text) { toast('先写一点内容，再拆成草稿。'); if (ta) ta.focus(); return; }
      var parent = S.ui.createParent || (parseHash().args[1] || '');
      var pSel = $('#create-parent'); if (pSel) parent = pSel.value;
      if (kind === 'dlc' || kind === 'script') {
        if (!parent || !S.worlds[parent]) { toast(kind === 'dlc' ? '先写一本主世界书，DLC 不能单独存在。' : '先选一本父世界书。'); return; }
        S.ui.createParent = parent;
      }
      toast('正在拆分草稿…');
      splitDraft(kind, text, '', function (usedAI) {
        save(); render(); toast(usedAI ? 'AI 已把原文拆成草稿；请先过目，再修改并保存。' : '已按本地规则拆成草稿；请先过目，再修改并保存。');
      });
    });
    var parentSel = $('#create-parent'); if (parentSel) parentSel.addEventListener('change', function () { S.ui.createParent = parentSel.value; save(); });
    var wform = $('#world-form');
    if (wform) wform.addEventListener('submit', function (e) {
      e.preventDefault();
      var kind = (S.ui.createKind === 'dlc' || (DRAFT && DRAFT.kind === 'dlc')) ? 'dlc' : 'world';
      var d = readWorldForm(wform);
      if (!d.name) { toast('先写一个名字。'); return; }
      var parent = S.ui.createParent || (parseHash().args[1] || '');
      var pSel = $('#create-parent'); if (pSel) parent = pSel.value;
      var w = publishWorldDraft(d, kind, parent);
      if (w) { go('#/world/' + enc(w.id)); }
    });
    var sform = $('#script-form');
    if (sform) sform.addEventListener('submit', function (e) {
      e.preventDefault();
      var d = readScriptForm(sform);
      var parent = S.ui.createParent || (parseHash().args[1] || '');
      var pSel = $('#create-parent'); if (pSel) parent = pSel.value;
      if (!d.title) { toast('给剧本写一个名字。'); return; }
      var s = saveScriptDraft(d, parent, d.aiCheck);
      if (s) { toast('剧本已保存'); go('#/world/' + enc(s.worldId)); }
    });
    var cform = $('#char-form');
    if (cform) cform.addEventListener('submit', function (e) {
      e.preventDefault();
      var d = readCharForm(cform);
      if (!d.name) { toast('角色需要一个名字。'); return; }
      saveCharDraft(d); render(); toast('已保存角色卡');
    });
  }

  /* ---------- 教程 / 我 接线 ---------- */
  function wireTutorial() {
    $$('.tut-check').forEach(function (cb) {
      cb.addEventListener('change', function () {
        var idx = parseInt(cb.getAttribute('data-tut'), 10);
        var done = (S.tutorial.done || []).slice();
        var at = done.indexOf(idx);
        if (cb.checked && at < 0) done.push(idx);
        if (!cb.checked && at >= 0) done.splice(at, 1);
        done.sort();
        S.tutorial.done = done; save();
        var n = done.length, total = TUTORIAL.length;
        var b = $('.progress b'); if (b) b.textContent = n + ' / ' + total;
        var bar = $('.progress div div'); if (bar) bar.style.width = Math.round(n / total * 100) + '%';
        var step = cb.closest ? cb.closest('.tut-step') : cb.parentNode.parentNode;
        if (step) step.classList.toggle('done', cb.checked);
      });
    });
  }
  function wireMe() {
    var saveBtn = $('#me-save-profile');
    if (saveBtn) saveBtn.addEventListener('click', function () {
      var n = $('#me-name'); var name = n ? n.value.trim() : '';
      S.profile.name = name || '旅人'; save(); render(); toast('身份已保存');
    });
    $$('[data-act="pick-color"]').forEach(function (el) {
      el.addEventListener('click', function (e) {
        e.preventDefault();
        S.profile.color = el.getAttribute('data-color') || '#e8c372';
        save(); render(); toast('颜色已更新');
      });
    });
    $$('input[name="me-theme"]').forEach(function (r) { r.addEventListener('change', function () { if (r.checked) { S.ui.theme = r.value; save(); applyPrefs(); } }); });
    $$('input[name="me-font"]').forEach(function (r) { r.addEventListener('change', function () { if (r.checked) { S.ui.font = r.value; save(); applyPrefs(); } }); });
    $$('input[name="me-motion"]').forEach(function (r) { r.addEventListener('change', function () { if (r.checked) { S.ui.motion = r.value; save(); applyPrefs(); } }); });
    var mc = $('#me-char'); if (mc) mc.addEventListener('change', function () { S.currentCharId = mc.value; save(); render(); toast('当前角色已切换'); });
    var mb = $('#me-save-model');
    if (mb) mb.addEventListener('click', function () {
      var k = $('#me-key'), b = $('#me-base'), m = $('#me-model');
      S.settings.apiKey = k ? k.value.trim() : '';
      S.settings.baseUrl = (b ? b.value.trim() : '') || 'https://api.deepseek.com';
      S.settings.model = (m ? m.value.trim() : '') || 'deepseek-chat';
      save(); render(); toast(onlineReady() ? '模型设置已保存，在线叙事已开启。' : '模型设置已保存（未填 Key，仍为离线优先）。');
    });
    var f = $('#me-import-file');
    if (f) f.addEventListener('change', function () { importBackupFile(f.files && f.files[0]); });
  }

  /* ---------- 弹窗 ---------- */
  var MODAL_OK = null;
  function openModal(html) {
    var m = $('#modal'), c = $('#modalCard');
    if (!m || !c) return;
    c.innerHTML = html; m.classList.remove('hidden');
  }
  function closeModal() {
    var m = $('#modal'), c = $('#modalCard');
    if (m) m.classList.add('hidden');
    if (c) c.innerHTML = '';
    MODAL_OK = null;
  }
  function confirmModal(title, text, okLabel, fn) {
    MODAL_OK = fn;
    openModal('<div class="modal-title">' + esc(title) + '</div><p class="hint" style="margin:8px 0 0">' + esc(text) + '</p><div class="btn-row end" style="margin-top:16px"><button type="button" class="btn" id="modal-cancel">取消</button><button type="button" class="btn danger" id="modal-ok">' + esc(okLabel || '确认') + '</button></div>');
  }

  /* ---------- 全局 data-act 分派 ---------- */
  function closestEl(el, sel) {
    while (el && el.nodeType === 1) { if (el.matches && el.matches(sel)) return el; el = el.parentElement; }
    return null;
  }
  function onActionClick(e) {
    var el = closestEl(e.target, '[data-act]');
    if (!el) return;
    var act = el.getAttribute('data-act');
    var convId, conv, mid, id;
    switch (act) {
      case 'map-layer':
        S.ui.mapLayer = el.getAttribute('data-layer') || 'terrain'; save(); render();
        var md = document.querySelector('#view details.map-details'); if (md) { md.open = true; try { md.scrollIntoView({ behavior: 'smooth', block: 'start' }); } catch (err) {} }
        break;
      case 'world-tab':
        S.ui.worldTab = decodeURIComponent(el.getAttribute('data-tab') || '背景'); save(); render(); break;
      case 'scene-tab': {
        S.ui.sceneTab = el.getAttribute('data-tab') || '现场'; save(); render();
        setTimeout(function () {
          var ap = document.getElementById('scene-appendix');
          if (ap) { try { ap.scrollIntoView({ behavior: 'smooth', block: 'start' }); } catch (err) {} }
          else if (S.ui.sceneTab === '现场') { try { window.scrollTo({ top: 0, behavior: 'smooth' }); } catch (err) {} }
        }, 40);
        break;
      }
      case 'roll': {
        convId = el.getAttribute('data-id') || ''; conv = S.conversations[convId]; if (!conv) break;
        if (BUSY) { toast('正在落笔，稍后再投。'); break; }
        var diceVal = 1 + Math.floor(Math.random() * 20);
        conv.rollView = { value: diceVal, label: '命运骰', formula: 'd20 ' + diceVal + ' · 仅作趣味，不改变属性与判定', note: '你想掷就掷——它不记账，也不改命。' };
        conv.rollSeq = (conv.rollSeq || 0) + 1;
        save(); render(); break;
      }
      case 'choice': {
        if (BUSY) break;
        var choiceText = el.getAttribute('data-text') || '';
        var choiceConv = lastConvId();
        if (choiceText && choiceConv) { S.ui.sceneTab = '现场'; runTurn(choiceConv, choiceText); }
        break;
      }
      case 'toggle-script-form': {
        var box = $('#script-studio'); if (box) box.classList.toggle('hidden');
        if (box && !box.classList.contains('hidden')) { try { box.scrollIntoView({ behavior: 'smooth', block: 'start' }); } catch (err) {} }
        break;
      }
      case 'del-script': {
        var sid = decodeURIComponent(el.getAttribute('data-id') || '');
        var sc = scriptById(sid); if (!sc) break;
        confirmModal('删除剧本', '《' + sc.title + '》删除后，引用它的对话会退回自由开局。', '删除', function () {
          S.scripts = S.scripts.filter(function (x) { return x.id !== sid; });
          Object.keys(S.conversations).forEach(function (k) {
            var c = S.conversations[k];
            if (c.scriptId === sid) c.scriptId = '';
            c.dlcScriptIds = (c.dlcScriptIds || []).filter(function (x) { return x !== sid; });
          });
          save(); render(); toast('剧本已删除');
        });
        break;
      }
      case 'dlg-reset':
        S.ui.dlgWizard = null; save(); render(); break;
      case 'del-conv': {
        convId = decodeURIComponent(el.getAttribute('data-id') || '');
        conv = S.conversations[convId]; if (!conv) break;
        confirmModal('删除这场对话', '《' + conv.title + '》的回合、记忆、物品与地图解锁都会一起删除，且不能恢复。', '删除', function () {
          delete S.conversations[convId]; save();
          var r = parseHash();
          if (r.page === 'scene' && r.args[0] === convId) go('#/dialogue'); else render();
          toast('对话已删除');
        });
        break;
      }
      case 'del-world': {
        id = decodeURIComponent(el.getAttribute('data-id') || '');
        var ww = S.worlds[id]; if (!ww) break;
        confirmModal('删除世界书', ww.kind === 'dlc' ? '这本 DLC 及其剧本会被删除；主书不受影响。' : '主书《' + ww.name + '》下的 DLC、剧本与使用它的对话都会被删除，且不能恢复。', '删除', function () {
          var rm = [id];
          Object.keys(S.worlds).forEach(function (k) { if (S.worlds[k].dlc_parent === id) rm.push(k); });
          rm.forEach(function (k) { delete S.worlds[k]; delete S.plugins[k]; });
          S.scripts = S.scripts.filter(function (s) { return rm.indexOf(s.worldId) < 0; });
          Object.keys(S.conversations).forEach(function (k) {
            var c = S.conversations[k];
            var hit = rm.indexOf(c.worldId) >= 0 || (c.dlcIds || []).some(function (d) { return rm.indexOf(d) >= 0; });
            if (hit) delete S.conversations[k];
          });
          if (rm.indexOf(S.currentWorldId) >= 0) S.currentWorldId = '';
          if (S.ui.dlgWizard && rm.indexOf(S.ui.dlgWizard.worldId) >= 0) S.ui.dlgWizard = null;
          save(); go('#/worlds'); toast('世界书已删除');
        });
        break;
      }
      case 'del-char': {
        id = el.getAttribute('data-id') || '';
        var chd = charById(id); if (!chd) break;
        confirmModal('删除角色卡', '「' + chd.name + '」删除后不能恢复；已开对话里的属性不会改变。', '删除', function () {
          S.chars = S.chars.filter(function (c) { return c.id !== id; });
          if (S.currentCharId === id) S.currentCharId = '';
          Object.keys(S.conversations).forEach(function (k) { if (S.conversations[k].characterId === id) S.conversations[k].characterId = ''; });
          if (S.ui.dlgWizard && S.ui.dlgWizard.characterId === id) S.ui.dlgWizard.characterId = '';
          save(); render(); toast('角色卡已删除');
        });
        break;
      }
      case 'set-char':
        S.currentCharId = el.getAttribute('data-id') || ''; save(); render(); toast('当前角色已切换'); break;
      case 'quick': {
        var q = el.getAttribute('data-text') || '';
        var inp = $('#action-input');
        if (!inp) break;
        inp.value = q; submitAction(lastConvId());
        break;
      }
      case 'travel': {
        convId = el.getAttribute('data-id') || '';
        conv = S.conversations[convId]; if (!conv) break;
        var tw = composeWorld(conv); if (!tw) break;
        var ok = attemptTravel(conv, tw, el.getAttribute('data-loc') || '');
        if (ok) { syncDiscovery(conv, tw); save(); }
        break;
      }
      case 'rest': restScene(el.getAttribute('data-id') || ''); break;
      case 'mem-save': {
        convId = el.getAttribute('data-id') || ''; conv = S.conversations[convId]; if (!conv) break;
        mid = el.getAttribute('data-mem') || '';
        var ta = document.getElementById('mem-edit-' + mid);
        var nt = ta ? ta.value.trim() : '';
        if (!nt) { toast('记忆正文不能为空。'); break; }
        if (editMemory(conv, mid, nt)) { conv.updatedAt = now(); save(); render(); toast('记忆已改写（事件流水不变）'); }
        break;
      }
      case 'mem-pin': {
        convId = el.getAttribute('data-id') || ''; conv = S.conversations[convId]; if (!conv) break;
        mid = el.getAttribute('data-mem') || '';
        var onPin = el.getAttribute('data-on') === '1';
        if (setMemoryFlag(conv, mid, 'pinned', onPin)) { save(); render(); toast(onPin ? '已固定：不再随时间衰减' : '已取消固定'); }
        break;
      }
      case 'mem-archive': {
        convId = el.getAttribute('data-id') || ''; conv = S.conversations[convId]; if (!conv) break;
        mid = el.getAttribute('data-mem') || '';
        var onArc = el.getAttribute('data-on') === '1';
        if (setMemoryFlag(conv, mid, 'archived', onArc)) { save(); render(); toast(onArc ? '已归档：默认不参与检索' : '已恢复这条记忆'); }
        break;
      }
      case 'inv-remove': {
        convId = el.getAttribute('data-id') || ''; conv = S.conversations[convId]; if (!conv) break;
        var itId = el.getAttribute('data-item') || '';
        conv.inventory = (conv.inventory || []).filter(function (x) { return x.id !== itId; });
        save(); render(); break;
      }
      case 'plugin-toggle': {
        convId = el.getAttribute('data-id') || ''; conv = S.conversations[convId]; if (!conv) break;
        setConvPlugin(conv, el.getAttribute('data-pid') || '', !!el.checked); save(); render();
        break;
      }
      case 'create-kind': {
        S.ui.createKind = el.getAttribute('data-kind') || 'world'; DRAFT = null;
        if ((S.ui.createKind === 'dlc' || S.ui.createKind === 'script') && !S.ui.createParent) {
          var mains0 = mainWorlds(); if (mains0.length) S.ui.createParent = mains0[0].id;
        }
        save(); render(); break;
      }
      case 'fill-example': {
        var ta0 = $('#create-text'); if (ta0) { ta0.value = exampleText(); ta0.focus(); }
        S.ui.createKind = 'world'; save(); toast('已填入示例《雾港纪事》，可以改名、改地点，再拆草稿。');
        break;
      }
      case 'draft-cancel':
        DRAFT = null; save(); render(); break;
      case 'export-backup': exportBackup(); break;
      case 'import-backup': { var lbf = $('#me-import-file'); if (lbf) lbf.click(); break; }
      case 'clear-all':
        confirmModal('清空所有数据', '全部世界书、DLC、剧本、角色、对话、设置与本机 API Key 都会被删除，且不能恢复。建议先导出存档备份。', '全部清空', function () {
          try { localStorage.removeItem(KEY); localStorage.removeItem(OLD_KEY); } catch (err) {}
          S = blankState(); DRAFT = null; BUSY = false;
          save(); applyPrefs(); go('#/home'); toast('已清空，回到空书架');
        });
        break;
      default: break;
    }
  }

  /* ---------- 路由与渲染 ---------- */
  function parseHash() {
    var h = String(location.hash || '').replace(/^#\/?/, '');
    var raw = h.split('/').filter(function (x) { return x !== ''; });
    var seg = raw.map(function (x) { try { return decodeURIComponent(x); } catch (e) { return x; } });
    return { page: seg[0] || 'home', args: seg.slice(1) };
  }
  function go(hash) {
    if (location.hash === hash) render(); else location.hash = hash;
  }
  function navActive(page) {
    if (page === 'world') return 'worlds';
    if (page === 'scene') return 'dialogue';
    return page;
  }
  function applyPrefs() {
    var b = document.body;
    if (!b) return;
    b.classList.toggle('theme-contrast', S.ui.theme === 'contrast');
    b.classList.toggle('font-large', S.ui.font === 'large');
    b.classList.toggle('motion-reduce', S.ui.motion === 'reduce');
  }
  var PAGE_TITLES = { home: '世界大厅', worlds: '世界书', world: '世界书', chars: '角色', dialogue: '对话', scene: '对话', create: '创作', tutorial: '新手教程', manual: '说明书', me: '我' };
  function updateChrome(page) {
    var nav = document.getElementById('nav');
    if (nav) {
      var active = navActive(page);
      nav.innerHTML = NAV.map(function (n) {
        return '<a class="nav-item' + (n.route === active ? ' active' : '') + '" href="#/' + n.route + '"><span class="ico">' + n.ico + '</span>' + n.label + '</a>';
      }).join('');
    }
    var pt = document.getElementById('pageTitle'); if (pt) pt.textContent = PAGE_TITLES[page] || '世界大厅';
    var tm = document.getElementById('topMeta');
    if (tm) {
      var st = stats();
      tm.textContent = 'WORLDS ' + pad(st.worlds) + ' · DLC ' + pad(st.dlc) + ' · DIALOGUES ' + pad(Object.keys(S.conversations).length) + ' · PLUGINS ' + pad(PLUGINS.length) + ' · EVENT-SOURCED';
    }
  }
  function paperVeil(ev) {
    var a = ev.target && ev.target.closest ? ev.target.closest('a.cta') : null;
    if (!a) return;
    if (document.body.classList.contains('motion-reduce')) return;
    var rect = a.getBoundingClientRect();
    var ox = Math.round(rect.left + Math.min(rect.width / 2, 180));
    var oy = Math.round(rect.top + rect.height / 2);
    var ov = document.createElement('div');
    ov.className = 'paper-veil';
    ov.style.setProperty('--ox', ox + 'px');
    ov.style.setProperty('--oy', oy + 'px');
    document.body.appendChild(ov);
    setTimeout(function () { if (ov.parentNode) ov.parentNode.removeChild(ov); }, 950);
  }
  function render() {
    var r = parseHash();
    var page = r.page, args = r.args || [];
    var html = '';
    switch (page) {
      case 'home': html = pageHome(); break;
      case 'worlds': html = pageWorlds(); break;
      case 'world': html = pageWorld(args[0] || ''); break;
      case 'chars': html = pageChars(); break;
      case 'dialogue': html = pageDialogue(args[0] || ''); break;
      case 'scene': html = pageScene(args[0] || ''); break;
      case 'create': html = pageCreate(args); break;
      case 'tutorial': html = pageTutorial(); break;
      case 'manual': html = pageManual(); break;
      case 'me': html = pageMe(); break;
      default: html = pageHome(); page = 'home';
    }
    var view = document.getElementById('view');
    if (view) { view.innerHTML = html; view.style.animation = 'none'; void view.offsetWidth; view.style.animation = ''; }
    if (page === 'home' || page === 'worlds' || page === 'world') { try { if (S.currentWorldId && !S.worlds[S.currentWorldId]) S.currentWorldId = ''; } catch (e) {} }
    updateChrome(page);
    afterRender(page, args);
    if (LAST_ROUTE !== location.hash) {
      LAST_ROUTE = location.hash;
      try { window.scrollTo(0, 0); } catch (e) {}
    }
  }
  function afterRender(page, args) {
    if (page === 'scene') wireScene();
    else if (page === 'world') wireWorld(args[0] || '');
    else if (page === 'dialogue') wireDialogue();
    else if (page === 'chars') wireChars();
    else if (page === 'create') wireCreate();
    else if (page === 'tutorial') wireTutorial();
    else if (page === 'me') wireMe();
  }

  /* ---------- 启动 ---------- */
  function init() {
    S = loadState();
    if (!S) S = blankState();
    applyPrefs();
    var modal = $('#modal'), card = $('#modalCard');
    if (modal) modal.addEventListener('click', function (e) { if (e.target === modal) closeModal(); });
    if (card) card.addEventListener('click', function (e) {
      var c = closestEl(e.target, '#modal-cancel');
      if (c) { closeModal(); return; }
      var ok = closestEl(e.target, '#modal-ok');
      if (ok) { var fn = MODAL_OK; closeModal(); if (fn) fn(); }
    });
    document.addEventListener('click', onActionClick);
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeModal(); });
    window.addEventListener('hashchange', render);
    if (!location.hash) {
      try { history.replaceState(null, '', '#/home'); } catch (e) { location.hash = '#/home'; }
    }
    render();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();

})();
