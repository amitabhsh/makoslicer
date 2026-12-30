'use strict';

const $ = id => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids);
  return node;
};
const UNPLACED = { x: 0, y: 0, z: 0, scale: 100, copies: 1 };
const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
const plain = s => String(s).toLowerCase().replace(/[^a-z0-9]/g, '');

/* ---------- state ---------- */
const app = {
  keys: new Map(), base: {}, edits: {}, bed: [250, 250, 250], model: null,
  slice: null, mesh: null, sync: new Map(),
  rev: 0, sentRev: -1, inflight: false, idle: [], legend: null, lastSeq: -1, modelGen: 0, lastBody: null, failed: false,
  jobs: [], place: null, placed: null, placeDirty: false, history: [], at: 0,
  inputAt: null, frame: null, measure: false, latencies: [],
  from: 0, to: 0, wantFromZ: null, wantToZ: null, moves: 1,
  hidden: new Set(), colourBy: 0, ghost: false,
  counters: { sent: 0, shown: 0, dropped: 0 },
};

/* ---------- settings panel ---------- */
/* The settings shown first. Ranges here keep the slider in the useful part of what is allowed. */
const COMMON = [
  ['Quality', [
    { key: 'layer_height', label: 'Layer height', min: 0.08, max: 0.32, step: 0.02 },
    { key: 'adaptive_layer_height', label: 'Adaptive layers' },
    { key: 'seam_position', label: 'Seam position' },
    { key: 'ironing_type', label: 'Ironing' },
    { key: 'fuzzy_skin', label: 'Fuzzy skin' }]],
  ['Strength', [
    { key: 'sparse_infill_density', label: 'Infill density', min: 0, max: 1, step: 0.01 },
    { key: 'sparse_infill_pattern', label: 'Infill pattern' },
    { key: 'wall_loops', label: 'Walls', min: 1, max: 8, step: 1 },
    { key: 'top_shell_layers', label: 'Top layers', min: 0, max: 12, step: 1 },
    { key: 'bottom_shell_layers', label: 'Bottom layers', min: 0, max: 12, step: 1 }]],
  ['Speed', [
    { key: 'outer_wall_speed', label: 'Outer wall', min: 20, max: 300, step: 5 },
    { key: 'inner_wall_speed', label: 'Inner wall', min: 20, max: 500, step: 5 },
    { key: 'sparse_infill_speed', label: 'Infill', min: 20, max: 500, step: 5 }]],
  ['Support and adhesion', [
    { key: 'enable_support', label: 'Supports' },
    { key: 'support_type', label: 'Support type' },
    { key: 'support_threshold_angle', label: 'Support angle', min: 0, max: 90, step: 1 },
    { key: 'brim_type', label: 'Brim' },
    { key: 'spiral_mode', label: 'Spiral vase' }]],
];

const KINDS = { toggle: 'bool', bool: 'bool', choice: 'enum', enum: 'enum', number: 'number', percent: 'number', whole: 'number' };
const kindOf = k => KINDS[k.type] || 'text';
const words = s => String(s).replace(/_/g, ' ').replace(/([a-z0-9])([A-Z])/g, '$1 $2').toLowerCase().replace(/^./, c => c.toUpperCase());
const asText = v => v == null ? '' : Array.isArray(v) || typeof v === 'object' ? JSON.stringify(v) : String(v);
const current = key => key in app.edits ? app.edits[key] : app.base[key];

function sameValue(a, b) {
  if (a === b) return true;
  if (String(a).endsWith('%') !== String(b).endsWith('%')) return false;
  a = String(a).replace(/%$/, '');
  b = String(b).replace(/%$/, '');
  return a !== '' && b !== '' && !isNaN(a) && !isNaN(b) && Math.abs(a - b) < 1e-9;
}

function setValue(key, value) {
  app.inputAt ??= performance.now();
  showNotice('');
  if (sameValue(value, app.base[key])) delete app.edits[key];
  else app.edits[key] = value;
  refreshKey(key);
  app.rev++;
  pump();
}

function refreshKey(key) {
  for (const sync of app.sync.get(key) || []) sync();
  const n = Object.keys(app.edits).length;
  $('changed-count').textContent = n ? `${n} changed` : 'No changes';
  $('reset-all').hidden = !n;
}

function numberControls(k, spec, id, label) {
  /* A percentage is written "15%", and its limits are fractions. */
  const percent = k.type === 'percent';
  const scale = percent ? 100 : 1, suffix = percent ? '%' : '';
  const unit = percent ? '%' : k.unit || '';
  const bounded = Number(k.max) > Number(k.min);
  const num = v => v === null || v === undefined || v === '' ? NaN : Number(v);
  const lo = [num(spec.min), bounded ? num(k.min) : NaN].filter(Number.isFinite);
  const hi = [num(spec.max), bounded ? num(k.max) : NaN].filter(Number.isFinite);
  const min = lo.length ? Math.max(...lo) : NaN, max = hi.length ? Math.min(...hi) : NaN;
  const step = num(spec.step ?? k.step);
  const limit = v => String(+(v * scale).toFixed(4));
  const shown = () => String(parseFloat(current(k.key)));
  const box = el('input', { type: 'number', id, step: step > 0 ? limit(step) : 'any' });
  if (bounded) Object.assign(box, { min: limit(k.min), max: limit(k.max) });
  let slider = null;
  if (spec.key && Number.isFinite(min) && Number.isFinite(max)) {
    slider = el('input', { type: 'range', className: 'slider', min: limit(min), max: limit(max), step: box.step });
    slider.setAttribute('aria-label', label);
    slider.dataset.key = k.key;
    slider.addEventListener('input', () => setValue(k.key, slider.value + suffix));
  }
  box.addEventListener('input', () => {
    if (box.value === '' || !box.validity.valid && !box.validity.stepMismatch) return;
    setValue(k.key, box.value + suffix);
  });
  box.addEventListener('blur', () => refreshKey(k.key));
  const sync = () => {
    const v = shown();
    if (document.activeElement !== box) box.value = v;
    if (slider) { slider.value = v; slider.setAttribute('aria-valuetext', `${v} ${unit}`); }
  };
  return { nodes: [box, el('span', { className: 'unit', textContent: unit })], slider, sync };
}

