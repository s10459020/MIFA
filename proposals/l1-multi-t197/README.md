# MIFA L1 多來源模組化系統

- [規範候選](SPEC.md)
- [L1 自述結構與流程](SELF-VIEW.md)
- [多來源形成與函式流程](EXAMPLE-VIEW.md)
- [實測呼叫順序](TRACE.md)
- [顯式重定義模型](resolution.json) 與 [契約驗證](AUDIT.json)
- [測試結果](validation.txt)

C 同時承接 A、B，兩者共享 Base。C 的 `sys4.run` 直接呼叫有效系統內的 `sys1` 與 `sys2` 函式。型別及列舉值來源由形成結果推導。

## 執行

需要 Python 3.10 以上。執行與測試僅使用標準函式庫。

```sh
python build.py
python cli.py check self.json
python cli.py check example.json
python cli.py run example.json C sys4.run '{"x":1,"y":2,"z":3}'
python cli.py run example.json C sys4.advance '{"counter":{"value":4},"delta":3}'
python cli.py run self.json L1 Meta.check "$(python -c 'import json; print(json.dumps({"model":json.load(open("self.json"))}))')"
python audit.py example.json Base C sys2.fun_add audit-domains.json
python verify_contracts.py
python execution_trace.py example.json C sys4.run '{"x":1,"y":2,"z":3}' TRACE
python -m unittest -v
```

執行結果依序包含 11、`{"value":7}`、true 與 PASS_FINITE。契約審查的輸入域由 audit-domains.json 指定。

## 視圖

L1.html、EXAMPLE.html 與 RESOLUTION.html 可離線開啟。重新產生 HTML 需要 Graphviz 的 dot 命令。

```sh
python views.py
python reader.py self.json L1 L1.html
python reader.py example.json C EXAMPLE.html
python reader.py resolution.json C RESOLUTION.html
```

## 檔案

| 檔案 | 用途 |
|---|---|
| self.json | L1 自述模型 |
| example.json | 多來源形成與執行模型 |
| system.py | 形成、靜態檢查與執行核心 |
| audit.py、verify_contracts.py | 有限輸入域契約審查與證據重建 |
| resolution.json、AUDIT.json | 同名函式重定義模型與實測結果 |
| execution_trace.py | 實際呼叫追蹤與順序視圖 |
| TRACE.json、TRACE.md | C 執行 sys4.run 的紀錄與視圖 |
| build.py | 重建模型 |
| cli.py | 命令列入口 |
| views.py | Markdown 視圖產生 |
| reader.py | 通用離線閱讀器 |
| test_system.py | 形成、執行、自述與反例測試 |

完整靜態分析與直譯由 Python 核心提供。有限契約審查的限制及 UML 合規範圍見規範第 6、7 節。正式採用待核可。
