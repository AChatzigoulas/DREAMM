'use strict';

const panel = document.querySelector('[data-molecular]');
if (panel) startMolecularViewer(panel);

async function startMolecularViewer(panel) {
  const base = panel.dataset.base;
  const frameInput = panel.querySelector('[data-frame]');
  const pocketInput = panel.querySelector('[data-pocket]');
  const message = panel.querySelector('[data-view-message]');
  const detail = panel.querySelector('[data-pocket-detail]');
  const canvasHost = panel.querySelector('[data-webgl]');
  const fallback = panel.querySelector('[data-fallback]');
  const atomToggle = panel.querySelector('[data-representation]');
  const clear = panel.querySelector('[data-clear-site]');
  const reset = panel.querySelector('[data-reset-view]');
  const surfaceInput = panel.querySelector('[data-surface]');
  const retry = panel.querySelector('[data-retry-view]');
  const clearResidue = panel.querySelector('[data-clear-residue]');
  const residueDetail = panel.querySelector('[data-residue-detail]');
  const siteBox = document.querySelector('[data-ranked-sites]');
  const siteList = siteBox.querySelector('[data-site-list]');
  const byId = new Map();
  const frames = new Map();
  const sites = new Map();
  const selectedMembrane = new Set();
  const residueKey = item => JSON.stringify([item.chain, item.residue, item.insertion, item.amino_acid]);
  let rendererReady, rendererChannel, frame, rawFrame, site, pocket, residue, atomic = false;
  let serial = 0, drawing = Promise.resolve(), resetCamera = false;
  let rendererSequence = 0;
  const protocol = 'dreamm-molecule/2';
  const exactKeys = (value, keys) => value && typeof value === 'object' && !Array.isArray(value)
    && Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value, key));
  const rendererError = code => Object.assign(new Error(code), { code });

  const okId = value => typeof value === 'string' && /^[a-z0-9-]{1,64}$/.test(value);
  const uniq = values => [...new Set(values)];
  const sameList = (a, b) => a.length === b.length && a.every((v, i) => v === b[i]);
  const numbers = values => {
    if (!Array.isArray(values) || values.some(value => !Number.isInteger(value) || value < 1 || value > 99999)) {
      throw new Error('Invalid atom serial');
    }
    return values;
  };
  const str = (value, max = 120) => {
    if (typeof value !== 'string' || value.length > max) throw new Error('Invalid display label');
    return value;
  };
  const fetchResult = async (url, limit) => {
    const reply = await fetch(url, { cache: 'no-store', redirect: 'error', signal: AbortSignal.timeout(25000) });
    if (!reply.ok || Number(reply.headers.get('Content-Length')) > limit) throw new Error('Result unavailable');
    const bytes = await reply.arrayBuffer();
    if (bytes.byteLength > limit) throw new Error('Result exceeds viewer limit');
    return bytes;
  };
  const sha = async bytes => Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)),
    x => x.toString(16).padStart(2, '0')).join('');
  const option = (value, label) => new Option(label, value);

  function validateMap(map) {
    if (map.schema !== 'dreamm-viewer/1' || !Array.isArray(map.frames) || !map.frames.length
        || map.frames.length > 51 || !Array.isArray(map.sites)) throw new Error('Unsupported viewer receipt');
    const manifestFrames = Array.from(frameInput.options, row => row.value);
    for (const [index, current] of map.frames.entries()) {
      if (current.id !== `frame-${String(index).padStart(2, '0')}` || current.index !== index
          || !/^[a-f0-9]{64}$/.test(current.sha256)
          || !Number.isInteger(current.atom_count) || current.atom_count < 1 || current.atom_count > 99999
          || !Array.isArray(current.membrane) || !Array.isArray(current.pockets)) throw new Error('Invalid frame receipt');
      str(current.name);
      const residues = new Map();
      for (const item of current.membrane) {
        if (!/^r_[a-f0-9]{64}$/.test(item.uid) || residues.has(item.uid) || !numbers(item.atoms).length) {
          throw new Error('Invalid membrane correspondence');
        }
        for (const field of ['chain', 'residue', 'insertion', 'amino_acid', 'terminal_flag']) str(item[field], 12);
        residues.set(item.uid, item);
      }
      const pockets = new Map();
      for (const item of current.pockets) {
        if (!okId(item.id) || pockets.has(item.id) || !Number.isInteger(item.rank) || item.rank < 1
            || !numbers(item.atoms).length || !Array.isArray(item.interface_uids)
            || item.interface_uids.some(uid => !residues.has(uid))) throw new Error('Invalid pocket correspondence');
        str(item.score, 50); str(item.probability, 50);
        pockets.set(item.id, item);
      }
      if (byId.has(current.id) || frames.has(current.name)) throw new Error('Duplicate frame');
      byId.set(current.id, { ...current, residues, pockets });
      frames.set(current.name, current.id);
    }
    if (!sameList([...byId.keys()], manifestFrames)) throw new Error('Frame manifest and viewer receipt differ');
    for (const row of map.sites) {
      if (!okId(row.id) || sites.has(row.id) || !Number.isInteger(row.rank) || row.rank < 1
          || row.denominator !== map.frames.length || !Array.isArray(row.members) || !row.members.length) {
        throw new Error('Invalid site receipt');
      }
      const members = new Map();
      for (const entry of row.members) {
        const model = byId.get(manifestFrames[entry.frame]);
        if (!model?.pockets.has(entry.pocket)) throw new Error('Unknown site pocket');
        if (!members.has(model.id)) members.set(model.id, []);
        members.get(model.id).push(entry.pocket);
      }
      if (members.size !== row.frames) throw new Error('Site occurrence receipt differs');
      sites.set(row.id, { ...row, members });
    }
  }

  function setSite(id) {
    const target = sites.get(id);
    if (!target) return;
    site = target;
    residue = null;
    if (!site.members.has(frameInput.value)) frameInput.value = site.members.keys().next().value;
    pocket = '';
    queueDraw();
  }

  function setPocket(id, frameName) {
    const model = byId.get(frames.get(frameName));
    const target = model && [...model.pockets.values()].find(p => String(p.rank) === id);
    if (!target) return;
    site = null;
    residue = null;
    frameInput.value = model.id;
    pocket = target.id;
    queueDraw();
  }

  function shortlist() {
    if (!sites.size) return;
    for (const row of sites.values()) {
      const li = document.createElement('li');
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'site-choice';
      button.dataset.selectSite = row.id;
      button.setAttribute('aria-pressed', 'false');
      const title = document.createElement('strong');
      title.textContent = `Site ${row.rank}`;
      const metrics = document.createElement('span');
      metrics.textContent = `${row.frames} / ${row.denominator} frames · highest P2Rank score ${str(row.score, 50)}`;
      button.append(title, metrics);
      li.append(button);
      siteList.append(li);
    }
    siteBox.hidden = false;
  }

  function modelAtoms(raw, model) {
    const atoms = new Map();
    let models = 0;
    for (const line of raw.split(/\r\n|\r|\n/)) {
      if (line.startsWith('MODEL ')) ++models;
      if (!(line.startsWith('ATOM  ') || line.startsWith('HETATM'))) continue;
      if (line.length < 54) throw new Error('Malformed PDB atom');
      const id = Number(line.slice(6, 11));
      const xyz = [30, 38, 46].map(pos => Number(line.slice(pos, pos + 8)));
      if (!Number.isInteger(id) || id < 1 || id > 99999 || atoms.has(id) || !xyz.every(Number.isFinite)) {
        throw new Error('Ambiguous PDB atom identity');
      }
      atoms.set(id, { chain: line.slice(21, 22), name: line.slice(12, 16).trim(), xyz });
    }
    if (models > 1 || atoms.size !== model.atom_count) throw new Error('Expected one complete frame');
    const annotated = [...model.residues.values(), ...model.pockets.values()];
    if (annotated.some(item => item.atoms.some(id => !atoms.has(id)))) throw new Error('Annotation names an absent atom');
    return atoms;
  }

  function highlights(model, selected) {
    const associated = uniq(selected.flatMap(row => row.interface_uids))
      .filter(uid => selectedMembrane.has(residueKey(model.residues.get(uid))))
      .flatMap(uid => model.residues.get(uid).atoms);
    const interfaceSet = new Set(associated);
    const pocketAtoms = uniq(selected.flatMap(row => row.atoms)).filter(id => !interfaceSet.has(id));
    const pocketSet = new Set(pocketAtoms);
    return {
      reference: uniq([...model.residues.values()].filter(row => selectedMembrane.has(residueKey(row)))
        .flatMap(row => row.atoms)).filter(id => !interfaceSet.has(id) && !pocketSet.has(id)),
      pocket: pocketAtoms, interface: associated,
    };
  }

  const colors = { reference: '#ecac53', pocket: '#55d5d0', interface: '#ee78ad' };
  function drawInFrame(model, sets) {
    rendererReady ??= new Promise((resolve, reject) => {
      rendererChannel = crypto.randomUUID().replaceAll('-', '');
      const bootChannel = rendererChannel;
      const receive = event => {
        if (!event.isTrusted || event.source !== canvasHost.contentWindow || event.origin !== 'null'
            || !exactKeys(event.data, ['type', 'protocol', 'channel'])
            || event.data.type !== 'ready' || event.data.protocol !== protocol
            || event.data.channel !== bootChannel) return;
        window.removeEventListener('message', receive);
        clearTimeout(timer);
        resolve();
      };
      const timer = setTimeout(() => {
        window.removeEventListener('message', receive);
        reject(rendererError('renderer_startup_timeout'));
      }, 90000);
      window.addEventListener('message', receive);
      canvasHost.src = `/molecular-frame?channel=${bootChannel}`;
    });
    return rendererReady.then(() => new Promise((resolve, reject) => {
      const channel = new MessageChannel();
      const correlation = { protocol, channel: rendererChannel, request: crypto.randomUUID().replaceAll('-', ''),
        sequence: ++rendererSequence, frame: model.id, sha256: model.sha256 };
      const finish = reason => {
        channel.port1.close();
        clearTimeout(timer);
        if (!reason) resolve();
        else reject(rendererError(reason));
      };
      const timer = setTimeout(() => finish('renderer_render_timeout'), 60000);
      channel.port1.onmessage = event => {
        const reply = event.data;
        const keys = [...Object.keys(correlation), 'status', ...(reply?.status === 'unavailable' ? ['reason'] : [])];
        if (!exactKeys(reply, keys) || !Object.keys(correlation).every(key => reply[key] === correlation[key])) {
          finish('renderer_invalid_reply');
        } else if (reply.status === 'rendered') finish();
        else finish(reply.status === 'unavailable' && reply.reason === 'webgl_unavailable'
          ? 'webgl_unavailable' : 'renderer_failed');
      };
      const sort = ids => [...ids].sort((a, b) => a - b);
      canvasHost.contentWindow.postMessage({ type: 'render', ...correlation, bytes: rawFrame.bytes,
        expected: sort(rawFrame.atoms.keys()), sets: Object.fromEntries(Object.entries(sets).map(([k, v]) => [k, sort(v)])),
        atomic, surface: surfaceInput.checked, selection: sort(model.residues.get(residue)?.atoms ?? []),
        reset: resetCamera }, '*', [channel.port2]);
    }));
  }

  function residueControls(model) {
    if (!model.residues.has(residue)) residue = null;
    clearResidue.hidden = !residue;
    const selected = model.residues.get(residue);
    residueDetail.textContent = selected
      ? `${selected.amino_acid} · chain ${selected.chain.trim() || '(blank)'} · residue ${selected.residue}${selected.insertion}` : '';
    for (const button of document.querySelectorAll('[data-select-residue]')) {
      button.setAttribute('aria-pressed', String(button.dataset.selectResidue === residue));
    }
    for (const input of document.querySelectorAll('[data-membrane-choice]')) {
      input.checked = selectedMembrane.has(input.dataset.membraneChoice);
    }
  }

  function connectResidueTable() {
    const table = document.querySelector('[data-membrane-table] table');
    if (!table) return;
    const columns = [...table.querySelectorAll('thead th')].map(cell => cell.dataset.column);
    const chain = columns.indexOf('chain'), number = columns.indexOf('resnum'), amino = columns.indexOf('Amino acid');
    const insertion = columns.indexOf('insertion_code');
    if (chain < 0 || number < 0 || amino < 0) return;
    const reference = byId.values().next().value;
    for (const item of reference.residues.values()) selectedMembrane.add(residueKey(item));
    const heading = document.createElement('th'); heading.scope = 'col'; heading.textContent = 'Highlight';
    table.tHead.rows[0].prepend(heading);
    for (const row of table.tBodies[0].rows) {
      const cells = row.cells;
      const label = cells[number].textContent.trim() + (insertion >= 0 ? cells[insertion].textContent.trim() : '');
      const matches = [...reference.residues.values()].filter(item => item.chain.trim() === cells[chain].textContent.trim()
        && `${item.residue}${item.insertion}` === label
        && item.amino_acid === cells[amino].textContent.trim());
      if (matches.length !== 1) continue; // Never guess a missing or ambiguous identity.
      const input = document.createElement('input'); input.type = 'checkbox'; input.checked = true;
      input.dataset.membraneChoice = residueKey(matches[0]);
      input.setAttribute('aria-label', `Highlight ${matches[0].amino_acid} ${matches[0].chain || 'blank chain'} ${matches[0].residue}${matches[0].insertion}`);
      const button = document.createElement('button');
      button.type = 'button'; button.className = 'text-button';
      button.dataset.selectResidue = matches[0].uid;
      button.setAttribute('aria-pressed', 'false');
      button.setAttribute('aria-label', `Show ${matches[0].amino_acid} ${matches[0].chain || 'blank chain'} ${matches[0].residue}${matches[0].insertion} in structure`);
      button.textContent = cells[number].textContent;
      cells[number].replaceChildren(button);
      row.insertCell(0).append(input);
    }
    document.querySelector('[data-predicted-controls]').hidden = false;
    document.querySelector('[data-select-predicted]').addEventListener('click', () => {
      for (const item of reference.residues.values()) selectedMembrane.add(residueKey(item));
      queueDraw();
    });
    document.querySelector('[data-deselect-predicted]').addEventListener('click', () => {
      selectedMembrane.clear(); residue = null; queueDraw();
    });
    table.addEventListener('change', event => {
      const input = event.target.closest('[data-membrane-choice]');
      if (!input) return;
      if (input.checked) selectedMembrane.add(input.dataset.membraneChoice);
      else {
        selectedMembrane.delete(input.dataset.membraneChoice);
        if (residue && residueKey(byId.get(frameInput.value).residues.get(residue)) === input.dataset.membraneChoice) residue = null;
      }
      queueDraw();
    });
  }

  function fallbackTrace(atoms, sets) {
    const svg = fallback.querySelector('svg');
    const add = (name, values) => {
      const node = document.createElementNS('http://www.w3.org/2000/svg', name);
      for (const [key, value] of Object.entries(values)) node.setAttribute(key, value);
      return node;
    };
    const colored = new Map(Object.entries(sets).flatMap(([key, ids]) => ids.map(id => [id, colors[key]])));
    const all = [...atoms.entries()].map(([id, a]) => ({ ...a, id, x: .83 * a.xyz[0] + .55 * a.xyz[2],
      y: .92 * a.xyz[1] - .37 * a.xyz[2] }));
    const trace = all.filter(a => a.name === 'CA');
    if (!trace.length) return;
    const xs = trace.map(a => a.x), ys = trace.map(a => a.y);
    const x0 = Math.min(...xs), y0 = Math.min(...ys);
    const w = Math.max(...xs) - x0, h = Math.max(...ys) - y0;
    const scale = Math.min(494 / (w || 1), 254 / (h || 1));
    const xy = a => [270 + (a.x - x0 - w / 2) * scale, 150 - (a.y - y0 - h / 2) * scale];
    const nodes = [];
    trace.forEach((a, i) => {
      if (!i || a.chain !== trace[i - 1].chain) return;
      const [x1, y1] = xy(trace[i - 1]), [x2, y2] = xy(a);
      nodes.push(add('line', { x1, x2, y1, y2, stroke: '#8dbdbf', 'stroke-width': 1.6 }));
    });
    for (const a of all) {
      if (!colored.has(a.id)) continue;
      const [cx, cy] = xy(a);
      nodes.push(add('circle', { cx, cy, r: 2, fill: colored.get(a.id) }));
    }
    svg.replaceChildren(...nodes);
  }

  function selectedPockets(model) {
    if (site) return (site.members.get(model.id) ?? []).map(id => model.pockets.get(id));
    return pocket && model.pockets.has(pocket) ? [model.pockets.get(pocket)] : [];
  }

  function controls(model) {
    const selected = selectedPockets(model);
    const items = [...model.pockets.values()].map(p => option(p.id,
      `Pocket ${p.rank}${p.interface_uids.length ? ' · interface' : ''}`));
    pocketInput.replaceChildren(option('', 'None selected'), ...items);
    pocketInput.value = selected.length === 1 ? selected[0].id : '';
    panel.querySelector('[data-pocket-control]').hidden = !model.pockets.size;
    panel.querySelector('[data-frame-download]').href = `${base}/files/${model.id}`;
    clear.hidden = !site && !pocket;
    for (const button of document.querySelectorAll('[data-select-site]')) {
      button.setAttribute('aria-pressed', String(button.dataset.selectSite === site?.id));
    }
    const results = selected.map(row => {
      const names = row.interface_uids.map(uid => {
        const loc = model.residues.get(uid);
        return `${loc.chain || 'blank chain'} ${loc.residue}${loc.insertion}`;
      });
      return `Pocket ${row.rank} · P2Rank score ${row.score} · model probability ${row.probability}`
        + (names.length ? ` · associated residues ${names.join(', ')}` : ' · no published membrane association');
    });
    detail.textContent = (site ? `Site ${site.rank} · ${site.frames}/${site.denominator} frames. ` : '')
      + (results.length ? results.join(' | ') : site ? 'This site is absent in this frame.' : '');
    return selected;
  }

  async function draw(ticket) {
    const model = byId.get(frameInput.value);
    const selected = controls(model);
    const sets = highlights(model, selected);
    residueControls(model);
    message.textContent = byId.size === 1 ? 'Loading the interactive 3D structure…' : `Loading conformation ${model.index}…`;
    panel.dataset.viewerState = 'loading';
    retry.hidden = true;
    fallback.hidden = true;
    canvasHost.hidden = false;
    if (model.id !== frame?.id) {
      const bytes = await fetchResult(`${base}/structure/${model.id}`, 10_000_000);
      if (await sha(bytes) !== model.sha256) throw new Error('Frame fingerprint differs from the viewer receipt');
      const raw = new TextDecoder('utf-8', { fatal: true }).decode(bytes);
      rawFrame = { bytes, atoms: modelAtoms(raw, model) };
      frame = model;
    }
    if (ticket !== serial) return;
    let failure;
    try {
      await drawInFrame(model, sets);
    } catch (error) {
      failure = error.code ?? 'renderer_failed';
      console.warn('DREAMM molecule renderer:', failure);
    }
    if (ticket !== serial) return;
    resetCamera = false;
    canvasHost.hidden = Boolean(failure);
    retry.hidden = !failure;
    panel.dataset.viewerError = failure ?? '';
    if (failure === 'webgl_unavailable') {
      fallback.hidden = false; fallbackTrace(rawFrame.atoms, sets);
    }
    panel.dataset.viewerState = failure === 'webgl_unavailable' ? 'fallback' : failure ? 'error' : 'molstar';
    panel.dataset.renderedFrame = model.id;
    panel.dataset.renderedStyle = atomic ? 'atomic' : 'cartoon';
    panel.dataset.renderedAtoms = String(model.atom_count);
    panel.dataset.selectedPockets = selected.map(row => row.id).join(' ');
    panel.dataset.referenceAtoms = String(sets.reference.length);
    panel.dataset.pocketAtoms = String(sets.pocket.length);
    panel.dataset.interfaceAtoms = String(sets.interface.length);
    panel.dataset.selectedResidue = residue ?? '';
    panel.dataset.renderedSurface = String(surfaceInput.checked);
    message.textContent = failure === 'webgl_unavailable'
      ? 'This browser could not initialize WebGL. A 2D Cα projection is shown; try another WebGL-capable browser for interactive 3D.'
      : failure ? 'The 3D viewer could not finish loading. Retry the viewer; structure downloads and scientific tables remain available.'
      : (byId.size > 1 ? `Conformation ${model.index} · ` : '') + `${model.atom_count.toLocaleString()} atoms · Interactive Mol* 3D structure.`;
  }

  function queueDraw() {
    const ticket = ++serial;
    drawing = drawing.then(async () => {
      if (ticket === serial) await draw(ticket);
    }).catch(() => {
      if (ticket !== serial) return;
      canvasHost.hidden = true;
      fallback.hidden = true;
      retry.hidden = false;
      panel.dataset.viewerState = 'unavailable';
      message.textContent = 'This frame could not be verified for visualization. Its protected export and the result tables are below.';
    });
  }

  try {
    if (!/^\/(?:admin\/)?jobs\/[a-f0-9]{32}$/.test(base)) throw new Error('Invalid result route');
    const bytes = await fetchResult(`${base}/viewer-map`, 8 * 1024 * 1024);
    validateMap(JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(bytes)));
    shortlist();
    connectResidueTable();
    frameInput.addEventListener('change', () => { pocket = ''; residue = null; queueDraw(); });
    pocketInput.addEventListener('change', () => { site = null; residue = null; pocket = pocketInput.value; queueDraw(); });
    clear.addEventListener('click', () => { site = null; pocket = ''; queueDraw(); });
    clearResidue.addEventListener('click', () => { residue = null; queueDraw(); });
    reset.addEventListener('click', () => { resetCamera = true; queueDraw(); });
    surfaceInput.addEventListener('change', queueDraw);
    retry.addEventListener('click', () => { rendererReady = undefined; rendererSequence = 0; queueDraw(); });
    atomToggle.addEventListener('click', () => {
      atomic = !atomic;
      atomToggle.setAttribute('aria-pressed', String(atomic));
      atomToggle.textContent = atomic ? 'Show cartoon' : 'Show atomic detail';
      queueDraw();
    });
    document.addEventListener('click', event => {
      const button = event.target.closest('[data-select-site], [data-select-pocket], [data-select-residue]');
      if (!button) return;
      if (button.dataset.selectResidue) {
        if (!byId.get(frameInput.value).residues.has(button.dataset.selectResidue)) return;
        selectedMembrane.add(residueKey(byId.get(frameInput.value).residues.get(button.dataset.selectResidue)));
        residue = button.dataset.selectResidue; queueDraw();
      } else if (button.dataset.selectSite) setSite(button.dataset.selectSite);
      else setPocket(button.dataset.selectPocket, button.dataset.pocketFrame);
      if (button.closest('.data-card')) {
        document.getElementById('viewer-title').focus({ preventScroll: true });
        document.getElementById('viewer-title').scrollIntoView({ block: 'start' });
      }
    });
    queueDraw();
  } catch {
    panel.dataset.viewerState = 'unavailable';
    canvasHost.hidden = true;
    message.textContent = 'The verified viewer map is unavailable. Use the scientific tables and structure downloads below.';
  }
}