function makeRow(k, spec, prefix) {
  const id = `${prefix}-${k.key}`;
  const label = spec.label || k.label || words(k.key);
  const row = el('div', { className: 'row', title: k.help || '' });
  row.dataset.key = k.key;
  const reset = el('button', { type: 'button', className: 'reset', textContent: 'reset' });
  reset.setAttribute('aria-label', `Reset ${label}`);
  reset.addEventListener('click', () => { setValue(k.key, app.base[k.key]); commit(); });
  const value = el('div', { className: 'value' }, reset);
  row.append(el('label', { htmlFor: id, textContent: label }), value);
  const kind = kindOf(k);
  let sync;
  if (kind === 'bool') {
    const box = el('input', { type: 'checkbox', id });
    box.addEventListener('change', () => setValue(k.key, box.checked ? '1' : '0'));
    sync = () => { box.checked = current(k.key) === '1' || current(k.key) === 'true'; };
    value.append(box);
  } else if (kind === 'enum') {
    const select = el('select', { id }, ...k.choices.map(c => el('option', { value: c, textContent: words(c) })));
    select.addEventListener('input', () => setValue(k.key, select.value));
    sync = () => {
      const match = k.choices.find(c => plain(c) === plain(current(k.key)));
      select.value = match ?? current(k.key);
    };
    value.append(select);
  } else if (kind === 'number') {
    const made = numberControls(k, spec, id, label);
    value.append(...made.nodes);
    if (made.slider) row.append(made.slider);
    sync = made.sync;
  } else {
    const long = String(app.base[k.key]).includes('\n') || /gcode/.test(k.key);
    const box = el(long ? 'textarea' : 'input', long ? { id, rows: 3 } : { id, type: 'text' });
    box.addEventListener('change', () => setValue(k.key, box.value));
    sync = () => { if (document.activeElement !== box) box.value = current(k.key); };
    (long ? row : value).append(box);
  }
  const all = () => { sync(); row.classList.toggle('changed', k.key in app.edits); };
  if (!app.sync.has(k.key)) app.sync.set(k.key, []);
  app.sync.get(k.key).push(all);
  all();
  return row;
}

function buildPanel() {
  app.sync.clear();
  const common = $('common');
  common.textContent = '';
  for (const [title, specs] of COMMON) {
    const rows = specs.filter(s => app.keys.has(s.key)).map(s => makeRow(app.keys.get(s.key), s, 'c'));
    if (rows.length) common.append(el('section', {}, el('h2', { textContent: title }), ...rows));
  }
  $('all-count').textContent = `(${app.keys.size})`;
  $('all-list').textContent = '';
  if ($('all').open) buildAll();
}

/* The long list is built when first opened. */
function buildAll() {
  const list = $('all-list');
  if (list.childElementCount) return filterAll();
  const groups = new Map();
  for (const k of app.keys.values()) {
    const name = k.category || 'Other';
    if (!groups.has(name)) groups.set(name, []);
    groups.get(name).push(k);
  }
  for (const [name, keys] of groups) {
    list.append(el('section', {}, el('h2', { textContent: name }), ...keys.map(k => makeRow(k, {}, 'a'))));
  }
  filterAll();
}

function filterAll() {
  const terms = $('search').value.toLowerCase().split(/\s+/).filter(Boolean);
  for (const section of $('all-list').children) {
    let any = false;
    for (const row of section.querySelectorAll('.row')) {
      const k = app.keys.get(row.dataset.key);
      const hay = `${k.key} ${k.label} ${k.help} ${k.category}`.toLowerCase();
      row.hidden = !terms.every(t => hay.includes(t));
      any ||= !row.hidden;
    }
    section.hidden = !any;
  }
}

/* ---------- server ---------- */
async function fail(response) {
  let message = `${response.status} ${response.statusText}`;
  try { message = (await response.json()).error || message; } catch { /* not JSON: keep the status */ }
  throw new Error(message);
}

function showError(message) {
  $('error').hidden = !message;
  $('error').textContent = message || '';
}

function showNotice(message) {
  if ($('notice').textContent === message) return;
  $('notice').hidden = !message;
  $('notice').textContent = message;
}

function showWarnings(list) {
  const joined = list.join('\n');
  if ($('warnings').dataset.shown === joined) return;
  $('warnings').dataset.shown = joined;
  $('warnings').hidden = !list.length;
  $('warnings').replaceChildren(...list.map(w => el('li', { textContent: w })));
}

function parseSlice(buffer) {
  const bytes = new Uint8Array(buffer);
  if (bytes.length < 12 || new TextDecoder().decode(bytes.subarray(0, 8)) !== 'MAKO0001') throw new Error('The server sent an unreadable slice.');
  const length = new DataView(buffer).getUint32(8, true);
  const head = JSON.parse(new TextDecoder().decode(bytes.subarray(12, 12 + length)));
  const start = 12 + length;
  if (start + head.segments * 32 > bytes.length) throw new Error('The server sent a shortened slice.');
  return { ...head, buffer, start };
}

/* One request at a time, as the server answers one at a time. Opening and loading come first,
   then placement, then whatever settings changed while the last slice ran. */
async function pump() {
  if (app.inflight) return;
  app.inflight = true;
  for (;;) {
    if (app.jobs.length) await app.jobs.shift()();
    else if (app.placeDirty) await sendPlace();
    else if (app.model && app.sentRev !== app.rev) await sendSlice();
    else break;
  }
  app.inflight = false;
  updateExport();
  for (const done of app.idle.splice(0)) done();
}

function queue(job) {
  app.jobs.push(job);
  pump();
}

const whenIdle = () => new Promise(done => app.inflight ? app.idle.push(done) : done());

async function sendSlice() {
  app.sentRev = app.rev;
  const body = JSON.stringify({ settings: app.edits });
  const input = app.inputAt;
  app.inputAt = null;
  if (body === app.lastBody) return;
  const gen = app.modelGen, sent = performance.now();
  app.counters.sent++;
  try {
    const response = await fetch('/api/slice', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body });
    if (!response.ok) await fail(response);
    const slice = parseSlice(await response.arrayBuffer());
    const answered = performance.now();
    if (gen !== app.modelGen || slice.seq <= app.lastSeq) { app.counters.dropped++; return; }
    app.lastSeq = slice.seq;
    app.lastBody = body;
    app.failed = false;
    app.frame = { input: input ?? sent, sent, answered, engine: slice.ms?.total ?? 0, segments: slice.segments };
    showSlice(slice);
    if (app.frame) app.frame.shown = performance.now();
    showError(viewer.missing || '');
    showTiming(slice, answered - sent);
  } catch (error) {
    if (gen !== app.modelGen) return;
    app.failed = true;
    app.lastBody = null;
    showError(error instanceof TypeError ? 'The slicer is not answering. Change a setting to try again.' : `Cannot slice: ${error.message}`);
    updateExport();
  }
}

async function post(path, body) {
  const response = await fetch(path, { method: 'POST', body });
  if (!response.ok) await fail(response);
  return response.json();
}

async function fetchMesh() {
  const gen = app.modelGen;
  try {
    const response = await fetch('/api/mesh');
    if (!response.ok) await fail(response);
    const buffer = await response.arrayBuffer();
    if (gen !== app.modelGen) return;
    const [vertices, triangles] = new Uint32Array(buffer, 0, 2);
    viewer.setMesh(triangles ? { positions: new Float32Array(buffer, 8, vertices * 3), indices: new Uint32Array(buffer, 8 + vertices * 12, triangles * 3) } : null);
    viewer.fit();
  } catch (error) {
    showNotice(`Cannot show the model: ${error.message}`);
  }
}

