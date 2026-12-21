# MIFA 更新紀錄

## 0.1.11｜L1 UML 視圖

- 明定 L1 Schema 結構與執行順序的 UML 表示來源及推導界線。
- 閱讀器由 Schema 與宣告順序產生 L1 類別圖與活動圖。

## 0.1.10｜UML 表示與閱讀器

- L1 明定 UML 表示對應、來源優先與未知處理。
- 閱讀器由現行 JSON 產生類別、活動及狀態機視圖，保留限制與原文查閱。
- L2 執行語意與資料結構維持原規範。

## 0.1.9｜模組化規範

- L1 明定 L2 歸屬、最小責任與跨模組組合。
- 驗證模組檔案與區段；語意重疊保留人工審查。
- 使用者核可採用。

## 0.1.8｜Outcome 成果導向規劃

- 新增 F032，依成果缺口組合 F023，保留 Outcome → Plan 依賴。
- 計畫覆蓋與成果認列分開，未知及未核可時停止。

## 0.1.7｜紀錄與閱讀器驗證

- 增補流程守衛與紀錄合併的正反測試。
- 閱讀器載入並呈現同源 L1 Schema。
- 使用者核可有限增量，保留 ER13 與未驗證事項。GitHub 發布另行授權。

## 0.1.6｜流程與閱讀器一致性

- 補入脈絡方向、核可與保存證據分支，以及暫停守衛。
- 閱讀器與規範使用同一建置來源，提供靜態網站建置工具。
- 緊急規則保留未獲完整執行證據的要求。

## 0.1.5｜移除 Mode

- 移除 L1、L2、L3 的 Mode 選擇及閱讀器、驗證器相關處理。
- F029 保留 Basic 行為與 C021；C023、C024 退役，未來依實際流程需求重新設計。

## 0.1.5｜模組繼承修正

- 依實際元件與功能使用調整父模組，支援多父模組與共同祖先去重。
- 同步 L1、Schema、引用檢查、閱讀器及測試。

## 0.1.5｜紀錄與清除邊界

- F020／F021 合併歷史；F022 僅處理明確指定的未執行 Task。
- 新增合併與入向連結計數運算，驗證清除條件。

## 0.1.5｜L1 Schema 責任調整

- 將 Schema 移至 L1 文件所在位置。
- Schema 保留表示結構；政策值由 L1 定義。
- 更新引用檢查與正反案例測試。

## 0.1.5｜L1 最小化

- Mode 使用 Bool 型別；簽章省略空 optional 及非陣列 order。
- 合併重複描述，保留實例型別解析與暫存提交語意。
- 同步 L0 Schema、簽章解析與正反案例測試。

## 0.1.5｜L1 控制規則結構化

- 結構化繼承、Mode、ID、執行、查詢及輸入准入規則。
- 同步 L0 Schema 與跨模組引用驗證，補入模式、流程與反例測試。

## 0.1.5｜L1 基礎規則結構化

- 型別、運算與效果改用具名簽章，明定參數順序、引用範圍與表示形式。
- 同步 L0 Schema，加入現行 L2 結構與錯誤案例檢查。

## 0.1.5｜L0／L1 開發候選調整

- 將 L1 結構綱要移至 L0，移除 L1 內嵌自述。
- 將 Outcome 進度與認列規則、Plan 紀錄保留規則歸回所屬模組。
- 更新 L1 驗證入口及正反測試。

## 0.1.5｜流程規則修訂

- 補明 Task、Section 共通流程、並行安排、推薦與紀錄保存規則。
- 納入 REVIEW 型別及入口，補充各 Type 與 REPLAN 核可界線、Temp 規則。
- 保留尚需承接或驗證的緊急規則。

## 0.1.5｜L1 自述範圍修訂

- 將零號規則聚焦於 L1；移除其中對下一層的描述欄位。
- 明確區分 JSON 序列化、JSON Schema 綱要語法檢查與 L1 文件驗證。
- 同步驗證基準及反例測試。其他 L1 內容與 L2、L3 未變更。

## 0.1.5｜L1 JSON Schema 修訂

- 將 L1 的技術基礎改為 JSON Schema 2020-12，保留零號規則位於 L1 首項。
- 增加結構描述缺漏檢查、獨立驗證基準及內嵌綱要一致性檢查。
- 固定 execution 的規範文字，拒絕空白自述範圍。文字語意與基準修訂仍需審查。
- 本次未變更 L2 模組與 L3 格式。

## 0.1.5｜MOF 對應補強

- 明確記錄 MOF 採用概念、L1/L2 對應及相容性邊界，附原始規範來源。

## 0.1.5｜零號規則開發修訂

