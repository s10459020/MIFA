# MIFA 0.0.0.6｜Project／Task 精簡規格

狀態：本輪討論修訂基準。來源為原 5.0.0.5（重新定位為 0.0.0.5）及後續討論。原始文件保留。成果軌尚未納入本版的具體定義。

## 架構

L1 定義 Meta、Definition、Function、Constraint、五個原語與單一繼承及五項自洽檢查。沿用 0.0.0.5 的原則。L2 為模組定義，L3 由專案保存單一專案實例及外部 Ref。MIFA 保存各層的儲存規格，MIFA 自身亦可作為 L3 專案。外部交付原件由專案保存。

## M0 Project

```yaml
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
  always: [COUNT(Project) <= 1, UNIQUE(Project.id)]
  allow_only_when:
    - op: init_project
      cond: COUNT(Project) == 0
    - op: close_project
      cond: p.state == ACTIVE
  forbid_when: []
```

## M1 Task

```yaml
module: Task
parent: Project
definition:
  elements:
    - name: Task
      attrs:
        id: ID
        state: State { initial: PENDING, middle: [ACTIVE], terminal: [DONE, TERMINATED] }
        terminate_reason: Text
    - name: Check
      attrs:
        id: ID
        title: Text
        passed: Bool
  relations:
    - name: has_check
      from: Task (task)
      to: Check (check)
      from_card: 1..1
      to_card: 0..*
    - name: depends_on
      from: Task (dependent)
      to: Task (prerequisite)
      from_card: 0..*
      to_card: 0..*
function:
  operations:
    - name: add_task
      inputs: [id: ID]
      effects:
        - create(t: Task { id: input.id, state: PENDING, terminate_reason: "" })
    - name: link_dep
      target: t: Task
      inputs: [prereq: Task]
      effects: [link(depends_on, t, input.prereq)]
    - name: unlink_dep
      target: t: Task
      inputs: [prereq: Task]
      effects: [unlink(depends_on, t, input.prereq)]
    - name: add_check
      target: t: Task
      inputs: [cid: ID, title: Text]
      effects:
        - create(c: Check { id: input.cid, title: input.title, passed: false })
        - link(has_check, t, c)
    - name: set_check_passed
      target: c: Check
      inputs: [passed: Bool]
      effects: [set(c.passed, input.passed)]
    - name: start_task
      target: t: Task
      effects: [set(t.state, ACTIVE)]
    - name: complete_task
      target: t: Task
      effects: [set(t.state, DONE)]
    - name: terminate_task
      target: t: Task
      inputs: [reason: Text]
      effects:
        - set(t.terminate_reason, input.reason)
        - set(t.state, TERMINATED)
constraint:
  always: [UNIQUE(Task.id), UNIQUE(Check.id), ACYCLIC(depends_on)]
  allow_only_when:
    - op: link_dep
      cond: t.state == PENDING AND t != input.prereq
    - op: unlink_dep
      cond: t.state == PENDING
    - op: start_task
      cond: t.state == PENDING AND ALL(dep IN t.depends_on.prerequisite : dep.state == DONE)
    - op: complete_task
      cond: t.state == ACTIVE AND ALL(c IN t.has_check.check : c.passed == true)
    - op: terminate_task
      cond: t.state == PENDING OR t.state == ACTIVE
  forbid_when: []
```

M1 以 extend_op 擴充 close_project，清除目前 L3 專案作用範圍內的 Task、Check、has_check、depends_on。清除須與結案同一原子操作，先解除相關關係再刪除元件。此處為效果描述，extend_op 的具體序列語法仍待確立。

## 調整與邊界

- 移除 has_task 及 Task 操作中的 Project 狀態檢查。L3 一個實例範圍僅含一個 Project。
- Check 的判定可獨立更新，其他模組可直接使用 Check。has_check 表達歸屬，不賦予 Task 對 Check 狀態的控制權。
- 完成 Task 讀取所屬 Check 的 passed。ALL 對空集合為真，故目前允許無 Check 完成。
- 移除無效果的 plan_workflow。規劃如何產生多次操作可由執行者展開。
- 已完成 Task 的 Check 仍可被更新，因此 DONE 表示完成當時通過，後續結果變動不會自動撤銷 DONE。是否需要重新判定尚待決定。
- 上述為討論後的候選定義，尚未由機械檢查器驗證。尚須確認 add_check 的狀態限制、結案擴充語法及跨模組引用清除範圍。
