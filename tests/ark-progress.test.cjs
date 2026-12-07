const {test} = require('node:test');
const assert = require('node:assert/strict');
const create = require('../shared/ark-progress.js');
const vm = require('node:vm');
const {readFileSync}=require('node:fs');
function memory(){
  const items = new Map();
  return {getItem:k=>items.get(k)??null,setItem:(k,v)=>items.set(k,v),removeItem:k=>items.delete(k)};
}
test('actual completed sessions only, scoped accuracy and dedupe across reload', () => {
  const store=memory(), p=create(store);
  assert.equal(p.summary().accuracy,null);
  assert.equal(p.record('unknown','x'),false);
  assert.equal(p.record('assessment','self',{correct:5,total:6}),false);
  p.record('knowledge','k1',{correct:1,total:2});
  p.record('knowledge','k2',{correct:3,total:3});
  p.record('knowledge','k2',{correct:3,total:3});
  p.record('battle','x'); p.record('theater','y'); p.record('soup','z');
  const reloaded=create(store), s=reloaded.summary();
  assert.equal(s.trainings,5);
  assert.equal(s.coverage,4);
  assert.equal(s.accuracy,80);
  assert.equal(s.gradedQuestions,5);
  assert.equal('assessment' in s,false);
  assert.ok(s.recent.every(e=>e.kind!=='assessment'));
  assert.ok(reloaded.clear());
  assert.equal(p.summary().trainings,0);
});
test('legacy assessment scores are ignored without deleting them or disrupting other practice',()=> {
  const store = memory();
  const key = 'fanzha-ark.local-practice.v1';
  const legacy = {kind:'assessment',id:'old',at:1700000000000,correct:6,total:6};
  store.setItem(key,JSON.stringify({events:[{kind:'knowledge',id:'k',at:1600000000000,correct:2,total:3},legacy]}));
  const p=create(store);
  const before = store.getItem(key);
  assert.equal(p.record('assessment','new',{correct:4,total:6}),false);
  assert.equal(store.getItem(key),before);
  assert.equal(p.summary().accuracy,67);
  assert.deepEqual(p.summary().recent.map(x=>x.kind),['knowledge']);
  assert.ok(p.record('soup','new-soup'));
  assert.deepEqual(JSON.parse(store.getItem(key)).events[1],legacy);
  assert.equal(create(store).summary().trainings,2);
});
test('storage denial and malformed contents are safe',()=>{
   const p=create({getItem:()=>'{',setItem:()=>{throw Error('denied');}});
   assert.equal(p.record('assessment','x',{correct:4,total:6}),false);
   assert.equal(p.summary().accuracy,null);
});
test('deployed front end never defaults to a user’s loopback address',()=>{
 const source=readFileSync(require.resolve('../shared/ark-api-config.js'),'utf-8');
 for(const [hostname,protocol,expected] of [
  ['orionfy.github.io','https:',''], ['127.0.0.1','http:','http://127.0.0.1:8000'], ['localhost','https:','']
 ]){
   const window={location:{hostname,protocol}};
   vm.runInNewContext(source,{window});
   assert.equal(window.ArkApiBase,expected);
 }
});
test('six-question form shows immediate result and never writes or sends it',()=>{
  const elements=new Map(), listeners=new Map();
  function node(){
    return {
      hidden:false,open:false,children:[],textContent:'',
      append(...kids){this.children.push(...kids);},
      replaceChildren(...kids){this.children=kids;},
      showModal(){this.open=true;},close(){this.open=false;},
      focus(){},reset(){},
      addEventListener(evt,cb){listeners.set(this.id+':'+evt,cb);}
    };
  }
  const get=id=>{
    if(!elements.has(id)) elements.set(id,{...node(),id});
    return elements.get(id);
  };
  const mockDoc={getElementById:get,createElement:node,createTextNode:x=>x};
  const mockWindow={addEventListener(){}};
  const select=[1,0,2,0,1,0];
  const api={summary:()=>({trainings:1,coverage:1,accuracy:67,gradedQuestions:3,recent:[]}),record(){assert.fail('assessment saved');},clear(){assert.fail('storage cleared');}};
  const ctx={document:mockDoc,window:mockWindow,ArkProgress:api,
     fetch(){assert.fail('assessment uploaded');},
     FormData:class {get(key){return String(select[Number(key.slice(1))]);}}};
  vm.runInNewContext(readFileSync(require.resolve('../shared/ark-midterm.js'),'utf-8'),ctx);
  assert.equal(get('ark-check-items').children.length,6);
  listeners.get('ark-check-form:submit')({preventDefault(){}});
  assert.equal(get('ark-check-mark').textContent,'答对 5 / 6 题');
  assert.equal(get('ark-check-advice').children.length,1);
  assert.equal(get('ark-check-result').hidden,false);
  listeners.get('ark-check-retry:click')();
  assert.equal(get('ark-check-result').hidden,true);
  assert.equal(get('ark-check-mark').textContent,'');
});
