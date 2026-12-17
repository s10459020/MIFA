# MIFA 更新紀錄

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