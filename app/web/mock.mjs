// A stand-in for the slicer's server: serves this folder and fakes the API with made-up toolpaths.
// Usage: node mock.mjs [--port 8765] [--delay ms] [--segments at_least] [--proxy http://127.0.0.1:7380]
// With --proxy the files here are served and /api is answered by the real engine.
import http from 'node:http';
import { readFile } from 'node:fs/promises';

const arg = (name, fallback) => {
  const i = process.argv.indexOf(`--${name}`);
  return i < 0 ? fallback : Number(process.argv[i + 1]);
};
const PORT = arg('port', 8765), DELAY = arg('delay', 0), AT_LEAST = arg('segments', 0);
const PROXY = process.argv.includes('--proxy') ? new URL(process.argv[process.argv.indexOf('--proxy') + 1]) : null;
/* The policy the engine sends, so that the page is tested under it. */
const CSP = "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'";
const BED = [250, 250, 250];
const ROLES = ['Outer wall', 'Inner wall', 'Overhang wall', 'Gap fill', 'Sparse infill', 'Solid infill', 'Top surface', 'Bottom surface',
  'Bridge', 'Internal bridge', 'Ironing', 'Support', 'Support interface', 'Skirt', 'Brim', 'Raft', 'Prime tower'];
const plain = s => s.toLowerCase().replace(/[^a-z]/g, '').replace('infill', 'fill');
const role = name => ROLES.findIndex(r => plain(r) === plain(name));

const KEYS = [];
function key(k, type, category, def, extra = {}) {
  KEYS.push({ key: k, type, unit: '', category, label: k.replace(/_/g, ' ').replace(/^./, c => c.toUpperCase()), help: `Mock help for ${k.replace(/_/g, ' ')}.`, default: def, min: null, max: null, step: null, choices: [], ...extra });
}
const num = (k, cat, def, min, max, step, unit = '', type = 'number') => key(k, type, cat, String(def), { min, max, step, unit });
const bool = (k, cat, def) => key(k, 'toggle', cat, def ? '1' : '0');
const pick = (k, cat, def, choices) => key(k, 'choice', cat, def, { choices });
num('layer_height', 'Quality', 0.2, 0.04, 0.6, 0.02, 'mm');
bool('adaptive_layer_height', 'Quality', false);
pick('seam_position', 'Quality', 'aligned', ['nearest', 'aligned', 'back', 'random']);
pick('ironing_type', 'Quality', 'no ironing', ['no ironing', 'top', 'topmost', 'solid']);
num('line_width', 'Quality', 0.42, 0.2, 1, 0.01, 'mm');
num('wall_loops', 'Strength', 2, 0, 20, 1, '', 'whole');
num('top_shell_layers', 'Strength', 5, 0, 50, 1, '', 'whole');
num('bottom_shell_layers', 'Strength', 3, 0, 50, 1, '', 'whole');
key('sparse_infill_density', 'percent', 'Strength', '15%', { unit: '%', min: 0, max: 1, step: 0.01 });
pick('sparse_infill_pattern', 'Strength', 'grid', ['grid', 'line', 'triangles', 'cubic', 'gyroid', 'honeycomb', 'concentric', 'lightning']);
num('outer_wall_speed', 'Speed', 120, 1, 1000, 1, 'mm/s');
num('inner_wall_speed', 'Speed', 200, 1, 1000, 1, 'mm/s');
num('sparse_infill_speed', 'Speed', 200, 1, 1000, 1, 'mm/s');
bool('enable_support', 'Support', false);
pick('support_type', 'Support', 'tree(auto)', ['normal(auto)', 'tree(auto)']);
num('support_threshold_angle', 'Support', 30, 0, 90, 1, 'deg');
pick('brim_type', 'Other', 'no_brim', ['auto_brim', 'no_brim', 'outer_only', 'inner_only']);
bool('spiral_mode', 'Other', false);
pick('fuzzy_skin', 'Other', 'none', ['none', 'external', 'all']);
num('nozzle_diameter', 'Printer', 0.4, 0.1, 1.2, 0.05, 'mm');
key('machine_start_gcode', 'text', 'Printer', 'G28\nG1 Z5 F3000\n');
key('printer_model', 'text', 'Printer', 'Generic 250');

