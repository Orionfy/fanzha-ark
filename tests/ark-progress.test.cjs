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
  p.record('assessment','self',{correct:5,total:6});
  p.record('knowledge','k1',{correct:1,total:2});
  p.record('knowledge','k2',{correct:3,total:3});
  p.record('knowledge','k2',{correct:3,total:3});
  p.record('battle','x'); p.record('theater','y'); p.record('soup','z');
  const reloaded=create(store), s=reloaded.summary();
  assert.equal(s.trainings,5);
  assert.equal(s.coverage,4);
  assert.equal(s.accuracy,80);
  assert.equal(s.gradedQuestions,5);
  assert.equal(s.assessment.correct,5);
  assert.ok(reloaded.clear());
  assert.equal(p.summary().trainings,0);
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
