# MIFA 0.0.0.1｜歷史迭代

來源：TWINMOD v5.0.0.1 基礎規範總表.docx。原文件版號為 5.0.0.1，依後續決議對應為 0.0.0.1。以下保留原文內容與原始識別。

TWINMOD v5.0.0.1 基礎規範總表

文件版本：5.0.0.1（大版本改版前置迭代版）

發布日期：2026-12-17

定位：TWINMOD v5.0 重構起跑基準線，整合三層硬性規範、M0 基準模組、軟性治理提醒與版本迭代規則。

一、版本編號與迭代更新原則

為防止在重構與單模組逐步擴張過程中遺忘既定規則，本框架於大版本重構期間採用四段式版本編號進行迭代存檔：

格式：大版本 . 小版本 . 開發號 . 改版前置號
範例：5.0.0.1 → 5.0.0.2 → ... → 5.0.0（初版正式發布）

大版本（Major）：架構或核心原則發生重大重構時遞增（本次重構為 5）。

小版本（Minor）：功能模組擴充或規範能力增量時遞增。

開發號（Dev）：內部修訂、錯誤修正與細部調整時遞增。

改版前置號（Pre-release Iteration）：專用於大版本初版定案前的逐步迭代保存。待大版本初版（5.0.0）正式發布後，改版前置號將消失，回歸三段式編號（5.0.0）。

二、三層架構總覽與權責邊界

TWINMOD v5.0 將原本繁雜的多層檔案收斂為「兩層接力（原則 → 框架狀態檔 → 專案狀態檔）」的三層結構，加上位於三層之外的外部交付原件邊界：

| 層級 | 維護者 | 本質定位 | 實際存放內容 | 變動約束來源<br>  |
| --- | --- | --- | --- | --- |
| L1 | TWINMOD | 原則（樹外憲法） | 模組模具格式、7 種型別、5 個原語、單一繼承規則、5 項自洽檢查（不含任何領域詞彙） | 框架設計者（極少變動） |
| L2 | TWINMOD | 框架的狀態檔 | 整棵模組繼承樹的當前定義（如 M0: Task 及其子模組） | L1 原則（機械檢查自洽） |
| L3 | 各專案 | 專案的狀態檔 | 該專案的具體任務、依賴、當前進度與外部 Ref 引用 | L2 對應葉節點版本快照 |
| 外部世界 | 各專案／工具 | 交付原件（三層之外） | 實際產出的報告、程式碼、截圖、測試 Log 等實體檔案 | 僅由 L3 透過 Ref 指向位置與雜湊 |

三、L1｜TWINMOD 原則 v1.0（硬性規範・樹外憲法）

L1 完全位於繼承樹之外，不得包含 Task、計畫、紀錄等任何特定領域詞彙。其唯一職責是定義「合法模組如何構成」以及「如何機械驗證葉節點自洽」。

3.1 固定 4 組件模具（禁止自由散文）

Meta（身分與樹位置）：包含 id（全樹唯一名稱）與 parent（唯一父模組 id；全樹僅允許一個 NONE 作為根節點）。

Definition（靜態結構綱要）：

Element：元件無內建「種類」之分，僅定義名稱與屬性。內建型別僅限 7 種：ID、Text、Bool、Int、Enum、State { initial, middle[], terminal[] }、Ref（僅存外部原件位置與雜湊，禁止內嵌正文）。

Relation：定義關係名稱、來源與目標元件、雙向角色名（from_role / to_role）與雙向基數（from_card / to_card）。

Function（原子操作集）：

封閉世界原則（Default-Deny）：任何未在 Function 宣告的操作一律禁止；L3 狀態檔的所有變動（包含計畫編輯與狀態推進）皆必須透過合法宣告的操作執行。

5 個原子原語：create(element)、delete(element)、link(rel, from, to)、unlink(rel, from, to)、set(ref.attr, value)。單一操作內的多個原語具原子性（同成同敗）。

Constraint（規則與約束）：

3 種固定句型：ALWAYS <結構條件>、ALLOW <op> ONLY WHEN <條件>（白名單，繼承疊加時自動取 AND）、FORBID <op> WHEN <條件>（明確禁令）。

