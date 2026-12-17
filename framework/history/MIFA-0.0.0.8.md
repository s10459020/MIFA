# MIFA 0.0.0.8｜模組規範整理

狀態：探索版。承接 0.0.0.7。本版整理規範呈現，維持 Aspect → Target 與 Task → Check 分離；暫不建立 Target ↔ Check 關係。歷史版本保留。

## L1 · 原則

三個構成為 Definition、Function、Constraint。Definition 包含 Element、屬性與 Relation；Function 定義目標、輸入與效果；Constraint 定義結構不變量及操作准入條件。每項定義可附 description，說明用途、用法與制定方向。description 不代替可判定的條件。

沿用單一繼承、只增不刪與限制收緊。操作以 create、delete、link、unlink、set 組成，同一操作的效果具原子性。未宣告操作不允許。葉節點檢查單樹閉包、引用完備、狀態與基數健全、條件無矛盾、不變量相容。

## L2 · 模組

每個定義的 description 屬於 L2。L3 保存實例值。下列為結構化設計表示，文字中的條件及效果尚未經機械檢查器驗證。

### M0 Project

```yaml
module: Project
parent: NONE
definition:
  elements:
    - name: Project
      description: 代表單一專案的生命週期。每個 L3 僅有一個 Project。
      attrs:
        id: ID
        state: "State { initial: ACTIVE, middle: [], terminal: [CLOSED] }"
  relations: []
function:
  operations:
    - name: init_project
      description: 建立 L3 時初始化 Project。
      inputs: ["id: ID"]
      effects: ["create(p: Project { id: input.id, state: ACTIVE })"]
    - name: close_project
      description: 結束專案。
      target: "p: Project"
      effects: ["set(p.state, CLOSED)"]
constraint:
  always: []
  allow_only_when:
    - op: close_project
      cond: p.state == ACTIVE
  forbid_when: []
```

Project 唯一性由 L3 結構保證。init_project 僅在建立 L3 時執行一次。

### M1 Task

```yaml
module: Task
parent: Project
definition:
  elements:
    - name: Task
      description: 定義具有獨立執行目的的工作，透過前置依賴與檢核推進狀態。
      attrs:
        id: ID
        state: "State { initial: PENDING, middle: [ACTIVE], terminal: [DONE, TERMINATED] }"
        terminate_reason: Text
    - name: Check
      description: 保存工作檢核項目及其判定，可由其他模組獨立使用。
      attrs:
        id: ID
        title: Text
        passed: Bool
  relations:
    - name: has_check
      description: 指定 Check 所屬的 Task。
      from: "Task (task)"
      to: "Check (check)"
      from_card: 1..1
      to_card: 0..*
    - name: depends_on
      description: 指定 Task 的必要前置工作。
      from: "Task (dependent)"
      to: "Task (prerequisite)"
      from_card: 0..*
      to_card: 0..*
function:
  operations:
    - name: add_task
      description: 建立待執行工作。
      inputs: ["id: ID"]
      effects: ['create(t: Task { id: input.id, state: PENDING, terminate_reason: "" })']
    - name: link_dep
      description: 新增前置依賴。
      target: "t: Task"
      inputs: ["prereq: Task"]
      effects: ["link(depends_on, t, input.prereq)"]
    - name: unlink_dep
      description: 移除前置依賴。
      target: "t: Task"
      inputs: ["prereq: Task"]
      effects: ["unlink(depends_on, t, input.prereq)"]
    - name: add_check
      description: 建立工作檢核並連結所屬 Task。
      target: "t: Task"
      inputs: ["cid: ID", "title: Text"]
      effects: ["create(c: Check { id: input.cid, title: input.title, passed: false })", "link(has_check, t, c)"]
    - name: set_check_passed
      description: 更新指定 Check 的判定結果。
      target: "c: Check"
      inputs: ["passed: Bool"]
      effects: ["set(c.passed, input.passed)"]
    - name: start_task
      description: 啟動已滿足前置條件的工作。
      target: "t: Task"
      effects: ["set(t.state, ACTIVE)"]
    - name: complete_task
      description: 所屬檢核通過後完成工作。
      target: "t: Task"
      effects: ["set(t.state, DONE)"]
    - name: terminate_task
      description: 終止工作並保存原因。
      target: "t: Task"
      inputs: ["reason: Text"]
      effects: ["set(t.terminate_reason, input.reason)", "set(t.state, TERMINATED)"]
constraint:
  always:
    - "UNIQUE(Task.id)"
    - "UNIQUE(Check.id)"
    - "ACYCLIC(depends_on)"
  allow_only_when:
    - op: link_dep
      cond: t.state == PENDING AND t != input.prereq
    - op: unlink_dep
      cond: t.state == PENDING
    - op: start_task
      cond: "t.state == PENDING AND ALL(dep IN t.depends_on.prerequisite : dep.state == DONE)"
    - op: complete_task
      cond: "t.state == ACTIVE AND ALL(c IN t.has_check.check : c.passed == true)"
    - op: terminate_task
      cond: t.state == PENDING OR t.state == ACTIVE
  forbid_when: []
```

