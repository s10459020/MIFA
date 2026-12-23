# MIFA 單檔模組適配候選 T208

此候選以 MIFA main 03a9f1d627dc3a5bdd38c64e93f9cae08e1141f2 為來源。正式規範與原始模組維持原狀。每個 YAML 檔案代表一個模組，檔名去除副檔名後即為名稱。

## 閱讀順序

1. [schema/Format.yaml](schema/Format.yaml) 定義正規化後的文件結構。
2. [FORMAT.md](FORMAT.md) 定義省略值、名稱、運算式及執行語意。
3. [modules/Project.yaml](modules/Project.yaml)、[modules/Feedback.yaml](modules/Feedback.yaml)、[modules/Plan.yaml](modules/Plan.yaml)、[modules/Outcome.yaml](modules/Outcome.yaml) 為四個適配模組。
4. [views/Outcome.html](views/Outcome.html) 展示由模型產生的來源、型別、關係與流程視圖。
5. [identity-map.json](identity-map.json) 保存舊定義 ID 與新限定名稱的追溯對照，形成時不讀取此檔。

## 執行

需要 Python 3.10 以上與 PyYAML。產生 SVG 視圖另需 Graphviz 的 dot。

在本目錄執行下列命令。

```sh
python validate_schema.py
python -m unittest discover -s tests -v
python cli.py check Outcome
python cli.py run Outcome --function Project.init_project --inputs '{"id":"MIFA"}'
python reader.py Outcome /tmp/Outcome.html
```

CLI 回傳結果與新狀態。若要接續，可將輸出中的 state 作為下一次 --state 的 JSON 檔案內容。CLI 不自動寫入外部狀態。

## 適配範圍

| 來源 | 候選 |
|---|---|
| 4 個模組 | 每檔一模組，保留直接來源 |
| 7 個 Element | 具名 record 型別 |
| 4 個 Relation | 型別化端點與雙向基數 |
| 32 個 Function | 具名函式、輸入、條件、結果與敘述 |
| 25 個 Constraint | 函式前條件或系統不變條件 |
| 4 個工作流程 | 含入口、讀取、語意判定、呼叫與終點的流程 |
| Task 類型工作指引 | Plan 的 guidance |

原始來源保留的定義 ID 以對照檔追溯。候選以限定名稱解析型別與函式。舊 ID 的外部介面相容可由宿主依對照檔轉換。

## 重建

轉換器針對上述來源版本的表示方式。來源須使用該提交的 modules 目錄。

```sh
python migrate.py --source ../../framework/current/modules --output /tmp/rebuilt
```

比較 /tmp/rebuilt/modules 與 modules，以及兩份 identity-map.json。轉換器不覆寫來源目錄。若來源版本改變，須重新核對轉換規則與來源雜湊。

## 驗證界線

已執行結構驗證、四個模組形成、26 項自動測試與 Outcome HTML 產生。測試包含依賴循環、准入、檢核完成、流程模擬、語意授權、證據錯配、擴充與重定義。

流程語意判定由測試宿主模擬。正式宿主權限、真實外部效果、跨程序持久化與現行專案資料遷移尚未部署。完整行為等價證明與一般型別推導尚未實現。此為可執行候選，採用與正式切換仍待裁決。
