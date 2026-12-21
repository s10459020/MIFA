# MIFA

模組定義與協同運作框架。

## 現行規範

`framework/current/` 為 **0.1.11 正式規範**。

- framework/current/l1.schema.json 為 L1 的 JSON Schema 2020-12，驗證 framework/current/principles.json（L1）。L1 定義 L2 的規範。
- `principles.json` 定義 L1、繼承、運算與 ID 指令准入規則。
- `modules/project.json` 定義 Project。
- `modules/feedback.json` 定義 Feedback、Issue 與統整。
- `modules/plan.json` 定義 Task、Check、五種 Type 與規劃流程。
- `modules/outcome.json` 定義 Aspect、Target 與進度。

繼承以實際使用其他模組的元件或功能為依據。Project 與 Feedback 各自為根模組；Plan 使用兩者；Outcome 使用 Plan。parents 依宣告順序由祖先至所選模組解析，共同祖先只處理一次。Feedback 統整形成 Issue，僅 REPLAN 使用 Issue 規劃工作。Target 認列依 F029 與 C021 判定。Task 完成不自動認列 Target，亦不自動清除 Issue。

使用 Task ID（例如 `T03`）啟動或接續；使用 Function ID 加必要參數執行合法操作。所有指令均須通過現行流程與 Constraint。

L1 採用 JSON Schema 2020-12。執行 `python3 tools/validate_l1.py` 核對 L1 結構、模組引用與流程連結。選用的 `--instance` 檢查 L3 JSON 可解析且無 Mode 欄位。執行 `python3 -m unittest discover -s tools -p "test_*.py"` 執行回歸測試。L3 由專案提供。

## 模組規範與繼承證據

各模組的正式結構、功能與限制 保存在 `framework/current/modules/` 的對應 JSON。以下說明各模組的責任及跨模組引用，供逐項核對。

### Project

- 文件為 `project.json`，定義 D001 Project。
- F001 建立專案，F002 關閉專案。C001、C002 限制操作條件。
- 無父模組。

### Feedback

- 文件為 `feedback.json`，定義 D002 Feedback、D003 Issue。
- F003 接收回饋，F004–F007 維護紀錄，F008 統整，F009 取得 Issue。
- 無父模組。回饋與專案的業務關聯由使用情境決定，現行模組未引用 Project 的定義或功能。

### Plan

- 文件為 `plan.json`，定義 D004 Task、D005 Check、R001 依賴及 R002 檢核關聯。
- F010–F022 維護任務與檢核；F023 定義規劃流程，F024 定義執行流程。各操作的准入條件由對應 Constraint 定義。
- 繼承 Project 與 Feedback。F022、F023 及 C018 使用 D001，F023 使用 D003、F009，F024 使用 F008。
- REPLAN 可使用 Issue；Task 的執行與完成仍依其 Type、交付及 Check 判定。

### Outcome

- 文件為 `outcome.json`，定義 D006 Aspect、D007 Target、R003 與 R004。
- F025–F031 維護成果與進度。F032 核對成果缺口，必要時呼叫 F023，並驗證計畫承接。Target 的認列由對應操作及限制決定。
- 繼承 Plan。R004、F027、F028 使用 D005 Check。

### 繼承解析與驗證

- `parents` 列出直接沿用的模組。每個父模組須提供至少一項被使用的元件、關係或功能。
- 依清單順序先解析祖先，再解析所選模組。共同祖先只解析一次。循環與缺失父模組應拒絕。
- 引用須指向繼承範圍內的對應種類。
- `tools/validate_links.py` 核對使用證據、引用與流程連結。執行方式見上方驗證指令。

## UML 表示

L1 的 `representation` 定義 UML 2.5.1 視圖對應。類別圖呈現元素、屬性及關聯，活動圖呈現流程與分支，狀態機呈現可由明確效果及准入條件推導的轉換。模組以套件及父依賴呈現。原子效果、查詢、限制及完整節點內容可在閱讀器查閱。

JSON 與 L1 執行規則持續作為權威。圖表不補造行為，無法推導的來源標為未知。UML 視圖不改變 L2 的模組歸屬或執行方式。

## 閱讀器

[開啟 GitHub Pages 閱讀器](https://s10459020.github.io/MIFA/)。閱讀器載入建置目錄的現行規範與 L1 Schema。閱讀器僅依來源規範呈現內容及圖表，提供通用導覽、活動圖選擇與元素查閱。閱讀器不另行加入框架範例或知識。

## 更新紀錄

`framework/history/CHANGELOG.md` 保存版本摘要。僅維護最新規範。

## 閱讀器建置

執行 `python3 tools/build_reader.py <新輸出目錄>` 產生靜態網站。網站與規範使用同一份建置來源；以 HTTP 伺服器提供輸出目錄。

本版依核可範圍發布規範與閱讀器。專案實例由原位工作紀錄維護。

## 模組責任規範

L1 module_rules 定義歸屬、責任、組合與審查。驗證器檢查模組檔案清單、ID、引用與循環。語意重疊由審查者比對用途、輸入、效果及限制並記錄理由。已依使用者核可採用。

## L1 UML 視圖

L1 類別圖由 L1 JSON Schema 產生，可選擇 Schema 物件檢視屬性與關聯。執行活動圖僅呈現 execution.order 宣告的順序。閱讀器不補造分支或框架解說。