const BASE = Object.fromEntries(KEYS.map(k => [k.key, k.default]));
let model = { name: 'flanged-spool.stl', size: [54, 54, 34], triangles: 0, open_edges: 0 };
let seq = 0, lastSettings = null, gcode = '';

/* The part: a twisted rounded square with a bore, and a round flange near the top. */
const CENTRE = [BED[0] / 2, BED[1] / 2], HEIGHT = 34, FLANGE = 24, BORE = 7;
function outer(a, z) {
  if (z >= FLANGE) return 27;
  const t = a + z * 0.025;
  const square = 1 / Math.pow(Math.cos(t) ** 4 + Math.sin(t) ** 4, 0.25);
  return (17 - 2.5 * Math.sin(Math.PI * z / FLANGE)) * square;
}
const at = (a, r) => [CENTRE[0] + r * Math.cos(a), CENTRE[1] + r * Math.sin(a)];

function mesh() {
  const around = 96, zs = [0, ...Array.from({ length: 23 }, (_, i) => i + 1), FLANGE - 1e-3, FLANGE, HEIGHT];
  const verts = [], tris = [];
  const ring = (z, radius) => {
    const first = verts.length;
    for (let i = 0; i < around; i++) { const a = i / around * 2 * Math.PI; verts.push([...at(a, radius(a)), z]); }
    return first;
  };
  const join = (a, b) => {
    for (let i = 0; i < around; i++) {
      const j = (i + 1) % around;
      tris.push([a + i, a + j, b + j], [a + i, b + j, b + i]);
    }
  };
  const sides = zs.map(z => ring(z, a => outer(a, z)));
  for (let i = 1; i < sides.length; i++) join(sides[i - 1], sides[i]);
  const low = ring(0, () => BORE), high = ring(HEIGHT, () => BORE);
  join(high, low);
  join(low, sides[0]);
  join(sides[sides.length - 1], high);
  return { verts, tris };
}
model.triangles = mesh().tris.length;

/* The values as the toolpath maker below reads them. */
function internal(s) {
  const title = v => v[0].toUpperCase() + v.slice(1);
  return { ...s,
    sparse_infill_density: parseFloat(s.sparse_infill_density) / 100,
    adaptive_layer_height: String(s.adaptive_layer_height === '1'),
    enable_support: String(s.enable_support === '1'),
    spiral_mode: String(s.spiral_mode === '1'),
    seam_position: title(s.seam_position),
    ironing_type: s.ironing_type === 'no ironing' ? 'None' : s.ironing_type === 'solid' ? 'AllSolid' : 'Top',
    brim_type: s.brim_type === 'no_brim' ? 'None' : 'Outer',
    fuzzy_skin: title(s.fuzzy_skin),
    sparse_infill_pattern: s.sparse_infill_pattern === 'line' ? 'Lines' : title(s.sparse_infill_pattern) };
}

