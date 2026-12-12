// Polling behavior only; no server or scientific execution.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const source=fs.readFileSync(new URL('../public/assets/app.js',import.meta.url),'utf8');
for(const mode of ['M1','M2','M3','M4','M5']){
 for(const [state,ready,redirect] of [['succeeded',true,true],['succeeded',false,false],['failed',false,false],['cancelled',false,false]]){
  const callbacks=[],navigation=[],nodes=new Map();
  const result={href:'https://example.test/jobs/'+'a'.repeat(32)+'/results',hidden:true};
  const card={dataset:{status:'/jobs/'+'a'.repeat(32)+'/status'},querySelector:selector=>{
   if(selector==='[data-results]')return result;
   if(!nodes.has(selector))nodes.set(selector,{textContent:'',replaceChildren(){}});
   return nodes.get(selector);
  }};
  vm.runInNewContext(source,{document:{querySelector:s=>s==='[data-status]'?card:null,querySelectorAll:()=>[],createElement:()=>({})},
   window:{location:{replace:url=>navigation.push(url)}},setTimeout:cb=>callbacks.push(cb),AbortSignal:{timeout:()=>({})},
   fetch:async()=>({ok:true,status:200,json:async()=>({mode,state,results_ready:ready,queue_position:null,elapsed_seconds:1,warnings:[]})})});
  await callbacks.shift()();
  assert.equal(navigation.length,redirect?1:0);
  assert.equal(callbacks.length,state==='succeeded'&&!ready?1:0);
  assert.equal(result.hidden,!redirect);
 }
}
const input={dataset:{uploadLimit:'100000000'},files:[{size:100000000}],addEventListener(_,cb){this.change=cb;},setCustomValidity(text){this.validity=text;}};
vm.runInNewContext(source,{document:{querySelector:()=>null,querySelectorAll:s=>s==='[data-upload-limit]'?[input]:[]}});
input.change();assert.equal(input.validity,'');input.files[0].size++;input.change();assert.match(input.validity,/100 MB/);
console.log('PASS: all five modes redirect only with published results; failures stop polling; frontend accepts 100 MB and rejects +1 byte.');
const pdb={value:'3ΗΙΖ',addEventListener(_,cb){this.input=cb;},setCustomValidity(text){this.validity=text;}};
vm.runInNewContext(source,{document:{querySelector:()=>null,querySelectorAll:s=>s==='input[name="structure_id"]'?[pdb]:[]}});
pdb.input();assert.match(pdb.validity,/non-English/);pdb.value='3HIZ';pdb.input();assert.equal(pdb.validity,'');