- 新增現行零號規則與 Schema，明確描述技術基礎、層級、共用規則、符合性及維護。
- 移除獨立零號規範，更新引用檢查工具。L1 描述 L2，L3 為專案實例。

## 0.1.5｜流程控制｜2026-12-18

- 開發中更新 ID 規則，D／R／F／C 為 MIFA 全域，S 為 Text 內 Section，N 為 Function 內流程節點；同步更新節點及跳轉引用，保留流水號。
- L1 定義最小 ID 指令、輸入准入、流程範圍、中斷接續及結尾指引。
- Plan 宣告 Task ID 啟動／接續入口；F024 補足 F017 合法檢核分支，且完成操作綁定目前 Task。
- 統整、REPLAN、Task 完成等指定 Function 限於合法流程呼叫；保留 Outcome Basic。
- 無新增模組、Element、Relation、Function 或狀態；規範為開發候選，完整通用執行器尚未提供。

## 0.1.4｜ID 精簡

定義 ID 改用 D、R、F、C 加三位流水號，流程節點使用 S 流水號。同步更新所有現行引用；實例 ID 維持原型別。舊定義 ID 對照如下。

```text
Project.D.Project → D001
Project.F.init_project → F001
Project.F.close_project → F002
Project.C.init → C001
Project.C.close → C002
Feedback.D.Feedback → D002
Feedback.D.Issue → D003
Feedback.F.add_feedback → F003
Feedback.F.add_issue → F004
Feedback.F.revise_issue → F005
Feedback.F.remove_feedback → F006
Feedback.F.remove_issue → F007
Feedback.F.integrate → F008
Feedback.F.get_issues → F009
Feedback.C.feedback → C003
Feedback.C.add_issue → C004
Feedback.C.revise_issue → C005
Feedback.C.remove_feedback → C006
Feedback.C.remove_issue → C007
Plan.D.Task → D004
Plan.D.Check → D005
Plan.R.depends_on → R001
Plan.R.task_check → R002
Plan.F.add_task → F010
Plan.F.revise_task → F011
Plan.F.link_dep → F012
Plan.F.unlink_dep → F013
Plan.F.add_check → F014
Plan.F.link_check → F015
Plan.F.unlink_check → F016
Plan.F.complete_check → F017
Plan.F.reopen_check → F018
Plan.F.start_task → F019
Plan.F.complete_task → F020
Plan.F.terminate_task → F021
Plan.F.clear_tasks → F022
Plan.F.planning → F023
Plan.F.execute_task → F024
Plan.C.acyclic → C008
Plan.C.add → C009
Plan.C.revise → C010
Plan.C.link → C011
Plan.C.unlink → C012
Plan.C.start → C013
Plan.C.complete → C014
Plan.C.terminate → C015
Plan.C.check_done → C016
Plan.C.check_open → C017
Plan.C.clear → C018
Plan.C.plan → C019
Plan.C.execute → C020
Outcome.D.Aspect → D006
Outcome.D.Target → D007
Outcome.R.has_target → R003
Outcome.R.registered_check → R004
Outcome.F.add_aspect → F025
Outcome.F.add_target → F026
Outcome.F.register_check → F027
Outcome.F.unregister_check → F028
Outcome.F.complete_target → F029
Outcome.F.reopen_target → F030
Outcome.F.calculate_progress → F031
Outcome.C.complete → C021
Outcome.C.reopen → C022
Outcome.C.has_check → C023
Outcome.C.check_done → C024
Outcome.C.register_check → C025
Outcome.C.unregister_check → C026
```


## 0.1.4｜開發候選｜2026-12-17

- 新增 Feedback 與 Issue，統整後安全清除原始紀錄。
- 恢復 RESEARCH、IMPLEMENTATION、RECONCILIATION、REPLAN 四種 Task Type。
- Issue 僅由 REPLAN 作為規劃輸入；保留 Loose Outcome。
- 補充集合查詢與單筆刪除的 L1 語意，維護現行規範。


## 0.1.3｜開發候選｜2026-12-17

基準為 GitHub `s10459020/MIFA` commit `b984218b8106b07a60a232fd66cd3abdfd742056`（0.1.2）。

- 明確定義 Element 為承載屬性規格的具名結構單位。
- 區分定義 ID 與實例的 ID 屬性，說明 Attribute 的歸屬與型別。
- 明確定義 Relation 端點引用 Element 定義 ID，並以基數約束實例關係。
- 保留 Project、Plan、Outcome 的既有定義、操作、約束與 Mode 對應。
- Library 僅維護現行規範與本更新紀錄，不建立逐版規範快照。