function slice(values) {
  const s = internal(values);
  const n = k => Number(s[k]);
  const h = n('layer_height'), width = n('line_width');
  const slabs = [];
  for (let z = 0; z < HEIGHT - 1e-6;) {
    let step = s.adaptive_layer_height === 'true' ? h * (z < 3 || (z > 21 && z < 27) || z > 31 ? 0.6 : 1.35) : h;
    step = Math.min(step, HEIGHT - z);
    if (step < 0.02) break;
    z += step;
    slabs.push({ z, height: step });
  }
  const segs = [], layers = [];
  const density = n('sparse_infill_density');
  const walls = s.spiral_mode === 'true' ? 1 : n('wall_loops');
  const speeds = { OuterWall: n('outer_wall_speed'), InnerWall: n('inner_wall_speed'), SparseFill: n('sparse_infill_speed') };

  slabs.forEach(({ z, height }, li) => {
    const first = segs.length, mid = z - height / 2;
    const add = (a, b, name, w = width, speed = speeds[name] || 100, top = z) =>
      segs.push([a[0], a[1], b[0], b[1], top, w, height, role(name), 0, Math.round(li ? speed : Math.min(speed, 50))]);
    const loop = (radius, name, w, steps = 120, start = 0, rough = 0) => {
      let prev = null;
      for (let i = 0; i <= steps; i++) {
        const a = start + (i % steps) / steps * 2 * Math.PI;
        const r = radius(a) + (rough ? rough * Math.sin(i * 91.7 + li * 13.1) : 0);
        const p = at(a, r);
        if (prev) add(prev, p, name, w);
        prev = p;
      }
    };
    const seam = { Back: Math.PI / 2, Nearest: 0, Random: li * 2.4, Aligned: -Math.PI / 2 }[s.seam_position] || 0;
    if (li === 0 && s.brim_type !== 'None') for (let i = 12; i > 0; i--) loop(a => outer(a, mid) + i * width, 'Brim', width, 120, 0);
    for (let w = walls - 1; w >= 0; w--) {
      const name = w ? 'InnerWall' : (z >= FLANGE && z < FLANGE + 2 * height ? 'OverhangWall' : 'OuterWall');
      const rough = w === 0 && s.fuzzy_skin !== 'None' ? 0.22 : 0;
      loop(a => outer(a, mid) - width * (w + 0.5), name, width, rough ? 240 : 120, seam, rough);
      if (s.spiral_mode !== 'true') loop(() => BORE + width * (w + 0.5), name, width, 48, seam);
    }
    const solid = li < n('bottom_shell_layers') || li >= slabs.length - n('top_shell_layers');
    const lo = a => BORE + walls * width, hi = a => outer(a, mid) - walls * width;
    const inside = (x, y) => {
      const dx = x - CENTRE[0], dy = y - CENTRE[1], r = Math.hypot(dx, dy);
      const a = Math.atan2(dy, dx);
      return r > lo(a) && r < hi(a);
    };
    const hatch = (angle, spacing, name, w, wave = 0, phase = 0, speed, top) => {
      const u = [Math.cos(angle), Math.sin(angle)], v = [-u[1], u[0]];
      for (let off = -40 + spacing / 2; off < 40; off += spacing) {
        let from = null, prev = null;
        for (let t = -40; t <= 40; t += wave ? 1 : 0.6) {
          const o = off + (wave ? wave * Math.sin(t / spacing * 2 * Math.PI * 0.7 + phase) : 0);
          const p = [CENTRE[0] + u[0] * t + v[0] * o, CENTRE[1] + u[1] * t + v[1] * o];
          if (inside(p[0], p[1])) {
            if (wave && prev) add(prev, p, name, w, speed, top);
            from ||= p;
            prev = p;
          } else if (from) {
            if (!wave) add(from, prev, name, w, speed, top);
            from = prev = null;
          }
        }
        if (from && !wave) add(from, prev, name, w, speed, top);
      }
    };
    if (s.spiral_mode === 'true') {
      if (li < n('bottom_shell_layers')) hatch(li % 2 ? 2.36 : 0.79, width, 'BottomSurface', width);
    } else if (solid) {
      const name = li === 0 ? 'BottomSurface' : li === slabs.length - 1 ? 'TopSurface' : 'SolidFill';
      hatch(li % 2 ? 2.36 : 0.79, width, name, width, 0, 0, name === 'SolidFill' ? 200 : 80);
      const ironing = s.ironing_type !== 'None' && (li === slabs.length - 1 || s.ironing_type === 'AllSolid');
      if (ironing) hatch(2.36, 0.3, 'Ironing', 0.15, 0, 0, 30, z + 0.01);
    } else if (density > 0.001) {
      const pattern = s.sparse_infill_pattern;
      const spacing = width / Math.min(1, density);
      if (pattern === 'Concentric') {
        for (let off = spacing / 2; off < 25; off += spacing) loop(a => Math.max(lo(a), hi(a) - off), 'SparseFill', width, 90);
      } else if (pattern === 'Gyroid' || pattern === 'Honeycomb') {
        const flip = Math.floor(z / spacing * 2) % 2;
        hatch(flip ? Math.PI / 2 : 0, spacing, 'SparseFill', width, spacing * (pattern === 'Gyroid' ? 0.28 : 0.18), z / spacing * Math.PI);
      } else {
        const angles = pattern === 'Lines' || pattern === 'Lightning' ? [li % 2 ? 2.36 : 0.79]
          : pattern === 'Grid' ? [0.79, 2.36] : [0, 1.047, 2.094];
        for (const a of angles) hatch(a, spacing * angles.length, 'SparseFill', width);
      }
    }
    if (s.enable_support === 'true' && z < FLANGE - 0.2) {
      const interface_ = z > FLANGE - 0.2 - 2 * height - height;
      for (let i = 0; i < 180; i += interface_ ? 1 : 6) {
        const a = i / 180 * 2 * Math.PI, inner = outer(a, mid) + 0.6;
        if (inner < 25.5) add(at(a, inner), at(a, 26.5), interface_ ? 'SupportInterface' : 'Support', width, 120);
      }
    }
    layers.push({ z: +z.toFixed(3), height: +height.toFixed(3), first, count: segs.length - first });
  });
  return { segs, layers };
}

