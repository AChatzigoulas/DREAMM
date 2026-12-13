// Only the changed concurrent-stage display; no scientific or server execution.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const source=fs.readFileSync(new URL('../public/assets/app.js',import.meta.url),'utf8');
const css=fs.readFileSync(new URL('../public/assets/style.css',import.meta.url),'utf8');
const main='Conservation — HHblits search',descriptors='ProtDCal — Descriptor calculation';
for(const remaining of [main,descriptors]){
 const callbacks=[],nodes=new Map(),stages=[main+'\n'+descriptors,remaining];
 const card={dataset:{status:'/jobs/'+'a'.repeat(32)+'/status'},querySelector:selector=>{
  if(!nodes.has(selector))nodes.set(selector,{textContent:'',replaceChildren(){}});
  return nodes.get(selector);
 }};
 vm.runInNewContext(source,{document:{querySelector:s=>s==='[data-status]'?card:null,querySelectorAll:()=>[],createElement:()=>({})},
  window:{location:{replace(){throw Error('Running jobs must not redirect');}}},setTimeout:cb=>callbacks.push(cb),AbortSignal:{timeout:()=>({})},
  fetch:async()=>({ok:true,status:200,json:async()=>({state:'running',stage:stages.shift(),queue_position:null,elapsed_seconds:1,warnings:[]})})});
 await callbacks.shift()();assert.equal(nodes.get('[data-stage]').textContent,main+'\n'+descriptors);
 await callbacks.shift()();assert.equal(nodes.get('[data-stage]').textContent,remaining);
 assert.equal(callbacks.length,1);
}
assert.match(css,/\[data-stage\]\s*\{\s*white-space:\s*pre-line;/);
console.log('PASS: concurrent stages render on separate lines; either finished stage disappears at the next existing poll.');
