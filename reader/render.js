export const escapeHTML = v => String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const e=escapeHTML;
const panel=(title,body)=>'<section class="panel"><h2>'+e(title)+'</h2>'+body+'</section>';
const prose=v=>v?'<div class="prose">'+e(v)+'</div>':'';
function tree(v) {
  if(Array.isArray(v))return v.length?'<div class="nested">'+v.map(x=>'<div class="row">'+tree(x)+'</div>').join('')+'</div>':'<span class="muted">空清單</span>';
  if(v&&typeof v==='object')return '<div class="nested">'+Object.entries(v).map(([k,x])=>'<div class="field">'+e(k)+'</div>'+tree(x)).join('')+'</div>';
  return '<span>'+e(v===null?'null':v)+'</span>';
}
export function renderPrinciples(p) {
  return '<div class="muted">MIFA / L1</div><h1>'+e(p.title||'框架原則')+'</h1><p class="muted">'+e(p.status)+'</p>'+
    panel('原則',prose(p.principles))+panel('模組說明',prose(p.module_intro));
}
export function renderSections(sections) {
  return '<h1>規範章節</h1>'+sections.map(s=>panel(s.title,prose(s.content))).join('');
}
function definition(d={}) {
  let out=panel('元件', (d.elements||[]).map(x=>'<div class="row"><h3>'+e(x.name)+'</h3>'+prose(x.description)+
    '<table class="kv"><thead><tr><th>屬性</th><th>型別</th></tr></thead><tbody>'+
    Object.entries(x.attrs||{}).map(([k,v])=>'<tr><td><code>'+e(k)+'</code></td><td>'+e(v)+'</td></tr>').join('')+'</tbody></table></div>').join(''));
  out+=panel('關係',(d.relations||[]).length?(d.relations||[]).map(r=>'<div class="relation"><h3>'+e(r.name)+'</h3><div class="relationflow"><span>'+e(r.from)+'</span><b>→</b><span>'+e(r.to)+'</span></div><div class="muted">基數 '+e(r.from_card)+' → '+e(r.to_card)+'</div>'+prose(r.description)+'</div>').join(''):'<p class="muted">未宣告關係</p>');
  return out;
}
function functions(f={},c={}) {
  return panel('操作', (f.operations||[]).map(op=>{
    const allowed=(c.allow_only_when||[]).filter(x=>x.op===op.name).map(x=>x.cond);
    const forbidden=(c.forbid_when||[]).filter(x=>x.op===op.name).map(x=>x.cond);
    return '<div class="row"><h3>'+e(op.name)+'</h3>'+prose(op.description)+
      ['target','inputs','effects'].filter(k=>op[k]!==undefined).map(k=>'<div class="field">'+e(k)+'</div><pre>'+e(Array.isArray(op[k])?op[k].join('\n'):op[k])+'</pre>').join('')+
      (allowed.length?'<div class="field">准入條件</div>'+tree(allowed):'')+
      (forbidden.length?'<div class="field">禁止條件</div>'+tree(forbidden):'')+'</div>';
  }).join(''));
}
export function renderModule(m,tab) {
  const tabs=[['definition','Definition'],['function','Function'],['constraint','Constraint']];
  return '<div class="muted">MIFA / L2</div><h1>'+e(m.module)+'</h1><p class="muted">父模組 · '+e(m.parent||'NONE')+'</p>'+
    '<nav class="tabs">'+tabs.map(([k,n])=>'<button data-tab="'+k+'" class="tab '+(k===tab?'active':'')+'">'+n+'</button>').join('')+'</nav>'+
    (tab==='definition'?definition(m.definition):tab==='function'?functions(m.function,m.constraint):
      panel('限制',Object.entries(m.constraint||{}).map(([k,v])=>'<div class="field">'+e(k)+'</div>'+tree(v)).join('')))+
    ((m.notes?.before||m.notes?.after)?panel('補充說明',prose([m.notes.before,m.notes.after].filter(Boolean).join('\n\n'))):'');
}