function updateExport() {
  $('export').disabled = app.failed || !app.slice;
}

const duration = s => {
  const m = Math.round(s / 60);
  return s < 90 ? `${Math.round(s)} s` : m < 60 ? `${m} min` : m < 1440 ? `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, '0')} min` : `${Math.floor(m / 1440)} d ${Math.floor(m % 1440 / 60)} h`;
};
const total = v => Array.isArray(v) ? v.reduce((a, b) => a + b, 0) : Number(v) || 0;
const ms = v => v < 10 ? v.toFixed(1) : String(Math.round(v));

function showTiming(slice, roundTrip) {
  $('rtt').textContent = `${app.counters.shown > 1 ? 're-sliced' : 'sliced'} in ${ms(roundTrip)} ms`;
  const times = slice.ms || {};
  const reused = new Set(slice.reused || []);
  const stages = $('stages');
  stages.textContent = '';
  if (times.total != null) stages.append(el('i', { textContent: `engine ${ms(times.total)} ms` }));
  for (const name of ['cut', 'walls', 'surfaces', 'infill', 'support', 'order', 'gcode']) {
    if (reused.has(name)) stages.append(el('i', { className: 'reused', textContent: `${name} kept`, title: 'Reused from the last slice' }));
    else if (times[name] != null) stages.append(el('i', { textContent: `${name} ${ms(times[name])}` }));
  }
}

function showSlice(slice) {
  const n = slice.segments, f = new Float32Array(slice.buffer, slice.start, n * 8);
  const u8 = new Uint8Array(slice.buffer, slice.start, n * 32);
  const speed = new Uint16Array(slice.buffer, slice.start, n * 16);
  const ranges = [[Infinity, -Infinity], [Infinity, -Infinity], [Infinity, -Infinity]];
  const present = new Uint8Array(256), tools = new Uint8Array(256);
  const grow = (r, v) => { if (v < r[0]) r[0] = v; if (v > r[1]) r[1] = v; };
  for (let i = 0; i < n; i++) {
    grow(ranges[0], speed[i * 16 + 15]);
    grow(ranges[1], f[i * 8 + 5]);
    grow(ranges[2], f[i * 8 + 6]);
    present[u8[i * 32 + 28]] = 1;
    tools[u8[i * 32 + 29]] = 1;
  }
  slice.ranges = n ? ranges : [[0, 0], [0, 0], [0, 0]];
  slice.present = present;
  slice.toolsUsed = [...tools.keys()].filter(t => tools[t]);
  app.slice = slice;
  app.counters.shown++;
  viewer.setSegments(u8, n);

  const s = slice.stats;
  $('st-time').textContent = duration(s.seconds);
  $('st-g').textContent = `${total(s.filament_g).toFixed(1)} g`;
  $('st-m').textContent = `${(total(s.filament_mm) / 1000).toFixed(2)} m`;
  $('st-cost').textContent = total(s.cost).toFixed(2);
  $('st-layers').textContent = s.layers;
  showWarnings(slice.warnings || []);
  updateExport();
  keepLayers();
  updateLegend();
  viewer.draw();
}

function showModel(model) {
  app.model = model;
  $('model-info').replaceChildren(el('b', { textContent: model.name }),
    ` ${model.size.map(v => +v.toFixed(1)).join(' × ')} mm, ${model.triangles.toLocaleString('en')} triangles` +
    (model.open_edges ? `, ${model.open_edges} open edges` : ''));
}

/* Takes over the settings, their descriptions and the bed. */
function applyState(state) {
  app.bed = state.bed;
  app.keys = new Map(state.keys.map(k => [k.key, k]));
  app.base = Object.fromEntries(Object.entries(state.settings).map(([k, v]) => [k, asText(v)]));
  for (const k of state.keys) if (!(k.key in app.base)) app.base[k.key] = asText(k.default);
  for (const [k, v] of Object.entries(app.edits)) if (!(k in app.base) || sameValue(v, app.base[k])) delete app.edits[k];
  showModel(state.model);
  buildPanel();
  for (const k of [...app.sync.keys()]) refreshKey(k);
  viewer.setBed(app.bed);
}

async function loadModel(state) {
  app.modelGen++;
  Object.assign(app, { lastSeq: -1, lastBody: null, slice: null, failed: false, wantFromZ: null, wantToZ: null, moves: 1, placeDirty: false });
  app.place = { ...UNPLACED };
  /* After a reload the server still has the model as it was placed. */
  const p = state.place;
  if (p) app.place = { x: p.rotate[0], y: p.rotate[1], z: p.rotate[2], scale: +(p.scale * 100).toFixed(2), copies: p.copies };
  app.placed = { ...app.place };
  showPlace();
  $('moves').value = 1000;
  applyState(state);
  resetHistory();
  showWarnings([]);
  updateExport();
  viewer.setSegments(new Uint8Array(0), 0);
  viewer.setMesh(null);
  viewer.fit();
  app.rev++;
  await fetchMesh();
}

function openFile(file) {
  if (!file) return;
  if (/\.json$/i.test(file.name)) return loadProfile(file);
  showNotice('');
  queue(async () => {
    $('model-info').textContent = `Opening ${file.name}`;
    try {
      await loadModel(await post(`/api/model?name=${encodeURIComponent(file.name)}`, file));
    } catch (error) {
      showNotice(`Cannot open ${file.name}: ${error.message}`);
      if (app.model) showModel(app.model);
    }
  });
}

/* ---------- placement ---------- */
const samePlace = (a, b) => Object.keys(UNPLACED).every(k => a[k] === b[k]);
const turned = v => { const a = ((v % 360) + 360) % 360; return a > 180 ? a - 360 : a; };

/* A box being typed in is left alone, unless what it says has been refused. */
function showPlace(refused = false) {
  const p = app.place;
  for (const key of Object.keys(UNPLACED)) if (refused || document.activeElement !== $(`place-${key}`)) $(`place-${key}`).value = p[key];
  const parts = [];
  if (p.x || p.y || p.z) parts.push(`turned ${p.x}, ${p.y}, ${p.z}°`);
  if (p.scale !== 100) parts.push(`${p.scale} %`);
  if (p.copies !== 1) parts.push(`${p.copies} copies`);
  $('model-summary').textContent = parts.join(' · ');
}

function setPlace(change) {
  Object.assign(app.place, change);
  showNotice('');
  showPlace();
  app.placeDirty = !samePlace(app.place, app.placed);
  pump();
}

async function sendPlace() {
  app.placeDirty = false;
  const wanted = { ...app.place };
  if (samePlace(wanted, app.placed)) return;
  try {
    const state = await post('/api/place', JSON.stringify({ rotate: [wanted.x, wanted.y, wanted.z], scale: wanted.scale / 100, copies: wanted.copies }));
    app.placed = wanted;
    app.modelGen++;
    Object.assign(app, { lastBody: null, wantFromZ: null, wantToZ: null });
    app.rev++;
    showModel(state.model);
    if (samePlace(app.place, wanted)) commit();
    await fetchMesh();
  } catch (error) {
    app.place = { ...app.placed };
    app.placeDirty = false;
    showPlace(true);
    showNotice(`Cannot place: ${error.message}`);
  }
}

