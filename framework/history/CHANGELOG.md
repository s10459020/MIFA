# MIFA 更新紀錄

## 0.1.5｜元件與步驟說明｜2026-12-18

- 補充模組、元件、關係、生命流程、限制及 112 個流程步驟的描述。
- 說明 L1／L2／L3 的責任與描述的用途。既有轉移及限制維持不變，未定義的綁定與證據仍需後續修正。

## 0.1.5｜Function 名稱｜2026-12-18

- 簡化 Function 名稱，允許同名。閱讀器以名稱顯示，ID 保留作為唯一引用鍵。

## 0.1.5｜Lifecycle 呈現規則｜2026-12-18

- 起點與中間轉移由 Function 及 Constraint 推導，僅保存明確的終點語意。
- 閱讀器由上至下使用實心圓及空心圓表示起點與終點。

## 0.1.5｜Lifecycle 邊界｜2026-12-18

- Lifecycle 分列起點、終點與其他行為；可重開的轉移與資料清除保留在其他行為。
- 閱讀器顯示各物件的生命邊界與對應 Function。

## 0.1.5｜Lifecycle 開發候選｜2026-12-18

- 為七個 Element 建立 Lifecycle，引用直接建立、刪除及狀態變更的 Function。狀態與限制沿用既有定義。
- 閱讀器新增通用 Lifecycle 檢視。未宣告的轉移不補造。

## 0.1.5｜流程控制｜2026-12-18

- 統一流程節點為各 Function 內自 S001 起連續編號，同步更新轉移引用及 L1 ID 規則。

- 開發候選重構所有 Function，統一以 flow 描述入口、效果、呼叫及結束。L1 與閱讀器同步使用同一規則。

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