固定運算子集合：==、!=、IN、AND、OR、NOT、ALL(x IN S : P)（空集合恆真）、EXISTS(x IN S : P)（空集合恆假）、COUNT(S)、ACYCLIC(rel)、UNIQUE(attr)。

3.2 嚴格單一繼承規則（只增不刪、只收緊不放寬）

| 組件 | 子模組允許（合法擴增） | 子模組禁止（違法破壞）<br>  |
| --- | --- | --- |
| Meta | 指定既有節點為唯一 parent。 | 多重繼承、指向自己或後代成環、建立第二個 Root（NONE）。 |
| Definition | 新增元件與關係；替父元件新增屬性或新增 State 值；收緊父關係基數（例：0..* → 1..*）。 | 刪除或改名父元件／屬性／狀態／關係；更改關係端點型別；放寬基數。 |
| Function | 新增操作；透過 extend_op 替父操作追加新 inputs 與新 effects（新 effects 僅可寫入本子模組新增的元件／屬性／關係）。 | 刪除父操作；修改、覆蓋或移除父操作既有的 inputs 與 effects。 |
| Constraint | 新增 ALWAYS 或 FORBID；對父操作疊加新的 ALLOW ... ONLY WHEN（自動取 AND）。 | 刪除、註銷或改寫父約束；以 OR 繞過父模組的 ALLOW 或 FORBID。 |

3.3 葉節點 5 項機械自洽檢查（Flatten 驗證）

任何 L2 葉節點開放給 L3 專案綁定前，必須沿 Root → ... → Leaf 合併為等效規範 M，並全數通過以下 5 項檢查：

單樹閉包：M 的所有內容皆來自單一祖先鏈，不得跨枝引用。

引用完備：Function 與 Constraint 中出現的每個元件名、屬性名、角色名、狀態值與操作名，皆須在 M 中有明確定義。

狀態與基數健全：每個 State 型別屬性的非初始態皆至少有一條 set 可進入、非終態皆至少有一條 set 可離開、所有 terminal 終態不得作為任何 set 的合法來源態；所有關係基數皆須滿足 min <= max。

條件無矛盾：同一操作合併後的所有 ALLOW ... ONLY WHEN 條件交集（AND）不得恆假（若欲永久停用父操作，應顯式宣告 FORBID）。

不變量相容：沒有任何操作的 effects 會在執行後必然違反任一條 ALWAYS 結構約束。

四、L2｜TWINMOD 框架狀態檔（目前基準：M0 Task）

目前 L2 狀態檔僅放入第 1 顆根模組 M0: Task（v0.0 基準），作為單模組逐步擴張的起點：

```yaml
module: Task
parent: NONE

definition:
  elements:
    - name: Task
      attrs:
        id: ID
        goal: Text
        state: State { initial: PENDING, middle: [ACTIVE], terminal: [DONE] }

  relations:
    - name: depends_on
      from: Task (dependent)
      to: Task (prerequisite)
      to_card: 0..*
      from_card: 0..*

function:
  operations:
    - name: add_task
      inputs: [id: ID, goal: Text]
      effects: [create(t: Task { id: input.id, goal: input.goal, state: PENDING })]

    - name: edit_goal
      target: t: Task
      inputs: [goal: Text]
      effects: [set(t.goal, input.goal)]

    - name: link_dep
      target: t: Task
      inputs: [p: Task]
      effects: [link(depends_on, t, input.p)]

    - name: unlink_dep
      target: t: Task
      inputs: [p: Task]
      effects: [unlink(depends_on, t, input.p)]

    - name: start
      target: t: Task
      effects: [set(t.state, ACTIVE)]

    - name: complete
      target: t: Task
      effects: [set(t.state, DONE)]

constraint:
  always:
    - ACYCLIC(depends_on)
    - UNIQUE(Task.id)

  allow_only_when:
    - op: edit_goal
      cond: t.state == PENDING
    - op: link_dep
      cond: t.state == PENDING AND t != input.p
    - op: unlink_dep
      cond: t.state == PENDING
    - op: start
      cond: t.state == PENDING AND ALL(p IN t.depends_on.prerequisite : p.state == DONE)
    - op: complete
      cond: t.state == ACTIVE

  forbid_when: []
```

