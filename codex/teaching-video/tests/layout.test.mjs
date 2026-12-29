import assert from 'node:assert/strict'
import {Layout} from '../scripts/layout.mjs'
function trial(dx) {
 const qa=new Layout(1280,720,25,101,6)
 for(let f=0;f<=100;f++){
   qa.begin(f)
   qa.box('model','art',0,0,50+(f===47?50:0),20,{a:2,b:0,c:0,d:2,e:dx,f:200})
   qa.box('formula','text',210,220,80,22)
 }
 return qa.finish()
}
assert.deepEqual(trial(20).conflicts,[{pair:'model / formula',first:47,last:47,seconds:[1.88,1.88]}])
assert.equal(trial(0).ok,true)
const a=new Layout(100,100,25,1)
assert.throws(()=>a.begin(1))
a.begin(0)
assert.throws(()=>a.finish())
a.box('icon','art',5,5,50,50)
a.box('tag','text',10,10,15,15,undefined,['icon'])
assert.equal(a.finish().ok,true)
a.box('caption','text',-1,10,30,10)
assert.equal(a.finish().conflicts.length,3)
console.log('layout tests passed')
