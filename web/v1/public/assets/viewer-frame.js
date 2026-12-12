'use strict';

// The frame has an opaque origin. Its CSP permits only local scripts and Blob
// model loading. The parent passes verified bytes, never a URL or credential.
const parentOrigin = new URL(location.href).origin;
let viewer;
let lastSequence = 0;
let busy = false;
const seenFrames = new Map();
const protocol = 'dreamm-molecule/2';
const channel = document.querySelector('meta[name="dreamm-channel"]').content;
const colors = { reference: '#ecac53', pocket: '#55d5d0', interface: '#ee78ad' };
const same = (a, b) => a.length === b.length && a.every((v, i) => v === b[i]);
const sorted = values => [...values].sort((a, b) => a - b);
function validIds(values) {
  if (!Array.isArray(values) || values.length > 99999) return false;
  let last = 0;
  for (const value of values) {
    if (!Number.isInteger(value) || value <= last || value > 99999) return false;
    last = value;
  }
  return true;
}
const exactKeys = (value, keys) => value && typeof value === 'object' && !Array.isArray(value)
  && Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value, key));

function validRequest(data) {
  if (!exactKeys(data, ['type', 'protocol', 'channel', 'request', 'sequence', 'frame', 'sha256', 'bytes', 'expected', 'sets', 'atomic', 'surface', 'selection', 'reset'])
      || data.type !== 'render' || data.protocol !== protocol
      || data.channel !== channel || !/^[a-f0-9]{32}$/.test(channel)
      || typeof data.request !== 'string' || !/^[a-f0-9]{32}$/.test(data.request)
      || !Number.isSafeInteger(data.sequence) || data.sequence <= lastSequence
      || typeof data.frame !== 'string' || !/^frame-(?:[0-4][0-9]|50)$/.test(data.frame)
      || typeof data.sha256 !== 'string' || !/^[a-f0-9]{64}$/.test(data.sha256)
      || (seenFrames.has(data.frame) && seenFrames.get(data.frame) !== data.sha256)
      || !(data.bytes instanceof ArrayBuffer) || data.bytes.byteLength < 1 || data.bytes.byteLength > 10_000_000
      || !validIds(data.expected) || !data.expected.length || !exactKeys(data.sets, Object.keys(colors))
      || typeof data.atomic !== 'boolean' || typeof data.surface !== 'boolean' || typeof data.reset !== 'boolean'
      || !validIds(data.selection)) return false;
  const available = new Set(data.expected);
  if (data.selection.some(id => !available.has(id))) return false;
  return Object.keys(colors).every(key => validIds(data.sets[key]) && data.sets[key].every(id => available.delete(id)));
}

function representation(type, color, atomic) {
  const params = { type };
  if (type !== 'cartoon') params.ignore_hydrogens = !atomic;
  return { kind: 'representation', params, children: [{ kind: 'color', params: { color } }] };
}

function scene(url, sets, atomic, surface, selection) {
  const base = representation(atomic ? 'ball_and_stick' : 'cartoon', '#aac1cf', atomic);
  if (atomic) {
    // Color the base atoms too: identical opaque overlaid sticks otherwise
    // compete with the uncolored base representation at the same depth.
    for (const [kind, atoms] of Object.entries(sets)) {
      if (atoms.length) base.children.push({ kind: 'color', params: {
        color: colors[kind], selector: atoms.map(atom_id => ({ atom_id })) } });
    }
    if (selection.length) base.children.push({ kind: 'color', params: {
      color: '#fff06a', selector: selection.map(atom_id => ({ atom_id })) } });
  }
  const components = [{ kind: 'component', params: { selector: atomic ? 'all' : 'polymer' },
    children: [base] }];
  if (!atomic) {
    for (const selector of ['ligand', 'ion', 'branched']) {
      components.push({ kind: 'component', params: { selector },
        children: [representation('ball_and_stick', '#b8ccda', false)] });
    }
  }
  if (surface) components.push({ kind: 'component', params: { selector: 'polymer' }, children: [
    { kind: 'representation', params: { type: 'surface' }, children: [
      { kind: 'color', params: { color: '#91b0c2' } }, { kind: 'opacity', params: { opacity: 0.3 } },
    ] },
  ] });
  for (const [kind, atoms] of Object.entries(sets)) {
    if (!atoms.length) continue;
    components.push({ kind: 'component', params: { selector: atoms.map(atom_id => ({ atom_id })) },
      children: [representation(kind === 'pocket' ? 'spacefill' : 'ball_and_stick', colors[kind], atomic),
        ...(kind === 'pocket' || kind === 'interface' ? [{ kind: 'focus' }] : [])] });
  }
  if (selection.length) components.push({ kind: 'component', params: { selector: selection.map(atom_id => ({ atom_id })) },
    children: [representation('ball_and_stick', '#fff06a', atomic), { kind: 'focus' }] });
  const structure = { kind: 'structure', params: { type: 'model', model_index: 0 }, children: components };
  return { kind: 'single', metadata: { version: '1', timestamp: new Date().toISOString() },
    root: { kind: 'root', children: [{ kind: 'canvas', params: { background_color: '#122c40' } },
      { kind: 'download', params: { url }, children: [
        { kind: 'parse', params: { format: 'pdb' }, children: [structure] },
      ] }] } };
}

