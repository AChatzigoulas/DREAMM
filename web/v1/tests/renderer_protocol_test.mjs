// Lightweight transport validation only; real Mol* rendering is browser-tested.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import { webcrypto } from 'node:crypto';
const channel = 'c'.repeat(32), origin = 'https://dreamm.example';
const parent = { postMessage() {} }, listeners = {};
const context = vm.createContext({ ArrayBuffer, URL, crypto: webcrypto, console,
  parent, location: { href: origin + '/molecular-frame' },
  window: { addEventListener(type, handler) { listeners[type] = handler; } },
  document: { querySelector() { return { content: channel }; } },
});
vm.runInContext(fs.readFileSync(new URL('../public/assets/viewer-frame.js', import.meta.url), 'utf8'), context);
const make = change => ({ type: 'render', protocol: 'dreamm-molecule/2', channel,
  request: 'a'.repeat(32), sequence: 1, frame: 'frame-00', sha256: 'b'.repeat(64),
  bytes: new ArrayBuffer(1), expected: [1, 2], sets: { reference: [1], pocket: [], interface: [] },
  atomic: false, surface: false, selection: [2], reset: false, ...change });
const valid = value => { context.payload = value; return vm.runInContext('validRequest(payload)', context); };
assert.equal(valid(make()), true);
for (const change of [
  { channel: 'd'.repeat(32) }, { protocol: 'dreamm-molecule/1' }, { frame: 'frame-51' },
  { request: '../bad' }, { sequence: 0 }, { sequence: 1.5 }, { sha256: 'x'.repeat(64) },
  { bytes: new ArrayBuffer(10_000_001) }, { expected: [1, 1] }, { expected: [2, 1] },
  { expected: new Array(1) }, { selection: [3] }, { selection: [2, 2] }, { selection: [0] },
  { surface: 'true' }, { reset: 1 }, { url: '/private' },
  { sets: { reference: [1], pocket: [1], interface: [] } },
  { sets: { reference: [3], pocket: [], interface: [] } },
  { sets: { reference: [1], pocket: [], interface: [], extra: [] } },
]) assert.equal(valid(make(change)), false, JSON.stringify(change));
vm.runInContext('lastSequence = 1', context);
assert.equal(valid(make()), false);
assert.equal(valid(make({ sequence: 2 })), true);
vm.runInContext("seenFrames.set('frame-00', 'd'.repeat(64))", context);
assert.equal(valid(make({ sequence: 2 })), false);
const replies = [], port = { postMessage(value) { replies.push(value); }, close() {} };
for (const event of [
  { isTrusted: false, source: parent, origin },
  { isTrusted: true, source: {}, origin },
  { isTrusted: true, source: parent, origin: 'https://other.example' },
]) await listeners.message({ ...event, ports: [port], data: make() });
assert.equal(replies.length, 0);
await listeners.message({ isTrusted: true, source: parent, origin, ports: [port], data: make({ channel: '0'.repeat(32) }) });
assert.equal(replies.pop().status, 'rejected');
const atomicScene=vm.runInContext("scene('blob:test', {reference:[1],pocket:[2],interface:[]}, true, false, [])",context);
const base=atomicScene.root.children[1].children[0].children[0].children[0].children[0];
assert.equal(base.params.type,'ball_and_stick');
assert(base.children.some(c=>c.kind==='color'&&c.params.color==='#ecac53'&&c.params.selector?.[0].atom_id===1));
assert(base.children.some(c=>c.kind==='color'&&c.params.color==='#55d5d0'&&c.params.selector?.[0].atom_id===2));
console.log('PASS: valid envelope; 20 invalid envelopes; replay/digest identity; three unexpected senders; rejected wrong channel');
