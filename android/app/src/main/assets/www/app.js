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

/* 夜航 · 世界书 — Android 完整版（离线优先，原生桥接可选） */
(function () {
  'use strict';

  var KEY = 'nightvoyage.android.v1';
  var NAV = [
    { route: 'home', ico: '厅', label: '世界大厅' },
    { route: 'worlds', ico: '书', label: '世界书' },
    { route: 'chars', ico: '角', label: '角色' },
    { route: 'rules', ico: '规', label: '规则' },
    { route: 'mods', ico: '模', label: '模组' },
    { route: 'plugins', ico: '插', label: '插件' },
    { route: 'create', ico: '创', label: '创作' },
    { route: 'tutorial', ico: '学', label: '新手教程' },
    { route: 'manual', ico: '典', label: '说明书' },
    { route: 'me', ico: '我', label: '我' }
  ];
  var COVERS = ['art/hero.jpg', 'art/world.jpg', 'art/scene.jpg', 'art/map.jpg', 'art/create.jpg', 'art/character.jpg'];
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
  var EXAMPLE = {
    name: '雾港纪事',
    background: '这是一座被潮汐与雾包围的自由港，船东、商会与守夜人轮流坐庄。表面上人人敬神，暗地里都替各自的账本办事。这里低魔而保守，魔法稀有而昂贵，施法要拿记忆作抵押。\n\n但外来的施法者在城里横行，街头偶尔能见到术士，教会对峙睁一只眼闭一只眼。',
    rules: '低魔：魔法稀有而昂贵，施法要付出记忆作代价。\n魔法等级：一至三星是街头术士，四星以上被教会登记。\n魔法观：教会视未被登记的力量为异端。',
    locations: [
      { name: '旧码头', desc: '木桩上挂着一排生锈的灯', hook: '守夜人说，昨晚有人从水里爬上来' },
      { name: '灯塔广场', desc: '雾里只有一盏灯亮着', hook: '灯油只剩最后一夜' },
      { name: '雾里石阶', desc: '石阶一直往下，消失在潮声里', hook: '台阶尽头有人放了一双湿鞋' }
    ],
    legends: ['三百年前，雾港的灯塔第一次没有亮。', '潮水退去时，沙滩上多了一排不是人的脚印。'],
    map: { mode: 'text', text: '旧码头在北，灯塔广场在东；断桥把两片城区分开，雾里只有一条石阶能下到水边。' }
  };

  var PLUGINS = [
    { id: 'inventory', icon: '🎒', name: '物品栏', desc: '把角色在旅途中捡到的物件、信物、钥匙记在案上，跨地点保留。' },
    { id: 'map', icon: '🗺️', name: '地图', desc: '把世界地点画成可读的地图；当前地点高亮，用户世界没配图时按地点自动生成。' },
    { id: 'sheet', icon: '🛡️', name: '角色面板', desc: '体质、理智、声望三条状态，外加身份标签；受伤会真的扣。' },
    { id: 'worldinput', icon: '📜', name: '世界输入', desc: '往世界书里投一条设定或事件，引擎会把它当事实记住，后续叙事会用。' },
    { id: 'timeline', icon: '🕯️', name: '时线', desc: '按回合记录世界发生了什么，可回看到第几天、哪一回合。' },
    { id: 'sceneart', icon: '🌫️', name: '动态视觉', desc: '按世界与地点生成一层会呼吸的场景氛围画面，不依赖三方服务，离线也动。' },
    { id: 'voice', icon: '💬', name: '人味语感', desc: '把模型写得像模板的句子润一遍：去翻译腔、去套话、长短句交错，句尾落在具体的动作或物件上。' }
  ];
  var MODULE_EXAMPLE = {
    title: '雾港的第七盏灯',
    level: '1–3 级', players: '1–4 人', length: '3 次聚会',
    pitch: '加冕夜之后的第七天，灯塔广场的最后一盏灯开始漏油。有人要在灯灭之前找到守夜人藏起来的账本，有人要让它彻底灭掉。',
    scenes: [
      '旧码头：守夜人拦路，先弄清他是在守灯，还是在守别的东西',
      '灯塔广场：雾里有人先开了枪，账本转到另一个人手里',
      '王座厅：点亮一盏灯，代价是一个许诺'
    ],
    hooks: [
      '守夜人请你查灯油账：每一笔都在减少',
      '教会想在广场公开烧一个「渎神者」',
      '商会愿出一百金买你今晚别进城'
    ],
    reward: '一盏不熄灯的灯芯，以及一个继承人的名字。'
  };

  var S = null;
  var BUSY = false;
  var CREATE_MAP = null;
  var TRY_EXAMPLE = false;
  var DRAFT = null;
  var STREAMS = {};
  var CB_SEQ = 0;
  var TOAST_TIMER = null;
  var LAST_ROUTE = '';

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
      version: 1,
      worlds: {}, chars: [], scenes: {}, modules: [],
      plugins: {},
      profile: { name: '旅人', color: '#e8c372' },
      settings: { apiKey: '', baseUrl: 'https://api.deepseek.com', model: 'deepseek-chat' },
      tutorial: { done: [] },
      archives: [],
      currentWorldId: '', currentCharId: '',
      ui: { worldTab: '背景', sceneTab: '现场', modWorld: '', plugWorld: '', theme: 'cream', font: 'normal', motion: 'full', memShowArchived: false }
    };
  }

  function normalizeState(raw) {
    var s = Object.assign(blankState(), raw || {});
    s.worlds = (s.worlds && typeof s.worlds === 'object' && !Array.isArray(s.worlds)) ? s.worlds : {};
    s.chars = Array.isArray(s.chars) ? s.chars : [];
    s.scenes = (s.scenes && typeof s.scenes === 'object' && !Array.isArray(s.scenes)) ? s.scenes : {};
    s.modules = Array.isArray(s.modules) ? s.modules : [];
    s.plugins = (s.plugins && typeof s.plugins === 'object' && !Array.isArray(s.plugins)) ? s.plugins : {};
    s.profile = Object.assign({ name: '旅人', color: '#e8c372' }, s.profile || {});
    s.profile.name = String(s.profile.name || '旅人').slice(0, 16) || '旅人';
    s.profile.color = safeColor(s.profile.color);
    s.settings = Object.assign({ apiKey: '', baseUrl: 'https://api.deepseek.com', model: 'deepseek-chat' }, s.settings || {});
    s.settings.apiKey = String(s.settings.apiKey || '');
    s.settings.baseUrl = String(s.settings.baseUrl || 'https://api.deepseek.com').trim() || 'https://api.deepseek.com';
    s.settings.model = String(s.settings.model || 'deepseek-chat').trim() || 'deepseek-chat';
    s.tutorial = Object.assign({ done: [] }, s.tutorial || {});
    if (!Array.isArray(s.tutorial.done)) s.tutorial.done = [];
    s.tutorial.done = s.tutorial.done.map(function (x) { return parseInt(x, 10); }).filter(function (x, i, a) { return x >= 0 && x < 7 && a.indexOf(x) === i; });
    s.archives = Array.isArray(s.archives) ? s.archives : [];
    s.ui = Object.assign({ worldTab: '背景', sceneTab: '现场', modWorld: '', plugWorld: '', theme: 'cream', font: 'normal', motion: 'full', memShowArchived: false }, s.ui || {});
    if (['背景', '规则', '地点', '传说', '地图'].indexOf(s.ui.worldTab) < 0) s.ui.worldTab = '背景';
    if (['现场', '记忆', '时间线', '模组', '物品', '设定'].indexOf(s.ui.sceneTab) < 0) s.ui.sceneTab = '现场';
    if (['cream', 'contrast'].indexOf(s.ui.theme) < 0) s.ui.theme = 'cream';
    if (['normal', 'large'].indexOf(s.ui.font) < 0) s.ui.font = 'normal';
    if (['full', 'reduce'].indexOf(s.ui.motion) < 0) s.ui.motion = 'full';
    s.ui.memShowArchived = !!s.ui.memShowArchived;
    s.ui.modWorld = String(s.ui.modWorld || '');
    s.ui.plugWorld = String(s.ui.plugWorld || '');

    Object.keys(s.worlds).forEach(function (id) {
      var w = s.worlds[id];
      if (!w || typeof w !== 'object') { delete s.worlds[id]; return; }
      if (!w.id) w.id = id;
      w.name = String(w.name || '未命名世界').slice(0, 40);
      w.background = String(w.background || '');
      w.rules = String(w.rules || '');
      w.legends = Array.isArray(w.legends) ? w.legends.map(function (x) { return String(x).slice(0, 240); }).filter(Boolean) : [];
      w.locations = Array.isArray(w.locations) ? w.locations : [];
      w.locations = w.locations.map(function (l, i) {
        if (!l || typeof l !== 'object') l = {};
        return {
          id: String(l.id || uid('loc')),
          name: String(l.name || ('地点 ' + (i + 1))).slice(0, 30),
          desc: String(l.desc || '').slice(0, 200),
          hook: String(l.hook || '').slice(0, 200)
        };
      });
      if (!w.locations.length) w.locations = [placeholderLoc()];
      w.map = sanitizeMap(w.map);
      w.facts = Array.isArray(w.facts) ? w.facts.map(function (x) { return String(x || '').trim().slice(0, 300); }).filter(Boolean).slice(-30) : [];
    });
    s.modules = s.modules.map(function (m, i) {
      if (!m || typeof m !== 'object') return null;
      var wid = String(m.worldId || m.world || '');
      if (!s.worlds[wid]) return null;
      var mdScenes = (Array.isArray(m.scenes) ? m.scenes : []).map(function (x) { return String(x || '').trim().slice(0, 200); }).filter(Boolean).slice(0, 6);
      var mdHooks = (Array.isArray(m.hooks) ? m.hooks : []).map(function (x) { return String(x || '').trim().slice(0, 200); }).filter(Boolean).slice(0, 6);
      return {
        id: String(m.id || uid('mod')), worldId: wid,
        title: String(m.title || ('未命名模组 ' + (i + 1))).slice(0, 40),
        level: String(m.level || '1–3 级').slice(0, 24),
        players: String(m.players || '1–4 人').slice(0, 24),
        length: String(m.length || '3 次聚会').slice(0, 24),
        pitch: String(m.pitch || '').slice(0, 600),
        scenes: mdScenes, hooks: mdHooks,
        reward: String(m.reward || '').slice(0, 120),
        author: String(m.author || s.profile.name || '旅人').slice(0, 20),
        createdAt: Number(m.createdAt) || now()
      };
    }).filter(Boolean);
    Object.keys(s.worlds).forEach(function (id) {
      var pm = (s.plugins[id] && typeof s.plugins[id] === 'object') ? s.plugins[id] : {};
      PLUGINS.forEach(function (p) { pm[p.id] = pm[p.id] !== false; });
      s.plugins[id] = pm;
    });
    Object.keys(s.plugins).forEach(function (id) { if (!s.worlds[id]) delete s.plugins[id]; });
    s.chars = s.chars.map(function (c, i) {
      if (!c || typeof c !== 'object') return null;
      return {
        id: String(c.id || uid('c')),
        name: String(c.name || ('角色 ' + (i + 1))).slice(0, 20),
        role: String(c.role || '无籍旅人').slice(0, 24),
        desc: String(c.desc || '').slice(0, 160),
        body: clampInt(c.body, 1, 10, 8),
        sanity: clampInt(c.sanity, 1, 10, 8),
        fame: clampInt(c.fame, 1, 10, 2),
        color: safeColor(c.color)
      };
    }).filter(Boolean);
    Object.keys(s.scenes).forEach(function (id) {
      if (!s.worlds[id]) { delete s.scenes[id]; return; }
      var sc = s.scenes[id];
      if (!sc || typeof sc !== 'object') { delete s.scenes[id]; return; }
      sc.log = Array.isArray(sc.log) ? sc.log : [];
      sc.memories = Array.isArray(sc.memories) ? sc.memories : [];
      sc.log.forEach(function (e) { if (!e.id) e.id = uid('e'); if (e.pending) { e.pending = false; if (!e.text) e.text = '（上次的旁白没有写完，已按本地规则继续。）'; } });
      sc.memories = sc.memories.map(function (m, i) {
        if (!m || typeof m !== 'object') return null;
        return Object.assign({}, m, {
          id: String(m.id || uid('m')),
          text: String(m.text || '').slice(0, 500),
          tick: Math.max(0, parseInt(m.tick, 10) || 0),
          weight: typeof m.weight === 'number' ? m.weight : 0.35,
          kind: String(m.kind || 'note'),
          locId: String(m.locId || ''),
          recalls: Math.max(0, parseInt(m.recalls, 10) || 0),
          pinned: !!m.pinned,
          archived: !!m.archived
        });
      }).filter(Boolean);
      if (!sc.stats || typeof sc.stats !== 'object') sc.stats = { body: 8, sanity: 8, fame: 2 };
      sc.stats.body = clampInt(sc.stats.body, 0, 10, 8);
      sc.stats.sanity = clampInt(sc.stats.sanity, 0, 10, 8);
      sc.stats.fame = clampInt(sc.stats.fame, 0, 10, 2);
      sc.downed = !!sc.downed;
      sc.tick = Math.max(0, parseInt(sc.tick, 10) || 0);
      sc.inventory = Array.isArray(sc.inventory) ? sc.inventory.map(function (it, i) {
        if (!it || typeof it !== 'object') return null;
        return { id: String(it.id || uid('it')), name: String(it.name || ('物品 ' + (i + 1))).slice(0, 40), note: String(it.note || '').slice(0, 120), tick: Math.max(0, parseInt(it.tick, 10) || 0) };
      }).filter(Boolean).slice(-40) : [];
      sc.moduleId = String(sc.moduleId || '');
      sc.act = Math.max(0, parseInt(sc.act, 10) || 0);
      var modRef = sc.moduleId ? s.modules.filter(function (m) { return m.id === sc.moduleId && m.worldId === id; })[0] : null;
      if (!modRef) { sc.moduleId = ''; sc.act = 0; }
      else if (modRef.scenes.length) sc.act = Math.min(sc.act, modRef.scenes.length - 1);
      else sc.act = 0;
    });
    if (s.currentWorldId && !s.worlds[s.currentWorldId]) s.currentWorldId = '';
    if (s.currentCharId && !s.chars.some(function (c) { return c.id === s.currentCharId; })) s.currentCharId = '';
    if (s.ui.modWorld && !s.worlds[s.ui.modWorld]) s.ui.modWorld = '';
    if (s.ui.plugWorld && !s.worlds[s.ui.plugWorld]) s.ui.plugWorld = '';
    return s;
  }

  function loadState() {
    var raw = null;
    try { raw = JSON.parse(localStorage.getItem(KEY) || 'null'); } catch (e) { raw = null; }
    return normalizeState(raw);
  }

  function save() {
    try {
      localStorage.setItem(KEY, JSON.stringify(S));
      return true;
    } catch (e) {
      toast('保存失败：本机存档空间不足。可以换一张更小的地图图片，或先导出备份。');
      return false;
    }
  }

  function sanitizeMap(m) {
    if (!m || typeof m !== 'object') return null;
    if (m.mode === 'text') {
      var t = String(m.text || '').trim().slice(0, 1600);
      return t ? { mode: 'text', text: t } : null;
    }
    if (m.mode === 'image') {
      var data = String(m.data || '');
      if (/^data:image\/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+$/.test(data) && data.length <= 4000000) {
        return { mode: 'image', data: data, filename: String(m.filename || '手绘地图').replace(/[\x00-\x1f]/g, '').slice(0, 80) || '手绘地图' };
      }
      return null;
    }
    return null;
  }

  /* ---------- 数据访问 ---------- */
  function locsOf(w) {
    if (!w.locations || !w.locations.length) w.locations = [placeholderLoc()];
    return w.locations;
  }
  function worldList() {
    return Object.keys(S.worlds).map(function (id) { return S.worlds[id]; }).sort(function (a, b) { return (b.createdAt || 0) - (a.createdAt || 0); });
  }
  function activeChar() {
    var found = null;
    S.chars.forEach(function (c) { if (c.id === S.currentCharId) found = c; });
    if (found) return found;
    return { id: '', name: S.profile.name || '旅人', role: '无籍旅人', desc: '', body: 8, sanity: 8, fame: 2, color: safeColor(S.profile.color) };
  }
  function coverFor(w) { return COVERS[hashStr(w.id || w.name) % COVERS.length]; }
  function stats() {
    var st = { worlds: Object.keys(S.worlds).length, locs: 0, memories: 0, scenes: 0, chars: S.chars.length, modules: (S.modules || []).length };
    Object.keys(S.worlds).forEach(function (id) { st.locs += locsOf(S.worlds[id]).length; });
    Object.keys(S.scenes).forEach(function (id) { var sc = S.scenes[id]; st.memories += (sc.memories || []).length; if (sc.started) st.scenes += 1; });
    return st;
  }
  function firstWorldId() { var l = worldList(); return l.length ? l[0].id : ''; }
  function moduleById(id) {
    var out = null;
    (S.modules || []).forEach(function (m) { if (m.id === id) out = m; });
    return out;
  }
  function modulesFor(worldId) {
    return (S.modules || []).filter(function (m) { return m.worldId === worldId; }).sort(function (a, b) { return (b.createdAt || 0) - (a.createdAt || 0); });
  }
  function activeModule(sc) { return (sc && sc.moduleId) ? moduleById(sc.moduleId) : null; }
  function pluginsFor(worldId) {
    if (!S.plugins) S.plugins = {};
    if (!S.plugins[worldId] || typeof S.plugins[worldId] !== 'object') S.plugins[worldId] = {};
    var pm = S.plugins[worldId];
    PLUGINS.forEach(function (p) { if (typeof pm[p.id] !== 'boolean') pm[p.id] = true; });
    return pm;
  }
  function pluginOn(worldId, pid) { return pluginsFor(worldId)[pid] !== false; }

  /* ---------- 记忆 ---------- */
  function addMemory(sc, m) {
    var mem = {
      id: m.id || uid('m'),
      text: String(m.text || '').slice(0, 500),
      tick: typeof m.tick === 'number' ? m.tick : (sc.tick || 1),
      weight: typeof m.weight === 'number' ? m.weight : 0.35,
      kind: m.kind || 'note',
      locId: m.locId || sc.locId || '',
      recalls: 0,
      pinned: !!m.pinned,
      archived: false
    };
    if (!sc.memories) sc.memories = [];
    sc.memories.push(mem);
    if (sc.memories.length > 80) sc.memories = sc.memories.slice(sc.memories.length - 80);
    return mem;
  }
  function tokenize(text) {
    var s = String(text || '').toLowerCase().replace(/[^\u4e00-\u9fa5a-z0-9]/g, '');
    var set = {};
    if (s.length === 1) set[s] = true;
    for (var i = 0; i < s.length - 1; i++) set[s.slice(i, i + 2)] = true;
    return set;
  }
  function overlapSets(a, b) {
    var na = 0, hit = 0;
    for (var k in a) { if (Object.prototype.hasOwnProperty.call(a, k)) { na++; if (b[k]) hit++; } }
    return na ? hit / na : 0;
  }
  function recallMemories(sc, query, n, beforeTick) {
    var q = tokenize(query);
    var cand = [];
    (sc.memories || []).forEach(function (m) {
      if (beforeTick && (m.tick || 0) >= beforeTick) return;
      if (m.kind === 'dice' || m.archived) return;
      var ov = overlapSets(q, tokenize(m.text));
      var wt = Number(m.weight || 0.3);
      var rec = m.pinned ? 1 : Math.pow(0.9, Math.max(0, (sc.tick || 0) - (m.tick || 0)));
      var score = ov * 0.72 + wt * 0.2 + rec * 0.08;
      if (ov > 0.05 || m.pinned || score > 0.3) cand.push({ m: m, s: score });
    });
    cand.sort(function (a, b) { return b.s - a.s; });
    return cand.slice(0, n).map(function (x) { return x.m; });
  }
  function memoryScore(sc, m) {
    var wt = Number(m.weight || 0.3);
    var rec = m.pinned ? 1 : Math.pow(0.92, Math.max(0, (sc.tick || 0) - (m.tick || 0)));
    return Math.max(0, Math.min(1, wt * 0.65 + rec * 0.25 + Math.min(0.1, (m.recalls || 0) * 0.02)));
  }
  function kindLabel(kind) {
    return { place: '地点', hook: '线索', action: '行动', dice: '判定', note: '记忆', system: '系统' }[kind] || '记忆';
  }
  function findMemory(sc, mid) {
    var arr = (sc && sc.memories) || [];
    for (var i = 0; i < arr.length; i++) { if (arr[i].id === mid) return arr[i]; }
    return null;
  }
  function editMemory(sc, mid, text) {
    var m = findMemory(sc, mid);
    if (!m) { toast('这条记忆已经不存在了。'); return; }
    var t = String(text || '').trim().slice(0, 400);
    if (!t) { toast('记忆正文不能为空。'); return; }
    m.text = t;
    m.editedAt = now();
    save();
    render();
    toast('记忆已改写（只改正文，不改事件流水）。');
  }
  function setMemoryFlag(sc, mid, flag, on) {
    var m = findMemory(sc, mid);
    if (!m) { toast('这条记忆已经不存在了。'); return; }
    if (flag === 'pinned') m.pinned = !!on;
    if (flag === 'archived') m.archived = !!on;
    save();
    render();
    toast(flag === 'pinned' ? (m.pinned ? '已固定：不再随时间衰减。' : '已取消固定。') : (m.archived ? '已归档：默认不进入检索，可随时恢复。' : '已恢复这条记忆。'));
  }

  /* ---------- 场景 ---------- */
  function pushLog(sc, e) {
    e.id = e.id || uid('e');
    e.ts = e.ts || now();
    if (!sc.log) sc.log = [];
    sc.log.push(e);
    return e;
  }
  function ensureScene(worldId) {
    var w = S.worlds[worldId]; if (!w) return null;
    var sc = S.scenes[worldId];
    if (!sc) {
      var ch = activeChar();
      sc = S.scenes[worldId] = {
        locId: locsOf(w)[0].id, tick: 0, log: [], memories: [],
        stats: { body: ch.body, sanity: ch.sanity, fame: ch.fame },
        started: false, downed: false, inventory: [], moduleId: '', act: 0
      };
    }
    if (!sc.stats) { var c2 = activeChar(); sc.stats = { body: c2.body, sanity: c2.sanity, fame: c2.fame }; }
    if (!sc.log) sc.log = [];
    if (!sc.memories) sc.memories = [];
    if (!Array.isArray(sc.inventory)) sc.inventory = [];
    if (!sc.moduleId) sc.moduleId = '';
    if (typeof sc.act !== 'number') sc.act = 0;
    var locs = locsOf(w);
    var ok = locs.some(function (l) { return l.id === sc.locId; });
    if (!ok) sc.locId = locs[0].id;
    return sc;
  }
  function ensureSceneStarted(w, sc) {
    if (sc.started) return;
    var locs = locsOf(w);
    var loc = locs.filter(function (l) { return l.id === sc.locId; })[0] || locs[0];
    sc.locId = loc.id;
    sc.started = true;
    sc.tick = 1;
    pushLog(sc, { kind: 'narr', tick: 1, text: '来到' + loc.name + '。' + loc.desc + (loc.hook ? ' ' + loc.hook + '。' : '') + ' 故事从这里开始。' });
    addMemory(sc, { text: '你来到' + loc.name + '：' + loc.desc, weight: 0.45, kind: 'place', tick: 1, locId: loc.id });
    if (loc.hook) addMemory(sc, { text: loc.name + '的线索：' + loc.hook, weight: 0.35, kind: 'hook', tick: 1, locId: loc.id });
    var mod0 = sc.moduleId ? moduleById(sc.moduleId) : null;
    if (mod0) {
      var act0 = mod0.scenes[sc.act] || mod0.scenes[0] || '';
      pushLog(sc, { kind: 'system', tick: 1, text: '模组已启用：《' + mod0.title + '》' + (act0 ? ' · 第 ' + ((sc.act || 0) + 1) + ' 幕：' + act0 : '') });
      addMemory(sc, { text: '模组《' + mod0.title + '》开场：' + (mod0.pitch || act0), weight: 0.42, kind: 'note', tick: 1, locId: loc.id });
    }
    save();
  }
  function enterScene(worldId, locId) {
    var w = S.worlds[worldId]; if (!w) return;
    var sc = ensureScene(worldId);
    var locs = locsOf(w);
    var loc = locs.filter(function (l) { return l.id === locId; })[0] || locs[0];
    if (!sc.started) {
      sc.locId = loc.id;
      ensureSceneStarted(w, sc);
      save();
      go('#/scene/' + enc(worldId));
      return;
    }
    if (sc.locId !== loc.id) {
      var prev = locs.filter(function (l) { return l.id === sc.locId; })[0];
      sc.locId = loc.id;
      sc.tick += 1;
      pushLog(sc, { kind: 'travel', tick: sc.tick, text: '你从' + (prev ? prev.name : '上一处') + '来到' + loc.name + '。' + loc.desc + (loc.hook ? ' ' + loc.hook + '。' : '') });
      addMemory(sc, { text: '你来到' + loc.name + '：' + loc.desc, weight: 0.4, kind: 'place', tick: sc.tick, locId: loc.id });
      if (loc.hook) addMemory(sc, { text: loc.name + '的线索：' + loc.hook, weight: 0.32, kind: 'hook', tick: sc.tick, locId: loc.id });
      save();
    }
    go('#/scene/' + enc(worldId));
  }
  function restScene(worldId) {
    var sc = ensureScene(worldId); if (!sc || !sc.downed) return;
    sc.downed = false;
    sc.tick += 1;
    sc.stats.body = Math.min(10, Number(sc.stats.body || 0) + 3);
    sc.stats.sanity = Math.min(10, Number(sc.stats.sanity || 0) + 1);
    pushLog(sc, { kind: 'narr', tick: sc.tick, text: '你靠着墙坐了一会儿，慢慢把气喘匀。伤口还在，但你已经能站起来了。' });
    pushLog(sc, { kind: 'system', tick: sc.tick, text: '休整：体质 +3，理智 +1。' });
    addMemory(sc, { text: '你倒下后休整了一会儿，重新站了起来。', weight: 0.3, kind: 'note', tick: sc.tick, locId: sc.locId });
    save();
    render();
  }

  function detectRule(text) {
    var t = String(text || '');
    var rules = [
      { stat: 'body', name: '体质', re: /(攻击|动手|拔剑|砍|刺|踢|推倒|拽|跳|爬|撬|追|冲|闯|搬|抬|游|砸|挡|打|抓|躲|跑|翻|举|扛)/ },
      { stat: 'sanity', name: '理智', re: /(调查|检查|搜查|辨认|分析|回忆|破解|潜行|观察|端详|研究|细看|痕迹|看看|查看|窥|听|嗅|读|找)/ },
      { stat: 'fame', name: '声望', re: /(说服|交涉|威胁|骗|撒谎|劝|质问|求|谈判|打听|询问|谈|问|请求|命令|招呼|喊)/ }
    ];
    for (var i = 0; i < rules.length; i++) { if (rules[i].re.test(t)) return rules[i]; }
    if (/(d20|检定|掷骰)/i.test(t)) return rules[0];
    return null;
  }

  function detectMode(text) {
    var t = String(text || '');
    var adv = /(优势|有利|占优|把握很大)/.test(t);
    var dis = /(劣势|不利|被压制|处于下风)/.test(t);
    if (adv && !dis) return 'advantage';
    if (dis && !adv) return 'disadvantage';
    return 'normal';
  }

  function localNarration(w, loc, action, check, used, sc, ch) {
    var parts = [];
    if (check) {
      parts.push('骰子落定：d20=' + check.roll + (check.mode === 'advantage' ? '（优势，两次取高）' : check.mode === 'disadvantage' ? '（劣势，两次取低）' : '') + '，' + check.modName + ' ' + check.mod + '，合计 ' + check.total + '，难度 ' + check.dc + '。');
      if (check.nat20) parts.push('掷出 20，顺势。');
      else if (check.nat1) parts.push('掷出 1，逆势。');
    }
    var modRef = activeModule(sc);
    if (modRef) {
      var actText = modRef.scenes[sc.act] || '';
      parts.push('模组《' + modRef.title + '》第 ' + ((sc.act || 0) + 1) + ' 幕' + (actText ? '：' + actText + '。' : '。'));
    }
    if (check && check.ok) {
      var okLines = ['事情办成了。', '你的动作没有落空。', '这一手接住了。'];
      parts.push(okLines[hashStr(action + sc.tick) % 3] + (loc.hook ? '你还注意到：' + loc.hook + '。' : '周围安静了一拍，像在等你往下说。'));
      if (check.nat20) parts.push('额外的线索落进你手里——这里的秘密，比你原以为的更值得追。');
    } else if (check && !check.ok) {
      if (check.stat === 'body') parts.push('你的动作慢了半拍，没能完全挡住。' + (loc.hook ? '慌乱里，你瞥见：' + loc.hook + '。' : '你稳住了身形，却还是吃了亏。'));
      else if (check.stat === 'sanity') parts.push('那一刻，你看见的画面多出一层影子。' + (loc.hook ? loc.hook + '——你不敢确定自己是不是看错了。' : '你分不清哪一层才是真的。'));
      else parts.push('对方没有顺着你的话往下接，空气凉了下来。' + (loc.hook ? '在场的人似乎都更在意：' + loc.hook + '。' : '你的面子折了一点，事情却更清楚了。'));
      if (check.nat1) parts.push('而且，你把柄落在了别人眼里。');
    } else {
      var lines = ['你做了想做的事。', '你按心里的主意动了。', '你把这句话说完了。'];
      parts.push(lines[hashStr(action + sc.tick) % 3] + (loc.hook ? ' ' + loc.hook + '——它没有躲开你的目光。' : ' ' + loc.name + '很安静，只有你自己的呼吸声。'));
    }
    if (used) parts.push('旧事浮上来：' + trimTo(used.text, 64) + '。它让这一步' + (check && !check.ok ? '分了神' : '更稳了一点') + '。');
    if (!check) parts.push('要做有风险的事时，写清「做什么、对谁做、做到什么程度」，判定会更容易接住你。');
    return parts.join('');
  }

  function buildPrompt(w, loc, sc, action, check, used, ch) {
    var stats = sc.stats;
    var mems = (sc.memories || []).filter(function (m) { return (m.tick || 0) <= sc.tick; }).slice(-12).map(function (m) { return '· ' + m.text; }).join('\n');
    var voiceOn = pluginOn(w.id, 'voice');
    var modRef = activeModule(sc);
    var facts = (w.facts || []).slice(-10);
    var inv = (sc.inventory || []).slice(-10);
    var system = '你是《夜航·世界书》的文字跑团旁白。用中文写作，文风克制、具体、有画面感，像一本旧书的旁白。规则：\n' +
      '1. 只描写玩家行动的结果、环境与在场者的反应；不替玩家决定下一步，不添加玩家没有说过的行动。\n' +
      '2. 严格遵守给出的检定结果：成功就是成功，失败就是失败，不要把失败写成成功。\n' +
      '3. 可以自然呼应一条旧记忆，但不要生硬复述记忆原文。\n' +
      '4. 不要输出标题、列表、骰子数字或规则说明。\n' +
      (voiceOn ? '5. 人味语感：避开「仿佛」「不禁」「这一刻」这类套话，长短句交错；最后一句落在一个具体的动作、物件或声音上。\n' : '') + '\n' +
      '世界书：《' + w.name + '》\n背景：' + w.background + '\n世界规则：' + (w.rules || '（无额外规则，使用核心 D20）') + '\n' +
      (facts.length ? '世界已确认的设定：\n' + facts.map(function (f) { return '· ' + f; }).join('\n') + '\n' : '') +
      (modRef ? '当前模组：《' + modRef.title + '》，第 ' + ((sc.act || 0) + 1) + ' 幕：' + (modRef.scenes[sc.act] || '（自由推进）') + '。\n' : '') +
      (inv.length ? '随身物品：' + inv.map(function (i) { return i.name + (i.note ? '（' + i.note + '）' : ''); }).join('、') + '。\n' : '') +
      '当前地点：' + loc.name + '——' + loc.desc + (loc.hook ? '（线索：' + loc.hook + '）' : '') + '\n' +
      '角色：' + ch.name + '（' + (ch.role || '旅人') + '），体质 ' + stats.body + '/10、理智 ' + stats.sanity + '/10、声望 ' + stats.fame + '/10。\n' +
      '最近记忆：\n' + (mems || '（暂无）');
    var user = '玩家行动：' + action + '\n';
    if (check) {
      var modeTxt = check.mode === 'advantage' ? '（优势：两次取高）' : check.mode === 'disadvantage' ? '（劣势：两次取低）' : '';
      user += '检定结果（必须遵守）：' + check.label + modeTxt + '，d20=' + check.roll + '，' + check.modName + '=' + check.mod + '，合计 ' + check.total + '，难度 ' + check.dc + '，结果是「' + (check.ok ? '成功' : '失败') + '」。';
      if (check.rolls && check.rolls.length > 1) user += '两次骰面：' + check.rolls.join('、') + '，取 ' + check.roll + '。';
      if (check.nat20) user += '掷出自然 20，格外顺遂，可以多给一层信息。';
      else if (check.nat1) user += '掷出自然 1，失败且留下把柄。';
      user += '\n';
    } else {
      user += '本回合没有检定，只做叙述。\n';
    }
    if (used) user += '可以自然带到的旧记忆：' + used.text + '\n';
    user += '请只写旁白正文，80 到 180 字。';
    return { system: system, user: user };
  }

  function humanizeText(text) {
    var t = String(text || '');
    if (!t) return '';
    t = t.replace(/仿佛/g, '像').replace(/不禁/g, '').replace(/这一刻/g, '此时').replace(/似乎/g, '像是').replace(/缓缓/g, '慢慢');
    t = t.replace(/总而言之[，,]?/g, '').replace(/综上所述[，,]?/g, '').replace(/不难发现[，,]?/g, '');
    t = t.replace(/[ \t]+\n/g, '\n').replace(/\n{3,}/g, '\n\n').replace(/[，,]\s*([。！？])/g, '$1');
    t = t.trim();
    if (t.length > 0 && !/[。！？…」』”]$/.test(t)) t += '。';
    return t;
  }

  function onlineReady() {
    return !!(S.settings && S.settings.apiKey && window.NightNative && typeof window.NightNative.chat === 'function');
  }
  function streamChat(opts) {
    var id = 'cb-' + (++CB_SEQ) + '-' + Date.now();
    STREAMS[id] = { onDelta: opts.onDelta, onDone: opts.onDone };
    try {
      window.NightNative.chat(opts.apiKey, opts.baseUrl, opts.model, opts.system, opts.user, id);
    } catch (e) {
      delete STREAMS[id];
      if (opts.onDone) opts.onDone(false, '');
    }
  }
  window.__nvDelta = function (id, piece) {
    var s = STREAMS[id];
    if (s && s.onDelta) s.onDelta(String(piece == null ? '' : piece));
  };
  window.__nvDone = function (id, ok, text) {
    var s = STREAMS[id]; if (!s) return;
    delete STREAMS[id];
    if (s.onDone) s.onDone(!!ok, String(text == null ? '' : text));
  };

  function runTurn(worldId, text) {
    if (BUSY) return;
    text = String(text || '').trim();
    if (!text) { toast('先写下你要做什么。'); return; }
    var w = S.worlds[worldId]; if (!w) return;
    var sc = ensureScene(worldId); ensureSceneStarted(w, sc);
    var locs = locsOf(w);
    var loc = locs.filter(function (l) { return l.id === sc.locId; })[0] || locs[0];
    var turn = ++sc.tick;
    pushLog(sc, { kind: 'player', text: text, tick: turn });
    var just = addMemory(sc, { text: '你说：' + text, weight: 0.35, kind: 'action', tick: turn, locId: loc.id });
    var recalled = recallMemories(sc, text, 3, turn);
    var rule = detectRule(text);
    var mode = detectMode(text);
    var check = null;
    if (rule) {
      var dc = /(极难|不可能)/.test(text) ? 16 : /(困难|危险|强行|硬闯|拼命|冒险)/.test(text) ? 13 : 10;
      var rolls = [1 + Math.floor(Math.random() * 20)];
      if (mode !== 'normal') rolls.push(1 + Math.floor(Math.random() * 20));
      var roll = mode === 'advantage' ? Math.max.apply(null, rolls) : mode === 'disadvantage' ? Math.min.apply(null, rolls) : rolls[0];
      var mod = Number(sc.stats[rule.stat] || 0);
      var total = roll + mod;
      var nat20 = roll === 20, nat1 = roll === 1;
      var ok = total >= dc;
      if (nat20) ok = true;
      if (nat1) ok = false;
      var modeTag = mode === 'advantage' ? '（优势）' : mode === 'disadvantage' ? '（劣势）' : '';
      check = { label: rule.name + '检定', stat: rule.stat, modName: rule.name, mod: mod, dc: dc, roll: roll, rolls: rolls, mode: mode, total: total, ok: ok, nat20: nat20, nat1: nat1 };
      pushLog(sc, { kind: 'dice', tick: turn, roll: roll, rolls: rolls, mode: mode, mod: mod, modName: rule.name, dc: dc, total: total, ok: ok, nat20: nat20, nat1: nat1 });
      addMemory(sc, { text: rule.name + '检定' + modeTag + '：d20=' + roll + '，' + rule.name + '=' + mod + '，合计 ' + total + '，难度 ' + dc + '，' + (ok ? '成功' : '失败'), weight: 0.26, kind: 'dice', tick: turn, locId: loc.id });
      if (!ok) {
        sc.stats[rule.stat] = Math.max(0, Number(sc.stats[rule.stat] || 0) - 1);
        if (rule.stat === 'body' && sc.stats.body <= 0) {
          sc.downed = true;
          pushLog(sc, { kind: 'system', tick: turn, text: '体质归零：你倒下了。先休整，再继续。' });
        }
        if (nat1) sc.stats.fame = Math.max(0, Number(sc.stats.fame || 0) - 1);
      } else if (nat20) {
        sc.stats[rule.stat] = Math.min(10, Number(sc.stats[rule.stat] || 0) + 1);
      }
    }
    var used = recalled.length ? recalled[0] : null;
    if (used) {
      var wt = Number(used.weight || 0.3);
      used.weight = Math.min(1, wt + 0.08 * (1 - wt));
      used.recalls = (used.recalls || 0) + 1;
      used.lastRecalled = turn;
    }
    var ch = activeChar();
    var fallback = localNarration(w, loc, text, check, used, sc, ch);
    save();
    if (onlineReady()) {
      BUSY = true;
      var entry = pushLog(sc, { kind: 'narr', text: '', pending: true, tick: turn });
      save();
      render();
      var prompt = buildPrompt(w, loc, sc, text, check, used, ch);
      var acc = '';
      streamChat({
        apiKey: S.settings.apiKey, baseUrl: S.settings.baseUrl, model: S.settings.model,
        system: prompt.system, user: prompt.user,
        onDelta: function (piece) {
          acc += piece;
          var node = document.querySelector('[data-eid="' + entry.id + '"] .narr-text');
          if (node) {
            node.textContent = acc;
            var lg = $('#log'); if (lg) lg.scrollTop = lg.scrollHeight;
          }
        },
        onDone: function (ok, full) {
          var got = String(full || acc || '').trim();
          if (ok && got && pluginOn(w.id, 'voice')) {
            try {
              var polished = humanizeText(got);
              if (polished && polished.length >= Math.min(20, got.length)) got = polished;
            } catch (e) { /* 润色失败就用原文 */ }
          }
          entry.text = (ok && got) ? got : fallback;
          entry.pending = false;
          addMemory(sc, { text: entry.text, weight: 0.3, kind: 'note', tick: turn, locId: loc.id });
          save();
          BUSY = false;
          if (!ok || !got) toast('在线叙事没有返回，已按本地规则继续。');
          render();
        }
      });
      return;
    }
    pushLog(sc, { kind: 'narr', text: fallback, tick: turn });
    addMemory(sc, { text: fallback, weight: 0.3, kind: 'note', tick: turn, locId: loc.id });
    save();
    render();
  }

  function submitAction(worldId) {
    if (BUSY) return;
    var input = $('#action-input'); if (!input) return;
    var text = input.value.trim();
    if (!text) { toast('先写下你要做什么。'); input.focus(); return; }
    input.value = '';
    runTurn(worldId, text);
  }

  /* ---------- 视图辅助 ---------- */
  function statBars(body, sanity, fame) {
    var rows = [['体质', body], ['理智', sanity], ['声望', fame]].map(function (r) {
      var v = clampInt(r[1], 0, 10, 0);
      var bad = v <= 2 ? ' bad' : '';
      return '<div class="bar-row"><span class="bn">' + r[0] + '</span><span class="bar' + bad + '"><i style="width:' + (v * 10) + '%"></i></span><span class="bv">' + v + '/10</span></div>';
    }).join('');
    return '<div class="bars">' + rows + '</div>';
  }

  function textBlocks(text) {
    var raw = String(text || '').trim();
    if (!raw) return '<p class="muted">这本书还没有写下背景。</p>';
    return raw.split(/\n{1,}/).filter(function (x) { return x.trim(); }).map(function (p) {
      return '<p>' + esc(p.trim()) + '</p>';
    }).join('');
  }

  function autoMapSvg(w, currentLocId) {
    var locs = locsOf(w), n = locs.length, W = 640, H = 380;
    var pos = locs.map(function (l, i) {
      var ang = n === 1 ? -Math.PI / 2 : (Math.PI * 2 * i / n - Math.PI / 2);
      var rx = Math.min(215, 60 + n * 16), ry = Math.min(125, 40 + n * 9);
      return { x: 320 + Math.cos(ang) * rx, y: 200 + Math.sin(ang) * ry, l: l };
    });
    var lines = '';
    for (var i = 1; i < pos.length; i++) {
      lines += '<line x1="' + pos[0].x.toFixed(1) + '" y1="' + pos[0].y.toFixed(1) + '" x2="' + pos[i].x.toFixed(1) + '" y2="' + pos[i].y.toFixed(1) + '" stroke="#b08a4f" stroke-width="1" stroke-dasharray="4 5" opacity=".55"/>';
    }
    var nodes = pos.map(function (p) {
      var cur = p.l.id === currentLocId;
      var r = cur ? 9 : 6;
      var labelY = p.y < 200 ? p.y - 14 : p.y + 22;
      return '<g><circle cx="' + p.x.toFixed(1) + '" cy="' + p.y.toFixed(1) + '" r="' + (r + 5) + '" fill="' + (cur ? 'rgba(217,90,62,.14)' : 'transparent') + '"/><circle cx="' + p.x.toFixed(1) + '" cy="' + p.y.toFixed(1) + '" r="' + r + '" fill="' + (cur ? '#d95a3e' : '#fffdf6') + '" stroke="' + (cur ? '#b9452f' : '#b08a4f') + '" stroke-width="1.6"/><text x="' + p.x.toFixed(1) + '" y="' + labelY.toFixed(1) + '" text-anchor="middle" font-size="12" fill="#4a3d2f" font-family="Noto Serif SC, serif">' + esc(String(p.l.name).slice(0, 9)) + '</text></g>';
    }).join('');
    return '<svg class="wmap" viewBox="0 0 640 380" role="img" aria-label="引擎自动生成的地图"><defs><pattern id="mgrid" width="32" height="32" patternUnits="userSpaceOnUse"><path d="M32 0H0V32" fill="none" stroke="#b08a4f" stroke-width=".5" opacity=".18"/></pattern></defs><rect x="1" y="1" width="638" height="378" rx="12" fill="#f4ead7" stroke="#b08a4f" stroke-opacity=".45"/><rect x="1" y="1" width="638" height="378" rx="12" fill="url(#mgrid)"/><text x="26" y="34" font-family="Cinzel, serif" font-size="9" letter-spacing="2.5" fill="#b08a4f">ENGINE MAP / 自动地图</text><line x1="26" y1="44" x2="614" y2="44" stroke="#b08a4f" stroke-opacity=".3"/>' + lines + nodes + '<text x="614" y="362" text-anchor="end" font-family="Cormorant Garamond, serif" font-style="italic" font-size="12" fill="#80705a">' + esc(w.name) + '</text></svg>';
  }

  function mapViewHtml(w, currentLocId, opts) {
    opts = opts || {};
    var m = w.map;
    if (m && m.mode === 'image') return '<div class="map-box"><img class="map-image" src="' + m.data + '" alt="作者手绘地图"></div>';
    if (m && m.mode === 'text') return '<div class="map-box"><div class="map-text"><div class="map-k">作者的文字地图 · MAP</div><div class="map-tx">' + esc(m.text) + '</div></div></div>';
    return '<div class="map-box">' + autoMapSvg(w, currentLocId) + '<div class="cap">' + esc(opts.caption || '引擎按地点自动生成的地图；在世界书里附上地图后会换成作者地图。') + '</div></div>';
  }

  function worldCard(w) {
    var locs = locsOf(w), sc = S.scenes[w.id], started = !!(sc && sc.started);
    var chips = ['<span class="chip">' + locs.length + ' 处地点</span>', '<span class="chip">' + (w.legends || []).length + ' 条传说</span>'];
    if (w.map && w.map.mode) chips.push('<span class="chip">' + (w.map.mode === 'image' ? '作者图绘地图' : '作者文字地图') + '</span>');
    if (w.flagged) chips.push('<span class="chip coral">本地检查 · 有疑点</span>');
    if (started) chips.push('<span class="chip">已走 ' + (sc.tick || 0) + ' 回合</span>');
    var enter = started
      ? '<a class="btn" href="#/scene/' + enc(w.id) + '">继续冒险</a>'
      : '<button type="button" class="btn" data-act="enter-loc" data-id="' + esc(w.id) + '" data-loc="' + esc(locs[0].id) + '">直接进场</button>';
    return '<article class="panel world-card"><div class="cover" style="background-image:url(\'' + esc(coverFor(w)) + '\')" role="img" aria-label="' + esc(w.name) + ' 的封面"></div><div class="world-body"><div class="eyebrow">WORLD FILE / ' + esc(String(w.id).toUpperCase()) + '</div><h3>' + esc(w.name) + '</h3><p class="brief">' + esc(brief(w.background, 110)) + '</p><div class="chips">' + chips.join('') + '</div><div class="btn-row"><a class="btn primary" href="#/world/' + enc(w.id) + '">打开世界书 →</a>' + enter + '</div></div></article>';
  }

  function emptyShelfHtml() {
    return '<div class="panel empty"><div class="eyebrow">THE FIRST SHELF / 第一本书</div><h3>书架上还没有书，正好由你来写第一本。</h3><p class="muted" style="margin:0;max-width:640px">打开「创作」写下世界名与背景，一本书就已经能走进去。地点、传说、地图都可以之后再补；不写角色也能用默认的旅人（8 / 8 / 2）进场。</p><div class="btn-row"><a class="btn primary" href="#/create">创建一本世界书 →</a><a class="btn" href="#/tutorial">先看新手教程</a></div></div>';
  }

  /* ---------- 页面：大厅 ---------- */
  function pageHome() {
    var worlds = worldList(), st = stats();
    var statBox = '<div class="stat-box"><div class="eyebrow" style="margin-bottom:4px">SYSTEM / 当前配置</div>' +
      '<div class="stat-row"><span class="k">WORLDS / 世界</span><span class="v">' + pad(st.worlds) + '</span></div>' +
      '<div class="stat-row"><span class="k">LOCATIONS / 地点</span><span class="v">' + pad(st.locs) + '</span></div>' +
      '<div class="stat-row"><span class="k">MEMORIES / 记忆</span><span class="v">' + pad(st.memories) + '</span></div>' +
      '<div class="stat-row"><span class="k">MODULES / 模组</span><span class="v">' + pad(st.modules) + '</span></div>' +
      '<div class="stat-row"><span class="k">SCENES / 启程</span><span class="v">' + pad(st.scenes) + '</span></div>' +
      '<div class="stat-row"><span class="k">ENGINE / 引擎</span><span class="v">v1.0.4</span></div>' +
      '<div class="stat-note">先挑世界，再挑身份。每一本书都从第一页开始；你写下的每一句，都会留在书脊里。</div></div>';
    var hero = '<section class="panel hero"><div class="hero-copy"><div class="script">A Library of Imagined Worlds</div><div class="eyebrow" style="margin-top:2px">01 — WORLD SELECT / 书架</div><h1 class="display">挑一本书，<br><span class="coral">再走进去。</span><span class="underline"></span></h1><p class="lead">这不是一间聊天室，而是一座有年表、有势力、有规矩的藏书楼。每一个世界都是一本厚书：谁在掌权，谁在暗处记账，哪一条规矩会在第三幕要你的命，全都写在纸页上。你带着自己的角色走进去，说过的话、欠下的人情、结下的仇怨，都会被同一套记忆引擎逐条记下——关掉页面再回来，他们仍然认得你。</p><p class="quote">“Every world is a book; every choice, a page.”</p><div class="btn-row"><a class="btn primary big" href="#/create">创建一本世界书 →</a><a class="btn" href="#/tutorial">新手教程</a><a class="btn" href="#/manual">说明书</a></div></div><div class="hero-art" style="background-image:url(\'art/hero.jpg\')">' + statBox + '<div class="hero-cap">NIGHTVOYAGE · A FIELD GUIDE TO IMAGINED WORLDS</div></div></section>';
    var strip = '<div class="steps-strip"><span class="lbl">怎么开始</span><span><b>01</b>挑一本世界书，把背景读完</span><span><b>02</b>选一张角色卡，或当场自己写一个</span><span><b>03</b>挑个地点走进去，说第一句话</span></div>';
    var list = worlds.length ? '<div class="world-list">' + worlds.map(worldCard).join('') + '</div>' : emptyShelfHtml();
    var features = '<div class="features"><article class="panel feature"><img src="art/memory.jpg" alt="记忆树"><div class="body"><h4>记忆会变重，也会变轻</h4><p>每一句话都进入记忆树。和当前行动相关的旧事会被召回，并压得更重；太久没被提起的事会慢慢变轻。</p></div></article><article class="panel feature"><img src="art/dice.jpg" alt="D20 骰子"><div class="body"><h4>核心 D20，一条难度线</h4><p>体质、理智、声望三条属性。d20 + 属性 ≥ 难度；20 顺势，1 逆势；失败会真的扣属性，体质归零会倒下。</p></div></article><article class="panel feature"><img src="art/backup.jpg" alt="备份"><div class="body"><h4>本地优先，离线可玩</h4><p>不填 API Key 也能玩：本地规则会写旁白、掷骰与记账。所有内容保存在本机，到「我」页可以导出 JSON 备份。</p></div></article></div>';
    return hero + strip + '<div class="section-head"><div class="left"><span class="section-title">AVAILABLE WORLDS / 已开放</span><span class="muted small">' + worlds.length + ' 本已开放</span></div><a class="btn small" href="#/worlds">全部世界书 →</a></div>' + list + '<div class="section-head"><div class="left"><span class="section-title">HOW IT WORKS / 夜航怎么运转</span></div></div>' + features;
  }

  /* ---------- 页面：世界书 ---------- */
  function pageWorlds() {
    var worlds = worldList();
    return '<div class="section-head" style="margin-top:0"><div class="left"><span class="kicker-row"><span class="eyebrow">WORLDBOOK PLAZA / 世界书</span></span></div><a class="btn primary" href="#/create">＋ 发布世界书</a></div><p class="muted" style="margin:0 0 14px;max-width:820px">世界书只写世界观：背景、规则、地点、传说，可附一张可选的地图。角色卡与模组挂在书后的另一层，不会混进书里。书架上现在是空的，因为第一本应该由你来写。</p>' + (worlds.length ? '<div class="world-list">' + worlds.map(worldCard).join('') + '</div>' : emptyShelfHtml());
  }

  function pageWorld(id) {
    var w = S.worlds[id];
    if (!w) return '<div class="panel empty"><h3>没有找到这本书</h3><p class="muted">它可能已经被删除，或者存档来自另一台设备。</p><a class="btn primary" href="#/worlds">回到世界书广场</a></div>';
    var locs = locsOf(w), sc = S.scenes[w.id];
    var tabs = ['背景', '规则', '地点', '传说', '地图'];
    var tab = S.ui.worldTab; if (tabs.indexOf(tab) < 0) tab = '背景';
    var content = '';
    if (tab === '背景') {
      content = '<div class="book-text">' + textBlocks(w.background) + '</div>';
    } else if (tab === '规则') {
      var rules = String(w.rules || '').split(/\n+/).map(function (x) { return x.trim(); }).filter(Boolean);
      content = '<div class="rule-callout" style="margin-top:0">这本书的判定永远使用「核心 D20」。下面只记录这个世界的魔法浓度、力量等级、禁忌与规矩。</div>' +
        (rules.length ? '<ul class="rule-list" style="margin-top:14px">' + rules.map(function (r) { return '<li>' + esc(r) + '</li>'; }).join('') + '</ul>' : '<p class="muted" style="margin-top:12px">没有额外的世界规则，使用核心 D20。</p>');
    } else if (tab === '地点') {
      content = '<div class="loc-list">' + locs.map(function (l) {
        return '<div class="loc-card"><h4>' + esc(l.name) + '</h4><p class="desc">' + esc(l.desc || '（没有描述）') + '</p>' + (l.hook ? '<p class="hook">钩子：' + esc(l.hook) + '</p>' : '') + '<button type="button" class="btn small" data-act="enter-loc" data-id="' + esc(w.id) + '" data-loc="' + esc(l.id) + '">从这里进场 →</button></div>';
      }).join('') + '</div>';
    } else if (tab === '传说') {
      content = (w.legends || []).length ? '<ul class="legend-list">' + w.legends.map(function (l) { return '<li>' + esc(l) + '</li>'; }).join('') + '</ul>' : '<p class="muted">这本书还没有写下传说。</p>';
    } else {
      content = mapViewHtml(w, locs[0].id, { caption: w.map ? '这张地图来自世界书；进入场景后会优先显示它。' : '引擎按地点自动生成的地图；想换成手绘图，可以在创作页补上地图。' });
    }
    var chips = ['<span class="chip dark">' + locs.length + ' 处地点</span>', '<span class="chip dark">' + (w.legends || []).length + ' 条传说</span>', '<span class="chip dark">难度中</span>'];
    if (w.flagged) chips.push('<span class="chip dark">本地检查 · 有疑点</span>');
    if (sc && sc.started) chips.push('<span class="chip dark">已走 ' + (sc.tick || 0) + ' 回合</span>');
    var ch = activeChar();
    var banner = '<section class="banner" style="background-image:url(\'' + esc(coverFor(w)) + '\')"><div class="banner-actions"><a class="btn" href="#/worlds">← 世界书广场</a></div><div class="eyebrow">WORLD FILE / ' + esc(String(w.id).toUpperCase()) + '</div><h2>' + esc(w.name) + '</h2><div class="sub">' + esc(brief(w.background, 130)) + '</div><div class="chips">' + chips.join('') + '</div></section>';
    var enter = '<div class="panel panel-pad"><div class="eyebrow">ENTER / 进场</div><p class="hint" style="margin-top:4px">选一个地点开始这一回合。进入后会按这个世界的记忆继续；换地点会记作一次移动。</p><div class="enter-list"><a class="btn primary" href="#/scene/' + enc(w.id) + '">' + (sc && sc.started ? '继续上次的回合 →' : '开始这一回合 →') + '</a>' + locs.map(function (l) {
      return '<button type="button" class="btn" data-act="enter-loc" data-id="' + esc(w.id) + '" data-loc="' + esc(l.id) + '">→ ' + esc(l.name) + '</button>';
    }).join('') + '</div></div>';
    var activeCard = '<div class="panel panel-pad"><div class="eyebrow">ACTIVE CHARACTER / 当前角色</div><div class="char-top" style="margin-top:9px"><span class="avatar" style="background:' + safeColor(ch.color) + '">' + esc(initial(ch.name)) + '</span><div><div class="char-name">' + esc(ch.name) + '</div><div class="char-role">' + esc(ch.role || '无籍旅人') + '</div></div></div>' + statBars(ch.body, ch.sanity, ch.fame) + '<p class="hint">换卡只换属性与身份，不会改世界书。进场后属性会单独记在这个世界。</p><a class="btn small" href="#/chars">换一张角色卡</a></div>';
    var side = '<aside class="side-stack">' + enter + activeCard + '</aside>';
    var tabsHtml = '<div class="tabs">' + tabs.map(function (t) { return '<button type="button" class="tab' + (t === tab ? ' active' : '') + '" data-act="world-tab" data-tab="' + t + '">' + t + '</button>'; }).join('') + '</div>';
    var main = '<div class="panel"><div class="kicker-row"><span class="eyebrow">WORLD FILE / ' + esc(w.name) + '</span></div>' + tabsHtml + '<div class="tab-panel">' + content + '</div><div class="divider"></div><div class="danger-zone"><span class="muted small">删除后，这本书的地点、传说与进行中的回合都会消失。</span><button type="button" class="btn small danger" data-act="delete-world" data-id="' + esc(w.id) + '">删除这本书</button></div></div>';
    return banner + '<div class="world-layout">' + main + side + '</div>';
  }

  /* ---------- 页面：创作 ---------- */
  function pageCreate() {
    CREATE_MAP = null;
    return '<div class="panel intro-row"><div><div class="kicker-row"><span class="eyebrow">COMMUNITY STUDIO / 创作</span></div><h2>写一本能被走进去的世界书</h2><p class="muted" style="margin:6px 0 0">世界书回答「这是个什么地方」：背景、规则、地点、传说，还可以附一张地图。角色卡与规则书是另挂的层，不混进书里。所有内容只保存在本机。</p><div class="btn-row" style="margin-top:10px"><a class="btn small" href="#/create/module">＋ 写一个模组</a><a class="btn small" href="#/mods">模组广场</a><a class="btn small" href="#/plugins">插件</a></div></div><img src="art/create.jpg" alt="创作插画"></div>' +
      '<div class="panel"><form id="createForm" autocomplete="off">' +
      '<div class="field"><label class="label" for="f-name">01 · 世界书名称 <span class="req">必填</span></label><input class="input" id="f-name" maxlength="40" placeholder="例如：雾港纪事"><div class="hint">最多 40 字。读者在大厅、书脊与场景顶部都会看到它。</div></div>' +
      '<div class="field"><label class="label" for="f-background">02 · 背景 <span class="req">必填</span></label><textarea class="textarea tall" id="f-background" maxlength="2400" placeholder="只写这个世界本身：它的时代、地貌、谁在掌权、什么值得争夺、世界如何运转……"></textarea><div class="hint">最多 2400 字。把地点、传说甚至规则混在背景里也可以，稍后审阅不会拦截你；但不要写可扮演的角色卡、模组三幕或系统提示词。</div></div>' +
      '<div class="field"><label class="label" for="f-rules">03 · 世界规则 <span class="opt">可选</span></label><textarea class="textarea" id="f-rules" maxlength="1200" placeholder="每行一条，例如：&#10;低魔：魔法稀有而昂贵，施法要付出记忆作代价。&#10;魔法等级：一至三星是街头术士，四星以上被教会登记。&#10;魔法观：教会视未被登记的力量为异端。"></textarea><div class="hint">只写这个世界的魔法浓度、力量等级与禁忌，不写 d20、掷骰或先攻——判定永远走「核心 D20」。留空也可以。</div></div>' +
      '<div class="field"><label class="label" for="f-locations">04 · 地点 <span class="opt">可选</span></label><textarea class="textarea" id="f-locations" placeholder="每行一处：名称|描述|钩子&#10;旧码头|木桩上挂着一排生锈的灯|守夜人说，昨晚有人从水里爬上来&#10;灯塔广场|雾里只有一盏灯亮着|灯油只剩最后一夜"></textarea><div class="hint">最多 12 处。地点是场景的入口，也是角色的落脚点。留空时，引擎会补一个「未名之地」，第一回合由你或旁白给它起名。</div></div>' +
      '<div class="field"><label class="label" for="f-legends">05 · 背景传说 <span class="opt">可选</span></label><textarea class="textarea" id="f-legends" maxlength="2400" placeholder="每行一条，例如：&#10;三百年前，雾港的灯塔第一次没有亮。&#10;潮水退去时，沙滩上多了一排不是人的脚印。"></textarea><div class="hint">最多 16 条。历史事件、神话、民间传闻都可以；不要写可扮演的角色卡、NPC 好感度或模组三幕。</div></div>' +
      '<div class="field"><div class="label">06 · 地图 <span class="opt">可选</span></div><div class="choice-row" id="map-choices"><label class="choice"><input type="radio" name="mapmode" value="none" checked><span>不附地图</span></label><label class="choice"><input type="radio" name="mapmode" value="text"><span>文字描述</span></label><label class="choice"><input type="radio" name="mapmode" value="image"><span>上传图片</span></label></div>' +
      '<div id="map-text-wrap" class="hidden"><textarea class="textarea" id="f-map-text" maxlength="1600" placeholder="旧码头在北，灯塔广场在东；断桥把两片城区分开，雾里只有一条石阶能下到水边。"></textarea><div class="hint">最多 1600 字。写方位与地标就够了，不需要写成小说。</div></div>' +
      '<div id="map-image-wrap" class="hidden"><input class="file-input" type="file" id="f-map-image" accept="image/png,image/jpeg,image/webp"><div class="hint">支持 PNG / JPEG / WebP。图片会自动压到 1280 像素以内的 JPEG，并随存档保存在本机。</div><div id="map-preview" class="map-preview"></div><div class="err" id="map-upload-err"></div></div>' +
      '<div class="hint">不附地图时，场景里会显示引擎按地点自动生成的地图。想换地图或之后补地点，可以回「我」页导出备份后重新写一本。</div></div>' +
      '<div class="btn-row"><button type="submit" class="btn primary big">我写完了 →</button><button type="button" class="btn" id="btn-example">用示例填表单</button></div><div class="err" id="create-err"></div></form></div>';
  }

  function setCreateMapMode(mode) {
    var radios = $$('input[name="mapmode"]');
    radios.forEach(function (r) { r.checked = (r.value === mode); });
    var tw = $('#map-text-wrap'), iw = $('#map-image-wrap');
    if (tw) tw.classList.toggle('hidden', mode !== 'text');
    if (iw) iw.classList.toggle('hidden', mode !== 'image');
  }

  function showMapPreview(info) {
    var wrap = $('#map-preview'); if (!wrap) return;
    if (!info) { wrap.innerHTML = ''; return; }
    wrap.innerHTML = '<img src="' + info.data + '" alt="地图预览"><div class="cap"><span>' + esc(info.filename) + ' · ' + info.width + '×' + info.height + '</span><button type="button" class="link-btn" id="btn-remove-map">移除已选地图</button></div>';
    var b = $('#btn-remove-map');
    if (b) b.onclick = function () {
      CREATE_MAP = null;
      var fi = $('#f-map-image'); if (fi) fi.value = '';
      showMapPreview(null);
    };
  }

  function fillExample() {
    var name = $('#f-name'); if (!name) return;
    name.value = EXAMPLE.name;
    $('#f-background').value = EXAMPLE.background;
    $('#f-rules').value = EXAMPLE.rules;
    $('#f-locations').value = EXAMPLE.locations.map(function (l) { return [l.name, l.desc, l.hook].join('|'); }).join('\n');
    $('#f-legends').value = EXAMPLE.legends.join('\n');
    $('#f-map-text').value = EXAMPLE.map.text;
    setCreateMapMode('text');
    showMapPreview(null);
    $('#create-err').textContent = '';
    toast('已填入示例《雾港纪事》。可以改名字、地点，再点「我写完了」。');
  }

  function readMapFile(file) {
    return new Promise(function (resolve, reject) {
      if (!file) { reject(new Error('没有选到图片。')); return; }
      if (!/^image\/(png|jpeg|webp)$/.test(file.type)) { reject(new Error('只支持 PNG、JPEG 或 WebP 图片。')); return; }
      if (file.size > 16 * 1024 * 1024) { reject(new Error('图片太大了，请选 16MB 以内的图片。')); return; }
      var fr = new FileReader();
      fr.onerror = function () { reject(new Error('图片读取失败。')); };
      fr.onload = function () {
        var img = new Image();
        img.onerror = function () { reject(new Error('这张图片无法显示，请换一张。')); };
        img.onload = function () {
          var max = 1280;
          var scale = Math.min(1, max / Math.max(img.naturalWidth || img.width, img.naturalHeight || img.height));
          var cw = Math.max(1, Math.round((img.naturalWidth || img.width) * scale));
          var chh = Math.max(1, Math.round((img.naturalHeight || img.height) * scale));
          var canvas = document.createElement('canvas'); canvas.width = cw; canvas.height = chh;
          var ctx = canvas.getContext('2d');
          ctx.fillStyle = '#f7efde'; ctx.fillRect(0, 0, cw, chh);
          ctx.drawImage(img, 0, 0, cw, chh);
          var data;
          try { data = canvas.toDataURL('image/jpeg', 0.82); } catch (e) { reject(new Error('图片压缩失败。')); return; }
          if (data.length > 2400000) { reject(new Error('图片压缩后仍偏大，请换一张小一点的图。')); return; }
          resolve({ data: data, filename: file.name || '手绘地图', width: cw, height: chh });
        };
        img.src = fr.result;
      };
      fr.readAsDataURL(file);
    });
  }

  function parseLocations(text) {
    var out = [];
    String(text || '').split(/\r?\n/).forEach(function (line) {
      line = line.trim(); if (!line || out.length >= 12) return;
      var parts = line.split('|');
      var name = (parts[0] || '').trim();
      if (!name) name = '地点 ' + (out.length + 1);
      out.push({ id: uid('loc'), name: name.slice(0, 30), desc: (parts[1] || '').trim().slice(0, 180), hook: (parts[2] || '').trim().slice(0, 180) });
    });
    return out;
  }
  function parseLegends(text) {
    return String(text || '').split(/\r?\n/).map(function (x) { return x.trim(); }).filter(Boolean).slice(0, 16).map(function (x) { return x.slice(0, 220); });
  }

  function auditWorld(p) {
    var issues = [], bg = String(p.background || ''), all = bg + '\n' + String(p.rules || '');
    function add(level, title, detail) { issues.push({ level: level, title: title, detail: detail }); }
    var dense = bg.replace(/\s/g, '');
    if (dense.length < 30) add('medium', '内容偏薄 · 背景偏薄', '背景不足 30 个字，玩家进场后可能缺少可抓的线索。多写两句世界现状与矛盾。');
    if (/(角色卡|NPC|好感度\s*[:：]|属性\s*[:：])/.test(bg)) add('medium', '混入角色 · 世界书里混入了角色卡 / NPC 设定', '把角色卡、属性、装备、好感度与对话脚本移到「角色」页；世界书只保留世界与不可扮演的历史人物。');
    if (/(d20|掷骰|检定|先攻|回合制)/i.test(all)) add('medium', '混入规则书 · 世界书里混入了游戏判定规则书', '把 d20、掷骰、检定、先攻、回合制等判定机制留给「核心 D20」；世界书的规则栏只写魔法浓度、等级与魔法观。');
    if (/(第一幕|第二幕|第三幕|三幕合议)/.test(bg)) add('medium', '混入模组 · 世界书里混入了模组故事线', '把主线与三幕写进「模组」页；世界书只写世界本身。');
    if (/(每回合必须|系统提示词|固定插件)/.test(bg)) add('medium', '混入插件 · 世界书里混入了插件 / 提示词', '世界书只写世界本身，不写每回合强制指令或系统提示词。');
    if (/高魔/.test(all) && /低魔/.test(all)) add('medium', '设定冲突 · 高魔与低魔同时出现', '文中既出现高魔又出现低魔。若是不同地区的分级设定，可以保留并补充说明；否则属于设定冲突。');
    if (!(p.locations || []).length) add('low', '地点为空 · 将使用「未名之地」', '发布后引擎会补一个「未名之地」作为起点；之后的第一回合可以由你或旁白给它起名。');
    return issues;
  }

  function showReview(payload) {
    DRAFT = payload;
    var issues = auditWorld(payload);
    var issueHtml = issues.length ? issues.map(function (i) {
      return '<div class="issue ' + i.level + '"><div class="issue-title">' + esc(i.title) + '</div><div class="issue-detail">' + esc(i.detail) + '</div></div>';
    }).join('') : '<div class="issue ok"><div class="issue-title">本地检查通过</div><div class="issue-detail">六栏都读得通。可以先发布；发布后也能在世界书页里看到它。</div></div>';
    var mapPreview = payload.map ? (payload.map.mode === 'image' ? '<img class="map-image" src="' + payload.map.data + '" alt="地图">' : '<div class="map-text"><div class="map-k">作者的文字地图 · MAP</div><div class="map-tx">' + esc(payload.map.text) + '</div></div>') : '<p class="muted" style="margin:0;font-size:12.5px">地图栏留空（可选）。</p>';
    var locHtml = payload.locations.length ? payload.locations.map(function (l) {
      return '<li><strong>' + esc(l.name) + '</strong>' + (l.desc ? ' — ' + esc(l.desc) : '') + (l.hook ? ' <em>（钩子：' + esc(l.hook) + '）</em>' : '') + '</li>';
    }).join('') : '<li class="muted">还没有地点；发布后引擎会给一个「未名之地」。</li>';
    var legendHtml = payload.legends.length ? payload.legends.map(function (l) { return '<li>' + esc(l) + '</li>'; }).join('') : '<li class="muted">尚未填写。</li>';
    openModal('<div class="kicker-row"><span class="eyebrow">MANUSCRIPT REVIEW / 世界书审阅</span></div><h2 class="modal-title">世界书审阅</h2><p class="modal-issue-summary">本地规则先过一遍：' + (issues.length ? issues.length + ' 条要留意（不会拦你进场，随时能改）。' : '没有发现明显问题。') + '</p>' + issueHtml +
      '<details class="review-details"><summary>看整理后的六栏</summary><div class="review-fields">' +
      '<div><label>名称</label><p>' + esc(payload.name) + '</p></div>' +
      '<div><label>背景</label><div class="pre">' + esc(payload.background) + '</div></div>' +
      '<div><label>世界规则</label><div class="pre">' + esc(payload.rules || '（留空，使用核心 D20）') + '</div></div>' +
      '<div><label>地点</label><ul>' + locHtml + '</ul></div>' +
      '<div><label>背景传说</label><ul>' + legendHtml + '</ul></div>' +
      '<div><label>地图</label>' + mapPreview + '</div>' +
      '</div></details>' +
      '<div class="btn-row end"><button type="button" class="btn" id="review-back">返回更改</button><button type="button" class="btn primary" id="review-publish">直接发布</button></div>' +
      '<p class="hint">带问题也可以发布；这本书会带上「本地检查 · 有疑点」标签，之后仍可查看或删除。</p>');
    $('#review-back').onclick = closeModal;
    $('#review-publish').onclick = function () { closeModal(); publishWorld(payload, issues); };
  }

  function publishWorld(payload, issues) {
    var id = uid('w');
    var locations = payload.locations.length ? payload.locations : [placeholderLoc()];
    var w = {
      id: id, createdAt: now(), name: payload.name, background: payload.background,
      rules: payload.rules || '', locations: locations, legends: payload.legends || [],
      map: sanitizeMap(payload.map), flagged: issues.length > 0, audit: issues.map(function (i) { return i.title; })
    };
    S.worlds[id] = w;
    S.currentWorldId = id;
    if (!save()) return;
    toast('已发布《' + w.name + '》');
    go('#/world/' + enc(id));
  }

  function wireCreate() {
    var form = $('#createForm'); if (!form) return;
    var radios = $$('input[name="mapmode"]', form);
    radios.forEach(function (r) {
      r.addEventListener('change', function () {
        var mode = 'none';
        radios.forEach(function (x) { if (x.checked) mode = x.value; });
        setCreateMapMode(mode);
        if (mode === 'image') showMapPreview(CREATE_MAP);
      });
    });
    var exampleBtn = $('#btn-example');
    if (exampleBtn) exampleBtn.addEventListener('click', fillExample);
    var fi = $('#f-map-image');
    if (fi) {
      fi.addEventListener('change', function () {
        var file = fi.files && fi.files[0]; if (!file) return;
        var errEl = $('#map-upload-err'); if (errEl) errEl.textContent = '正在处理图片…';
        readMapFile(file).then(function (info) {
          CREATE_MAP = info;
          if (errEl) errEl.textContent = '';
          showMapPreview(info);
        }).catch(function (err) {
          CREATE_MAP = null;
          if (errEl) errEl.textContent = (err && err.message) ? err.message : '图片无法读取。';
          fi.value = '';
          showMapPreview(null);
        });
      });
    }
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var errEl = $('#create-err'); if (errEl) errEl.textContent = '';
      function fail(msg) { if (errEl) errEl.textContent = msg; toast(msg); }
      var name = $('#f-name').value.trim();
      var bg = $('#f-background').value.trim();
      if (!name) { fail('请填写 01 世界书名称。'); $('#f-name').focus(); return; }
      if (!bg) { fail('请填写 02 背景。'); $('#f-background').focus(); return; }
      var rules = $('#f-rules').value.trim().slice(0, 1200);
      var locs = parseLocations($('#f-locations').value);
      var legends = parseLegends($('#f-legends').value);
      var mode = 'none';
      radios.forEach(function (r) { if (r.checked) mode = r.value; });
      var map = null;
      if (mode === 'text') {
        var mt = $('#f-map-text').value.trim();
        if (mt) map = { mode: 'text', text: mt.slice(0, 1600) };
      } else if (mode === 'image') {
        if (!CREATE_MAP) { fail('你选了上传图片，但还没有选到图片。可以选一张，或改回「不附地图」。'); return; }
        map = { mode: 'image', data: CREATE_MAP.data, filename: CREATE_MAP.filename };
      }
      showReview({ name: name.slice(0, 40), background: bg.slice(0, 2400), rules: rules, locations: locs, legends: legends, map: map });
    });
  }

  /* ---------- 页面：角色 ---------- */
  function pageChars() {
    var cards = S.chars.map(function (ch) {
      var active = ch.id === S.currentCharId;
      return '<article class="char-card"><div class="char-top"><span class="avatar" style="background:' + safeColor(ch.color) + '">' + esc(initial(ch.name)) + '</span><div><div class="char-name">' + esc(ch.name) + (active ? ' <span class="chip coral" style="vertical-align:middle">当前</span>' : '') + '</div><div class="char-role">' + esc(ch.role || '无籍旅人') + '</div></div></div>' +
        (ch.desc ? '<p class="char-quote">「' + esc(ch.desc) + '」</p>' : '') + statBars(ch.body, ch.sanity, ch.fame) +
        '<div class="char-actions">' + (active ? '' : '<button type="button" class="btn small primary" data-act="set-char" data-id="' + esc(ch.id) + '">设为当前角色</button>') + '<button type="button" class="btn small danger" data-act="delete-char" data-id="' + esc(ch.id) + '">删除</button></div></article>';
    }).join('');
    return '<div class="panel intro-row"><div><div class="kicker-row"><span class="eyebrow">CHARACTER PLAZA / 角色</span></div><h2>先选一张起手式，或者自己写一个</h2><p class="muted" style="margin:6px 0 0">角色卡只是一句身份、一句自我介绍与三条属性（体质 / 理智 / 声望，各 1–10）。进场后属性会记进那个世界的独立存档。不建角色也能用默认的旅人（8 / 8 / 2）。</p></div><img src="art/character.jpg" alt="角色插画"></div>' +
      '<div class="panel"><div class="kicker-row"><span class="eyebrow">NEW CHARACTER / 新角色</span></div><form id="charForm" autocomplete="off"><div class="form-grid-2"><div class="field"><label class="label" for="c-name">名字 <span class="req">必填</span></label><input class="input" id="c-name" maxlength="20" placeholder="例如：失誓骑士"></div><div class="field"><label class="label" for="c-role">职业 / 身份</label><input class="input" id="c-role" maxlength="24" placeholder="例如：战士 · 灰烬王座"></div></div><div class="field"><label class="label" for="c-desc">一句话</label><input class="input" id="c-desc" maxlength="160" placeholder="例如：「我不替王国打仗了，但我还替人挡刀。」"></div><div class="stat-inputs"><div class="stat-input"><label for="c-body">体质</label><input class="input" id="c-body" type="number" min="1" max="10" value="8"></div><div class="stat-input"><label for="c-sanity">理智</label><input class="input" id="c-sanity" type="number" min="1" max="10" value="8"></div><div class="stat-input"><label for="c-fame">声望</label><input class="input" id="c-fame" type="number" min="1" max="10" value="2"></div></div><div class="btn-row" style="margin-top:14px"><button type="submit" class="btn primary">＋ 发布角色</button><span class="hint" style="margin-top:0">属性 1–10；建卡后仍可在场景里靠事件增减。</span></div><div class="err" id="char-err"></div></form></div>' +
      '<div class="section-head"><div class="left"><span class="section-title">ROSTER / 可用角色</span><span class="muted small">' + S.chars.length + ' 张角色卡</span></div></div>' +
      (S.chars.length ? '<div class="char-list">' + cards + '</div>' : '<div class="panel empty"><h3>还没有角色卡</h3><p class="muted" style="margin:0">不写也没关系：进场时默认用「旅人」，体质 8、理智 8、声望 2。想认真玩，再写一张。</p></div>');
  }

  function wireChars() {
    var f = $('#charForm'); if (!f) return;
    f.addEventListener('submit', function (e) {
      e.preventDefault();
      var errEl = $('#char-err'); if (errEl) errEl.textContent = '';
      var name = $('#c-name').value.trim();
      if (!name) { if (errEl) errEl.textContent = '请给角色起个名字。'; $('#c-name').focus(); return; }
      var ch = {
        id: uid('c'), name: name.slice(0, 20),
        role: ($('#c-role').value.trim() || '无籍旅人').slice(0, 24),
        desc: $('#c-desc').value.trim().slice(0, 160),
        body: clampInt($('#c-body').value, 1, 10, 8),
        sanity: clampInt($('#c-sanity').value, 1, 10, 8),
        fame: clampInt($('#c-fame').value, 1, 10, 2),
        color: COLORS[S.chars.length % COLORS.length].value
      };
      S.chars.push(ch);
      if (!S.currentCharId) S.currentCharId = ch.id;
      save();
      toast('已发布角色「' + ch.name + '」');
      render();
    });
  }

  /* ---------- 页面：规则 ---------- */
  function pageRules() {
    var rows = D20.map(function (r) { return '<li><b>' + esc(r[0]) + '：</b>' + esc(r[1]) + '</li>'; }).join('');
    return '<div class="rules-layout"><div><div class="panel"><div class="kicker-row"><span class="eyebrow">RULESET PLAZA / 规则书</span></div><h2>核心 D20</h2><p class="muted" style="margin:4px 0 12px">三属性、一条难度线，掷骰决定成败。夜航只带这一套判定规则，创建世界书时不用再写 d20 数值。</p><ul class="rule-list">' + rows + '</ul><div class="rule-callout">世界书里的「规则」栏写的是那个世界的魔法浓度、等级与魔法观，不承担判定；判定永远走核心 D20。Android、Windows 与 DSH 插件用的是同一套判定。</div></div>' +
      '<div class="panel" style="margin-top:16px"><div class="kicker-row"><span class="eyebrow">AT THE TABLE / 在场景里怎么用</span></div><h3 style="margin-bottom:6px">不用手动选骰子</h3><p class="muted" style="margin:0;line-height:1.9">你在场景里输入行动后，引擎会按用词自动选属性：动手、奔跑、硬闯看体质；调查、观察、潜行看理智；说服、交涉、威胁看声望。输入里带「困难 / 危险 / 强行」会把难度提到 13，带「极难 / 不可能」提到 16，否则是 10。写「优势 / 有利 / 占优」会掷两次取高，写「劣势 / 不利 / 被压制」掷两次取低。判定结果会直接写进旁白与记忆，不需要你另点骰子。</p></div></div>' +
      '<aside class="rules-art"><img src="art/dice.jpg" alt="D20 骰子插画"><div class="cap">掷出 20 是顺势，掷出 1 是逆势。骰子不会替你决定故事，只决定代价。</div></aside></div>';
  }

  /* ---------- 页面：新手教程 ---------- */
  var TUTORIAL = [
    { title: '写第一本世界书', img: 'art/world.jpg', cap: '世界书只写世界本身：背景、规则、地点、传说，可附一张地图。', body: '<p>打开「创作 → 世界书」，填 01 世界名与 02 背景。最少这两栏就能发布；06 地图可以留空，也可以写一段文字或上传一张图。</p><p>最省事的做法：点下面的按钮，到创作页用《雾港纪事》作示例，再改成你自己的名字与地点。</p><p><strong>示例世界《雾港纪事》</strong>：被潮汐与雾包围的自由港，低魔、守夜人、灯塔广场与旧码头。</p>', btn: { act: 'tut-example', label: '去创作页，用示例填表单' } },
    { title: '建一张角色卡', img: 'art/character.jpg', cap: '角色是身份与三条属性，不是另一个人格。', body: '<p>到「角色」页写一个名字、一句自我介绍与三条属性。体质管动作与硬闯，理智管调查与观察，声望管交涉与说服。</p><p>不建角色也能玩：默认的「旅人」会以 8 / 8 / 2 进场。把角色卡设为「当前角色」后，下一次进入新世界会按它初始化属性；已经在进行中的世界不会被追溯修改。</p>', link: { href: '#/chars', label: '去角色页' } },
    { title: '挑一本书，走进第一处地点', img: 'art/scene.jpg', cap: '场景是书页的现场：地点、旁白、你的行动与骰子。', body: '<p>回到「世界书广场」，挑一本已发布的书，点「直接进场」或进入世界书后选一个地点。</p><p>世界书页右侧的「ENTER / 进场」会列出所有地点。第一次进场会落在你选的地点；之后换地点会记作一次移动，并消耗一个回合。</p>', link: { href: '#/worlds', label: '去世界书广场' } },
    { title: '说第一句话', img: 'art/dice.jpg', cap: '写清楚「做什么、对谁做、做到什么程度」，判定更容易接住你。', body: '<p>在场景底部输入框写你要做的事，按 Enter 或点「执行 →」。比如：「我把信压在桌上，问赛拉这封信原本要送到谁手里。」</p><p>引擎会自动判断要不要掷骰：写「优势 / 有利 / 占优」会掷两次取高，写「劣势 / 不利 / 被压制」掷两次取低。骰子落定后会显示 d20 + 属性与难度；成功或失败都会写进旁白，并可能增减属性。</p>', btn: { act: 'tut-scene', label: '去第一个世界说第一句话' } },
    { title: '看记忆与时间线', img: 'art/memory.jpg', cap: '记忆带权重与衰减分；被召回的旧事会变重。', body: '<p>在场景里点「记忆」标签，可以看到当前世界记下的每一条记忆：检索分数、权重、回合与地点。与当前行动用词重叠的旧事会被优先召回，权重增加；太久没被提起的会随时间衰减。</p><p>下面的「记忆工作台」可以把一条记忆改写、固定（不再衰减）或归档（默认不参与检索）；固定与归档都能随时恢复。</p><p>点「时间线」标签，可以按倒序回看每一回合发生了什么。判定记录也会保留在时间线里。</p>', btn: { act: 'tut-memory', label: '打开第一个世界的记忆' } },
    { title: '用模组与插件扩充世界', img: 'art/map.jpg', cap: '模组是三幕主线，插件是七个可开关的世界功能。', body: '<p>进入世界书页的「地图」标签，可以看到作者地图：文字地图是一张纸页卡片，图片地图会直接铺开，没写地图时引擎会按地点自动画一张节点图。</p><p>到「模组」页可以发布自己的模组，或者用示例「雾港的第七盏灯」开局：三幕会跟着回合推进，可随时放下。到「插件」页可以按世界开关物品栏、地图、角色面板、世界输入、时线、动态视觉与人味语感七项功能。</p>', link: { href: '#/mods', label: '去模组页' } },
    { title: '备份与清空', img: 'art/backup.jpg', cap: '所有内容保存在本机；换设备前先导出 JSON。', body: '<p>到「我」页可以填写 API Key（不填也能离线玩）、导出全部存档为 JSON、导入旧备份，或者清空所有数据。</p><p>导出文件包含世界书、角色、场景、记忆与设置（包括 API Key），请自己妥善保管，不要发给陌生人。</p>', link: { href: '#/me', label: '去「我」页' } }
  ];

  function pageTutorial() {
    var done = S.tutorial.done || [];
    var count = done.length, pct = Math.round(count / TUTORIAL.length * 100);
    var steps = TUTORIAL.map(function (t, i) {
      var isDone = done.indexOf(i) >= 0;
      var action = '';
      if (t.btn) action = '<button type="button" class="btn small primary" data-act="' + t.btn.act + '">' + esc(t.btn.label) + '</button>';
      if (t.link) action = '<a class="btn small primary" href="' + t.link.href + '">' + esc(t.link.label) + '</a>';
      return '<section class="tut-step' + (isDone ? ' done' : '') + '" data-step="' + i + '"><div class="tut-head"><span class="num">STEP ' + (i + 1) + ' / 7</span><h3>' + esc(t.title) + '</h3><span class="tut-done-tag">✓ 已完成</span><input type="checkbox" class="tut-check" data-idx="' + i + '" aria-label="标记第 ' + (i + 1) + ' 步已完成"' + (isDone ? ' checked' : '') + '></div><div class="tut-body"><div><p>' + t.body + '</p><div class="btn-row">' + action + '</div></div><figure class="tut-figure"><img src="' + t.img + '" alt="' + esc(t.title) + '" loading="lazy"><figcaption>' + esc(t.cap) + '</figcaption></figure></div></section>';
    }).join('');
    return '<section class="panel hero" style="min-height:0"><div class="hero-copy" style="padding:30px 26px 28px 34px"><div class="script">First Steps</div><div class="eyebrow">新手教程 · QUICK START</div><h1 class="display" style="font-size:clamp(32px,4.4vw,52px);margin-top:4px">第一次翻开夜航，<br><span class="coral">从这里开始。</span></h1><p class="lead" style="margin-bottom:6px">七步，从空书架走到第一回合。每一步都有一句该做什么、一个可以点的按钮，以及一张提示图；做完一步就勾一下，进度会留在本机。也可以先跳到「说明书」查细节。</p></div><div class="hero-art" style="background-image:url(\'art/scene.jpg\')"><div class="hero-cap">FIRST STEPS · 7 SMALL STEPS</div></div></section>' +
      '<div class="panel panel-pad" style="margin-top:16px"><div style="display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;align-items:baseline"><span class="eyebrow" style="color:var(--coral)">TUTORIAL PROGRESS</span><span class="muted small" id="tut-count">教程进度 ' + count + ' / ' + TUTORIAL.length + '</span></div><div class="progress"><i id="tut-bar" style="width:' + pct + '%"></i></div><div class="btn-row" style="margin-top:10px"><a class="btn small" href="#/manual">打开说明书</a><button type="button" class="btn small" data-act="tut-reset">重置进度</button></div></div>' +
      steps +
      '<div class="panel empty' + (count >= TUTORIAL.length ? '' : ' hidden') + '" id="tut-all" style="margin-top:14px"><div class="eyebrow">ALL DONE / 七步走完</div><h3>你已经从空书架走到第一回合了。</h3><p class="muted" style="margin:0">接下来就去写自己的世界书吧。遇到问题，随时到「说明书」或「规则」里查。</p><div class="btn-row"><a class="btn primary" href="#/create">创建一本世界书 →</a><a class="btn" href="#/worlds">去世界书广场</a></div></div>';
  }

  function refreshTutorial() {
    var count = S.tutorial.done.length;
    var pct = Math.round(count / TUTORIAL.length * 100);
    var c = $('#tut-count'); if (c) c.textContent = '教程进度 ' + count + ' / ' + TUTORIAL.length;
    var b = $('#tut-bar'); if (b) b.style.width = pct + '%';
    $$('.tut-step').forEach(function (el) {
      var i = parseInt(el.getAttribute('data-step'), 10);
      el.classList.toggle('done', S.tutorial.done.indexOf(i) >= 0);
    });
    var all = $('#tut-all'); if (all) all.classList.toggle('hidden', count < TUTORIAL.length);
  }

  function wireTutorial() {
    $$('.tut-check').forEach(function (cb) {
      cb.addEventListener('change', function () {
        var i = parseInt(cb.getAttribute('data-idx'), 10);
        var arr = S.tutorial.done; var pos = arr.indexOf(i);
        if (cb.checked && pos < 0) arr.push(i);
        else if (!cb.checked && pos >= 0) arr.splice(pos, 1);
        save();
        refreshTutorial();
      });
    });
  }

  /* ---------- 页面：说明书 ---------- */
  function pageManual() {
    return '<div class="manual-actions"><div class="kicker-row" style="margin:0"><span class="eyebrow">USER MANUAL / 使用说明书</span></div><div style="flex:1"></div><a class="btn small" href="manual.html">打开整页说明书</a></div><p class="muted" style="margin:0 0 12px;max-width:820px">12 章带图说明书：从第一本世界书，到 D20、记忆、备份与常见问题。下面是完整版，可以直接翻阅；手机横屏或放大字号会更舒服。</p><iframe class="manual-frame" src="manual.html" title="夜航世界书使用说明书"></iframe>';
  }

  /* ---------- 页面：我 ---------- */
  function pageMe() {
    var st = stats();
    var colorPicks = COLORS.map(function (c) {
      return '<label class="color-pick"><input type="radio" name="pcolor" value="' + c.value + '"' + (S.profile.color === c.value ? ' checked' : '') + '><i style="background:' + c.value + '"></i><span>' + c.name + '</span></label>';
    }).join('');
    var charOptions = '<option value="">默认旅人（8 / 8 / 2）</option>' + S.chars.map(function (c) {
      return '<option value="' + esc(c.id) + '"' + (c.id === S.currentCharId ? ' selected' : '') + '>' + esc(c.name) + ' · ' + esc(c.role || '无籍旅人') + '</option>';
    }).join('');
    var profile = '<div class="panel me-card"><div class="kicker-row"><span class="eyebrow">PROFILE / 我</span></div><div class="profile-card" style="margin:6px 0 16px"><span class="profile-avatar" style="background:' + safeColor(S.profile.color) + '">' + esc(initial(S.profile.name)) + '</span><div><div class="profile-name">' + esc(S.profile.name) + '</div><div class="profile-sub">' + esc(activeChar().role || '无籍旅人') + ' · 当前角色</div></div></div><form id="profileForm"><div class="field"><label class="label" for="p-name">显示名</label><input class="input" id="p-name" maxlength="16" value="' + esc(S.profile.name) + '"></div><div class="field"><div class="label">名字颜色 <span class="muted small" style="font-weight:400">十色任选</span></div><div class="color-grid">' + colorPicks + '</div><div class="hint">颜色随便挑。真撞上了，NPC 和同行会自己换开，不用你让。</div></div><div class="btn-row"><button type="submit" class="btn primary">保存身份</button></div></form>' +
      '<div class="divider"></div><div class="field" style="margin-bottom:0"><label class="label" for="cur-char">当前使用的角色卡</label><select class="select" id="cur-char">' + charOptions + '</select><div class="hint">换卡只换属性与身份，不会改你上面挑的名字颜色，也不会追溯修改已经进行中的世界。</div></div></div>';
    var api = '<div class="panel me-card"><div class="kicker-row"><span class="eyebrow">MODEL / 在线叙事（可选）</span></div><p class="muted" style="margin:4px 0 12px;font-size:12.5px">不填也能玩：本地规则写旁白、判定、记忆与事件。填了 Key，会把世界书、地点、属性、最近记忆与判定结果交给模型，句子更长、也更能接住你的话。Key 只保存在本机，不写入任何云同步。</p><form id="apiForm" autocomplete="off"><div class="field"><label class="label" for="p-key">API Key</label><div style="display:flex;gap:8px"><input class="input" id="p-key" type="password" placeholder="sk-..." value="' + esc(S.settings.apiKey) + '" autocomplete="off" spellcheck="false"><button type="button" class="btn small" id="toggle-key">显示</button></div></div><div class="form-grid-2"><div class="field"><label class="label" for="p-base">Base URL</label><input class="input" id="p-base" value="' + esc(S.settings.baseUrl) + '" placeholder="https://api.deepseek.com" spellcheck="false"></div><div class="field"><label class="label" for="p-model">模型</label><input class="input" id="p-model" value="' + esc(S.settings.model) + '" placeholder="deepseek-chat" spellcheck="false"></div></div><div class="btn-row"><button type="submit" class="btn primary">保存设置</button><button type="button" class="btn" id="btn-test">测试连接</button></div><div class="status-line" id="api-status"></div></form></div>';
    function uiRadio(name, value, label, cur) {
      return '<label class="radio-pick"><input type="radio" name="' + name + '" value="' + value + '"' + (cur === value ? ' checked' : '') + '><span>' + label + '</span></label>';
    }
    var uiPanel = '<div class="panel" style="margin-top:18px"><div class="kicker-row"><span class="eyebrow">INTERFACE / 界面</span></div><p class="muted" style="margin:4px 0 10px;font-size:12.5px;line-height:1.8">只影响本机界面，不改存档。高对比会关掉纸纹与玻璃效果；减弱动效会停用大部分过渡。</p><div class="ui-grid">' +
      '<div class="field"><div class="label">界面主题</div><div class="radio-row">' + uiRadio('ui-theme', 'cream', '奶油纸', S.ui.theme) + uiRadio('ui-theme', 'contrast', '高对比', S.ui.theme) + '</div></div>' +
      '<div class="field"><div class="label">字体大小</div><div class="radio-row">' + uiRadio('ui-font', 'normal', '标准', S.ui.font) + uiRadio('ui-font', 'large', '大号', S.ui.font) + '</div></div>' +
      '<div class="field"><div class="label">界面动效</div><div class="radio-row">' + uiRadio('ui-motion', 'full', '完整', S.ui.motion) + uiRadio('ui-motion', 'reduce', '减弱', S.ui.motion) + '</div></div>' +
      '</div></div>';
    var data = '<div class="panel" style="margin-top:18px"><div class="kicker-row"><span class="eyebrow">ARCHIVE / 存档</span></div><div class="kv-row"><span>世界书</span><span class="v">' + st.worlds + '</span></div><div class="kv-row"><span>地点</span><span class="v">' + st.locs + '</span></div><div class="kv-row"><span>角色卡</span><span class="v">' + st.chars + '</span></div><div class="kv-row"><span>已启程世界</span><span class="v">' + st.scenes + '</span></div><div class="kv-row"><span>记忆</span><span class="v">' + st.memories + '</span></div><div class="btn-row" style="margin-top:14px"><button type="button" class="btn primary" data-act="export">导出存档 JSON</button><label class="btn" for="import-file" style="margin:0">导入存档</label><input id="import-file" class="hidden-file" type="file" accept="application/json,.json"><button type="button" class="btn small danger" data-act="clear-all" style="margin-left:auto">清空所有数据</button></div><div class="hint">导出文件包含全部世界书、角色、场景、记忆与设置（包括 API Key）。请自己妥善保管，不要发给陌生人。导入会整份替换当前存档，请先导出备份。</div></div>' +
      '<div class="panel" style="margin-top:18px"><div class="kicker-row"><span class="eyebrow">ABOUT / 关于</span></div><h3 style="margin-bottom:4px">夜航 · 世界书 <span class="muted small" style="font-weight:400">Android 完整版 v1.0.4</span></h3><p class="muted" style="margin:0;font-size:12.5px;line-height:1.9">这是与桌面端对齐的完整版：世界书（六栏 + 可选地图）、角色、核心 D20（含优势 / 劣势）、场景、记忆与时间线、记忆工作台（改写 / 固定 / 归档）、模组（三幕推进）、七个可开关插件、物品栏、世界设定、界面偏好、新手教程、说明书与本地存档，全部离线可玩。世界书与记忆存在本机 localStorage；卸载应用会一起清掉，重要存档请先导出。</p><div class="btn-row" style="margin-top:10px"><a class="btn small" href="#/tutorial">新手教程</a><a class="btn small" href="#/manual">说明书</a><a class="btn small" href="#/rules">核心 D20</a></div></div>';
    return '<div class="me-grid">' + profile + api + '</div>' + uiPanel + data;
  }

  function exportBackup() {
    var json = JSON.stringify(S, null, 2);
    var stamp = new Date().toISOString().slice(0, 19).replace(/[:T]/g, '-');
    var filename = '夜航世界书-备份-' + stamp + '.json';
    try {
      if (window.NightNative && typeof window.NightNative.saveBackup === 'function') {
        var ret = window.NightNative.saveBackup(json, filename);
        toast('备份已保存' + (ret ? '：' + String(ret) : '到应用文件目录') + '。');
        return;
      }
    } catch (e) { /* fall through to browser download */ }
    try {
      var blob = new Blob([json], { type: 'application/json' });
      var url = URL.createObjectURL(blob);
      var a = document.createElement('a'); a.href = url; a.download = filename;
      document.body.appendChild(a); a.click();
      setTimeout(function () { URL.revokeObjectURL(url); if (a.parentNode) a.parentNode.removeChild(a); }, 600);
      toast('备份已开始下载：' + filename);
    } catch (e2) { toast('无法导出备份：当前环境不支持文件保存。'); }
  }

  function importBackupFile(file) {
    if (!file) return;
    var fr = new FileReader();
    fr.onerror = function () { toast('备份文件读取失败。'); };
    fr.onload = function () {
      var obj = null;
      try { obj = JSON.parse(String(fr.result || '')); } catch (e) { toast('这不是有效的 JSON 备份。'); return; }
      if (!obj || typeof obj !== 'object' || !obj.worlds || typeof obj.worlds !== 'object') { toast('这不是夜航世界书的备份文件。'); return; }
      var wc = Object.keys(obj.worlds).length;
      confirmModal({
        title: '导入这份备份？',
        body: '备份里有 <b>' + wc + ' 本世界书</b>。导入会<b>整份替换</b>当前本机的全部世界书、角色、场景与设置（包括 API Key），不可撤销。',
        ok: '替换并导入', danger: true,
        onOk: function () {
          S = normalizeState(obj);
          save();
          toast('备份已导入。');
          go('#/home');
        }
      });
    };
    fr.readAsText(file);
  }

  function wireMe() {
    var pf = $('#profileForm');
    if (pf) pf.addEventListener('submit', function (e) {
      e.preventDefault();
      var name = $('#p-name').value.trim() || '旅人';
      var checked = $('input[name="pcolor"]:checked');
      S.profile.name = name.slice(0, 16);
      S.profile.color = safeColor(checked ? checked.value : S.profile.color);
      save();
      toast('身份已保存');
      render();
    });
    var cur = $('#cur-char');
    if (cur) cur.addEventListener('change', function () {
      S.currentCharId = cur.value;
      save();
      toast(cur.value ? '当前角色已切换。下一次进入新世界会使用它的属性。' : '已切回默认旅人。');
    });
    var af = $('#apiForm');
    if (af) af.addEventListener('submit', function (e) {
      e.preventDefault();
      S.settings.apiKey = $('#p-key').value.trim();
      S.settings.baseUrl = $('#p-base').value.trim() || 'https://api.deepseek.com';
      S.settings.model = $('#p-model').value.trim() || 'deepseek-chat';
      save();
      toast('模型设置已保存到本机。');
      var st = $('#api-status'); if (st) { st.className = 'status-line'; st.textContent = '已保存。' + (S.settings.apiKey ? '下次场景回合会走在线叙事。' : '当前为离线规则叙事。'); }
    });
    var tk = $('#toggle-key');
    if (tk) tk.addEventListener('click', function () {
      var inp = $('#p-key'); if (!inp) return;
      var show = inp.type === 'password';
      inp.type = show ? 'text' : 'password';
      tk.textContent = show ? '隐藏' : '显示';
    });
    var tb = $('#btn-test');
    if (tb) tb.addEventListener('click', function () {
      var st = $('#api-status');
      function setStatus(msg, cls) { if (st) { st.className = 'status-line' + (cls ? ' ' + cls : ''); st.textContent = msg; } }
      var key = $('#p-key').value.trim();
      var base = $('#p-base').value.trim() || 'https://api.deepseek.com';
      var model = $('#p-model').value.trim() || 'deepseek-chat';
      if (!key) { setStatus('请先填写 API Key。', 'bad'); return; }
      if (!window.NightNative || typeof window.NightNative.chat !== 'function') { setStatus('当前环境没有原生桥，无法发起在线请求。请安装 Android 应用，或继续离线游玩。', 'bad'); return; }
      var got = '';
      tb.disabled = true; tb.textContent = '测试中…';
      setStatus('正在请求模型…');
      streamChat({
        apiKey: key, baseUrl: base, model: model,
        system: '你是连通性测试助手。只回复用户要求的那几个字，不要添加任何解释。',
        user: '请只回复四个字：连接成功',
        onDelta: function (piece) { got += piece; setStatus('正在请求模型… ' + brief(got, 40)); },
        onDone: function (ok, full) {
          tb.disabled = false; tb.textContent = '测试连接';
          var text = String(full || got || '').trim();
          if (ok && text) setStatus('连接成功：模型回复「' + text.slice(0, 60) + '」。', 'ok');
          else setStatus('连接失败。请检查 API Key、账户余额、Base URL 与网络。', 'bad');
        }
      });
    });
    $$('input[name="ui-theme"], input[name="ui-font"], input[name="ui-motion"]').forEach(function (r) {
      r.addEventListener('change', function () {
        if (!r.checked) return;
        if (r.name === 'ui-theme') S.ui.theme = r.value;
        else if (r.name === 'ui-font') S.ui.font = r.value;
        else if (r.name === 'ui-motion') S.ui.motion = r.value;
        save();
        applyPrefs();
        toast('界面设置已更新。');
      });
    });
    var imp = $('#import-file');
    if (imp) imp.addEventListener('change', function () {
      var file = imp.files && imp.files[0]; if (!file) return;
      importBackupFile(file);
      imp.value = '';
    });
  }

  /* ---------- 页面：场景 ---------- */
  function logEntry(e) {
    var idAttr = esc(e.id || '');
    if (e.kind === 'narr') {
      var txt = e.text ? esc(e.text) : (e.pending ? '正在落笔…' : '');
      return '<div class="narr" data-eid="' + idAttr + '"><div class="narr-cap">NARRATIVE / 旁白</div><div class="narr-text">' + txt + (e.pending ? '<span class="dots"> …</span>' : '') + '</div></div>';
    }
    if (e.kind === 'travel') return '<div class="narr travel-narr"><div class="narr-cap">MOVE / 移动</div><div class="narr-text">' + esc(e.text || '') + '</div></div>';
    if (e.kind === 'player') {
      return '<div class="bubble-row right"><div class="bubble player"><div class="bubble-meta">' + esc(S.profile.name || '旅人') + ' · 你 · T' + esc(String(e.tick || '')) + '</div>' + esc(e.text || '') + '</div><div class="avatar sm" style="background:' + safeColor(S.profile.color) + '">' + esc(initial(S.profile.name)) + '</div></div>';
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

  function pageScene(worldId) {
    var w = S.worlds[worldId];
    if (!w) return '<div class="panel empty"><h3>没有找到这本书</h3><p class="muted">它可能已经被删除。</p><a class="btn primary" href="#/worlds">回到世界书广场</a></div>';
    var sc = ensureScene(worldId);
    ensureSceneStarted(w, sc);
    var locs = locsOf(w);
    var loc = locs.filter(function (l) { return l.id === sc.locId; })[0] || locs[0];
    var ch = activeChar();
    var mod = activeModule(sc);
    var onMap = pluginOn(worldId, 'map');
    var onSheet = pluginOn(worldId, 'sheet');
    var onInv = pluginOn(worldId, 'inventory');
    var onTime = pluginOn(worldId, 'timeline');
    var onInput = pluginOn(worldId, 'worldinput');
    var onArt = pluginOn(worldId, 'sceneart');

    var tabs = ['现场'];
    if (mod) tabs.push('模组');
    tabs.push('记忆');
    if (onTime) tabs.push('时间线');
    if (onInv) tabs.push('物品');
    if (onInput) tabs.push('设定');
    var tab = S.ui.sceneTab;
    if (tabs.indexOf(tab) < 0) tab = '现场';
    var tabsHtml = '<div class="tabs">' + tabs.map(function (t) {
      return '<button type="button" class="tab' + (t === tab ? ' active' : '') + '" data-act="scene-tab" data-tab="' + t + '">' + t + '</button>';
    }).join('') + '</div>';

    var body = '';
    if (tab === '现场') {
      var quick = quickSuggestions(w, loc).map(function (q) {
        return '<button type="button" class="btn" data-act="quick" data-text="' + esc(q) + '">' + esc(q) + '</button>';
      }).join('');
      var composer;
      if (sc.downed) {
        composer = '<div class="downed-box"><span>你倒下了。先休整一下，再继续这一回合。</span><button type="button" class="btn primary small" data-act="rest" data-id="' + esc(w.id) + '">休整（体质 +3）</button></div>';
      } else {
        composer = '<div class="composer"><textarea class="composer-input" id="action-input" rows="2" maxlength="500" placeholder="' + (BUSY ? '正在落笔，请稍候…' : '你要做什么？说，或者做。') + '"' + (BUSY ? ' disabled' : '') + '></textarea><button type="button" class="btn primary" id="btn-send"' + (BUSY ? ' disabled' : '') + '>' + (BUSY ? '落笔中…' : '执行 →') + '</button></div>';
      }
      var ribbon = '';
      if (mod) {
        var actText = mod.scenes[sc.act] || '';
        ribbon = '<div class="module-ribbon"><div class="ribbon-copy"><span class="eyebrow">ACTIVE MODULE · 第 ' + esc(String((sc.act || 0) + 1)) + ' / ' + esc(String(mod.scenes.length || 1)) + ' 幕</span><b>《' + esc(mod.title) + '》</b>' + (actText ? '<span>' + esc(actText) + '</span>' : '') + '</div><button type="button" class="btn small" data-act="scene-tab" data-tab="模组">看模组 →</button></div>';
      }
      body = ribbon + '<div id="log" class="log">' + sc.log.map(logEntry).join('') + '</div>' +
        (sc.downed ? '' : '<div class="quick-actions">' + quick + '</div>') + composer +
        '<div class="composer-note">Enter 发送 · Shift+Enter 换行 · ' + (onlineReady() ? '在线叙事已接入（流式）' : '离线规则叙事；到「我」页填 API Key 可接入在线模型') + '</div>';
    } else if (tab === '模组') {
      var actList = (mod.scenes || []).map(function (a, i) {
        return '<li class="act-row' + (i === (sc.act || 0) ? ' current' : '') + (i < (sc.act || 0) ? ' done' : '') + '"><span class="act-n">第 ' + (i + 1) + ' 幕</span><span class="act-t">' + esc(a) + '</span></li>';
      }).join('');
      var hookList = (mod.hooks || []).map(function (h) { return '<li>' + esc(h) + '</li>'; }).join('');
      body = '<div class="memory-head"><span class="eyebrow">MODULE / 模组</span><span class="muted small">' + esc(mod.level) + ' · ' + esc(mod.players) + ' · ' + esc(mod.length) + '</span></div>' +
        '<h3 class="module-inline-title">《' + esc(mod.title) + '》</h3>' +
        (mod.pitch ? '<p class="module-pitch">' + esc(mod.pitch) + '</p>' : '') +
        (actList ? '<ol class="act-list current-only">' + actList + '</ol>' : '<p class="muted">这个模组没有写三幕，会按自由沙盒推进。</p>') +
        (hookList ? '<div class="module-hooks"><span class="act-k">钩子 / HOOKS</span><ul class="hook-list">' + hookList + '</ul></div>' : '') +
        (mod.reward ? '<div class="module-reward"><span class="act-k">报酬 / REWARD</span><p>' + esc(mod.reward) + '</p></div>' : '') +
        '<div class="btn-row"><button type="button" class="btn small" data-act="module-act" data-id="' + esc(w.id) + '" data-dir="-1">← 上一幕</button><button type="button" class="btn small primary" data-act="module-act" data-id="' + esc(w.id) + '" data-dir="1">下一幕 →</button><button type="button" class="btn small danger" data-act="drop-module" data-id="' + esc(w.id) + '">放下模组</button></div>' +
        '<div class="hint">推进一幕会消耗一个回合，并写进系统记录与记忆。旁白下一回合会自动带上当前这一幕。</div>';
    } else if (tab === '记忆') {
      var allMems = (sc.memories || []).slice();
      var activeCount = allMems.filter(function (m) { return !m.archived; }).length;
      var archivedCount = allMems.length - activeCount;
      var mems = allMems.filter(function (m) { return !m.archived; }).map(function (m) { return { m: m, score: memoryScore(sc, m) }; }).sort(function (a, b) { return b.score - a.score; });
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
          '<div class="btn-row"><button type="button" class="btn small primary" data-act="mem-save" data-id="' + esc(w.id) + '" data-mem="' + mid + '">保存修改</button>' +
          '<button type="button" class="btn small" data-act="mem-pin" data-id="' + esc(w.id) + '" data-mem="' + mid + '" data-on="' + (m.pinned ? '0' : '1') + '">' + (m.pinned ? '取消固定' : '固定') + '</button>' +
          '<button type="button" class="btn small" data-act="mem-archive" data-id="' + esc(w.id) + '" data-mem="' + mid + '" data-on="' + (m.archived ? '0' : '1') + '">' + (m.archived ? '恢复' : '归档') + '</button></div></details>';
      }).join('');
      var workbench = '<div class="mem-wb"><div class="memory-head" style="margin-top:16px"><span class="eyebrow">MEMORY WORKBENCH / 记忆工作台</span><span class="muted small">共 ' + activeCount + ' 条 · 已归档 ' + archivedCount + ' 条</span></div>' +
        '<p class="muted small" style="margin:0 0 8px;line-height:1.7">固定：不再随时间衰减，也不会被门槛滤掉；归档：默认不进入检索，可随时恢复；改写只动正文，不改事件流水。</p>' +
        '<label class="mem-check"><input type="checkbox" id="mem-show-archived"' + (S.ui.memShowArchived ? ' checked' : '') + '> 显示已归档的记忆</label>' +
        (wbHtml ? '<div class="mem-wb-list">' + wbHtml + '</div>' : '<p class="muted">还没有记忆。在「现场」里做点什么，或换一个地点，它就会开始生长。</p>') + '</div>';
      body = '<div class="memory-head"><span class="eyebrow">MEMORY TREE / 记忆树</span><span class="muted small">共 ' + activeCount + ' 条 · 被召回的旧事会变重，太久没提起的会变轻</span></div>' + (mems.length ? '<div class="memory-list">' + memItems + '</div>' : '<p class="muted">还没有可用的记忆。在「现场」里做点什么，或换一个地点，它就会开始生长。</p>') + workbench;
    } else if (tab === '时间线') {
      var entries = sc.log.slice().reverse();
      var tl = entries.map(function (e) {
        var text = '';
        if (e.kind === 'dice') text = 'd20=' + ((e.rolls && e.rolls.length > 1) ? e.rolls.join('/') + '（' + (e.mode === 'advantage' ? '取高' : '取低') + '）' : e.roll) + ' + ' + (e.modName || '') + ' ' + e.mod + ' = ' + e.total + ' / 难度 ' + e.dc + ' → ' + (e.ok ? '成功' : '失败');
        else text = e.text || (e.pending ? '正在落笔…' : '');
        return '<div class="tl-item"><div class="tl-k">T' + esc(String(e.tick || '')) + ' · ' + ({ narr: '旁白', player: '行动', dice: '判定', travel: '移动', system: '系统' }[e.kind] || '记录') + '</div><div class="tl-t">' + esc(text) + '</div></div>';
      }).join('');
      body = '<div class="memory-head"><span class="eyebrow">TIMELINE / 时间线</span><span class="muted small">按回合倒序 · 共 ' + sc.log.length + ' 条</span></div>' + (entries.length ? '<div class="timeline">' + tl + '</div>' : '<p class="muted">还没有回合记录。</p>');
    } else if (tab === '物品') {
      var invHtml = (sc.inventory || []).map(function (it) {
        return '<div class="inv-item"><div class="inv-main"><b>' + esc(it.name) + '</b>' + (it.note ? '<span>' + esc(it.note) + '</span>' : '') + '<em>T' + esc(String(it.tick || 0)) + '</em></div><button type="button" class="btn small" data-act="inv-remove" data-id="' + esc(w.id) + '" data-item="' + esc(it.id) + '">移除</button></div>';
      }).join('');
      body = '<div class="memory-head"><span class="eyebrow">INVENTORY / 物品栏</span><span class="muted small">共 ' + (sc.inventory || []).length + ' 件 · 跨地点保留</span></div>' +
        '<div class="inline-form"><input class="input" id="inv-name" maxlength="40" placeholder="物品名，例如：生锈的钥匙"><input class="input" id="inv-note" maxlength="120" placeholder="一句话注记（可选）"><button type="button" class="btn primary" data-act="inv-add" data-id="' + esc(w.id) + '">记下</button></div>' +
        (invHtml ? '<div class="inv-list">' + invHtml + '</div>' : '<p class="muted">物品栏是空的。捡到东西、收到信物、拿到钥匙，都可以记在这里；旁白也能看到它们。</p>');
    } else {
      var factsHtml = (w.facts || []).map(function (f, i) {
        return '<div class="inv-item fact-item"><div class="inv-main"><b>' + esc(f) + '</b></div><button type="button" class="btn small" data-act="fact-remove" data-id="' + esc(w.id) + '" data-idx="' + i + '">移除</button></div>';
      }).join('');
      body = '<div class="memory-head"><span class="eyebrow">WORLD INPUT / 世界设定</span><span class="muted small">每一条都会作为事实进入后续旁白</span></div>' +
        '<div class="inline-form"><input class="input" id="fact-text" maxlength="300" placeholder="往世界里投一条设定或事件，例如：灯塔只在退潮时亮"><button type="button" class="btn primary" data-act="fact-add" data-id="' + esc(w.id) + '">记下</button></div>' +
        (factsHtml ? '<div class="inv-list fact-list">' + factsHtml + '</div>' : '<p class="muted">还没有额外设定。写下一条，下次旁白就会知道它。</p>');
    }

    var leftChar = '';
    if (onSheet) {
      leftChar = '<div class="panel char-panel"><div class="head"><span class="avatar big" style="background:' + safeColor(ch.color) + '">' + esc(initial(ch.name)) + '</span><div class="name">' + esc(ch.name) + '</div><div class="sub">' + esc(ch.role || '无籍旅人') + ' · ' + esc(w.name) + ' / 现场</div></div>' + statBars(sc.stats.body, sc.stats.sanity, sc.stats.fame) + (ch.desc ? '<p class="quote">「' + esc(ch.desc) + '」</p>' : '') + '</div>';
    }
    var travel = locs.map(function (l) {
      var cur = l.id === loc.id;
      return '<button type="button" class="btn' + (cur ? ' current' : '') + '" data-act="travel" data-id="' + esc(w.id) + '" data-loc="' + esc(l.id) + '">' + esc(l.name) + '</button>';
    }).join('');
    var mapBlock = onMap
      ? '<div class="panel panel-pad map-mini"><h4>地图 / MAP</h4>' + mapViewHtml(w, loc.id) + '<div class="travel-list">' + travel + '</div></div>'
      : '<div class="panel panel-pad map-mini"><h4>移动 / TRAVEL</h4><div class="travel-list">' + travel + '</div><div class="hint">地图插件已关闭，仍可以移动。</div></div>';
    var invMini = '';
    if (onInv && (sc.inventory || []).length) {
      invMini = '<div class="panel panel-pad inv-mini"><h4>随身物品 / ' + sc.inventory.length + '</h4>' + sc.inventory.slice(-6).map(function (it) { return '<div class="inv-mini-row"><b>' + esc(it.name) + '</b>' + (it.note ? '<span>' + esc(it.note) + '</span>' : '') + '</div>'; }).join('') + '</div>';
    }

    var chips = ['<span class="chip dark">第 ' + esc(String(sc.tick || 1)) + ' 回合</span>'];
    if (mod) chips.push('<span class="chip dark">模组《' + esc(mod.title) + '》· 第 ' + esc(String((sc.act || 0) + 1)) + ' 幕</span>');
    chips.push('<span class="chip dark">SPACE ' + esc(w.id + '/' + loc.id) + '</span><span class="chip dark">视角 · 跑团视角</span>');
    var banner = '<section class="banner scene-banner" style="background-image:url(\'' + esc(coverFor(w)) + '\')"><div class="banner-actions"><a class="btn" href="#/world/' + enc(w.id) + '">← 世界书</a></div><div class="eyebrow">' + esc(w.name) + ' · 第 ' + esc(String(sc.tick || 1)) + ' 回合</div><h2>' + esc(loc.name) + '</h2><div class="sub">' + esc(loc.desc || '') + (loc.hook ? ' ' + esc(loc.hook) + '。' : '') + '</div><div class="chips">' + chips.join('') + '</div>' + (onSheet ? '<div class="stats-banner"><span class="chip dark">体质 ' + sc.stats.body + '/10</span><span class="chip dark">理智 ' + sc.stats.sanity + '/10</span><span class="chip dark">声望 ' + sc.stats.fame + '/10</span></div>' : '') + '</section>';

    return banner + '<div class="scene-grid' + (onArt ? ' scene-art' : '') + '"><aside class="scene-left">' + leftChar + mapBlock + invMini + '</aside><div class="scene-main"><div class="panel log-panel">' + tabsHtml + body + '</div></div></div>';
  }

  /* ---------- 页面：模组 ---------- */
  function pageMods() {
    var worlds = worldList();
    if (!worlds.length) {
      return '<div class="panel empty"><div class="eyebrow">MODULE PLAZA / 模组</div><h3>模组要挂在世界书上。</h3><p class="muted" style="margin:0;max-width:640px">先写一本世界书，再来给它搭一段三幕主线。模组是一段搭好骨架的戏：动机、三幕、报酬都写好了，选中后挂在场景里，可以照着推，也可以中途放下。</p><div class="btn-row"><a class="btn primary" href="#/create">先写一本世界书 →</a></div></div>';
    }
    var filt = S.ui.modWorld; if (!S.worlds[filt]) filt = worlds[0].id;
    var w = S.worlds[filt];
    var mods = modulesFor(filt);
    var opts = worlds.map(function (x) { return '<option value="' + esc(x.id) + '"' + (x.id === filt ? ' selected' : '') + '>' + esc(x.name) + '</option>'; }).join('');
    var cards = mods.map(function (m) {
      var acts = (m.scenes || []).length ? '<div class="module-acts"><span class="act-k">三幕 / ACTS</span><ol class="act-list">' + m.scenes.map(function (a) { return '<li>' + esc(a) + '</li>'; }).join('') + '</ol></div>' : '';
      var hooks = (m.hooks || []).length ? '<div class="module-hooks"><span class="act-k">钩子 / HOOKS</span><ul class="hook-list">' + m.hooks.map(function (h) { return '<li>' + esc(h) + '</li>'; }).join('') + '</ul></div>' : '';
      var reward = m.reward ? '<div class="module-reward"><span class="act-k">报酬 / REWARD</span><p>' + esc(m.reward) + '</p></div>' : '';
      return '<article class="panel module-card"><div class="module-kicker">MODULE / ' + esc(String(m.id).toUpperCase()) + ' · ' + esc(w.name) + '</div><div class="module-title-row"><h3>' + esc(m.title) + '</h3><span class="chip">' + esc(m.level) + ' · ' + esc(m.players) + ' · ' + esc(m.length) + '</span></div><p class="module-pitch">' + esc(m.pitch || '（还没有写梗概）') + '</p>' + acts + hooks + reward + '<div class="module-meta">作者：' + esc(m.author || '旅人') + '</div><div class="btn-row"><button type="button" class="btn primary" data-act="start-module" data-id="' + esc(m.id) + '">以这个模组开局 →</button><button type="button" class="btn small danger" data-act="delete-module" data-id="' + esc(m.id) + '">删除模组</button></div></article>';
    }).join('');
    var empty = '<div class="panel empty"><div class="eyebrow">NO MODULE YET / 还没有模组</div><h3>给《' + esc(w.name) + '》搭一段三幕主线。</h3><p class="muted" style="margin:0;max-width:640px">模组只写「这一段戏怎么走」：动机、三幕、钩子与报酬；世界本身仍然由世界书负责。写好之后可以选世界书里的地点开局，三幕会跟着回合推进。</p><div class="btn-row"><a class="btn primary" href="#/create/module/' + enc(filt) + '">＋ 写一个模组 →</a></div></div>';
    return '<div class="section-head" style="margin-top:0"><div class="left"><span class="kicker-row"><span class="eyebrow">MODULE PLAZA / 模组</span></span></div><a class="btn primary" href="#/create/module/' + enc(filt) + '">＋ 发布模组</a></div>' +
      '<p class="muted" style="margin:0 0 12px;max-width:820px">模组是一段搭好骨架的戏：动机、三幕、报酬都写好了。选中后挂在场景里，DM 会顺着三幕推；你可以照着走，也可以中途放下。模组依附于某本世界书，不会混进书里。</p>' +
      '<div class="filter-row"><label for="mod-world">当前世界</label><select class="select" id="mod-world">' + opts + '</select></div>' +
      (mods.length ? '<div class="module-list">' + cards + '</div>' : empty);
  }

  function wireMods() {
    var sel = $('#mod-world');
    if (sel) sel.addEventListener('change', function () { S.ui.modWorld = sel.value; save(); render(); });
  }

  /* ---------- 页面：插件 ---------- */
  function pagePlugins() {
    var worlds = worldList();
    if (!worlds.length) {
      return '<div class="panel empty"><div class="eyebrow">PLUGIN PLAZA / 插件</div><h3>插件按世界书开关。</h3><p class="muted" style="margin:0;max-width:640px">世界书还没有，暂时没有可挂插件的地方。先写一本世界书，再回来按书打开或关掉七项功能。</p><div class="btn-row"><a class="btn primary" href="#/create">先写一本世界书 →</a></div></div>';
    }
    var filt = S.ui.plugWorld; if (!S.worlds[filt]) filt = worlds[0].id;
    var pm = pluginsFor(filt);
    var opts = worlds.map(function (x) { return '<option value="' + esc(x.id) + '"' + (x.id === filt ? ' selected' : '') + '>' + esc(x.name) + '</option>'; }).join('');
    var cards = PLUGINS.map(function (p) {
      var on = pm[p.id] !== false;
      return '<article class="panel plugin-card"><div class="plugin-icon">' + p.icon + '</div><div class="plugin-body"><div class="plugin-name">' + esc(p.name) + '</div><p class="plugin-desc">' + esc(p.desc) + '</p></div><button type="button" class="toggle ' + (on ? 'on' : 'off') + '" data-act="plugin-toggle" data-id="' + esc(filt) + '" data-plugin="' + esc(p.id) + '" aria-pressed="' + (on ? 'true' : 'false') + '"><i></i><span>' + (on ? '已启用' : '未启用') + '</span></button></article>';
    }).join('');
    return '<div class="section-head" style="margin-top:0"><div class="left"><span class="kicker-row"><span class="eyebrow">PLUGIN PLAZA / 插件</span></span></div><span class="muted small">' + PLUGINS.length + ' 项 · 开关只存本机</span></div>' +
      '<p class="muted" style="margin:0 0 12px;max-width:820px">插件是提示词型的世界功能，开关按世界书保存，不执行外部代码。关掉某一项，对应的面板、标签或提示词规则就不会在场景里出现；需要时随时回来打开。</p>' +
      '<div class="filter-row"><label for="plug-world">当前世界</label><select class="select" id="plug-world">' + opts + '</select></div>' +
      '<div class="plugin-grid">' + cards + '</div>' +
      '<div class="panel panel-pad" style="margin-top:14px"><div class="kicker-row"><span class="eyebrow">当前组合 / ENABLED</span></div><div class="chips">' + (PLUGINS.filter(function (p) { return pm[p.id] !== false; }).map(function (p) { return '<span class="chip">' + p.icon + ' ' + esc(p.name) + '</span>'; }).join('') || '<span class="muted small">七项全部关闭：场景回到最朴素的命令行。</span>') + '</div></div>';
  }

  function wirePlugins() {
    var sel = $('#plug-world');
    if (sel) sel.addEventListener('change', function () { S.ui.plugWorld = sel.value; save(); render(); });
  }

  /* ---------- 页面：创作模组 ---------- */
  function pageCreateModule(presetWorld) {
    var worlds = worldList();
    if (!worlds.length) {
      return '<div class="panel empty"><div class="eyebrow">MODULE STUDIO / 创作模组</div><h3>先有世界，再写模组。</h3><p class="muted" style="margin:0;max-width:640px">模组需要挂在一本世界书下面。先写完世界书，再回来写这段三幕主线。</p><div class="btn-row"><a class="btn primary" href="#/create">写一本世界书 →</a><a class="btn" href="#/mods">看模组广场</a></div></div>';
    }
    var wid = (presetWorld && S.worlds[presetWorld]) ? presetWorld : worlds[0].id;
    var opts = worlds.map(function (x) { return '<option value="' + esc(x.id) + '"' + (x.id === wid ? ' selected' : '') + '>' + esc(x.name) + '</option>'; }).join('');
    return '<div class="panel intro-row"><div><div class="kicker-row"><span class="eyebrow">MODULE STUDIO / 创作模组</span></div><h2>写一段能开局的三幕主线</h2><p class="muted" style="margin:6px 0 0">模组只写这一段戏：动机、三幕、钩子与报酬。它挂在世界书下面，开局后会和当前回合一起记进时间线；世界本身仍由世界书负责。</p><div class="btn-row" style="margin-top:10px"><a class="btn small" href="#/mods">← 模组广场</a><a class="btn small" href="#/create">写世界书</a></div></div><img src="art/module.jpg" alt="模组插画"></div>' +
      '<div class="panel"><form id="moduleForm" autocomplete="off">' +
      '<div class="form-grid-2"><div class="field"><label class="label" for="m-title">模组名 <span class="req">必填</span></label><input class="input" id="m-title" maxlength="40" placeholder="例如：雾港的第七盏灯"></div><div class="field"><label class="label" for="m-world">挂哪本世界书</label><select class="select" id="m-world">' + opts + '</select></div></div>' +
      '<div class="form-grid-3"><div class="field"><label class="label" for="m-level">等级</label><input class="input" id="m-level" maxlength="24" value="1–3 级"></div><div class="field"><label class="label" for="m-players">人数</label><input class="input" id="m-players" maxlength="24" value="1–4 人"></div><div class="field"><label class="label" for="m-length">时长</label><input class="input" id="m-length" maxlength="24" value="3 次聚会"></div></div>' +
      '<div class="field"><label class="label" for="m-pitch">一句话梗概 <span class="opt">可选</span></label><textarea class="textarea" id="m-pitch" maxlength="600" placeholder="玩家会被卷进什么麻烦？谁在争什么，代价是什么？"></textarea><div class="hint">最多 600 字。开局后这段梗概会写进第一幕的记忆。</div></div>' +
      '<div class="field"><label class="label" for="m-scenes">三幕 <span class="opt">可选</span></label><textarea class="textarea" id="m-scenes" placeholder="每行一幕，最多 6 幕，例如：&#10;旧码头：守夜人拦路，先弄清他是在守灯，还是在守别的东西&#10;灯塔广场：雾里有人先开了枪&#10;王座厅：点亮一盏灯，代价是一个许诺"></textarea><div class="hint">每行一幕，最多 6 行。每行会去掉开头的「第X幕：」，把竖线换成冒号。</div></div>' +
      '<div class="field"><label class="label" for="m-hooks">钩子 <span class="opt">可选</span></label><textarea class="textarea" id="m-hooks" placeholder="每行一条，最多 6 条，例如：&#10;守夜人请你查灯油账：每一笔都在减少&#10;教会想在广场公开烧一个「渎神者」"></textarea></div>' +
      '<div class="field"><label class="label" for="m-reward">报酬 <span class="opt">可选</span></label><input class="input" id="m-reward" maxlength="120" placeholder="玩家走完三幕后会得到什么"></div>' +
      '<div class="btn-row"><button type="submit" class="btn primary big">发布模组 →</button><button type="button" class="btn" id="btn-module-example">用示例填表单</button></div><div class="err" id="module-err"></div></form></div>';
  }

  function parseModuleLines(text, max) {
    var arr = String(text || '').split(/\r?\n/).map(function (x) { return x.trim(); }).filter(Boolean);
    arr = arr.map(function (x) { return x.replace(/^第[一二三四五六七八九十0-9]+幕\s*[：:]\s*/, '').replace(/\s*\|\s*/g, '：').slice(0, 200); }).filter(Boolean);
    return arr.slice(0, max || 6);
  }

  function wireModuleCreate() {
    var form = $('#moduleForm'); if (!form) return;
    var ex = $('#btn-module-example');
    if (ex) ex.addEventListener('click', function () {
      var set = function (id, val) { var el = $(id); if (el) el.value = val; };
      set('#m-title', MODULE_EXAMPLE.title);
      set('#m-level', MODULE_EXAMPLE.level);
      set('#m-players', MODULE_EXAMPLE.players);
      set('#m-length', MODULE_EXAMPLE.length);
      set('#m-pitch', MODULE_EXAMPLE.pitch);
      set('#m-scenes', MODULE_EXAMPLE.scenes.join('\n'));
      set('#m-hooks', MODULE_EXAMPLE.hooks.join('\n'));
      set('#m-reward', MODULE_EXAMPLE.reward);
      toast('已填入示例「雾港的第七盏灯」，可以改字后再发布。');
    });
    form.addEventListener('submit', function (ev) {
      ev.preventDefault();
      var title = String(($('#m-title') || {}).value || '').trim().slice(0, 40);
      var worldId = String(($('#m-world') || {}).value || '');
      var err = $('#module-err');
      if (!title) { if (err) err.textContent = '模组名不能为空。'; return; }
      if (!S.worlds[worldId]) { if (err) err.textContent = '请选择要挂靠的世界书。'; return; }
      if (err) err.textContent = '';
      var m = {
        id: uid('mod'), worldId: worldId, title: title,
        level: String(($('#m-level') || {}).value || '').trim().slice(0, 24) || '1–3 级',
        players: String(($('#m-players') || {}).value || '').trim().slice(0, 24) || '1–4 人',
        length: String(($('#m-length') || {}).value || '').trim().slice(0, 24) || '3 次聚会',
        pitch: String(($('#m-pitch') || {}).value || '').trim().slice(0, 600),
        scenes: parseModuleLines(($('#m-scenes') || {}).value, 6),
        hooks: parseModuleLines(($('#m-hooks') || {}).value, 6),
        reward: String(($('#m-reward') || {}).value || '').trim().slice(0, 120),
        author: S.profile.name || '旅人', createdAt: now()
      };
      S.modules.push(m);
      S.ui.modWorld = worldId;
      save();
      toast('已发布模组「' + m.title + '」');
      go('#/mods');
    });
  }

  /* ---------- 模组推进与场景物品/设定 ---------- */
  function startModule(id) {
    var m = moduleById(id); if (!m) return;
    var w = S.worlds[m.worldId]; if (!w) { toast('模组挂靠的世界书已不存在。'); return; }
    var sc = ensureScene(m.worldId);
    var prev = sc.moduleId || '';
    sc.moduleId = m.id;
    sc.act = 0;
    if (!sc.started) {
      ensureSceneStarted(w, sc);
    } else if (prev !== m.id) {
      sc.tick = (sc.tick || 0) + 1;
      var act0 = m.scenes[0] || '';
      pushLog(sc, { kind: 'system', tick: sc.tick, text: '模组已启用：《' + m.title + '》' + (act0 ? ' · 第 1 幕：' + act0 : '') });
      addMemory(sc, { text: '模组《' + m.title + '》启用：' + (m.pitch || act0), weight: 0.42, kind: 'note', tick: sc.tick, locId: sc.locId });
    }
    S.currentWorldId = m.worldId;
    S.ui.sceneTab = '现场';
    save();
    toast('以《' + m.title + '》开局。');
    go('#/scene/' + m.worldId);
  }

  function advanceModule(worldId, delta) {
    var w = S.worlds[worldId]; if (!w) return;
    var sc = ensureScene(worldId);
    var m = activeModule(sc);
    if (!m) return;
    var total = (m.scenes || []).length;
    if (!total) { toast('这个模组没有写三幕，按自由沙盒推进。'); return; }
    var next = Math.max(0, Math.min(total - 1, (sc.act || 0) + delta));
    if (next === (sc.act || 0)) {
      toast(delta > 0 ? '已经是最后一幕了。' : '已经是第一幕了。');
      return;
    }
    sc.act = next;
    sc.tick = (sc.tick || 0) + 1;
    pushLog(sc, { kind: 'system', tick: sc.tick, text: '模组推进到第 ' + (next + 1) + ' 幕：' + (m.scenes[next] || '（自由推进）') });
    addMemory(sc, { text: '《' + m.title + '》第 ' + (next + 1) + ' 幕：' + (m.scenes[next] || ''), weight: 0.4, kind: 'note', tick: sc.tick, locId: sc.locId });
    save();
    toast('第 ' + (next + 1) + ' 幕。');
    render();
  }

  function dropModule(worldId) {
    var w = S.worlds[worldId]; if (!w) return;
    var sc = ensureScene(worldId);
    var m = activeModule(sc);
    if (!m) return;
    confirmModal({
      title: '放下《' + m.title + '》？',
      body: '模组会从当前场景卸下，三幕进度清零；已经写下的记忆、物品与时间线都会留在世界里，不会丢失。',
      ok: '放下模组',
      onOk: function () {
        sc.moduleId = ''; sc.act = 0;
        sc.tick = (sc.tick || 0) + 1;
        pushLog(sc, { kind: 'system', tick: sc.tick, text: '模组《' + m.title + '》已放下，故事按沙盒继续。' });
        save(); toast('已放下模组。'); render();
      }
    });
  }

  function addInventory(worldId) {
    var w = S.worlds[worldId]; if (!w) return;
    var sc = ensureScene(worldId);
    var nameEl = $('#inv-name'), noteEl = $('#inv-note');
    var name = String(nameEl ? nameEl.value : '').trim().slice(0, 40);
    var note = String(noteEl ? noteEl.value : '').trim().slice(0, 120);
    if (!name) { toast('先写物品名字。'); if (nameEl) nameEl.focus(); return; }
    sc.inventory.push({ id: uid('it'), name: name, note: note, tick: sc.tick || 0 });
    if (sc.inventory.length > 40) sc.inventory = sc.inventory.slice(-40);
    save(); toast('已记下「' + name + '」。'); render();
  }

  function removeInventory(worldId, itemId) {
    var sc = S.scenes[worldId]; if (!sc) return;
    sc.inventory = (sc.inventory || []).filter(function (it) { return it.id !== itemId; });
    save(); render();
  }

  function addFact(worldId) {
    var w = S.worlds[worldId]; if (!w) return;
    var sc = ensureScene(worldId);
    var el = $('#fact-text');
    var text = String(el ? el.value : '').trim().slice(0, 300);
    if (!text) { toast('先写一条设定。'); if (el) el.focus(); return; }
    w.facts = w.facts || [];
    w.facts.push(text);
    if (w.facts.length > 30) w.facts = w.facts.slice(-30);
    sc.tick = (sc.tick || 0) + 1;
    pushLog(sc, { kind: 'system', tick: sc.tick, text: '世界设定已记下：' + text });
    addMemory(sc, { text: '世界设定：' + text, weight: 0.42, kind: 'note', tick: sc.tick, locId: sc.locId });
    save(); toast('设定已记住。'); render();
  }

  function removeFact(worldId, idx) {
    var w = S.worlds[worldId]; if (!w) return;
    var i = parseInt(idx, 10);
    if (!(i >= 0) || !w.facts || i >= w.facts.length) return;
    w.facts.splice(i, 1);
    save(); render();
  }

  /* ---------- 路由与渲染 ---------- */
  function parseHash() {
    var h = String(location.hash || '').replace(/^#\/?/, '');
    var parts = h.split('/').filter(Boolean).map(function (p) { try { return decodeURIComponent(p); } catch (e) { return p; } });
    return { page: parts[0] || 'home', args: parts.slice(1) };
  }
  function go(hash) {
    if (location.hash === hash) render();
    else location.hash = hash;
  }
  function navActive(page) {
    if (page === 'world' || page === 'scene') return 'worlds';
    return page;
  }
  function applyPrefs() {
    if (!S) return;
    var b = document.body; if (!b) return;
    b.classList.toggle('theme-contrast', S.ui.theme === 'contrast');
    b.classList.toggle('font-large', S.ui.font === 'large');
    b.classList.toggle('motion-reduce', S.ui.motion === 'reduce');
  }
  function updateChrome(active, title) {
    var nav = $('#nav');
    if (nav) nav.innerHTML = NAV.map(function (n) {
      return '<a class="nav-item' + (n.route === active ? ' active' : '') + '" href="#/' + n.route + '"><span class="ico">' + n.ico + '</span><span>' + n.label + '</span></a>';
    }).join('');
    var pt = $('#pageTitle'); if (pt) pt.textContent = title;
    var tm = $('#topMeta'); var st = stats();
    if (tm) tm.textContent = 'WORLDS ' + pad(st.worlds) + ' · PLUGINS ' + PLUGINS.length + ' · MODULES ' + pad(st.modules) + ' · LOCATIONS ' + st.locs + ' · MEMORIES ' + st.memories + ' · EVENT-SOURCED';
    document.title = title + ' · 夜航 · 世界书';
  }
  function render() {
    if (!S) S = loadState();
    var r = parseHash();
    var page = r.page, args = r.args;
    var title = '世界大厅', active = 'home', html = '';
    if (page === 'home') { html = pageHome(); }
    else if (page === 'worlds') { title = '世界书'; active = 'worlds'; html = pageWorlds(); }
    else if (page === 'world') { title = '世界书'; active = 'worlds'; html = pageWorld(args[0]); }
    else if (page === 'scene') { title = '场景'; active = 'worlds'; html = pageScene(args[0]); }
    else if (page === 'chars') { title = '角色'; active = 'chars'; html = pageChars(); }
    else if (page === 'rules') { title = '规则'; active = 'rules'; html = pageRules(); }
    else if (page === 'mods') { title = '模组'; active = 'mods'; html = pageMods(); }
    else if (page === 'plugins') { title = '插件'; active = 'plugins'; html = pagePlugins(); }
    else if (page === 'create') {
      if (args[0] === 'module') { title = '创作 · 模组'; active = 'create'; html = pageCreateModule(args[1] || ''); }
      else { title = '创作'; active = 'create'; html = pageCreate(); }
    }
    else if (page === 'tutorial') { title = '新手教程'; active = 'tutorial'; html = pageTutorial(); }
    else if (page === 'manual') { title = '说明书'; active = 'manual'; html = pageManual(); }
    else if (page === 'me') { title = '我'; active = 'me'; html = pageMe(); }
    else { title = '世界大厅'; html = pageHome(); }
    var view = $('#view'); if (view) view.innerHTML = html;
    applyPrefs();
    updateChrome(navActive(page), title);
    if (LAST_ROUTE !== location.hash) { try { window.scrollTo(0, 0); } catch (e) { } }
    LAST_ROUTE = location.hash;
    afterRender(page, args);
  }

  function afterRender(page, args) {
    if (page === 'scene') {
      var mShow = $('#mem-show-archived');
      if (mShow) mShow.addEventListener('change', function () { S.ui.memShowArchived = !!mShow.checked; save(); render(); });
      var lg = $('#log'); if (lg) lg.scrollTop = lg.scrollHeight;
      var btn = $('#btn-send');
      if (btn) btn.addEventListener('click', function () { submitAction(args[0]); });
      var inp = $('#action-input');
      if (inp) inp.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
          e.preventDefault();
          submitAction(args[0]);
        }
      });
    } else if (page === 'create') {
      if (args[0] === 'module') { wireModuleCreate(); }
      else {
        wireCreate();
        if (TRY_EXAMPLE) { TRY_EXAMPLE = false; fillExample(); }
      }
    } else if (page === 'mods') {
      wireMods();
    } else if (page === 'plugins') {
      wirePlugins();
    } else if (page === 'chars') {
      wireChars();
    } else if (page === 'tutorial') {
      wireTutorial();
    } else if (page === 'me') {
      wireMe();
    }
  }

  /* ---------- 弹窗 ---------- */
  function openModal(html) {
    var card = $('#modalCard'); if (!card) return;
    card.innerHTML = html;
    var m = $('#modal'); if (m) m.classList.remove('hidden');
    card.scrollTop = 0;
  }
  function closeModal() {
    var m = $('#modal'); if (m) m.classList.add('hidden');
    var card = $('#modalCard'); if (card) card.innerHTML = '';
  }
  function confirmModal(opts) {
    openModal('<div class="kicker-row"><span class="eyebrow">CONFIRM / 确认</span></div><h2 class="modal-title">' + esc(opts.title) + '</h2><p style="font-size:13.5px;line-height:1.9;color:var(--ink2);margin:0 0 6px">' + opts.body + '</p><div class="btn-row end" style="margin-top:16px"><button type="button" class="btn" id="modal-cancel">' + esc(opts.cancel || '取消') + '</button><button type="button" class="btn ' + (opts.danger ? 'danger' : 'primary') + '" id="modal-ok">' + esc(opts.ok || '确认') + '</button></div>');
    $('#modal-cancel').onclick = closeModal;
    $('#modal-ok').onclick = function () { closeModal(); opts.onOk(); };
  }

  /* ---------- 全局事件 ---------- */
  function onActionClick(e) {
    var el = (e.target && e.target.closest) ? e.target.closest('[data-act]') : null;
    if (!el) return;
    var act = el.getAttribute('data-act');
    var id = el.getAttribute('data-id') || '';
    var loc = el.getAttribute('data-loc') || '';

    if (act === 'enter-loc' || act === 'travel') { enterScene(id, loc); return; }
    if (act === 'quick') {
      var inp = $('#action-input');
      if (inp) {
        inp.value = el.getAttribute('data-text') || '';
        inp.focus();
        try { inp.setSelectionRange(inp.value.length, inp.value.length); } catch (err) { }
      }
      return;
    }
    if (act === 'rest') { restScene(id); return; }
    if (act === 'start-module') { startModule(id); return; }
    if (act === 'delete-module') {
      var md = moduleById(id); if (!md) return;
      confirmModal({
        title: '删除模组「' + md.title + '」？',
        body: '这个模组会从本机删除。已经进入场景的三幕进度会停止；世界书、记忆与时间线不受影响。',
        ok: '删除模组', danger: true,
        onOk: function () {
          S.modules = (S.modules || []).filter(function (m) { return m.id !== id; });
          Object.keys(S.scenes || {}).forEach(function (wid) {
            var sc0 = S.scenes[wid];
            if (sc0 && sc0.moduleId === id) { sc0.moduleId = ''; sc0.act = 0; }
          });
          save(); toast('模组已删除。'); render();
        }
      });
      return;
    }
    if (act === 'module-act') {
      var dir = Number(el.getAttribute('data-dir') || '1') >= 0 ? 1 : -1;
      advanceModule(id, dir);
      return;
    }
    if (act === 'drop-module') { dropModule(id); return; }
    if (act === 'plugin-toggle') {
      var pid = el.getAttribute('data-plugin') || '';
      if (!pid || !S.worlds[id]) return;
      var pm = pluginsFor(id);
      pm[pid] = pm[pid] === false;
      save();
      toast((pm[pid] ? '已启用：' : '已关闭：') + ({ inventory: '物品栏', map: '地图', sheet: '角色面板', worldinput: '世界输入', timeline: '时线', sceneart: '动态视觉', voice: '人味语感' }[pid] || pid));
      render();
      return;
    }
    if (act === 'mem-save') {
      var scm = S.scenes[id]; var mid = el.getAttribute('data-mem') || '';
      var ta = document.getElementById('mem-edit-' + mid);
      if (scm) editMemory(scm, mid, ta ? ta.value : '');
      return;
    }
    if (act === 'mem-pin') {
      var scp = S.scenes[id];
      if (scp) setMemoryFlag(scp, el.getAttribute('data-mem') || '', 'pinned', el.getAttribute('data-on') === '1');
      return;
    }
    if (act === 'mem-archive') {
      var sca = S.scenes[id];
      if (sca) setMemoryFlag(sca, el.getAttribute('data-mem') || '', 'archived', el.getAttribute('data-on') === '1');
      return;
    }
    if (act === 'inv-add') { addInventory(id); return; }
    if (act === 'inv-remove') { removeInventory(id, el.getAttribute('data-item') || ''); return; }
    if (act === 'fact-add') { addFact(id); return; }
    if (act === 'fact-remove') { removeFact(id, el.getAttribute('data-idx') || '-1'); return; }
    if (act === 'world-tab') { S.ui.worldTab = el.getAttribute('data-tab') || '背景'; render(); return; }
    if (act === 'scene-tab') { S.ui.sceneTab = el.getAttribute('data-tab') || '现场'; render(); return; }
    if (act === 'set-char') {
      S.currentCharId = id; save(); toast('已切换当前角色。'); render(); return;
    }
    if (act === 'delete-char') {
      var ch = null; S.chars.forEach(function (c) { if (c.id === id) ch = c; });
      if (!ch) return;
      confirmModal({
        title: '删除角色「' + ch.name + '」？',
        body: '这张角色卡会从本机删除。已经进入场景的属性与记忆会留在各自的世界里，不受影响。',
        ok: '删除', danger: true,
        onOk: function () {
          S.chars = S.chars.filter(function (c) { return c.id !== id; });
          if (S.currentCharId === id) S.currentCharId = '';
          save(); toast('角色已删除。'); render();
        }
      });
      return;
    }
    if (act === 'delete-world') {
      var w = S.worlds[id]; if (!w) return;
      confirmModal({
        title: '删除《' + w.name + '》？',
        body: '这本书的全部地点、传说、地图，以及这个世界进行中的回合与记忆都会一起删除，<b>无法恢复</b>。',
        ok: '删除这本书', danger: true,
        onOk: function () {
          delete S.worlds[id]; delete S.scenes[id];
          if (S.plugins) delete S.plugins[id];
          S.modules = (S.modules || []).filter(function (m) { return m.worldId !== id; });
          if (S.ui.modWorld === id) S.ui.modWorld = '';
          if (S.ui.plugWorld === id) S.ui.plugWorld = '';
          if (S.currentWorldId === id) S.currentWorldId = '';
          save(); toast('世界书已删除。'); go('#/worlds');
        }
      });
      return;
    }
    if (act === 'tut-example') { TRY_EXAMPLE = true; go('#/create'); return; }
    if (act === 'tut-reset') { S.tutorial.done = []; save(); render(); return; }
    if (act === 'tut-scene') {
      S.ui.sceneTab = '现场';
      var fw = firstWorldId();
      if (!fw) { toast('还没有世界书，先去创作一本吧。'); go('#/create'); return; }
      go('#/scene/' + enc(fw));
      return;
    }
    if (act === 'tut-memory') {
      S.ui.sceneTab = '记忆';
      var fw2 = firstWorldId();
      if (!fw2) { toast('还没有世界书，先去创作一本吧。'); go('#/create'); return; }
      go('#/scene/' + enc(fw2));
      return;
    }
    if (act === 'tut-map') {
      S.ui.worldTab = '地图';
      var fw3 = firstWorldId();
      if (!fw3) { toast('还没有世界书，先去创作一本吧。'); go('#/create'); return; }
      go('#/world/' + enc(fw3));
      return;
    }
    if (act === 'export') { exportBackup(); return; }
    if (act === 'clear-all') {
      confirmModal({
        title: '清空所有数据？',
        body: '这会删掉本机上的全部世界书、角色、场景、记忆与 API Key，<b>不可撤销</b>。如果还想留底，请先取消并导出备份。',
        ok: '清空并重启', danger: true,
        onOk: function () {
          try { localStorage.removeItem(KEY); } catch (err) { }
          S = blankState(); save();
          toast('已清空所有数据。');
          go('#/home');
        }
      });
      return;
    }
  }

  function init() {
    S = loadState();
    document.addEventListener('click', onActionClick);
    window.addEventListener('hashchange', render);
    var modal = $('#modal');
    if (modal) modal.addEventListener('click', function (e) { if (e.target === modal) closeModal(); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeModal(); });
    if (!location.hash) {
      try { history.replaceState(null, '', '#/home'); } catch (e) { location.hash = '#/home'; }
    }
    render();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
