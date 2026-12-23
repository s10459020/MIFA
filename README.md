# MIFA

MIFA L1 定義模組形成與執行的系統模型。正式規範與自述可由下列入口閱讀。

- [L1 模組化系統規範](framework/formation/SPEC.md)
- [L1 自述模型](framework/formation/self.yaml)
- [L1 結構與行為視圖](https://s10459020.github.io/MIFA/formation.html)
- [現行規範閱讀器](https://s10459020.github.io/MIFA/)

## 形成與現行表示

`framework/formation/system.py` 形成有效系統並執行函式。多來源合併、顯式重定義、型別與契約規則由此實現。來源圖檢查由 `source_graph.py` 共用。

`framework/current/` 保存現行資料與流程表示。其全域 ID 表示採新增定義與引用，來源圖與形成核心共用。具備名稱重定義或列舉擴充需求的模型使用 L1 構件表示。兩種表示的界線詳見形成規範第 9 節。

## 驗證

需要 Python 3.10 以上、PyYAML、jsonschema 與 Node.js。重新產生 L1 HTML 視圖另需 Graphviz 的 dot。

```sh
python tools/validate_l1.py
python -m unittest discover -s tools -p 'test_*.py'
node tools/test_reader.cjs
cd framework/formation
python -m unittest -q
python cli.py check self.yaml
python verify_contracts.py
cd ../..
python framework/formation/reader.py framework/formation/self.yaml L1 docs/formation.html
```

有限契約審查僅涵蓋指定輸入域。完整自我解譯與 UML／fUML 合規認證仍在規範所列邊界之外。