/* Repeat the plate in a grid until there are enough segments, for timing the viewer. */
function multiply({ segs, layers }) {
  const copies = Math.max(1, Math.ceil(AT_LEAST / segs.length)), side = Math.ceil(Math.sqrt(copies));
  if (copies === 1) return { segs, layers };
  const out = [], outLayers = layers.map(l => {
    const first = out.length;
    for (let c = 0; c < copies; c++) {
      const dx = (c % side - (side - 1) / 2) * 58, dy = (Math.floor(c / side) - (side - 1) / 2) * 58;
      for (let i = l.first; i < l.first + l.count; i++) {
        const g = segs[i];
        out.push([g[0] + dx, g[1] + dy, g[2] + dx, g[3] + dy, ...g.slice(4)]);
      }
    }
    return { ...l, first, count: out.length - first };
  });
  return { segs: out, layers: outLayers };
}

function pack(settings) {
  const began = performance.now();
  const { segs, layers } = multiply(slice(settings));
  let mm = 0, seconds = 0;
  for (const g of segs) {
    const len = Math.hypot(g[2] - g[0], g[3] - g[1]);
    mm += len * g[5] * g[6] / 2.405;
    seconds += len / Math.max(1, g[9]);
  }
  const grams = mm * 2.405 * 1.24 / 1000;
  const took = performance.now() - began;
  const changed = Object.keys(settings).filter(k => !lastSettings || lastSettings[k] !== settings[k]);
  const reused = lastSettings && !changed.some(k => /layer_height|wall|line_width/.test(k)) ? ['cut', 'walls'] : [];
  lastSettings = settings;
  gcode = `; mock G-code, ${segs.length} segments\n`;
  const head = {
    seq: ++seq,
    stats: { seconds: seconds * 1.25 + layers.length * 0.8, filament_mm: mm, filament_g: grams, cost: grams * 0.02, layers: layers.length },
    ms: { total: took, cut: took * 0.08, walls: took * 0.3, surfaces: took * 0.12, infill: took * 0.3, support: took * 0.05, order: took * 0.1, gcode: took * 0.05 },
    reused, warnings: settings.enable_support === '1' ? [] : ['Something starts in the air. Turn on supports or turn the model.'], segments: segs.length, layers, roles: ROLES,
  };
  let json = JSON.stringify(head);
  json += ' '.repeat((4 - Buffer.byteLength(json) % 4) % 4);
  const out = Buffer.alloc(12 + json.length + segs.length * 32);
  out.write('MAKO0001');
  out.writeUInt32LE(json.length, 8);
  out.write(json, 12);
  let p = 12 + json.length;
  for (const g of segs) {
    for (let i = 0; i < 7; i++) out.writeFloatLE(g[i], p + i * 4);
    out[p + 28] = g[7];
    out[p + 29] = g[8];
    out.writeUInt16LE(g[9], p + 30);
    p += 32;
  }
  return out;
}

