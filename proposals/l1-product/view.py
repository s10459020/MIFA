"""Render the language and product model without domain-specific content."""
import json,re
from pathlib import Path
D=Path(__file__).parent
s=json.loads((D/"product.json").read_text());lang=json.loads((D/"language.json").read_text())
out=["# L1 模組化系統","", "## 系統形成","", "```mermaid","flowchart TD"]
for i,x in enumerate(lang["formation"]):out.append(f'  F{i}["{x}"]')
for i in range(len(lang["formation"])-1):out.append(f"  F{i} --> F{i+1}")
out+=["```","","## 模組內部與外部","", "```mermaid","flowchart LR",
'  A["行為流程"] --> B["需求介面"]','  B --> C["系統連接"]','  C --> D["提供介面"]','  D --> E["擁有者行為"]',
'  E --> F["擁有者狀態"]',"```","",
"## 模組結構","", "```mermaid","classDiagram"]
types={k:v for m in s["modules"].values() for k,v in m["types"].items()}
def ident(x):return re.sub(r"[^A-Za-z0-9_]","_",x)
for name,t in types.items():
 out.append(f"  class {ident(name)} {{")
 for field,typ in t.get("fields",{}).items():out.append("    "+typ.replace("<","~").replace(">","~").replace("::","_")+" "+field.replace("?","_optional"))
 out.append("  }")
for name,t in types.items():
 for typ in t.get("fields",{}).values():
  base=typ.replace("Map<","").replace("List<","").rstrip(">").split("::")[-1]
  if base in types:out.append(f"  {ident(name)} --> {ident(base)}")
out+=["```","","## 行為節點","", "| 節點 | 執行語意 |","|---|---|"]
for n,v in lang["nodes"].items():out.append(f'| {n} | {v["meaning"]} |')
out+=["","## 執行順序","", "```mermaid","flowchart TD"]
for i,x in enumerate(lang["invocation"]):out.append(f'  I{i}["{x}"]')
for i in range(len(lang["invocation"])-1):out.append(f"  I{i} --> I{i+1}")
out+=["```","","## 模型中的行為流程",""]
for mn,m in s["modules"].items():
 for bn,b in m["behaviors"].items():
  out+=["### "+mn+"."+bn,"","```mermaid","flowchart TD"]
  ids={k:"N"+str(i) for i,k in enumerate(b["nodes"])}
  for k,n in b["nodes"].items():
   label=k+" · "+n["kind"]
   out.append(f'  {ids[k]}{{"{label}"}}' if n["kind"]=="branch" else f'  {ids[k]}["{label}"]')
  for k,n in b["nodes"].items():
   for edge in ("next","yes","no"):
    if edge in n:out.append(f"  {ids[k]} -->|{edge}| {ids[n[edge]]}")
  out+=["```",""]
(D/"VIEW.md").write_text("\n".join(out)+"\n")
