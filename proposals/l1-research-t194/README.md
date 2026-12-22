# MIFA L1 模組化系統研究候選

L1 定義一個可形成、擴充及執行的系統。模組保存構件宣告，繼承形成有效構件集合。構件的型別與函式共同決定可執行的運作模式。

- [L1 規範](SPEC.md)
- [L1 自述結構與行為](SELF-VIEW.md)
- [繼承與函式流程](EXAMPLE-VIEW.md)
- [驗證結果](validation.txt)
- [L1 離線視圖](L1.html)
- [繼承離線視圖](EXAMPLE.html)

## 執行

需要 Python 3.10 以上，僅使用標準函式庫。於此目錄執行

```sh
python build.py
python views.py
python cli.py check self.json
python cli.py check example.json
python cli.py run example.json B sys1.B_in '{"x":1,"y":2,"z":3}'
python cli.py run example.json B sys1.advance '{"counter":{"value":4},"delta":3}'
python -m unittest -v
```

前兩個命令重建模型與 Markdown 視圖。兩次執行結果分別為 `11` 與 `{"value":7}`。

```sh
python cli.py run self.json L1 Meta.check "$(python -c 'import json; print(json.dumps({"model":json.load(open("self.json"))}))')"
```

自述檢查回傳 `true`。本候選與正式規範的採用決策分開保存。

## 檔案

| 檔案 | 用途 |
|---|---|
| self.json | L1 型別、運算式、敘述與檢查函式的自述模型 |
| example.json | A、B 的獨立繼承與流程驗證模型 |
| system.py | 形成、靜態檢查與同步函式執行核心 |
| build.py | 可重建上述模型的建置工具 |
| cli.py | 命令列入口 |
| views.py | 從模型產生 Markdown 結構與流程視圖 |
| reader.py | 通用模型閱讀器，產生離線 HTML |
| L1.html、EXAMPLE.html | 可直接開啟的離線視圖 |
| test_system.py | 正反案例與自述執行測試 |

離線 HTML 已產生，可直接開啟。需要重新產生時，安裝 Graphviz 並執行

```sh
python reader.py self.json L1 L1.html
python reader.py example.json B EXAMPLE.html
```

## 驗證範圍

38 項測試涵蓋父系獨立形成、繼承呼叫、列舉擴充、重複宣告、型別與作用域、前後條件、顯式狀態轉移、循環與執行預算。自述模型以自身語言執行結構驗證、型別宣告形狀及父鏈檢查。完整靜態型別分析與直譯由 Python 核心實作。視圖採 UML 常用結構與活動圖表示法，尚未取得 UML 或 fUML 工具合規認證。