function renderedSerials(structure) {
  const ids = [];
  for (const unit of structure.units) {
    const column = unit.model.atomicConformation.atomId;
    for (const index of unit.elements) ids.push(column.value(index));
  }
  return sorted(ids);
}

async function draw(data) {
  const { bytes, sets, expected, atomic } = data;
  if (!viewer) {
    if (!window.molstar?.Viewer || window.molstar.version !== '5.13.0') throw new Error('Pinned Mol* unavailable');
    viewer = await window.molstar.Viewer.create('molecule', { extensions: ['mvs'], layoutIsExpanded: false, layoutShowControls: false,
      layoutShowLeftPanel: false, viewportShowControls: false, viewportShowToggleFullscreen: false, viewportShowSettings: false,
      layoutShowSequence: false, layoutShowLog: false, layoutShowRemoteState: false, volumeStreamingDisabled: true,
      viewportShowExpand: false, viewportShowSelectionMode: false, viewportShowScreenshotControls: false,
      viewportShowAnimation: false, allowMajorPerformanceCaveat: true });
  }
  // Mol* may finish mounting its UI after logging a failed WebGL initialization.
  // Do not mistake that UI shell for a successfully initialized 3D canvas.
  if (!viewer.plugin.canvas3d) throw new Error('WebGL rendering context unavailable');
  const url = URL.createObjectURL(new Blob([bytes], { type: 'text/plain' }));
  try {
    await viewer.loadMvsData(JSON.stringify(scene(url, sets, atomic, data.surface, data.selection)), 'mvsj', { extensions: [] });
    if (data.reset) viewer.plugin.managers.camera.reset({ durationMs: 0 });
  } finally {
    URL.revokeObjectURL(url);
  }
  const actual = viewer.plugin.managers.structure.hierarchy.current.structures;
  if (!viewer.plugin.canvas3d || actual.length !== 1 || !actual[0].cell.obj?.data
      || !same(renderedSerials(actual[0].cell.obj.data), sorted(expected))) {
    throw new Error('Mol* did not load the complete verified atom set');
  }
  const components = actual[0].components.flatMap(ref => ref.cell.obj?.data ? [renderedSerials(ref.cell.obj.data)] : []);
  for (const values of [...Object.values(sets), data.selection]) {
    if (!values.length) continue;
    const ordered = sorted(values);
    const index = components.findIndex(candidate => same(candidate, ordered));
    if (index < 0) throw new Error('Mol* annotation selection did not resolve');
    components.splice(index, 1);
  }
}

window.addEventListener('message', async event => {
  if (!event.isTrusted || parent === window || event.source !== parent || event.origin !== parentOrigin
      || event.ports.length !== 1) return;
  const reply = event.ports[0];
  const data = event.data;
  if (busy || !validRequest(data)) {
    reply.postMessage({ protocol, status: 'rejected' });
    reply.close();
    return;
  }
  busy = true;
  const correlation = { protocol, channel, request: data.request, sequence: data.sequence, frame: data.frame, sha256: data.sha256 };
  try {
    const digest = await crypto.subtle.digest('SHA-256', data.bytes);
    const hex = [...new Uint8Array(digest)].map(value => value.toString(16).padStart(2, '0')).join('');
    if (hex !== data.sha256) {
      reply.postMessage({ ...correlation, status: 'rejected' });
      return;
    }
    lastSequence = data.sequence;
    await draw(data);
    seenFrames.set(data.frame, data.sha256);
    reply.postMessage({ ...correlation, status: 'rendered' });
  } catch (error) {
    console.warn('DREAMM molecule renderer:', error.message);
    const reason = /webgl|gpu|(?:failed|could not) to create.*context/i.test(String(error.message)) ? 'webgl_unavailable' : 'renderer_failed';
    reply.postMessage({ ...correlation, status: 'unavailable', reason });
  } finally {
    busy = false;
    reply.close();
  }
});

if (parent !== window && /^[a-f0-9]{32}$/.test(channel)) parent.postMessage({ type: 'ready', protocol, channel }, parentOrigin);
