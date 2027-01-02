const {JSDOM}=require('jsdom'), fs=require('fs'),assert=require('node:assert/strict');
const {window:w}=new JSDOM(fs.readFileSync('index.html','utf8'),{runScripts:'dangerously'}),doc=w.document;
const get=id=>doc.getElementById(id), uri=value=>({type:'uri',value}), literal=value=>({type:'literal',value});
const triple={s:uri('urn:s'),p:uri('urn:p'),o:literal('<img src=x>')};
let data={executed:true,rows:[triple,triple],columns:['s','p','o'],sql:['SELECT 1'],ms:1};
w.fetch=async()=>({ok:true,json:async()=>data});
(async()=>{
 assert.deepEqual(JSON.parse(JSON.stringify(w.eval('samples.map(q=>prefix+q)'))),JSON.parse(fs.readFileSync('examples.json')));
 await w.submit('run');assert.equal(doc.querySelectorAll('rect').length,2);
 get('table').click();assert.equal(doc.querySelectorAll('td').length,6);
 assert.equal(doc.querySelectorAll('img').length,0);get('code').click();assert.equal(doc.querySelector('pre').textContent,'SELECT 1');
 data={...data,columns:['id'],rows:[]};await w.submit('run');assert(get('graph').disabled);assert(doc.querySelector('table'));
 data.executed=false;await w.submit('sql');assert(get('table').disabled);assert(doc.querySelector('pre'));
 get('reset').click();assert(get('code').disabled);
 console.log('UI OK')
})().catch(e=>{console.error(e);process.exitCode=1})