function initPlace() {
  for (const axis of ['x', 'y', 'z']) {
    const name = axis.toUpperCase();
    const step = d => {
      const button = el('button', { type: 'button', className: 'btn small', textContent: `${d > 0 ? '+' : '−'}90°` });
      button.setAttribute('aria-label', `Turn ${d} degrees about ${name}`);
      button.addEventListener('click', () => setPlace({ [axis]: turned(app.place[axis] + d) }));
      return button;
    };
    const box = el('input', { type: 'number', id: `place-${axis}`, step: 'any' });
    $('turns').append(el('div', { className: 'turn' }, el('label', { htmlFor: box.id, textContent: `Rotate ${name}` }), step(-90), box, step(90)));
  }
  const limits = { x: v => turned(v), y: v => turned(v), z: v => turned(v), scale: v => clamp(v, 0.1, 100000), copies: v => clamp(Math.round(v), 1, 100) };
  for (const [key, limit] of Object.entries(limits)) {
    $(`place-${key}`).addEventListener('change', e => {
      if (e.target.value !== '') setPlace({ [key]: limit(Number(e.target.value)) });
      e.target.value = app.place[key];
    });
  }
  $('place-reset').addEventListener('click', () => setPlace(UNPLACED));
}

/* ---------- profiles ---------- */
function loadProfile(file) {
  showNotice('');
  queue(async () => {
    try {
      const answer = await post('/api/profile', file);
      const before = app.base;
      for (const [k, v] of Object.entries(answer.state.settings)) if (k in before && !sameValue(before[k], asText(v))) delete app.edits[k];
      applyState(answer.state);
      resetHistory();
      app.lastBody = null;
      app.rev++;
      const ignored = answer.ignored || [];
      $('profile-summary').textContent = `${answer.applied} settings read, ${ignored.length} not supported`;
      $('profile-ignored').replaceChildren(...ignored.map(k => el('li', { textContent: k })));
      $('profile-report').hidden = false;
      $('profile-report').open = false;
    } catch (error) {
      showNotice(`Cannot load ${file.name}: ${error.message}`);
    }
  });
}

/* Waits for the server to have sliced what is on screen, then saves a file from it. */
async function download(path, name) {
  await whenIdle();
  if (app.failed) return showNotice('These settings cannot be sliced, so there is nothing to save. The message says why.');
  el('a', { href: path, download: name }).click();
}

/* ---------- undo and redo ---------- */
const snapshot = () => JSON.stringify({ edits: Object.fromEntries(Object.entries(app.edits).sort()), place: app.place });

function resetHistory() {
  app.history = [snapshot()];
  app.at = 0;
}

/* A step is what one gesture did: a drag counts once, when it is let go. */
function commit() {
  const now = snapshot();
  if (now === app.history[app.at]) return;
  app.history.splice(app.at + 1, Infinity, now);
  app.at = app.history.length - 1;
}

function travel(by) {
  if (!app.history.length) return;
  if (by < 0) commit();
  const to = app.at + by;
  if (to < 0 || to >= app.history.length) return;
  app.at = to;
  const { edits, place } = JSON.parse(app.history[to]);
  const keys = new Set([...Object.keys(app.edits), ...Object.keys(edits)]);
  app.edits = edits;
  app.inputAt ??= performance.now();
  if (document.activeElement?.matches('input[type=number]')) document.activeElement.blur();
  keys.forEach(refreshKey);
  app.rev++;
  setPlace(place);
}

/* ---------- layers and moves ---------- */
const layers = () => app.slice ? app.slice.layers : [];

function nearestLayer(z) {
  const all = layers();
  let best = 0;
  for (let i = 1; i < all.length; i++) if (Math.abs(all[i].z - z) < Math.abs(all[best].z - z)) best = i;
  return best;
}

/* After a re-slice, show the same heights as before. */
function keepLayers() {
  const last = layers().length - 1;
  app.to = app.wantToZ == null ? Math.max(0, last) : nearestLayer(app.wantToZ);
  app.from = app.wantFromZ == null ? 0 : Math.min(nearestLayer(app.wantFromZ), app.to);
  showLayers();
}

function setLayers(from, to) {
  const all = layers(), last = all.length - 1;
  if (last < 0) return;
  app.to = clamp(to, 0, last);
  app.from = clamp(from, 0, app.to);
  app.wantToZ = app.to === last ? null : all[app.to].z;
  app.wantFromZ = app.from === 0 ? null : all[app.from].z;
  showLayers();
  viewer.draw();
}

function showLayers() {
  const all = layers(), last = Math.max(1, all.length - 1);
  const at = i => `${i / last * 100}%`;
  for (const [thumb, i] of [[$('thumb-to'), app.to], [$('thumb-from'), app.from]]) {
    thumb.style.bottom = at(i);
    thumb.setAttribute('aria-valuemin', 1);
    thumb.setAttribute('aria-valuemax', all.length);
    thumb.setAttribute('aria-valuenow', i + 1);
    thumb.setAttribute('aria-valuetext', all[i] ? `layer ${i + 1}, height ${all[i].z.toFixed(2)} mm` : 'no layers');
  }
  $('span').style.bottom = at(app.from);
  $('span').style.height = `${(app.to - app.from) / last * 100}%`;
  $('layer-top').textContent = all[app.to] ? `${app.to + 1}\n${all[app.to].z.toFixed(2)}` : '–';
  $('layer-bottom').textContent = all[app.from] ? `${app.from + 1}\n${all[app.from].z.toFixed(2)}` : '–';
  showMoves();
}

/* The instances to draw: whole layers below the top one, then part of the top one. */
function drawRange() {
  const all = layers();
  if (!all.length) return [0, 0];
  const first = all[app.from].first, top = all[app.to];
  return [first, top.first - first + Math.round(top.count * app.moves)];
}

function showMoves() {
  const top = layers()[app.to];
  $('moves-out').textContent = top ? `${Math.round(top.count * app.moves)} of ${top.count}` : '';
}

