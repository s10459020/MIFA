# MIFA 0.0.0.4｜歷史迭代

來源：TWINMOD v5.0.0.4 規範總表（驗收與結案判定版）.docx。原文件版號為 5.0.0.4，依後續決議對應為 0.0.0.4。以下保留原文內容與原始識別。

uˋㄜㄉ˙TWINMOD v5.0.0.4 規範總表（驗收與結案判定版）

文件版本：5.0.0.4（大版本改版前置迭代版・驗收與結案判定版）

發布日期：2026-12-17

定位：承接 5.0.0.3 基礎規範，以模組為主體於 M1: Task 模組內納入 Check 驗收檢核、TERMINATED 終止結案狀態與 terminate_reason 原因留存，並確立模組與元件允許同名、以內外層與 Mx:xxx / xxx_mod 標示區隔之表達慣例。

一、版本編號與迭代更新原則

本框架於大版本重構期間採用四段式版本編號進行迭代存檔，以防止遺忘既定規則：

格式：大版本 . 小版本 . 開發號 . 改版前置號
目前版本：5.0.0.4 → 後續迭代 → 5.0.0（初版正式發布，屆時改版前置號消失）

大版本（Major）：架構或核心原則發生重大重構時遞增（目前為 5）。

小版本（Minor）：功能模組擴充或規範能力增量時遞增。

開發號（Dev）：內部修訂、錯誤修正與細部調整時遞增。

改版前置號（Pre-release Iteration）：大版本初版（5.0.0）正式發布前的迭代序號；5.0.0 發布後即消失，回歸三段式編號。

二、三層架構與權責邊界

TWINMOD 採「L1 原則 → L2 框架狀態檔 → L3 專案狀態檔」三層架構，並於三層之外區隔外部交付原件：

| 層級 | 維護者 | 本質定位 | 存放內容與約束來源<br>  |
| --- | --- | --- | --- |
| L1 | TWINMOD | 原則（樹外憲法） | 4 組件模具、7 種型別、5 個原子原語、單一繼承規則、5 項自洽檢查（不含領域詞彙）。 |
| L2 | TWINMOD | 框架狀態檔 | 模組繼承樹定義（M0: Project 根節點與 M1: Task 子模組），受 L1 機械檢查約束。 |
| L3 | 各專案 | 專案狀態檔 | 單一專案實例資料與外部 Ref 引用，受 L2 綁定葉節點版本快照約束。 |
| 外部世界 | 各專案／工具 | 交付原件（三層之外） | 實際產出的報告、程式碼、截圖與 Log，僅由 L3 透過 Ref 指向位置與雜湊。 |

三、L1｜TWINMOD 原則 v1.0（硬性規範・樹外憲法）

3.1 固定 4 組件模具

Meta：包含全樹唯一的 id 與唯一父模組 parent（全樹僅允許一個 NONE 作為根節點）。

Definition：

Element：元件無內建種類區分，僅定義名稱與屬性；7 種內建型別為 ID、Text、Bool、Int、Enum、State { initial, middle[], terminal[] }、Ref（僅存外部原件位置與雜湊）。

Relation：定義關係名稱、端點元件、雙向角色名（from_role / to_role）與雙向基數（from_card / to_card）。

Function：採封閉世界（Default-Deny），未宣告操作一律禁止；僅使用 5 個原子原語（create、delete、link、unlink、set），同操作內多原語具原子性。

Constraint：僅使用 3 種句型（ALWAYS、ALLOW <op> ONLY WHEN、FORBID <op> WHEN）與固定運算子（==、!=、IN、AND、OR、NOT、ALL、EXISTS、COUNT、ACYCLIC、UNIQUE）。

3.2 嚴格單一繼承規則

只增不刪、只收緊不放寬：子模組可新增元件、關係、屬性、狀態值、操作或約束，亦可透過 extend_op 為父操作追加新輸入與僅寫入新定義元件／屬性／關係的副作用；不可刪除或改寫父定義、不可放寬基數或以 OR 繞過父約束。

3.3 葉節點 5 項機械自洽檢查

單樹閉包：合併結果僅來自單一祖先鏈。

引用完備：所有被引用之元件、屬性、角色、狀態值與操作皆已定義。

狀態與基數健全：State 非初始態有入口、非終態有出口、終態無出口；關係基數滿足 min <= max。

條件無矛盾：同一操作合併後之 ALLOW 條件交集（AND）不恆假。

不變量相容：操作副作用不會必然違反 ALWAYS 結構約束。

四、L2｜TWINMOD 框架狀態檔（5.0.0.4：驗收與結案判定版）