Task 不保存或檢查 Project 狀態。Check 更新不受 Task 狀態限制。ALL 對空集合為真，現行設計允許無 Check 的 Task 完成。已完成 Task 的 Check 更新不自動改變 Task 狀態。

M1 透過 extend_op 擴充 close_project，在結案同一原子操作中解除相關關係並清除本專案的 Task、Check。具體擴充語法仍待驗證。

### M2 Outcome

目前以 Task 為父模組形成單一繼承葉，供單一 L3 同時使用兩軌定義。此位置為本版的組合方式，仍可在後續研究繼承適切性。

```yaml
module: Outcome
parent: Task
definition:
  elements:
    - name: Aspect
      description: 依成果內容分類面向，容納該面向的 Target 清單。
      attrs:
        id: ID
        title: Text
    - name: Target
      description: 定義所屬 Aspect 下可獨立評估的預期成果及完整成立標準。
      attrs:
        id: ID
        criteria: Text
  relations:
    - name: has_target
      description: 表達每個 Target 所屬的 Aspect。
      from: "Aspect (aspect)"
      to: "Target (target)"
      from_card: 1..1
      to_card: 0..*
function:
  operations:
    - name: add_aspect
      description: 建立成果面向。
      inputs: ["id: ID", "title: Text"]
      effects: ["create(a: Aspect { id: input.id, title: input.title })"]
    - name: add_target
      description: 建立成果清單項目並連結其面向。
      target: "a: Aspect"
      inputs: ["id: ID", "criteria: Text"]
      effects: ["create(t: Target { id: input.id, criteria: input.criteria })", "link(has_target, a, t)"]
constraint:
  always: ["UNIQUE(Aspect.id)", "UNIQUE(Target.id)"]
  allow_only_when: []
  forbid_when: []
```

M2 透過 extend_op(close_project) 補入清除 has_target、Target 與 Aspect 的效果。兩軌間沒有 uses_check，不以 Task 或 Check 完成推定 Target 成立。成果判定與認列操作尚待定義。

## L3 · 專案實例

每個 L3 保存一個 Project、所採模組快照與其元件實例及關係。實際資料由各專案保存，交付原件以 Ref 引用。MIFA 定義各層儲存規格，亦可作為自己的 L3 專案。

## 本版關係

- Aspect → Target：成果清單。
- Task → Check：工作檢核。
- Task → Task：工作前置依賴。
- Target 與 Check 的連動留至下一版研究。

## 本版範圍

本版為設計規格，尚無可執行的完整驗證器。模組擴充語法、儲存格式及成果認列行為仍需後續驗證。

## 規範資源

現行規範保存於 `current/MIFA.md`。版本快照保存於 `specs/`。閱讀器位於 `docs/`，直接讀取現行規範。各專案的 L3 實例由各專案保存。