function initLayerSlider() {
  const track = $('track');
  let dragging = null;
  const indexAt = y => {
    const box = track.getBoundingClientRect();
    return Math.round(clamp((box.bottom - y) / box.height, 0, 1) * Math.max(0, layers().length - 1));
  };
  const move = y => {
    const i = indexAt(y);
    if (dragging === 'to') setLayers(Math.min(app.from, i), i);
    else setLayers(i, Math.max(app.to, i));
  };
  track.addEventListener('pointerdown', e => {
    const i = indexAt(e.clientY);
    dragging = e.target.id === 'thumb-from' ? 'from' : e.target.id === 'thumb-to' ? 'to'
      : Math.abs(i - app.from) < Math.abs(i - app.to) ? 'from' : 'to';
    track.setPointerCapture(e.pointerId);
    $(`thumb-${dragging}`).focus();
    if (e.target.getAttribute('role') !== 'slider') move(e.clientY);
    e.preventDefault();
  });
  track.addEventListener('pointermove', e => { if (dragging) move(e.clientY); });
  for (const type of ['pointerup', 'pointercancel']) track.addEventListener(type, () => { dragging = null; });
  const steps = { ArrowUp: 1, ArrowRight: 1, ArrowDown: -1, ArrowLeft: -1, PageUp: 10, PageDown: -10, Home: -1e9, End: 1e9 };
  for (const which of ['from', 'to']) {
    $(`thumb-${which}`).addEventListener('keydown', e => {
      if (!(e.key in steps)) return;
      e.preventDefault();
      const d = steps[e.key];
      if (which === 'to') setLayers(Math.min(app.from, app.to + d), app.to + d);
      else setLayers(app.from + d, Math.max(app.to, app.from + d));
    });
  }
  document.addEventListener('keydown', e => {
    if (e.target !== document.body || (e.key !== 'ArrowUp' && e.key !== 'ArrowDown')) return;
    e.preventDefault();
    const d = steps[e.key];
    setLayers(Math.min(app.from, app.to + d), app.to + d);
  });
  $('moves').addEventListener('input', e => { app.moves = e.target.value / 1000; showMoves(); viewer.draw(); });
}

/* ---------- colours and legend ---------- */
const ROLE_COLOURS = {
  outerwall: '#f08a24', innerwall: '#e8c547', overhangwall: '#3f6fe0', gapfill: '#d9d4c5',
  sparsefill: '#b5473a', solidfill: '#9a62c7', sparseinfill: '#b5473a', solidinfill: '#9a62c7', topsurface: '#e2527a', bottomsurface: '#5b8c5a',
  bridge: '#54b4e4', internalbridge: '#8fa8c9', ironing: '#f7b7a3', support: '#4caf6a',
  supportinterface: '#2a7d52', skirt: '#1e9c9c', brim: '#35b7a5', raft: '#7a8b52', primetower: '#b0a08a',
};
const RAMP = ['#2c5fb8', '#1fa2b8', '#5cb860', '#e3b92f', '#d8503a'];
const TOOL_COLOURS = ['#1fa2b8', '#f08a24', '#9a62c7', '#5cb860', '#e2527a', '#e8c547', '#3f6fe0', '#b5473a'];
const rgb = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255);

/* Rebuilds the legend only when what it says has changed, not for every slice of a drag. */
function updateLegend() {
  const s = app.slice;
  const says = s && JSON.stringify([app.colourBy, s.roles.filter((_, i) => s.present[i]), s.toolsUsed, s.ranges[app.colourBy - 1]]);
  if (says === app.legend) return;
  app.legend = says;
  buildLegend();
}

function buildLegend() {
  const slice = app.slice, list = $('roles');
  list.textContent = '';
  if (!slice) return;
  slice.roles.forEach((name, id) => {
    if (!slice.present[id]) return;
    const box = el('input', { type: 'checkbox', checked: !app.hidden.has(plain(name)) });
    box.addEventListener('change', () => {
      app.hidden[box.checked ? 'delete' : 'add'](plain(name));
      viewer.draw();
    });
    const swatch = el('span', { className: 'swatch' });
    swatch.style.background = app.colourBy === 0 ? ROLE_COLOURS[plain(name)] || '#999999' : 'var(--dim)';
    list.append(el('li', {}, el('label', {}, box, swatch, el('span', { textContent: words(name) }))));
  });
  const scalar = app.colourBy >= 1 && app.colourBy <= 3;
  $('ramp').hidden = !scalar;
  if (scalar) {
    const [lo, hi] = slice.ranges[app.colourBy - 1];
    const digits = app.colourBy === 1 ? 0 : 2;
    $('ramp-bar').style.background = `linear-gradient(90deg, ${RAMP.join(',')})`;
    $('ramp-lo').textContent = lo.toFixed(digits);
    $('ramp-hi').textContent = hi.toFixed(digits);
    $('ramp-unit').textContent = app.colourBy === 1 ? 'mm/s' : 'mm';
  }
  $('tools').hidden = app.colourBy !== 4;
  $('tools').replaceChildren(...slice.toolsUsed.map(t => {
    const swatch = el('span', { className: 'swatch' });
    swatch.style.background = TOOL_COLOURS[t % 8];
    return el('li', {}, swatch, `Tool ${t + 1}`);
  }));
}

/* ---------- WebGL viewer ---------- */
const BEAD_VS = `#version 300 es
layout(location=0) in vec4 ends;
layout(location=1) in vec3 size;
layout(location=2) in uvec2 kind;
layout(location=3) in uint speed;
uniform mat4 view;
uniform vec4 roles[32];
uniform vec3 ramp[5], toolColour[8];
uniform vec2 range;
uniform int mode;
out vec3 normal, colour;
/* The cross-section. The last pair closes the underside, drawn only when the eye can see it. */
const vec2 shape[6] = vec2[](vec2(1, -1), vec2(0.92, 0.5), vec2(0, 1), vec2(-0.92, 0.5), vec2(-1, -1), vec2(1, -1));
const vec2 facing[6] = vec2[](vec2(1, -0.2), vec2(0.8, 0.6), vec2(0, 1), vec2(-0.8, 0.6), vec2(-1, -0.2), vec2(0.2, -1));
void main() {
  vec4 role = roles[kind.x & 31u];
  if (role.a < 0.5) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); normal = colour = vec3(0); return; }
  vec2 d = ends.zw - ends.xy;
  float len = length(d);
  vec2 dir = len > 1e-6 ? d / len : vec2(1, 0);
  vec3 across = vec3(-dir.y, dir.x, 0);
  int end = gl_VertexID & 1;
  vec2 ring = shape[gl_VertexID / 2], side = facing[gl_VertexID / 2];
  vec2 half_size = 0.5 * size.yz;
  vec2 xy = (end == 0 ? ends.xy - dir * size.y * 0.2 : ends.zw + dir * size.y * 0.2);
  vec3 p = vec3(xy, size.x - half_size.y) + across * ring.x * half_size.x + vec3(0, 0, ring.y * half_size.y);
  normal = normalize(across * side.x + vec3(0, 0, side.y));
  if (mode == 0) colour = role.rgb;
  else if (mode == 4) colour = toolColour[kind.y & 7u];
  else {
    float v = mode == 1 ? float(speed) : mode == 2 ? size.y : size.z;
    float t = range.y - range.x > 1e-5 ? clamp((v - range.x) / (range.y - range.x), 0.0, 1.0) : 0.5;
    float s = t * 4.0;
    int i = int(min(s, 3.0));
    colour = mix(ramp[i], ramp[i + 1], s - float(i));
  }
  gl_Position = view * vec4(p, 1);
}`;
const BEAD_FS = `#version 300 es
precision mediump float;
in vec3 normal, colour;
uniform vec3 light;
out vec4 pixel;
void main() {
  vec3 n = normalize(normal);
  float key = max(dot(n, light), 0.0);
  float fill = 0.5 + 0.5 * n.z;
  vec3 h = normalize(light + vec3(0, 0, 1));
  pixel = vec4(colour * (0.36 + 0.52 * key + 0.2 * fill) + vec3(0.12 * pow(max(dot(n, h), 0.0), 24.0)), 1);
}`;
const FLAT_VS = `#version 300 es
layout(location=0) in vec3 position;
uniform mat4 view;
out vec3 world;
void main() { world = position; gl_Position = view * vec4(position, 1); }`;
const FLAT_FS = `#version 300 es
precision mediump float;
in vec3 world;
uniform vec4 colour;
uniform bool shade;
out vec4 pixel;
void main() {
  float a = colour.a;
  if (shade) {
    vec3 n = normalize(cross(dFdx(world), dFdy(world)));
    a *= 0.35 + 0.65 * abs(dot(n, vec3(0.45, 0.35, 0.82)));
  }
  pixel = vec4(colour.rgb, a);
}`;

