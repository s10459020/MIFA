"""Generate views from the same serialized models used by the interpreter."""
import json
import re
from pathlib import Path
from system import System, typ_parts
D=Path(__file__).parent

def read(n): return json.loads((D/(n+".json")).read_text())
def safe(s): return str(s).replace('"',"#quot;").replace("\n"," ").replace("`","#96;")
def expr(e):
 k,v=next(iter(e.items()))
 if k=="literal": return json.dumps(v,ensure_ascii=False)
 if k=="var": return v
 if k=="enum": return v[0]+"."+v[1]
 if k=="get": return expr(v[0])+"."+v[1]
 if k=="call": return v[0]+"("+", ".join(n+"="+expr(x) for n,x in v[1].items())+")"
 if k=="record": return v[0]+"{"+", ".join(n+"="+expr(x) for n,x in v[1].items())+"}"
 if k=="op": return v[0]+"("+", ".join(expr(x) for x in v[1])+")"
 if k=="all": return "all("+v[1]+" in "+expr(v[0])+", "+expr(v[2])+")"
 if k in ("is","as"): return k+"("+expr(v[0])+", "+v[1]+")"
 if k=="list": return "List<"+v[0]+">["+", ".join(expr(x) for x in v[1])+"]"
 raise ValueError(k)

def flow(f):
 lines=["flowchart TD"]; counter=[0]
 def node(label,decision=False):
  n="N"+str(counter[0]);counter[0]+=1
  label=safe(label)
  if len(label)>125: label=label[:122]+"…"
  lines.append('  '+n+('{"'+label+'"}' if decision else '["'+label+'"]'))
  return n
 def edge(a,b,label=""):
  lines.append("  "+a+" -->"+("|"+label+"|" if label else "")+" "+b)
 def block(stmts,following):
  next_node=following
  for stmt in reversed(stmts):
   kind,v=next(iter(stmt.items()))
   if kind=="return":
    n=node("return "+expr(v));edge(n,post)
   elif kind=="let":
    n=node(v[0]+" = "+expr(v[1]));edge(n,next_node)
   else:
    yes=block(v[1],next_node);no=block(v[2],next_node)
    n=node(expr(v[0]),True);edge(n,yes,"是");edge(n,no,"否")
   next_node=n
  return next_node
 done=node("回傳結果")
 fail=node("契約失敗")
 post=done
 for ex in reversed(f["ensures"]):
  n=node(expr(ex),True);edge(n,post,"是");edge(n,fail,"否");post=n
 entry=block(f["body"],done)
 for ex in reversed(f["requires"]):
  n=node(expr(ex),True);edge(n,entry,"是");edge(n,fail,"否");entry=n
 start=node("輸入型別檢查");edge(start,entry)
 return "\n".join(lines)

def type_refs(t):
 k,v=typ_parts(t)
 if k=="named": return [v]
 if k in ("List","Map","nullable"): return type_refs(v)
 if k=="Tuple": return [z for item in v for z in type_refs(item)]
 return []

def meta_view():
 s=System(read("self")["modules"],"L1")
 types=s.components["Meta"]["types"]
 groups=[
  ("模型結構",["System","Module","Component","Function","TypeDefinition","RecordType","EnumType","EnumExtension","UnionType","TypeKind"]),
  ("運算式",["Expression","Literal","Variable","EnumValue","RecordValue","Field","Call","Operator","Every","Is","As","ListValue"]),
  ("敘述",["Statement","Let","Return","If"])]
 out=["# L1 自述視圖","","由 self.json 產生。欄位型別使用 L1 型別語法。","","## 模組與型別"]
 for title, names in groups:
  out+=["","### "+title,"","\x60\x60\x60mermaid","classDiagram"]
  for n in names:
   d=types["Meta."+n]
   out.append("  class "+n+" {")
   if d["kind"]=="record":
    for field,t in d["fields"].items(): out.append("    "+t.replace("<","~").replace(">","~").replace(",","_").replace(".","_").replace("?","_nullable")+" "+field)
   elif d["kind"]=="enum":
    for v in d["values"]:out.append("    "+v)
   out.append("  }")
  for n in names:
   d=types["Meta."+n]
   refs=d.get("variants",[]) if d["kind"]=="union" else [r for t in d.get("fields",{}).values() for r in type_refs(t)]
   for r in sorted(set(refs)):
    target=r.split(".")[-1]
    if target in names and target!=n:out.append("  "+n+" --> "+target+(" : variant" if d["kind"]=="union" else ""))
  out+=["\x60\x60\x60"]
 out+=["","## 完整型別欄位","","| 型別 | 定義 |","|---|---|"]
 for path,d in types.items():
  definition=", ".join(n+" "+t for n,t in d.get("fields",{}).items()) if d["kind"]=="record" else ", ".join(d.get("values",d.get("variants",[])))
  out.append("| "+path+" | "+definition+" |")
 out+=["","## 行為"]
 for path,f in s.components["Meta"]["functions"].items():
  out+=["","### "+path,"","\x60\x60\x60mermaid",flow(f),"\x60\x60\x60","","<details><summary>完整運算式</summary>","","\x60\x60\x60text",json.dumps(f,ensure_ascii=False,indent=2),"\x60\x60\x60","","</details>"]
 (D/"SELF-VIEW.md").write_text("\n".join(out)+"\n")

def example_view():
 model=read("example")
 out=["# 繼承與執行視圖","","## 模組形成","","\x60\x60\x60mermaid","classDiagram",
      "  class A","  class B","  B --|> A : extends","\x60\x60\x60","","## B 的有效構件",
      "","^ 表示繼承成員。宣告來源列於下表。","","\x60\x60\x60mermaid","classDiagram"]
 s=System(model["modules"],"B")
 for c,content in s.components.items():
  out.append("  class "+c+" {")
  for p,d in content["types"].items():
   origin=s.origins["types",p];out.append("    "+("^ " if origin!="B" else "")+p.split(".")[-1])
  for p,f in content["functions"].items():
   origin=s.origins["functions",p]
   args=", ".join(t+" "+n for n,t in f["inputs"].items())
   out.append("    "+("^ " if origin!="B" else "")+p.split(".")[-1]+"("+args+") "+f["result"])
  out.append("  }")
 out+=["\x60\x60\x60","","| 成員 | 原始宣告 |","|---|---|"]
 for (category,path),origin in s.origins.items():out.append("| "+path+" | "+origin+" |")
 out+=["","sys2.TaskType 的原始值為 RESEARCH，B 擴充 REVIEW。","","## 函式流程"]
 for c,content in s.components.items():
  for p,f in content["functions"].items():
   out+=["","### "+p,"","\x60\x60\x60mermaid",flow(f),"\x60\x60\x60"]
 (D/"EXAMPLE-VIEW.md").write_text("\n".join(out)+"\n")
if __name__=="__main__": meta_view();example_view()
