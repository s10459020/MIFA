import { renderPrinciples, renderModule, renderSections, escapeHTML } from './render.js';
const base = new URL('https://raw.githubusercontent.com/s10459020/MIFA/main/framework/current/');
const nav = document.querySelector('#navigation');
const content = document.querySelector('#content');
const status = document.querySelector('#status');
let principles, modules = [], selected = 'principles', tab = 'definition';
async function readJSON(path) {
  const response = await fetch(new URL(path, base), {cache:'no-cache'});
  if (!response.ok) throw Error(path + ' · HTTP ' + response.status);
  return response.json();
}
function render() {
  nav.innerHTML = '<div class="navlabel">框架</div><button class="navbtn" data-id="principles">原則</button><div class="navlabel">模組</div>' +
    modules.map((m,i)=>'<button class="navbtn" data-id="'+i+'">'+escapeHTML(m.module)+'</button>').join('') +
    '<div class="navlabel">其他</div><button class="navbtn" data-id="sections">規範章節</button>';
  nav.querySelectorAll('button').forEach(b=>{
    const id=b.dataset.id;
    b.classList.toggle('active',id===String(selected));
    b.onclick=()=>{selected=/^\d+$/.test(id)?Number(id):id;tab='definition';render()};
  });
  if(selected==='principles') content.innerHTML=renderPrinciples(principles);
  else if(selected==='sections') content.innerHTML=renderSections(principles.sections||[]);
  else {
    content.innerHTML=renderModule(modules[selected],tab);
    content.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>{tab=b.dataset.tab;render()});
  }
}
async function start() {
  try {
    status.textContent='載入現行規範中…';
    principles=await readJSON('principles.json');
    modules=await Promise.all((principles.modules||[]).map(readJSON));
    document.querySelector('#version').textContent=principles.version||'';
    status.textContent=''; render();
  } catch(error) {
    status.textContent='載入失敗：'+error.message+' ';
    const retry=document.createElement('button');retry.textContent='重試';retry.onclick=start;status.append(retry);
  }
}
start();