const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const unit = a => { const l = Math.hypot(...a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };

function createViewer(canvas) {
  const gl = canvas.getContext('webgl2', { antialias: true, preserveDrawingBuffer: false });
  if (!gl) {
    const missing = 'This browser has no WebGL2, so the preview cannot be drawn. Slicing and export still work.';
    showError(missing);
    const none = () => {};
    return { missing, setSegments: none, setBed: none, setMesh: none, fit: none, draw: none, theme: none, info: {} };
  }
  const program = (vs, fs) => {
    const p = gl.createProgram();
    for (const [type, source] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
      const shader = gl.createShader(type);
      gl.shaderSource(shader, source);
      gl.compileShader(shader);
      if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(shader));
      gl.attachShader(p, shader);
    }
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    const uniforms = {};
    for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) {
      const name = gl.getActiveUniform(p, i).name;
      uniforms[name.replace('[0]', '')] = gl.getUniformLocation(p, name);
    }
    return { p, u: uniforms };
  };

  let bead, flat, beadArray, beadBuffer, bedArray, bedBuffer, meshArray, meshBuffer, meshIndex;
  let segments = null, count = 0, mesh = null, bed = [250, 250, 250], gridCounts = [0, 0], colours = {};
  const camera = { yaw: -2.15, pitch: 0.55, distance: 300, target: [125, 125, 20] };
  const info = { drawn: 0, frames: 0 };
  let pending = false, matrix = null, capacity = 0, width = 1, height = 1;

  /* A bead is a triangle strip: a pair of vertices for each corner of its cross-section. */
  function init() {
    bead = program(BEAD_VS, BEAD_FS);
    flat = program(FLAT_VS, FLAT_FS);
    beadArray = gl.createVertexArray();
    beadBuffer = gl.createBuffer();
    capacity = 0;
    gl.bindVertexArray(beadArray);
    for (let i = 0; i < 4; i++) { gl.enableVertexAttribArray(i); gl.vertexAttribDivisor(i, 1); }
    const plainArray = buffer => {
      const array = gl.createVertexArray();
      gl.bindVertexArray(array);
      gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
      gl.enableVertexAttribArray(0);
      gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
      return array;
    };
    bedBuffer = gl.createBuffer();
    bedArray = plainArray(bedBuffer);
    meshBuffer = gl.createBuffer();
    meshArray = plainArray(meshBuffer);
    meshIndex = gl.createBuffer();
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, meshIndex);
    gl.bindVertexArray(null);
    uploadSegments();
    uploadBed();
    uploadMesh();
  }

  /* The buffer is kept while the new lines fit in it, with room to grow. */
  function uploadSegments() {
    const bytes = segments || new Uint8Array(0);
    gl.bindBuffer(gl.ARRAY_BUFFER, beadBuffer);
    if (bytes.length > capacity || bytes.length < capacity / 4) {
      capacity = Math.ceil(bytes.length * 1.25);
      gl.bufferData(gl.ARRAY_BUFFER, capacity, gl.DYNAMIC_DRAW);
    }
    gl.bufferSubData(gl.ARRAY_BUFFER, 0, bytes);
  }

  function uploadBed() {
    const [w, d] = bed, minor = [], major = [];
    const lines = (size, other, make) => {
      for (let v = 0; v <= size + 1e-6; v += 10) (v % 50 === 0 ? major : minor).push(...make(v, 0), ...make(v, other));
      if (size % 50) major.push(...make(size, 0), ...make(size, other));
    };
    lines(w, d, (x, y) => [x, y, -0.02]);
    lines(d, w, (y, x) => [x, y, -0.02]);
    gridCounts = [minor.length / 3, major.length / 3];
    gl.bindBuffer(gl.ARRAY_BUFFER, bedBuffer);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([...minor, ...major]), gl.STATIC_DRAW);
  }

  function uploadMesh() {
    if (!mesh) return;
    gl.bindVertexArray(meshArray);
    gl.bindBuffer(gl.ARRAY_BUFFER, meshBuffer);
    gl.bufferData(gl.ARRAY_BUFFER, mesh.positions, gl.STATIC_DRAW);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, meshIndex);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, mesh.indices, gl.STATIC_DRAW);
    gl.bindVertexArray(null);
  }

  function theme() {
    const style = getComputedStyle(document.documentElement);
    for (const [name, key] of [['bg', '--bg'], ['grid', '--grid'], ['major', '--grid-major'], ['accent', '--accent']]) {
      const value = style.getPropertyValue(key).trim();
      colours[name] = rgb(value.length === 4 ? '#' + [...value.slice(1)].map(c => c + c).join('') : value);
    }
    draw();
  }

  function eye() {
    const { yaw, pitch, distance, target } = camera;
    return [target[0] + distance * Math.cos(pitch) * Math.cos(yaw), target[1] + distance * Math.cos(pitch) * Math.sin(yaw), target[2] + distance * Math.sin(pitch)];
  }

  function basis() {
    const from = eye(), z = unit(sub(from, camera.target)), x = unit(cross([0, 0, 1], z)), y = cross(z, x);
    return { from, x, y, z };
  }

  const TAN = Math.tan(17 * Math.PI / 180);
  function viewMatrix(aspect) {
    const { from, x, y, z } = basis();
    const near = Math.max(0.5, camera.distance / 100), far = camera.distance * 4 + 1500;
    const f = 1 / TAN, a = f / aspect, b = (far + near) / (near - far), c = 2 * far * near / (near - far);
    const t = [-dot(x, from), -dot(y, from), -dot(z, from)];
    return new Float32Array([
      a * x[0], f * y[0], b * z[0], -z[0],
      a * x[1], f * y[1], b * z[1], -z[1],
      a * x[2], f * y[2], b * z[2], -z[2],
      a * t[0], f * t[1], b * t[2] + c, -t[2]]);
  }

  function draw() {
    if (pending) return;
    pending = true;
    requestAnimationFrame(render);
  }

  function render() {
    pending = false;
    if (gl.isContextLost() || !colours.bg) return;
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    const w = Math.max(1, Math.round(width * ratio)), h = Math.max(1, Math.round(height * ratio));
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
    gl.viewport(0, 0, w, h);
    gl.clearColor(...colours.bg, 1);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST);
    matrix = viewMatrix(w / h);

    gl.useProgram(flat.p);
    gl.uniformMatrix4fv(flat.u.view, false, matrix);
    gl.uniform1i(flat.u.shade, 0);
    gl.bindVertexArray(bedArray);
    gl.uniform4f(flat.u.colour, ...colours.grid, 1);
    gl.drawArrays(gl.LINES, 0, gridCounts[0]);
    gl.uniform4f(flat.u.colour, ...colours.major, 1);
    gl.drawArrays(gl.LINES, gridCounts[0], gridCounts[1]);

    const [first, many] = drawRange();
    info.drawn = many;
    if (many > 0 && first + many <= count) {
      const { x, y, z } = basis();
      gl.useProgram(bead.p);
      gl.uniformMatrix4fv(bead.u.view, false, matrix);
      gl.uniform3f(bead.u.light, ...unit([0, 1, 2].map(i => z[i] * 0.6 + y[i] * 0.6 + x[i] * -0.45)));
      const roles = new Float32Array(128);
      app.slice.roles.forEach((name, id) => {
        if (id < 32) roles.set([...rgb(ROLE_COLOURS[plain(name)] || '#999999'), app.hidden.has(plain(name)) ? 0 : 1], id * 4);
      });
      gl.uniform4fv(bead.u.roles, roles);
      gl.uniform3fv(bead.u.ramp, RAMP.flatMap(rgb));
      gl.uniform3fv(bead.u.toolColour, TOOL_COLOURS.flatMap(rgb));
      gl.uniform1i(bead.u.mode, app.colourBy);
      gl.uniform2f(bead.u.range, ...(app.slice.ranges[app.colourBy - 1] || [0, 1]));
      gl.bindVertexArray(beadArray);
      gl.bindBuffer(gl.ARRAY_BUFFER, beadBuffer);
      const at = first * 32;
      gl.vertexAttribPointer(0, 4, gl.FLOAT, false, 32, at);
      gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 32, at + 16);
      gl.vertexAttribIPointer(2, 2, gl.UNSIGNED_BYTE, 32, at + 28);
      gl.vertexAttribIPointer(3, 1, gl.UNSIGNED_SHORT, 32, at + 30);
      info.under = eye()[2] < app.slice.layers[app.to].z;
      gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, info.under ? 12 : 10, many);
    }

    if (mesh && (app.ghost || !count)) {
      gl.useProgram(flat.p);
      gl.uniformMatrix4fv(flat.u.view, false, matrix);
      gl.uniform1i(flat.u.shade, 1);
      gl.uniform4f(flat.u.colour, ...colours.accent, count ? 0.22 : 0.5);
      gl.enable(gl.BLEND);
      gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
      gl.depthMask(false);
      gl.bindVertexArray(meshArray);
      gl.drawElements(gl.TRIANGLES, mesh.indices.length, gl.UNSIGNED_INT, 0);
      gl.depthMask(true);
      gl.disable(gl.BLEND);
    }
    gl.bindVertexArray(null);
    info.frames++;
    placeLabel();
    if (app.frame) frameDone();
  }

  /* For the latency readings: from the input that asked to the frame that answers. */
  function frameDone() {
    if (app.measure) gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4));
    const f = app.frame;
    app.frame = null;
    app.latencies.push({ ...f, drawn: performance.now() });
    if (app.latencies.length > 200) app.latencies.shift();
  }

  function placeLabel() {
    const label = $('bed-label'), p = [bed[0] / 2, 0, 0], m = matrix;
    const c = [0, 1, 3].map(r => m[r] * p[0] + m[4 + r] * p[1] + m[8 + r] * p[2] + m[12 + r]);
    const x = (c[0] / c[2] + 1) / 2 * width, y = (1 - c[1] / c[2]) / 2 * height;
    label.textContent = `${bed[0]} × ${bed[1]} mm`;
    label.style.visibility = c[2] > 0 && x > 0 && x < width - 90 && y > 0 && y < height - 80 ? 'visible' : 'hidden';
    label.style.transform = `translate(${x - 36}px, ${y + 6}px)`;
  }

  function bounds() {
    const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
    if (mesh) {
      for (let i = 0; i < mesh.positions.length; i++) {
        const a = i % 3, v = mesh.positions[i];
        if (v < lo[a]) lo[a] = v;
        if (v > hi[a]) hi[a] = v;
      }
    }
    if (lo[0] < Infinity) return [lo, hi];
    const s = app.model ? app.model.size : [50, 50, 20];
    return [[(bed[0] - s[0]) / 2, (bed[1] - s[1]) / 2, 0], [(bed[0] + s[0]) / 2, (bed[1] + s[1]) / 2, s[2]]];
  }

  function fit() {
    const [lo, hi] = bounds();
    camera.target = lo.map((v, i) => (v + hi[i]) / 2);
    const radius = Math.max(5, Math.hypot(...sub(hi, lo)) / 2);
    const aspect = canvas.clientWidth / Math.max(1, canvas.clientHeight);
    camera.distance = radius / Math.sin(Math.atan(TAN * Math.min(1, aspect))) * (aspect < 1 ? 1.05 : 1.2);
    draw();
  }

  function orbit(dx, dy) {
    camera.yaw -= dx * 0.008;
    camera.pitch = clamp(camera.pitch + dy * 0.008, -1.55, 1.55);
    draw();
  }
  function pan(dx, dy) {
    const { x, y } = basis(), k = 2 * camera.distance * TAN / Math.max(1, canvas.clientHeight);
    camera.target = camera.target.map((v, i) => v - x[i] * dx * k + y[i] * dy * k);
    draw();
  }
  function zoom(factor) {
    camera.distance = clamp(camera.distance * factor, 5, 4000);
    draw();
  }

  const pointers = new Map();
  canvas.addEventListener('pointerdown', e => {
    canvas.setPointerCapture(e.pointerId);
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY, pan: e.button !== 0 || e.shiftKey });
  });
  canvas.addEventListener('pointermove', e => {
    const p = pointers.get(e.pointerId);
    if (!p) return;
    const dx = e.clientX - p.x, dy = e.clientY - p.y;
    const other = [...pointers.entries()].find(([id]) => id !== e.pointerId)?.[1];
    if (other) {
      const before = Math.hypot(p.x - other.x, p.y - other.y);
      const after = Math.hypot(e.clientX - other.x, e.clientY - other.y);
      if (before > 0 && after > 0) zoom(before / after);
      pan(dx / 2, dy / 2);
    } else if (p.pan) pan(dx, dy);
    else orbit(dx, dy);
    p.x = e.clientX;
    p.y = e.clientY;
  });
  for (const type of ['pointerup', 'pointercancel']) canvas.addEventListener(type, e => pointers.delete(e.pointerId));
  canvas.addEventListener('contextmenu', e => e.preventDefault());
  /* A trackpad scroll pans and its pinch arrives as ctrl+wheel; a mouse wheel zooms. */
  let trackpadUntil = 0;
  canvas.addEventListener('wheel', e => {
    e.preventDefault();
    const scale = e.deltaMode === 1 ? 16 : 1;
    if (e.ctrlKey || e.metaKey) return zoom(Math.exp(clamp(e.deltaY * scale, -50, 50) * 0.01));
    const now = performance.now();
    if (e.deltaMode === 0 && (e.deltaX !== 0 || Math.abs(e.deltaY) < 40 || now < trackpadUntil)) {
      trackpadUntil = now + 250;
      pan(-e.deltaX, -e.deltaY);
    } else zoom(Math.exp(e.deltaY * scale * 0.0012));
  }, { passive: false });
  canvas.addEventListener('keydown', e => {
    const turn = { ArrowLeft: [-12, 0], ArrowRight: [12, 0], ArrowUp: [0, -12], ArrowDown: [0, 12] }[e.key];
    if (turn) (e.shiftKey ? pan : orbit)(...turn);
    else if (e.key === '+' || e.key === '=') zoom(0.87);
    else if (e.key === '-') zoom(1.15);
    else if (e.key.toLowerCase() === 'f' && !e.ctrlKey && !e.metaKey) fit();
    else return;
    e.preventDefault();
  });
  canvas.addEventListener('webglcontextlost', e => e.preventDefault());
  canvas.addEventListener('webglcontextrestored', () => { init(); draw(); });
  new ResizeObserver(([entry]) => {
    ({ width, height } = entry.contentRect);
    draw();
  }).observe(canvas);
  width = canvas.clientWidth;
  height = canvas.clientHeight;
  init();

  return {
    info, camera, draw, fit, theme,
    setSegments(bytes, n) { segments = bytes; count = n; uploadSegments(); draw(); },
    setBed(size) { bed = size; uploadBed(); draw(); },
    setMesh(m) { mesh = m; uploadMesh(); draw(); },
    /* Milliseconds for one frame, finished on the GPU. */
    time(frames) {
      const pixel = new Uint8Array(4), times = [];
      for (let i = 0; i <= frames; i++) {
        const began = performance.now();
        camera.yaw += 0.01;
        render();
        gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel);
        if (i) times.push(performance.now() - began);
      }
      return times.sort((a, b) => a - b)[times.length >> 1];
    },
  };
}

