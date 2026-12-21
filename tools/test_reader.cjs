const fs=require('fs'),vm=require('vm'),assert=require('assert');
const root=require('path').resolve(__dirname,'..');
let html=fs.readFileSync(root+'/docs/index.html','utf8');
let js=html.split('<script type="module">')[1].split('</script>')[0].replace(/start\(\);\s*$/,'');
new vm.Script(js);
const ctx=vm.createContext({location:{pathname:'/',href:'http://localhost/'},ResizeObserver:class{disconnect(){} observe(){}},console,URL});
vm.runInContext(js,ctx);
ctx.p=JSON.parse(fs.readFileSync(root+'/framework/current/principles.json'));
ctx.ms=ctx.p.modules.map(f=>JSON.parse(fs.readFileSync(root+'/framework/current/'+f)));
vm.runInContext('principles=p;mods=ms;',ctx);
for(let i=0;i<4;i++){
 let a=vm.runInContext('structuredStructure(mods['+i+'])',ctx);
 let b=vm.runInContext('structuredBehavior(mods['+i+'])',ctx);
 assert(a.includes('內部資料結構')); assert(b.includes('功能'));assert(b.includes('限制'));
}
assert(vm.runInContext("readable({a:'<script>',b:[1,2]})",ctx).includes('&lt;script&gt;'));
assert(vm.runInContext("renderL1()",ctx).includes('module_rules'));
console.log('4 modules rendered; L1, escaping, structure and behavior PASS');