5.0.0.4 以模組為主體，在 M0: Project 之下擴充 M1: Task 的驗收與結案判定能力：納入 Check 檢核元件與完成門檻、新增 TERMINATED 終止結案狀態與 terminate_reason 原因留存，並維持單向互鎖（Project → Task）：

```yaml
# 模組 M0: Project（根節點）
module: Project
parent: NONE

definition:
  elements:
    - name: Project
      attrs:
        id: ID
        state: State { initial: ACTIVE, middle: [], terminal: [CLOSED] }

  relations: []

function:
  operations:
    - name: init_project
      inputs: [id: ID]
      effects: [create(p: Project { id: input.id, state: ACTIVE })]

    - name: close_project
      target: p: Project
      effects: [set(p.state, CLOSED)]

constraint:
  always:
    - COUNT(Project) <= 1
    - UNIQUE(Project.id)

  allow_only_when:
    - op: init_project
      cond: COUNT(Project) == 0
    - op: close_project
      cond: p.state == ACTIVE

  forbid_when: []

---

# 模組 M1: Task（子模組，掛載於 Project）
module: Task
parent: Project

definition:
  elements:
    - name: Task
      attrs:
        id: ID
        state: State { initial: PENDING, middle: [], terminal: [DONE, TERMINATED] }
        terminate_reason: Text

    - name: Check
      attrs:
        id: ID
        title: Text
        passed: Bool

  relations:
    - name: has_task
      from: Project (project)
      to: Task (task)
      from_card: 1..1
      to_card: 0..*

    - name: has_check
      from: Task (task)
      to: Check (check)
      from_card: 1..1
      to_card: 0..*

function:
  operations:
    - name: add_task
      inputs: [p: Project, id: ID]
      effects:
        - create(t: Task { id: input.id, state: PENDING, terminate_reason: "" })
        - link(has_task, input.p, t)

    - name: add_check
      target: t: Task
      inputs: [cid: ID, title: Text]
      effects:
        - create(c: Check { id: input.cid, title: input.title, passed: false })
        - link(has_check, t, c)

    - name: set_check_passed
      target: t: Task
      inputs: [cid: ID, passed: Bool]
      effects:
        - set(c.passed, input.passed)

    - name: complete_task
      target: t: Task
      effects:
        - set(t.state, DONE)

    - name: terminate_task
      target: t: Task
      inputs: [reason: Text]
      effects:
        - set(t.terminate_reason, input.reason)
        - set(t.state, TERMINATED)

constraint:
  always:
    - UNIQUE(Task.id)
    - UNIQUE(Check.id)

  allow_only_when:
    - op: add_task
      cond: input.p.state == ACTIVE
    - op: add_check
      cond: t.state == PENDING AND t.has_task.project.state == ACTIVE
    - op: set_check_passed
      cond: t.state == PENDING AND t.has_task.project.state == ACTIVE
    - op: complete_task
      cond: t.state == PENDING AND t.has_task.project.state == ACTIVE AND ALL(c IN t.has_check.check : c.passed == true)
    - op: terminate_task
      cond: t.state == PENDING AND t.has_task.project.state == ACTIVE

  forbid_when: []
```

驗收與終止結案要點：Check 歸入 Task 模組內一併管理；complete_task 要求所屬專案為 ACTIVE、任務為 PENDING 且所有關聯 Check 皆通過（無關聯 Check 時依空集合 ALL 恆真規則放行）；案件廢棄可透過 terminate_task 寫入原因並轉入 TERMINATED 終態；專案結案維持單向鎖定，不被任務狀態反向阻擋。

L1 自洽驗證結果：單樹閉包、引用完備、狀態與基數健全、條件無矛盾、不變量相容，五項全數通過。

五、L3 紀律、軟性治理提醒與模組擴充流程

5.1 L3 專案狀態檔紀律

檔頭鎖定 project_id 與 L2 葉節點版本快照（例：module: Task@5.0.0.4）。

所有變動須走 L2 宣告操作與約束；不存衍生統計摘要；長篇產出外置並以 Ref 引用。

5.2 軟性治理提醒與圖表表達慣例

L1 提醒（模組間）：不可重疊性、責任明確、互斥與共用、依賴單純。

L2 提醒（模組內）：正確性優先、痛點驅動最小化、演進節制。

模組與元件表達慣例：模組與元件允許同名，不增設硬性命名禁令；圖表與討論時採內外層結構包覆並以 Mx:xxx 或 xxx_mod 標示模組邊界，避免混淆。

5.3 新模組最小化擴充流程

參考既有框架與 record 歷史紀錄找出真實痛點候選。

以最小化原則篩選出單一最必要增量，暫不納入尚未定案或易膨脹項目。

套用 L1 模具與 5 項自洽檢查，遞增四段式版本號（如 5.0.0.5）後出版。