/* ---------- start ---------- */
const viewer = createViewer($('gl'));

function initControls() {
  initLayerSlider();
  $('colour-by').addEventListener('input', e => { app.colourBy = Number(e.target.value); updateLegend(); viewer.draw(); });
  $('ghost').addEventListener('change', e => { app.ghost = e.target.checked; viewer.draw(); });
  $('fit').addEventListener('click', () => viewer.fit());
  $('search').addEventListener('input', filterAll);
  $('all').addEventListener('toggle', () => { if ($('all').open) buildAll(); });
  $('reset-all').addEventListener('click', () => {
    const keys = Object.keys(app.edits);
    commit();
    app.edits = {};
    keys.forEach(refreshKey);
    app.rev++;
    commit();
    pump();
  });
  $('open').addEventListener('click', () => $('file').click());
  $('file').addEventListener('change', e => { openFile(e.target.files[0]); e.target.value = ''; });
  const stem = () => (app.model?.name || 'print').replace(/\.\w+$/, '');
  $('export').addEventListener('click', () => download('/api/gcode', `${stem()}.gcode`));
  $('save-profile').addEventListener('click', () => download('/api/profile', `${stem()}-profile.json`));
  $('load-profile').addEventListener('click', () => $('profile-file').click());
  $('profile-file').addEventListener('change', e => { if (e.target.files[0]) loadProfile(e.target.files[0]); e.target.value = ''; });
  initPlace();
  for (const id of ['common', 'all-list']) $(id).addEventListener('change', commit);
  const help = () => $('help').open ? $('help').close() : $('help').showModal();
  $('help-button').addEventListener('click', help);
  document.addEventListener('keydown', e => {
    const writing = e.target.matches('textarea, input[type=text], input[type=search]');
    if (writing) return;
    const key = e.key.toLowerCase();
    if ((e.ctrlKey || e.metaKey) && (key === 'z' || key === 'y')) {
      e.preventDefault();
      travel(key === 'y' || e.shiftKey ? 1 : -1);
    } else if (e.key === '?' && !e.ctrlKey && !e.metaKey) {
      e.preventDefault();
      help();
    }
  });

  const hasFiles = e => e.dataTransfer && [...e.dataTransfer.types].includes('Files');
  let depth = 0;
  addEventListener('dragenter', e => { if (hasFiles(e)) { depth++; $('drop').hidden = false; } });
  addEventListener('dragleave', e => { if (hasFiles(e) && --depth <= 0) $('drop').hidden = true; });
  addEventListener('dragover', e => { if (hasFiles(e)) e.preventDefault(); });
  addEventListener('drop', e => {
    if (!hasFiles(e)) return;
    e.preventDefault();
    depth = 0;
    $('drop').hidden = true;
    openFile(e.dataTransfer.files[0]);
  });

  const phone = matchMedia('(max-width: 760px)');
  const layout = () => { $('legend').open = !phone.matches; };
  phone.addEventListener('change', layout);
  layout();
  /* The sheet cycles: half, tall, closed. */
  $('grip').addEventListener('click', () => {
    const c = document.body.classList;
    if (c.contains('sheet-full')) c.replace('sheet-full', 'sheet-min');
    else if (c.contains('sheet-min')) c.remove('sheet-min');
    else c.add('sheet-full');
    $('grip').setAttribute('aria-expanded', c.contains('sheet-full'));
  });
  /* On a narrow screen the legend and layer slider start under the stats, however tall those are. */
  const stats = document.querySelector('.stats');
  new ResizeObserver(() => $('view').style.setProperty('--below', `${stats.offsetTop + stats.offsetHeight + 6}px`)).observe(stats);
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => viewer.theme());
}

async function start() {
  initControls();
  viewer.theme();
  try {
    const response = await fetch('/api/state');
    if (!response.ok) await fail(response);
    const state = await response.json();
    queue(() => loadModel(state));
  } catch (error) {
    $('model-info').textContent = 'Not connected';
    showError(`Cannot reach the slicer: ${error.message}`);
  }
}

/* For the tests. */
window.mako = { app, viewer };
start();
