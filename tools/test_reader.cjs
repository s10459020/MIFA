const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const root=path.resolve(__dirname,'..');
const html=fs.readFileSync(root+'/docs/index.html','utf8');
let js=html.split('<script type="module">')[1].split('</script>')[0].replace(/init\(\);\s*$/,'');
new vm.Script(js);
const ctx=vm.createContext({console,URL});
vm.runInContext(js,ctx);
ctx.p=JSON.parse(fs.readFileSync(root+'/framework/current/principles.json'));
ctx.ms=fs.readdirSync(root+'/framework/current/modules').filter(f=>f.endsWith('.json')).map(f=>JSON.parse(fs.readFileSync(root+'/framework/current/modules/'+f)));
ctx.sc=JSON.parse(fs.readFileSync(root+'/framework/current/l1.schema.json'));
vm.runInContext('principles=p;schema=sc;mods=ms;indexAll();',ctx);
const run=s=>vm.runInContext(s,ctx);
for(let i=0;i<ctx.ms.length;i++){
 for(const expr of ['dataDiagram(mods['+i+'])','behaviorView(mods['+i+'])']){
  const out=run(expr);assert(!/NaN|undefined|Infinity/.test(out),expr);
 }
 for(const op of ctx.ms[i].function.operations.filter(o=>o.flow)){
  ctx.op=op;
  const svg=run('flowDiagram(op)');assert(svg.includes('<svg'));assert(!/NaN|undefined|Infinity/.test(svg),op.id);
  for(const n of op.flow.steps)assert(svg.includes(n.id),op.id+':'+n.id);
 }
 for(const el of ctx.ms[i].definition.elements.filter(e=>Array.isArray(e.attrs?.state?.enum))){
  ctx.el=el;ctx.m=ctx.ms[i];assert(run('stateDiagram(el,m)').includes('狀態機')||run('stateModel(el,m).edges.length')===0);
 }
}
ctx.m=ctx.ms.find(m=>m.module==='Outcome');
ctx.el=ctx.m.definition.elements.find(e=>e.id==='D007');
const transitions=JSON.parse(run('JSON.stringify(stateModel(el,m).edges.map(e=>[e.from,e.to,e.op.id]))'));
assert(transitions.some(x=>x[0]==='OPEN'&&x[1]==='DONE'&&x[2]==='F029'));
assert(transitions.some(x=>x[0]==='DONE'&&x[1]==='OPEN'&&x[2]==='F030'));
assert(!transitions.some(x=>x[2]==='F032'));
assert.deepEqual(JSON.parse(run('JSON.stringify(stateGuard({or:[{eq:["$t.state","OPEN"]}]},"t"))')),[]);
assert(run("fields({a:'<script>'})").includes('&lt;script&gt;'));
assert(run('architecture()').includes('套件依賴'));
const l1=run('l1View()');
assert(l1.includes('execution.order'));
assert(l1.includes('類別圖'));
assert(l1.includes('execution.order') && l1.includes('<svg'));
assert(run("pointer(schema,'#/$defs/signature').type")==='object');
for(const key of JSON.parse(run('JSON.stringify([...schemaObjects(schema).keys()])'))){
 ctx.k=key;const svg=run('schemaDiagram(schema,k)');assert(svg.includes('<svg'),key);assert(!/NaN|undefined|Infinity/.test(svg),key);
}
assert(!l1.includes('類別圖範例') && !l1.includes('查看 Plan'));
assert(run('behaviorView(mods.find(m=>m.module==="Plan"))').includes('flow-choice'));
assert(!/NaN|undefined|Infinity/.test(l1));
console.log('UML reader: 4 modules, flows, state transitions, unknown guards, escaping PASS');