自然防呆效果：任務進入 ACTIVE 後，goal 與 depends_on 自動凍結；未宣告 delete_task 與 rename_id，依 Default-Deny 全面禁止；DONE 為終態不可逆。

L1 自洽驗證結果：單樹閉包、引用完備、狀態與基數健全、條件無矛盾、不變量相容，五項全數通過。

五、L3｜專案狀態檔與外部邊界紀律

檔頭鎖定：每個 L3 專案狀態檔必須於檔頭綁定唯一的 project_id 與具體的 L2 葉節點版本快照（例：module: Task@5.0.0.1），防止跨專案紀錄污染與上游改版衝擊。

唯一合法入口：L3 內所有資料的新增、修改、連結與狀態推進，皆須對應 L2 合法宣告的 Function 並通過 Constraint 門檻。

禁止存衍生摘要：如「全案 19/46 完成」等統計數值一律由 L3 資料即時計算，嚴禁手寫存檔。

交付原件外置：長篇報告、規格表、程式碼、截圖等實際成品一律置於三層之外，L3 僅以 Ref 型別指向位置與雜湊。

六、軟性治理提醒清單（不寫進語法）

治理原則定位為設計與審查階段的軟性提醒，不轉化為 L1 的額外語法欄位或機械規則，以避免形成第二套實質規則而與元件定義產生衝突。

6.1 L1 治理提醒（規劃模組邊界與模組間關係時自問）

不可重疊性：新規劃的模組是否與既有模組的功能或責任產生重疊？

責任明確：能否用一句話清楚說出這個模組唯一承擔的責任域？

互斥與共用：該模組與其他模組屬於同責任域的互斥替代（擇一），還是可安全共用？

依賴單純：模組間的依賴路徑是否必要且直接，不繞遠路？

6.2 L2 治理提醒（維護單一模組內部規則時自問）

正確性優先：是否守住防呆底線，寧可攔截操作也絕不允許失真、矛盾或冒充完成？

痛點驅動最小化：砍掉這個欄位或操作，眼前的真實痛點是否依然解得掉？不為假想需求預造複雜度。

演進節制：這次修改是否讓規則變繞？是否應透過升版迭代而非硬改既有快照？

七、已定案的架構共識（簡化決策紀錄）

三層即完備：原討論的「計畫（L3）」與「紀錄（L4）」本質皆為 L2 的專案實例，統一收斂為 L3 專案狀態檔。

元件無內建種類：所謂定義型、狀態型、歷程型並非元件天生種類，而是由 L2 掛載的操作與約束塑造出來的行為表現；L1 只認統一的 Element。

不把儲存技巧混入邏輯層：如 absent_means（缺席即初始態）等省字技巧不進入 L1／L2 語法，保持邏輯模型單純。

消滅舊版 Mode 與 Off 機制：以繼承樹的深度取代離散的 Mode，以綁定父節點取代 Off，根除舊版大量的「關閉模組後仍需保留底線義務」補丁。

八、v4.9.0 核心關注點涵蓋度追蹤表（v5.0.0.1 基準）

| 編號 | 原框架核心關注功能 | 目前涵蓋狀態 | 對應模組<br>  |
| --- | --- | --- | --- |
| F1 | 任務定義、無環依賴圖、開工後目標凍結、防搶跑 | 已涵蓋 | M0: Task |
| F2 | 任務驗收判準與非正常結案（Check 檢核項、跳過理由、TERMINATED 終止） | 待擴充 | — |
| F3 | 交付原件佐證與防冒充完成（Ref 指向外部原件雜湊、無證據不可過關） | 待擴充 | — |
| F4 | 外部寫入安全底線（Attempt、UNKNOWN 狀態、獨立讀回、禁止盲目重試） | 待擴充 | — |
| F5 | 執行歷程與多輪退回紀錄（只增不改軌跡） | 待擴充 | — |
| F6 | 跨人／跨 AI 協作交接（委派、交接驗收、外部等待） | 待擴充 | — |
| F7 | 方向規劃、排程容量與正式報告基準（Planning / Scheduling / Reporting） | 待擴充 | — |