const state = () => ({ model, bed: BED, settings: BASE, keys: KEYS });
const TYPES = { html: 'text/html; charset=utf-8', js: 'text/javascript', css: 'text/css' };

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, 'http://localhost');
  const send = (code, body, type = 'application/json', extra = {}) => {
    res.writeHead(code, { 'Content-Type': type, 'Cache-Control': 'no-store', ...extra });
    res.end(body);
  };
  const refuse = error => send(400, JSON.stringify({ error }));
  const chunks = [];
  for await (const c of req) chunks.push(c);
  const body = Buffer.concat(chunks);
  if (PROXY && url.pathname.startsWith('/api/')) {
    const headers = { ...req.headers, host: PROXY.host };
    delete headers.origin;
    delete headers.referer;
    headers['content-length'] = body.length;
    const onward = http.request({ host: PROXY.hostname, port: PROXY.port, method: req.method, path: req.url, headers, agent: false }, answer => {
      res.writeHead(answer.statusCode, answer.headers);
      answer.pipe(res);
    });
    onward.on('error', e => send(502, JSON.stringify({ error: e.message })));
    return onward.end(body);
  }
  if (url.pathname === '/api/place' && req.method === 'POST') {
    const { scale = 1, copies = 1 } = JSON.parse(body.toString());
    if (scale * 54 * Math.ceil(Math.sqrt(copies)) > BED[0]) return refuse('That does not fit on the bed.');
    return send(200, JSON.stringify({ ...state(), model: { ...model, size: model.size.map(v => v * scale) } }));
  }
  if (url.pathname === '/api/profile') {
    if (req.method === 'GET') return send(200, JSON.stringify(BASE));
    let profile;
    try { profile = JSON.parse(body.toString()); } catch { return refuse('that is not a JSON profile'); }
    const known = Object.keys(profile).filter(k => k in BASE);
    for (const k of known) BASE[k] = String(profile[k]);
    return send(200, JSON.stringify({ applied: known.length, ignored: Object.keys(profile).filter(k => !(k in BASE)), state: state() }));
  }
  if (url.pathname === '/api/state') return send(200, JSON.stringify(state()));
  if (url.pathname === '/api/mesh') {
    const { verts, tris } = mesh();
    const out = Buffer.alloc(8 + verts.length * 12 + tris.length * 12);
    out.writeUInt32LE(verts.length, 0);
    out.writeUInt32LE(tris.length, 4);
    let p = 8;
    for (const v of verts) for (const c of v) { out.writeFloatLE(c, p); p += 4; }
    for (const t of tris) for (const i of t) { out.writeUInt32LE(i, p); p += 4; }
    return send(200, out, 'application/octet-stream');
  }
  if (url.pathname === '/api/model' && req.method === 'POST') {
    const name = url.searchParams.get('name') || '';
    if (!/\.(stl|3mf|obj)$/i.test(name) || !body.length) return refuse('not an STL, 3MF or OBJ file');
    model = { ...model, name };
    return send(200, JSON.stringify(state()));
  }
  if (url.pathname === '/api/slice' && req.method === 'POST') {
    const settings = { ...BASE, ...JSON.parse(body.toString() || '{}').settings };
    await new Promise(done => setTimeout(done, DELAY));
    if (Number(settings.layer_height) > 0.8 * Number(settings.nozzle_diameter)) return refuse('layer_height must be at most 80 % of nozzle_diameter');
    return send(200, pack(settings), 'application/octet-stream');
  }
  if (url.pathname === '/api/gcode') return send(200, gcode, 'text/plain', { 'Content-Disposition': 'attachment; filename="print.gcode"' });
  const file = url.pathname === '/' ? 'index.html' : url.pathname.slice(1);
  if (!['index.html', 'app.js', 'style.css'].includes(file)) return send(404, '{"error":"not found"}');
  send(200, await readFile(new URL(file, import.meta.url)), TYPES[file.split('.').pop()], { 'Content-Security-Policy': CSP });
});
server.listen(PORT, '127.0.0.1', () => console.log(`MakoSlicer mock on http://127.0.0.1:${PORT}`));
