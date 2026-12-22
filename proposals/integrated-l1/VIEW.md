# MIFA 系統模型

由模型的模組、型別及行為定義產生。

## 模組依賴

```mermaid
flowchart TD
    M0["Feedback"]
    M1["Outcome"]
    M2["Plan"]
    M3["Project"]
    M4["Core"]
    M0 -.-> M4
    M1 -.-> M4
    M1 -.-> M2
    M2 -.-> M4
    M2 -.-> M3
    M2 -.-> M0
    M3 -.-> M4
```

## Feedback

```mermaid
classDiagram
    class D002["Feedback · D002"]
    class D002 {
        ID id
        Text content
        Text_or_Null context
    }
    class D003["Issue · D003"]
    class D003 {
        ID id
        Text title
        Text content
    }
```

### 型別

| 定義 | 結構 |
|---|---|
| Feedback · D002 | id ID, content Text, context Text \| Null |
| Issue · D003 | id ID, title Text, content Text |
| Ref_D002 · Ref_D002 | $ref Text |
| Ref_D003 · Ref_D003 | $ref Text |

### 行為

| 操作 | 輸入 | 輸出 | 說明 |
|---|---|---|---|
| F003 · add_feedback | id ID, content Text, context Text \| Null | Null | 快速記錄，允許重複。 |
| F004 · add_issue | id ID, title Text, content Text | Null | 建立統整後的主題。 |
| F005 · revise_issue | i Ref_D003, title Text, content Text | Null | 補充既有主題，保留有意義的差異。 |
| F006 · remove_feedback | f Ref_D002, confirmed Bool | Null | 僅在確認資訊已由 Issue 承接後清除。 |
| F007 · remove_issue | i Ref_D003, confirmed Bool | Null | 確認處理完成且無須保留後移除。 |
| F008 · integrate |  | BLOCKED \| DONE \| UNKNOWN | 由執行者依內容判斷同題與差異，逐次確認寫入成功後才清除對應原始紀錄。失敗或未知時保留並重新讀取核對。 |
| F009 · get_issues |  | list<Ref_D003> | 唯讀取得 Issue 集合，供 REPLAN 使用。 |

#### F008 · integrate

```mermaid
flowchart TD
    N001["N001 · read"]
    N002{"N002 · decide"}
    N003["N003 · apply"]
    N004["N004 · refresh"]
    N005(["N005 · done"])
    N006(["N006 · blocked"])
    N007(["N007 · unknown"])
    N001 --> N002
    N002 -->|change| N003
    N002 -->|done| N005
    N002 -->|blocked| N006
    N003 -->|success| N001
    N003 -->|failure| N004
    N004 -->|known| N002
    N004 -->|unknown| N007
```

- **N001** read · 來源 D002, D003
- **N002** decide
- **N003** apply · 可呼叫 F004, F005, F006
- **N004** refresh · 來源 D002, D003
- **N005** done
- **N006** blocked
- **N007** unknown

<details>
<summary>執行定義</summary>

<details>
<summary>C003(graph, input, bindings)</summary>

```text
primitive "nonblank"(primitive "get"(input, "content"))
```

</details>

<details>
<summary>C004(graph, input, bindings)</summary>

```text
if primitive "nonblank"(primitive "get"(input, "title")) then if primitive "nonblank"(primitive "get"(input, "content")) then true else false else false
```

</details>

<details>
<summary>C005(graph, input, bindings)</summary>

```text
if primitive "nonblank"(primitive "get"(input, "title")) then if primitive "nonblank"(primitive "get"(input, "content")) then true else false else false
```

</details>

<details>
<summary>C006(graph, input, bindings)</summary>

```text
primitive "eq"(primitive "get"(input, "confirmed"), true)
```

</details>

<details>
<summary>C007(graph, input, bindings)</summary>

```text
primitive "eq"(primitive "get"(input, "confirmed"), true)
```

</details>

<details>
<summary>F003(graph, input)</summary>

```text
let bindings = {} in if "C003"(graph, input, {}) then let graph = primitive "graph_create"(graph, "D002", primitive "put"(primitive "put"(primitive "put"({}, "id", primitive "get"(input, "id")), "content", primitive "get"(input, "content")), "context", primitive "get"(input, "context"))) in primitive "put"(primitive "put"({}, "state", graph), "result", null) else primitive "fail"("admission F003")
```

</details>

<details>
<summary>F004(graph, input)</summary>

```text
let bindings = {} in if "C004"(graph, input, {}) then let graph = primitive "graph_create"(graph, "D003", primitive "put"(primitive "put"(primitive "put"({}, "id", primitive "get"(input, "id")), "title", primitive "get"(input, "title")), "content", primitive "get"(input, "content"))) in primitive "put"(primitive "put"({}, "state", graph), "result", null) else primitive "fail"("admission F004")
```

</details>

<details>
<summary>F005(graph, input)</summary>

```text
let bindings = {} in if "C005"(graph, input, {}) then let graph = primitive "graph_set"(graph, primitive "get"(input, "i"), "title", primitive "get"(input, "title")) in let graph = primitive "graph_set"(graph, primitive "get"(input, "i"), "content", primitive "get"(input, "content")) in primitive "put"(primitive "put"({}, "state", graph), "result", null) else primitive "fail"("admission F005")
```

</details>

<details>
<summary>F006(graph, input)</summary>

```text
let bindings = {} in if "C006"(graph, input, {}) then let graph = primitive "graph_delete"(graph, primitive "get"(input, "f")) in primitive "put"(primitive "put"({}, "state", graph), "result", null) else primitive "fail"("admission F006")
```

</details>

<details>
<summary>F007(graph, input)</summary>

```text
let bindings = {} in if "C007"(graph, input, {}) then let graph = primitive "graph_delete"(graph, primitive "get"(input, "i")) in primitive "put"(primitive "put"({}, "state", graph), "result", null) else primitive "fail"("admission F007")
```

</details>

<details>
<summary>F008(graph, input)</summary>

```text
let bindings = {} in primitive "put"(primitive "put"({}, "state", graph), "result", null)
```

</details>

<details>
<summary>FCF008_N003_F006(graph, input, bindings)</summary>

```text
primitive "eq"(primitive "get"(input, "confirmed"), true)
```

</details>

<details>
<summary>F009(graph, input)</summary>

```text
let bindings = {} in primitive "put"(primitive "put"({}, "state", graph), "result", primitive "graph_collection"(graph, "D003"))
```

</details>

</details>

## Outcome

```mermaid
classDiagram
    class D006["Aspect · D006"]
    class D006 {
        ID id
        Text title
    }
    class D007["Target · D007"]
    class D007 {
        ID id
        Text criteria
        PositiveInt weight
        OPEN_or_DONE state
    }
    class D005["Check · D005"]
    class D005 {
        ID id
        Text title
        OPEN_or_DONE state
    }
    D006 "1..1" -- "0..*" D007 : R003
    D007 "0..*" -- "0..*" D005 : R004
```

### 型別

| 定義 | 結構 |
|---|---|
| Aspect · D006 | id ID, title Text |
| Target · D007 | id ID, criteria Text, weight PositiveInt, state OPEN \| DONE |
| Ref_D006 · Ref_D006 | $ref Text |
| Ref_D007 · Ref_D007 | $ref Text |

### 行為

| 操作 | 輸入 | 輸出 | 說明 |
|---|---|---|---|
| F025 · add_aspect | id ID, title Text | Null | 建立 Aspect，記錄其 ID 與標題。 |
| F026 · add_target | a Ref_D006, id ID, criteria Text, weight PositiveInt | Null | 建立 OPEN Target，記錄判定條件與權重，並連結所屬 Aspect。 |
| F027 · register_check | t Ref_D007, c Ref_D005 | Null | 將 Check 連結至 Target，供成果判定使用。 |
| F028 · unregister_check | t Ref_D007, c Ref_D005 | Null | 解除 Target 與指定 Check 的連結。 |
| F029 · complete_target | t Ref_D007 | Null | 認列 OPEN Target。成果成立由呼叫者依目標判定。 |
| F030 · reopen_target | t Ref_D007 | Null | 重開 Target；Check 狀態獨立，Check 重開不自動變更 Target。 |
| F031 · calculate_progress | a Ref_D006 | NumberOrNull | 進度為 DONE Target 權重總和除以全部 Target 權重總和；無 Target 時回傳 null。查詢不寫入 Target。 |
| F032 · outcome_planning | purpose Text | BLOCKED \| DONE \| UNKNOWN | 成果導向規劃。依成果證據判斷計畫缺口，必要時組合 Plan 的 F023，再核對承接。無 Target 或證據不足時停止並保留未知。計畫覆蓋不代表成果完成，不自動認列 Target 或清除 Issue。 |

#### F032 · outcome_planning

```mermaid
flowchart TD
    N001["N001 · read_outcomes"]
    N002{"N002 · assess_coverage"}
    N003["N003 · plan_work"]
    N004["N004 · read_outcomes"]
    N005{"N005 · verify_coverage"}
    N006(["N006 · done"])
    N007(["N007 · unknown"])
    N008(["N008 · blocked"])
    N001 --> N002
    N002 -->|change| N003
    N002 -->|covered| N006
    N002 -->|unknown| N007
    N002 -->|blocked| N008
    N003 -->|success| N004
    N003 -->|failure| N007
    N004 --> N005
    N005 -->|covered| N006
    N005 -->|remaining| N008
    N005 -->|unknown| N007
```

- **N001** read_outcomes · 來源 D006, D007, D005, R003, R004, D004, R001, R002
- **N002** 依 Aspect、Target 判定條件、相關 Check 證據與現行 Task 承接，判斷成果缺口。無 Target 或證據不足時保留未知。只檢視，不認列成果。
- **N003** 以本次目的呼叫 F023，交由 Plan 依其准入、核可與限制規劃 Task、Check 及依賴。 · 可呼叫 F023
- **N004** read_outcomes · 來源 D006, D007, D005, R003, R004, D004, R001, R002
- **N005** 核對新計畫是否承接成果缺口；尚有缺口時停止並保留未承接事項，避免無進展重複規劃。
- **N006** done
- **N007** unknown
- **N008** blocked

<details>
<summary>執行定義</summary>

<details>
<summary>C021(graph, input, bindings)</summary>

```text
primitive "eq"(primitive "graph_get"(graph, primitive "get"(input, "t"), "state"), "OPEN")
```

</details>

<details>
<summary>C022(graph, input, bindings)</summary>

```text
primitive "eq"(primitive "graph_get"(graph, primitive "get"(input, "t"), "state"), "DONE")
```

</details>

<details>
<summary>C025(graph, input, bindings)</summary>

```text
primitive "eq"(primitive "graph_get"(graph, primitive "get"(input, "t"), "state"), "OPEN")
```

</details>

<details>
<summary>C026(graph, input, bindings)</summary>

```text
primitive "eq"(primitive "graph_get"(graph, primitive "get"(input, "t"), "state"), "OPEN")
```

</details>

<details>
<summary>C027(graph, input, bindings)</summary>

```text
primitive "nonblank"(primitive "get"(input, "purpose"))
```

</details>

<details>
<summary>F025(graph, input)</summary>

```text
let bindings = {} in let graph = primitive "graph_create"(graph, "D006", primitive "put"(primitive "put"({}, "id", primitive "get"(input, "id")), "title", primitive "get"(input, "title"))) in primitive "put"(primitive "put"({}, "state", graph), "result", null)
```

</details>

<details>
<summary>F026(graph, input)</summary>

```text
let bindings = {} in let graph = primitive "graph_create"(graph, "D007", primitive "put"(primitive "put"(primitive "put"(primitive "put"({}, "id", primitive "get"(input, "id")), "criteria", primitive "get"(input, "criteria")), "weight", primitive "get"(input, "weight")), "state", "OPEN")) in let graph = primitive "graph_link"(graph, "R003", primitive "get"(input, "a"), primitive "put"({}, "$ref", primitive "ref_key"("D007", primitive "get"(input, "id")))) in primitive "put"(primitive "put"({}, "state", graph), "result", null)
```

</details>

<details>
<summary>F027(graph, input)</summary>

```text
let bindings = {} in if "C025"(graph, input, {}) then let graph = primitive "graph_link"(graph, "R004", primitive "get"(input, "t"), primitive "get"(input, "c")) in primitive "put"(primitive "put"({}, "state", graph), "result", null) else primitive "fail"("admission F027")
```

</details>

<details>
<summary>F028(graph, input)</summary>

```text
let bindings = {} in if "C026"(graph, input, {}) then let graph = primitive "graph_unlink"(graph, "R004", primitive "get"(input, "t"), primitive "get"(input, "c")) in primitive "put"(primitive "put"({}, "state", graph), "result", null) else primitive "fail"("admission F028")
```

</details>

<details>
<summary>F029(graph, input)</summary>

```text
let bindings = {} in if "C021"(graph, input, {}) then let graph = primitive "graph_set"(graph, primitive "get"(input, "t"), "state", "DONE") in primitive "put"(primitive "put"({}, "state", graph), "result", null) else primitive "fail"("admission F029")
```

</details>

<details>
<summary>F030(graph, input)</summary>

```text
let bindings = {} in if "C022"(graph, input, {}) then let graph = primitive "graph_set"(graph, primitive "get"(input, "t"), "state", "OPEN") in primitive "put"(primitive "put"({}, "state", graph), "result", null) else primitive "fail"("admission F030")
```

</details>

<details>
<summary>Q3(items, graph, input, bindings)</summary>

```text
if primitive "empty"(items) then 0 else let item = primitive "head"(items) in if primitive "eq"(primitive "graph_get"(graph, item, "state"), "DONE") then primitive "sub"(primitive "graph_get"(graph, item, "weight"), primitive "sub"(0, "Q3"(primitive "tail"(items), graph, input, bindings))) else "Q3"(primitive "tail"(items), graph, input, bindings)
```

</details>

<details>
<summary>Q4(items, graph, input, bindings)</summary>

```text
if primitive "empty"(items) then 0 else let item = primitive "head"(items) in if true then primitive "sub"(primitive "graph_get"(graph, item, "weight"), primitive "sub"(0, "Q4"(primitive "tail"(items), graph, input, bindings))) else "Q4"(primitive "tail"(items), graph, input, bindings)
```

</details>

<details>
<summary>F031(graph, input)</summary>

```text
let bindings = {} in primitive "put"(primitive "put"({}, "state", graph), "result", primitive "percent"("Q3"(primitive "graph_neighbors"(graph, "R003", primitive "get"(input, "a")), graph, input, bindings), "Q4"(primitive "graph_neighbors"(graph, "R003", primitive "get"(input, "a")), graph, input, bindings)))
```

</details>

<details>
<summary>F032(graph, input)</summary>

```text
let bindings = {} in if "C027"(graph, input, {}) then primitive "put"(primitive "put"({}, "state", graph), "result", null) else primitive "fail"("admission F032")
```

</details>

</details>

## Plan

```mermaid
classDiagram
    class D004["Task · D004"]
    class D004 {
        ID id
        Text purpose
        PENDING_or_ACTIVE_or_DONE_or_TERMINATED state
        Text_or_Null note
        RESEARCH_or_IMPLEMENTATION_or_RECONCILIATION_or_REPLAN_or_REVIEW type
    }
    class D005["Check · D005"]
    class D005 {
        ID id
        Text title
        OPEN_or_DONE state
    }
    D004 "0..*" -- "0..*" D004 : R001
    D004 "0..*" -- "0..*" D005 : R002
```

### 型別

| 定義 | 結構 |
|---|---|
| Task · D004 | id ID, purpose Text, state PENDING \| ACTIVE \| DONE \| TERMINATED, note Text \| Null, type RESEARCH \| IMPLEMENTATION \| RECONCILIATION \| REPLAN \| REVIEW |
| Check · D005 | id ID, title Text, state OPEN \| DONE |
| Ref_D004 · Ref_D004 | $ref Text |
| Ref_D005 · Ref_D005 | $ref Text |

### 工作方法

#### RESEARCH

分析、研究、設計

1. 取得目的與既有資訊
2. 辨識未知及必要證據
3. 分析、比較或實驗
4. 形成有據結論；證據不足時繼續取得，無法取得則記錄限制
5. 依原 Check 核對交付；不足且無法繼續時受阻

#### IMPLEMENTATION

執行已確定變更

1. 核對已確定要求與現況
2. 確認影響範圍
3. 執行合法修改
4. 驗證結果；不符時在授權範圍內修正再驗證，受阻則保留現況
5. 核對 Check 與交付

#### RECONCILIATION

蒐集意見與清點 Issue

1. 讀取 Feedback 與 Issue
2. 統整同題及差異
3. 建立或補充 Issue
4. 確認承接後清除對應 Feedback
5. 交付清點結果

#### REPLAN

視需要重新規劃

1. 讀取計畫、成果、Check 與 Issue
2. 比對現況
3. 判斷維持或調整
4. 依需要修訂 Task 與依賴
5. 核對規劃結果

#### REVIEW

審查現況與提出建議

1. 核對原始目標與近期脈絡
2. 整理已做、在做及待做工作
3. 依需要核對證據與提出發現
4. 提交報告與建議
5. 等待使用者確認後才依核可內容更新脈絡或規劃


### 行為

| 操作 | 輸入 | 輸出 | 說明 |
|---|---|---|---|
| F010 · add_task | id ID, purpose Text, type RESEARCH \| IMPLEMENTATION \| RECONCILIATION \| REPLAN \| REVIEW | Null | 建立 PENDING 任務，記錄目的與 Type。 |
| F011 · revise_task | t Ref_D004, purpose Text, type RESEARCH \| IMPLEMENTATION \| RECONCILIATION \| REPLAN \| REVIEW | Null | 修訂待執行任務的目的與 Type。 |
| F012 · link_dep | t Ref_D004, pre Ref_D004 | Null | 將指定前置任務加入任務依賴。 |
| F013 · unlink_dep | t Ref_D004, pre Ref_D004 | Null | 解除指定的任務依賴。 |
| F014 · add_check | id ID, title Text | Null | 建立 OPEN 檢核項目。 |
| F015 · link_check | t Ref_D004, c Ref_D005 | Null | 將檢核項目連結至待執行任務。 |
| F016 · unlink_check | t Ref_D004, c Ref_D005 | Null | 解除待執行任務與檢核項目的連結。 |
| F017 · complete_check | c Ref_D005 | Null | 依確認的 Check 判定更新其狀態；Task 執行流程須透過 F024 的檢核入口。 |
| F018 · reopen_check | c Ref_D005 | Null | 將 DONE 檢核項目重新設為 OPEN。 |
| F019 · start_task | t Ref_D004 | Null | 在前置任務完成後將 PENDING 任務設為 ACTIVE。 |
| F020 · complete_task | t Ref_D004, note Text \| Null | Null | 完成前核對交付及關聯 Check。未提供 note 時保留原值；提供時須保留既有 Section 歷史與已執行事實。 同一 Section 的相同紀錄合併，衝突回報；無法保留歷史時拒絕寫入。 note 為 JSON 物件文字；終止原因記於 reason。 |
| F021 · terminate_task | t Ref_D004, note Text | Null | 終止時保留既有 Section 歷史與已執行事實，並記錄終止原因。 同一 Section 的相同紀錄合併，衝突回報；無法保留歷史時拒絕寫入。 note 為 JSON 物件文字；終止原因記於 reason。 |
| F022 · clear_tasks | p Ref_D001, t Ref_D004, confirmed Bool | Null | 僅清除唯一已關閉專案中，經確認從未執行、無紀錄及外部引用的指定 Task。呼叫者須核對從未執行的證據；刪除時保留 Check。 confirmed 表示呼叫者已核對從未執行的證據。 |
| F023 · planning | purpose Text | BLOCKED \| DONE \| UNKNOWN | REPLAN 專用規劃流程。讀取 Issue、現行工作及 Check，依需要調整 Task，維持原計畫亦可完成。 先核對近期脈絡；需更新時提出原因與內容，取得使用者核可後保存前版及原因，未核可不得進入重新編排。無須更新則保留原脈絡。核對未完成工作與依賴，保留已執行事實；無須變更可完成規劃。 |
| F024 · execute_task | t Ref_D004 | BLOCKED \| DONE \| UNKNOWN | 依 Task ID 及其 Type 執行；PENDING 由入口合法啟動，ACTIVE 由本流程讀取入口接續。阻塞保留現況，未知先核對效果。 Task 共通流程先讀取目的、規則與 Check；PENDING 依 F019／C013 啟動，ACTIVE 接續。依 Type 執行主任務，核對交付與 Check 後才依 F020 完成。結果未知先重新讀取，仍未知則停止。Section 按需產生，核對所屬 Task 目的與適用規則、執行、核對並保存結果；不限時序因果，獨立且符合准入的工作可並行。S001 預設直接處理完整目標，僅有分節價值時新增 Section。Temp 是無正式 Task 編號的臨時任務，仍須有目的、完成條件並遵守適用 Type 與 Section 規則；必要時保存接續位置。 Section 結束核對並追加本節結果，同一 Section 不重複追加；結尾依 L1 guidance 推薦，預告不建立 Section。暫停 Task 保留原因、目前 Section 與接續條件，未獲接續指示不得執行。 執行前核對暫停原因、Section 與接續條件；Temp 完成後依使用者指示及原任務准入決定返回。 |

#### F023 · planning

```mermaid
flowchart TD
    N008["N008 · read"]
    N009{"N009 · decide"}
    N010["N010 · apply"]
    N011["N011 · refresh"]
    N012(["N012 · done"])
    N013(["N013 · blocked"])
    N014(["N014 · unknown"])
    N029{"N029 · direction"}
    N031{"N031 · discussion"}
    N030{"N030 · context_need"}
    N032{"N032 · approval"}
    N033{"N033 · context_saved"}
    N008 --> N029
    N009 -->|change| N010
    N009 -->|done| N012
    N009 -->|blocked| N013
    N010 -->|success| N008
    N010 -->|failure| N011
    N011 -->|known| N009
    N011 -->|unknown| N014
    N029 -->|clear| N030
    N029 -->|discuss| N031
    N029 -->|blocked| N013
    N031 -->|confirmed| N029
    N031 -->|pending| N013
    N030 -->|keep| N009
    N030 -->|update| N032
    N032 -->|confirmed| N033
    N032 -->|pending| N013
    N033 -->|known| N009
    N033 -->|unknown| N014
```

- **N008** read · 來源 D001, D004, D005, R001, R002, D003 · 可呼叫 F009
- **N009** decide
- **N010** apply · 可呼叫 F010, F011, F021, F012, F013, F014, F015, F016
- **N011** refresh · 來源 D001, D004, D005, R001, R002, D003
- **N012** done
- **N013** blocked
- **N014** unknown
- **N029** 方向有衝突或疑慮時先與使用者討論。
- **N031** 討論收束後重新核對方向。
- **N030** 核對近期脈絡是否需要更新。
- **N032** 核對使用者對具體更新內容與原因的核可證據。
- **N033** 核對新脈絡、前版與原因已保存；未知時停止並重新讀取。

#### F024 · execute_task

```mermaid
flowchart TD
    N015["N015 · read"]
    N016{"N016 · type"}
    N017{"N017 · research"}
    N018{"N018 · implementation"}
    N019["N019 · reconcile"]
    N020["N020 · replan"]
    N021["N021 · verify"]
    N022{"N022 · assess"}
    N027["N027 · check"]
    N023["N023 · complete"]
    N024(["N024 · done"])
    N025(["N025 · blocked"])
    N026(["N026 · unknown"])
    N028{"N028 · review"}
    N034{"N034 · suspension"}
    N015 --> N034
    N016 -->|RESEARCH| N017
    N016 -->|IMPLEMENTATION| N018
    N016 -->|RECONCILIATION| N019
    N016 -->|REPLAN| N020
    N016 -->|blocked| N025
    N016 -->|REVIEW| N028
    N017 -->|more| N017
    N017 -->|ready| N021
    N017 -->|blocked| N025
    N018 -->|more| N018
    N018 -->|ready| N021
    N018 -->|blocked| N025
    N019 -->|success| N021
    N019 -->|failure| N026
    N020 -->|success| N021
    N020 -->|failure| N026
    N021 --> N022
    N022 -->|pass| N023
    N022 -->|more| N016
    N022 -->|blocked| N025
    N022 -->|check| N027
    N027 -->|success| N021
    N027 -->|failure| N026
    N023 -->|success| N024
    N023 -->|failure| N026
    N028 -->|more| N028
    N028 -->|ready| N021
    N028 -->|blocked| N025
    N034 -->|clear| N016
    N034 -->|paused| N025
    N034 -->|unknown| N026
```

- **N015** read · 來源 D004, D005, R002, R001
- **N016** 依 ACTIVE Task 的主要 Type 選擇工作方法。
- **N017** 依 task_types.RESEARCH 執行研究；由執行者判定交付是否充分。
- **N018** 依 task_types.IMPLEMENTATION 執行合法修改及驗證。
- **N019** reconcile · 可呼叫 F008
- **N020** replan · 可呼叫 F023
- **N021** verify · 來源 D004, D005, R002, R001
- **N022** 核對原 Task 交付與 Check。僅在證據支持該 OPEN Check 時選擇 check；全部 Check DONE 且交付充分時選擇 pass。
- **N027** 呼叫 F017 完成目前 Task 已驗證且關聯的 Check；逐筆確認效果後重新讀取。 · 可呼叫 F017
- **N023** complete · 可呼叫 F020
- **N024** done
- **N025** blocked
- **N026** unknown
- **N028** 核對原始目標與近期脈絡，整理已做、在做與待做工作，提交發現與建議。使用建議更新脈絡或規劃前須取得使用者核可。
- **N034** 核對暫停紀錄；解除暫停須有使用者接續指示並符合保存的接續條件。

<details>
<summary>執行定義</summary>

<details>
<summary>C008(graph, input, bindings)</summary>

```text
primitive "graph_acyclic"(graph, "R001")
```

</details>

<details>
<summary>C009(graph, input, bindings)</summary>

```text
primitive "nonblank"(primitive "get"(input, "purpose"))
```

</details>

<details>
<summary>C010(graph, input, bindings)</summary>

```text
if primitive "eq"(primitive "graph_get"(graph, primitive "get"(input, "t"), "state"), "PENDING") then if primitive "nonblank"(primitive "get"(input, "purpose")) then true else false else false
```

</details>

<details>
<summary>C011(graph, input, bindings)</summary>

```text
if primitive "eq"(primitive "graph_get"(graph, primitive "get"(input, "t"), "state"), "PENDING") then if if primitive "eq"(primitive "get"(input, "t"), primitive "get"(input, "pre")) then false else true then true else false else false
```

</details>

<details>
<summary>C012(graph, input, bindings)</summary>

```text
primitive "eq"(primitive "graph_get"(graph, primitive "get"(input, "t"), "state"), "PENDING")
```

</details>

<details>
<summary>Q1(items, graph, input, bindings)</summary>

```text
if primitive "empty"(items) then true else let item = primitive "head"(items) in if primitive "eq"(primitive "graph_get"(graph, item, "state"), "DONE") then "Q1"(primitive "tail"(items), graph, input, bindings) else false
```

</details>

<details>
<summary>C013(graph, input, bindings)</summary>

```text
if primitive "eq"(primitive "graph_get"(graph, primitive "get"(input, "t"), "state"), "PENDING") then if "Q1"(primitive "graph_neighbors"(graph, "R001", primitive "get"(input, "t")), graph, input, bindings) then true else false else false
```

</details>

<details>
<summary>Q2(items, graph, input, bindings)</summary>

```text
if primitive "empty"(items) then true else let item = primitive "head"(items) in if primitive "eq"(primitive "graph_get"(graph, item, "state"), "DONE") then "Q2"(primitive "tail"(items), graph, input, bindings) else false
```

</details>

<details>
<summary>C014(graph, input, bindings)</summary>

```text
if primitive "eq"(primitive "graph_get"(graph, primitive "get"(input, "t"), "state"), "ACTIVE") then if "Q2"(primitive "graph_neighbors"(graph, "R002", primitive "get"(input, "t")), graph, input, bindings) then true else false else false
```

</details>

<details>
<summary>C015(graph, input, bindings)</summary>

```text
if if primitive "eq"(primitive "graph_get"(graph, primitive "get"(input, "t"), "state"), "PENDING") then true else if primitive "eq"(primitive "graph_get"(graph, primitive "get"(input, "t"), "state"), "ACTIVE") then true else false then if primitive "nonblank"(primitive "get"(input, "note")) then true else false else false
```

</details>

<details>
<summary>C016(graph, input, bindings)</summary>

```text
primitive "eq"(primitive "graph_get"(graph, primitive "get"(input, "c"), "state"), "OPEN")
```

</details>

<details>
<summary>C017(graph, input, bindings)</summary>

```text
primitive "eq"(primitive "graph_get"(graph, primitive "get"(input, "c"), "state"), "DONE")
```

</details>

<details>
<summary>C018(graph, input, bindings)</summary>

```text
if primitive "eq"(primitive "graph_get"(graph, primitive "get"(input, "p"), "state"), "CLOSED") then if primitive "eq"(primitive "graph_count"(graph, "D001"), 1) then if primitive "eq"(primitive "graph_get"(graph, primitive "get"(input, "t"), "state"), "PENDING") then if primitive "eq"(primitive "graph_get"(graph, primitive "get"(input, "t"), "note"), null) then if primitive "eq"(primitive "size"(primitive "graph_incoming"(graph, "R001", primitive "get"(input, "t"))), 0) then if primitive "eq"(primitive "get"(input, "confirmed"), true) then true else false else false else false else false else false else false
```

</details>

<details>
<summary>C019(graph, input, bindings)</summary>

```text
primitive "nonblank"(primitive "get"(input, "purpose"))
```

</details>

<details>
<summary>C020(graph, input, bindings)</summary>

```text
primitive "eq"(primitive "graph_get"(graph, primitive "get"(input, "t"), "state"), "ACTIVE")
```

</details>

<details>
<summary>F010(graph, input)</summary>

```text
let bindings = {} in if "C009"(graph, input, {}) then let graph = primitive "graph_create"(graph, "D004", primitive "put"(primitive "put"(primitive "put"(primitive "put"(primitive "put"({}, "id", primitive "get"(input, "id")), "purpose", primitive "get"(input, "purpose")), "state", "PENDING"), "note", null), "type", primitive "get"(input, "type"))) in primitive "put"(primitive "put"({}, "state", graph), "result", null) else primitive "fail"("admission F010")
```

</details>

<details>
<summary>F011(graph, input)</summary>

```text
let bindings = {} in if "C010"(graph, input, {}) then let graph = primitive "graph_set"(graph, primitive "get"(input, "t"), "purpose", primitive "get"(input, "purpose")) in let graph = primitive "graph_set"(graph, primitive "get"(input, "t"), "type", primitive "get"(input, "type")) in primitive "put"(primitive "put"({}, "state", graph), "result", null) else primitive "fail"("admission F011")
```

</details>

<details>
<summary>F012(graph, input)</summary>

```text
let bindings = {} in if "C011"(graph, input, {}) then let graph = primitive "graph_link"(graph, "R001", primitive "get"(input, "t"), primitive "get"(input, "pre")) in primitive "put"(primitive "put"({}, "state", graph), "result", null) else primitive "fail"("admission F012")
```

</details>

<details>
<summary>F013(graph, input)</summary>

```text
let bindings = {} in if "C012"(graph, input, {}) then let graph = primitive "graph_unlink"(graph, "R001", primitive "get"(input, "t"), primitive "get"(input, "pre")) in primitive "put"(primitive "put"({}, "state", graph), "result", null) else primitive "fail"("admission F013")
```

</details>

<details>
<summary>F014(graph, input)</summary>

```text
let bindings = {} in let graph = primitive "graph_create"(graph, "D005", primitive "put"(primitive "put"(primitive "put"({}, "id", primitive "get"(input, "id")), "title", primitive "get"(input, "title")), "state", "OPEN")) in primitive "put"(primitive "put"({}, "state", graph), "result", null)
```

</details>

<details>
<summary>F015(graph, input)</summary>

```text
let bindings = {} in let graph = primitive "graph_link"(graph, "R002", primitive "get"(input, "t"), primitive "get"(input, "c")) in primitive "put"(primitive "put"({}, "state", graph), "result", null)
```

</details>

<details>
<summary>F016(graph, input)</summary>

```text
let bindings = {} in let graph = primitive "graph_unlink"(graph, "R002", primitive "get"(input, "t"), primitive "get"(input, "c")) in primitive "put"(primitive "put"({}, "state", graph), "result", null)
```

</details>

<details>
<summary>F017(graph, input)</summary>

```text
let bindings = {} in if "C016"(graph, input, {}) then let graph = primitive "graph_set"(graph, primitive "get"(input, "c"), "state", "DONE") in primitive "put"(primitive "put"({}, "state", graph), "result", null) else primitive "fail"("admission F017")
```

</details>

<details>
<summary>F018(graph, input)</summary>

```text
let bindings = {} in if "C017"(graph, input, {}) then let graph = primitive "graph_set"(graph, primitive "get"(input, "c"), "state", "OPEN") in primitive "put"(primitive "put"({}, "state", graph), "result", null) else primitive "fail"("admission F018")
```

</details>

<details>
<summary>F019(graph, input)</summary>

```text
let bindings = {} in if "C013"(graph, input, {}) then let graph = primitive "graph_set"(graph, primitive "get"(input, "t"), "state", "ACTIVE") in primitive "put"(primitive "put"({}, "state", graph), "result", null) else primitive "fail"("admission F019")
```

</details>

<details>
<summary>F020(graph, input)</summary>

```text
let bindings = {} in if "C014"(graph, input, {}) then let graph = primitive "graph_set"(graph, primitive "get"(input, "t"), "state", "DONE") in let graph = primitive "graph_set"(graph, primitive "get"(input, "t"), "note", primitive "merge"(primitive "graph_get"(graph, primitive "get"(input, "t"), "note"), primitive "get"(input, "note"))) in primitive "put"(primitive "put"({}, "state", graph), "result", null) else primitive "fail"("admission F020")
```

</details>

<details>
<summary>F021(graph, input)</summary>

```text
let bindings = {} in if "C015"(graph, input, {}) then let graph = primitive "graph_set"(graph, primitive "get"(input, "t"), "state", "TERMINATED") in let graph = primitive "graph_set"(graph, primitive "get"(input, "t"), "note", primitive "merge"(primitive "graph_get"(graph, primitive "get"(input, "t"), "note"), primitive "get"(input, "note"))) in primitive "put"(primitive "put"({}, "state", graph), "result", null) else primitive "fail"("admission F021")
```

</details>

<details>
<summary>F022(graph, input)</summary>

```text
let bindings = {} in if "C018"(graph, input, {}) then let graph = primitive "graph_delete"(graph, primitive "get"(input, "t")) in primitive "put"(primitive "put"({}, "state", graph), "result", null) else primitive "fail"("admission F022")
```

</details>

<details>
<summary>F023(graph, input)</summary>

```text
let bindings = {} in if "C019"(graph, input, {}) then primitive "put"(primitive "put"({}, "state", graph), "result", null) else primitive "fail"("admission F023")
```

</details>

<details>
<summary>FCF023_N010_F015(graph, input, bindings)</summary>

```text
primitive "eq"(primitive "graph_get"(graph, primitive "get"(bindings, "t"), "state"), "PENDING")
```

</details>

<details>
<summary>FCF023_N010_F016(graph, input, bindings)</summary>

```text
primitive "eq"(primitive "graph_get"(graph, primitive "get"(bindings, "t"), "state"), "PENDING")
```

</details>

<details>
<summary>F024(graph, input)</summary>

```text
let bindings = {} in if "C020"(graph, input, {}) then primitive "put"(primitive "put"({}, "state", graph), "result", null) else primitive "fail"("admission F024")
```

</details>

<details>
<summary>SF024_N016(graph, input)</summary>

```text
primitive "graph_get"(graph, primitive "get"(input, "t"), "type")
```

</details>

<details>
<summary>Q5(items, graph, input, bindings)</summary>

```text
if primitive "empty"(items) then true else let item = primitive "head"(items) in if if primitive "eq"(item, primitive "get"(input, "c")) then false else true then "Q5"(primitive "tail"(items), graph, input, bindings) else false
```

</details>

<details>
<summary>FCF024_N027_F017(graph, input, bindings)</summary>

```text
primitive "eq"("Q5"(primitive "graph_neighbors"(graph, "R002", primitive "get"(bindings, "t")), graph, input, bindings), false)
```

</details>

<details>
<summary>FCF024_N023_F020(graph, input, bindings)</summary>

```text
primitive "eq"(primitive "get"(input, "t"), primitive "get"(bindings, "t"))
```

</details>

</details>

## Project

```mermaid
classDiagram
    class D001["Project · D001"]
    class D001 {
        ID id
        ACTIVE_or_CLOSED state
    }
```

### 型別

| 定義 | 結構 |
|---|---|
| Project · D001 | id ID, state ACTIVE \| CLOSED |
| Ref_D001 · Ref_D001 | $ref Text |

### 行為

| 操作 | 輸入 | 輸出 | 說明 |
|---|---|---|---|
| F001 · init_project | id ID | Null | 建立 ACTIVE 專案，記錄專案 ID。 |
| F002 · close_project | p Ref_D001 | Null | 將指定專案標記為 CLOSED。 |

<details>
<summary>執行定義</summary>

<details>
<summary>C001(graph, input, bindings)</summary>

```text
primitive "eq"(primitive "graph_count"(graph, "D001"), 0)
```

</details>

<details>
<summary>C002(graph, input, bindings)</summary>

```text
primitive "eq"(primitive "graph_get"(graph, primitive "get"(input, "p"), "state"), "ACTIVE")
```

</details>

<details>
<summary>F001(graph, input)</summary>

```text
let bindings = {} in if "C001"(graph, input, {}) then let graph = primitive "graph_create"(graph, "D001", primitive "put"(primitive "put"({}, "id", primitive "get"(input, "id")), "state", "ACTIVE")) in primitive "put"(primitive "put"({}, "state", graph), "result", null) else primitive "fail"("admission F001")
```

</details>

<details>
<summary>F002(graph, input)</summary>

```text
let bindings = {} in if "C002"(graph, input, {}) then let graph = primitive "graph_set"(graph, primitive "get"(input, "p"), "state", "CLOSED") in primitive "put"(primitive "put"({}, "state", graph), "result", null) else primitive "fail"("admission F002")
```

</details>

</details>

## Core

### 型別

| 定義 | 結構 |
|---|---|
| Field · Field | type Type, optional Bool |
| RecordType · RecordType | kind record, fields map<Field> |
| ListType · ListType | kind list, item Type |
| MapType · MapType | kind map, item Type |
| EnumType · EnumType | kind enum, values list<Any> |
| UnionType · UnionType | kind union, options list<Type> |
| Type · Type | Text \| RecordType \| ListType \| MapType \| EnumType \| UnionType \| IntMinType \| NonblankType \| NonemptyType |
| Literal · Literal | kind lit, value Any |
| Variable · Variable | kind var, name Text |
| Let · Let | kind let, name Text, value Expr, body Expr |
| If · If | kind if, test Expr, then Expr, else Expr |
| Arguments · Arguments | kind arguments, items list<Expr> |
| Call · Call | kind call \| prim, name Expr, args Expr |
| Expr · Expr | Literal \| Variable \| Let \| If \| Arguments \| Call |
| Function · Function | params list<Text>, body Expr |
| Signature · Signature | parameters list<Text>, result Text |
| Model · Model | name Text, types map<Type>, functions map<Function>, primitives map<Signature>, modules map<Module>, entry list<EntryPolicy> ?, references map<Text> |
| IntMinType · IntMinType | kind int_min, minimum Int |
| NonblankType · NonblankType | kind nonblank |
| NonemptyType · NonemptyType | kind nonempty |
| Module · Module | parents list<Text>, operations map<Operation>, elements list<Text>, relations map<Relation>, rules list<Text>, procedures map<Procedure>, labels map<Text>, functions list<Text>, entities list<Text>, invariants list<Text> |
| FlowNode · FlowNode | id Text, kind read \| decision \| call \| end, name Text, sources list<Text> ?, scope Text ?, next Text ?, branches map<Text> ?, allowed list<Text> ?, success Text ?, failure Text ?, result Text ?, description Text ?, compiled_conditions map<Text> ?, selector Text ? |
| Flow · Flow | entry Text, steps list<FlowNode> |
| Operation · Operation | name Text, description Text, inputs map<Type>, result Type, mode command \| query \| flow \| function, function Text, flow Flow \| Null, flow_only Bool |
| Procedure · Procedure | purpose Text, steps list<Text> |
| EntryPolicy · EntryPolicy | element Text, attribute Text, input Text, cases map<list<Text>> |
| Relation · Relation | source Text, target Text, source_min Int, source_max Int \| Null, target_min Int, target_max Int \| Null |
| ID · ID | nonempty |
| PositiveInt · PositiveInt | Int ≥ 1 |
| NumberOrNull · NumberOrNull | Int \| Float \| Null |
| TextOrNull · TextOrNull | Text \| Null |

### 行為

| 操作 | 輸入 | 輸出 | 說明 |
|---|---|---|---|
| validate_model · validate_model | model Any | Bool |  |
| eval · eval | node Any, env Any, defs Any | Any |  |

<details>
<summary>執行定義</summary>

<details>
<summary>contains(items, item)</summary>

```text
if primitive "empty"(items) then false else if primitive "eq"(primitive "head"(items), item) then true else "contains"(primitive "tail"(items), item)
```

</details>

<details>
<summary>valid(value, type, types)</summary>

```text
if primitive "eq"(primitive "kind"(type), "map") then if "contains"(primitive "keys"(type), "kind") then if primitive "eq"(primitive "get"(type, "kind"), "nonempty") then if primitive "eq"(primitive "kind"(value), "text") then if primitive "eq"(primitive "size"(value), 0) then false else true else false else if primitive "eq"(primitive "get"(type, "kind"), "int_min") then if primitive "eq"(primitive "kind"(value), "int") then if primitive "lt"(value, primitive "get"(type, "minimum")) then false else true else false else if primitive "eq"(primitive "get"(type, "kind"), "nonblank") then if primitive "eq"(primitive "kind"(value), "text") then primitive "nonblank"(value) else false else "valid_base"(value, type, types) else false else "valid_base"(value, type, types)
```

</details>

<details>
<summary>valid_list(items, type, types)</summary>

```text
if primitive "empty"(items) then true else if "valid"(primitive "head"(items), type, types) then "valid_list"(primitive "tail"(items), type, types) else false
```

</details>

<details>
<summary>valid_map(items, value, type, types)</summary>

```text
if primitive "empty"(items) then true else let key = primitive "head"(items) in if "valid"(primitive "get"(value, key), type, types) then "valid_map"(primitive "tail"(items), value, type, types) else false
```

</details>

<details>
<summary>known_fields(items, fields)</summary>

```text
if primitive "empty"(items) then true else if "contains"(primitive "keys"(fields), primitive "head"(items)) then "known_fields"(primitive "tail"(items), fields) else false
```

</details>

<details>
<summary>valid_fields(items, value, fields, types)</summary>

```text
if primitive "empty"(items) then true else let key = primitive "head"(items) in let field = primitive "get"(fields, key) in if if "contains"(primitive "keys"(value), key) then "valid"(primitive "get"(value, key), primitive "get"(field, "type"), types) else primitive "get"(field, "optional") then "valid_fields"(primitive "tail"(items), value, fields, types) else false
```

</details>

<details>
<summary>valid_union(items, value, types)</summary>

```text
if primitive "empty"(items) then false else if "valid"(value, primitive "head"(items), types) then true else "valid_union"(primitive "tail"(items), value, types)
```

</details>

<details>
<summary>validate(model)</summary>

```text
"valid"(model, "Model", primitive "get"(model, "types"))
```

</details>

<details>
<summary>valid_base(value, type, types)</summary>

```text
if primitive "eq"(primitive "kind"(type), "text") then if primitive "eq"(type, "Any") then true else if primitive "eq"(type, "Text") then primitive "eq"(primitive "kind"(value), "text") else if primitive "eq"(type, "Bool") then primitive "eq"(primitive "kind"(value), "bool") else if primitive "eq"(type, "Int") then primitive "eq"(primitive "kind"(value), "int") else if primitive "eq"(type, "Float") then primitive "eq"(primitive "kind"(value), "float") else if primitive "eq"(type, "Null") then primitive "eq"(primitive "kind"(value), "null") else if "contains"(primitive "keys"(types), type) then "valid"(value, primitive "get"(types, type), types) else false else if primitive "eq"(primitive "kind"(type), "map") then if "contains"(primitive "keys"(type), "kind") then if primitive "eq"(primitive "get"(type, "kind"), "record") then if primitive "eq"(primitive "kind"(value), "map") then if "valid_fields"(primitive "keys"(primitive "get"(type, "fields")), value, primitive "get"(type, "fields"), types) then "known_fields"(primitive "keys"(value), primitive "get"(type, "fields")) else false else false else if primitive "eq"(primitive "get"(type, "kind"), "list") then if primitive "eq"(primitive "kind"(value), "list") then "valid_list"(value, primitive "get"(type, "item"), types) else false else if primitive "eq"(primitive "get"(type, "kind"), "map") then if primitive "eq"(primitive "kind"(value), "map") then "valid_map"(primitive "keys"(value), value, primitive "get"(type, "item"), types) else false else if primitive "eq"(primitive "get"(type, "kind"), "enum") then "contains"(primitive "get"(type, "values"), value) else if primitive "eq"(primitive "get"(type, "kind"), "union") then "valid_union"(primitive "get"(type, "options"), value, types) else false else false else false
```

</details>

<details>
<summary>eval(node, env, defs)</summary>

```text
if primitive "eq"(primitive "get"(node, "kind"), "lit") then primitive "get"(node, "value") else if primitive "eq"(primitive "get"(node, "kind"), "var") then primitive "get"(env, primitive "get"(node, "name")) else if primitive "eq"(primitive "get"(node, "kind"), "let") then "eval"(primitive "get"(node, "body"), primitive "put"(env, primitive "get"(node, "name"), "eval"(primitive "get"(node, "value"), env, defs)), defs) else if primitive "eq"(primitive "get"(node, "kind"), "if") then if "eval"(primitive "get"(node, "test"), env, defs) then "eval"(primitive "get"(node, "then"), env, defs) else "eval"(primitive "get"(node, "else"), env, defs) else if primitive "eq"(primitive "get"(node, "kind"), "arguments") then "eval_list"(primitive "get"(node, "items"), env, defs) else if primitive "eq"(primitive "get"(node, "kind"), "call") then "dispatch"("eval"(primitive "get"(node, "name"), env, defs), "eval"(primitive "get"(node, "args"), env, defs), defs) else if primitive "eq"(primitive "get"(node, "kind"), "prim") then primitive "apply_primitive"("eval"(primitive "get"(node, "name"), env, defs), "eval"(primitive "get"(node, "args"), env, defs)) else primitive "fail"("unknown expression")
```

</details>

<details>
<summary>eval_list(items, env, defs)</summary>

```text
if primitive "empty"(items) then [] else primitive "cons"("eval"(primitive "head"(items), env, defs), "eval_list"(primitive "tail"(items), env, defs))
```

</details>

<details>
<summary>bind(params, values)</summary>

```text
if primitive "empty"(params) then if primitive "empty"(values) then {} else primitive "fail"("arity") else if primitive "empty"(values) then primitive "fail"("arity") else primitive "put"("bind"(primitive "tail"(params), primitive "tail"(values)), primitive "head"(params), primitive "head"(values))
```

</details>

<details>
<summary>dispatch(name, values, defs)</summary>

```text
let function = primitive "get"(defs, name) in "eval"(primitive "get"(function, "body"), "bind"(primitive "get"(function, "params"), values), defs)
```

</details>

<details>
<summary>valid_expr(node, scope, defs, primitives)</summary>

```text
if primitive "eq"(primitive "get"(node, "kind"), "lit") then true else if primitive "eq"(primitive "get"(node, "kind"), "var") then "contains"(scope, primitive "get"(node, "name")) else if primitive "eq"(primitive "get"(node, "kind"), "let") then if "valid_expr"(primitive "get"(node, "value"), scope, defs, primitives) then "valid_expr"(primitive "get"(node, "body"), primitive "cons"(primitive "get"(node, "name"), scope), defs, primitives) else false else if primitive "eq"(primitive "get"(node, "kind"), "if") then if "valid_expr"(primitive "get"(node, "test"), scope, defs, primitives) then if "valid_expr"(primitive "get"(node, "then"), scope, defs, primitives) then "valid_expr"(primitive "get"(node, "else"), scope, defs, primitives) else false else false else if primitive "eq"(primitive "get"(node, "kind"), "arguments") then "valid_exprs"(primitive "get"(node, "items"), scope, defs, primitives) else if primitive "eq"(primitive "get"(node, "kind"), "call") then if primitive "eq"(primitive "get"(primitive "get"(node, "name"), "kind"), "lit") then let callee = primitive "get"(primitive "get"(node, "name"), "value") in if "contains"(primitive "keys"(defs), callee) then let signature = primitive "get"(defs, callee) in if primitive "eq"(primitive "get"(primitive "get"(node, "args"), "kind"), "arguments") then if primitive "eq"(primitive "size"(primitive "get"(primitive "get"(node, "args"), "items")), primitive "size"(primitive "get"(signature, "params"))) then "valid_expr"(primitive "get"(node, "args"), scope, defs, primitives) else false else false else false else false else if primitive "eq"(primitive "get"(node, "kind"), "prim") then if primitive "eq"(primitive "get"(primitive "get"(node, "name"), "kind"), "lit") then let callee = primitive "get"(primitive "get"(node, "name"), "value") in if "contains"(primitive "keys"(primitives), callee) then let signature = primitive "get"(primitives, callee) in if primitive "eq"(primitive "get"(primitive "get"(node, "args"), "kind"), "arguments") then if primitive "eq"(primitive "size"(primitive "get"(primitive "get"(node, "args"), "items")), primitive "size"(primitive "get"(signature, "parameters"))) then "valid_expr"(primitive "get"(node, "args"), scope, defs, primitives) else false else false else false else false else false
```

</details>

<details>
<summary>valid_exprs(items, scope, defs, primitives)</summary>

```text
if primitive "empty"(items) then true else if "valid_expr"(primitive "head"(items), scope, defs, primitives) then "valid_exprs"(primitive "tail"(items), scope, defs, primitives) else false
```

</details>

<details>
<summary>unique_names(items)</summary>

```text
if primitive "empty"(items) then true else if if "contains"(primitive "tail"(items), primitive "head"(items)) then false else true then "unique_names"(primitive "tail"(items)) else false
```

</details>

<details>
<summary>valid_functions(names, defs, primitives)</summary>

```text
if primitive "empty"(names) then true else let f = primitive "get"(defs, primitive "head"(names)) in if "unique_names"(primitive "get"(f, "params")) then if "valid_expr"(primitive "get"(f, "body"), primitive "get"(f, "params"), defs, primitives) then "valid_functions"(primitive "tail"(names), defs, primitives) else false else false
```

</details>

<details>
<summary>validate_model(model)</summary>

```text
if "validate_program"(model) then if "contains"(primitive "keys"(model), "modules") then "valid_catalog"(model) else true else false
```

</details>

<details>
<summary>append(items, other)</summary>

```text
if primitive "empty"(items) then other else primitive "cons"(primitive "head"(items), "append"(primitive "tail"(items), other))
```

</details>

<details>
<summary>subset(items, other)</summary>

```text
if primitive "empty"(items) then true else if "contains"(other, primitive "head"(items)) then "subset"(primitive "tail"(items), other) else false
```

</details>

<details>
<summary>collect(names, modules, field)</summary>

```text
if primitive "empty"(names) then [] else "append"(primitive "get"(primitive "get"(modules, primitive "head"(names)), field), "collect"(primitive "tail"(names), modules, field))
```

</details>

<details>
<summary>valid_type_fields(items, fields, types)</summary>

```text
if primitive "empty"(items) then true else if "valid_type_spec"(primitive "get"(primitive "get"(fields, primitive "head"(items)), "type"), types) then "valid_type_fields"(primitive "tail"(items), fields, types) else false
```

</details>

<details>
<summary>valid_type_options(items, types)</summary>

```text
if primitive "empty"(items) then true else if "valid_type_spec"(primitive "head"(items), types) then "valid_type_options"(primitive "tail"(items), types) else false
```

</details>

<details>
<summary>valid_type_spec(type, types)</summary>

```text
if primitive "eq"(primitive "kind"(type), "text") then if "contains"(["Any", "Text", "Bool", "Int", "Float", "Null"], type) then true else "contains"(primitive "keys"(types), type) else if primitive "eq"(primitive "kind"(type), "map") then if primitive "eq"(primitive "get"(type, "kind"), "record") then "valid_type_fields"(primitive "keys"(primitive "get"(type, "fields")), primitive "get"(type, "fields"), types) else if primitive "eq"(primitive "get"(type, "kind"), "list") then "valid_type_spec"(primitive "get"(type, "item"), types) else if primitive "eq"(primitive "get"(type, "kind"), "map") then "valid_type_spec"(primitive "get"(type, "item"), types) else if primitive "eq"(primitive "get"(type, "kind"), "union") then "valid_type_options"(primitive "get"(type, "options"), types) else if primitive "eq"(primitive "get"(type, "kind"), "enum") then true else if primitive "eq"(primitive "get"(type, "kind"), "int_min") then true else if primitive "eq"(primitive "get"(type, "kind"), "nonblank") then true else if primitive "eq"(primitive "get"(type, "kind"), "nonempty") then true else false else false
```

</details>

<details>
<summary>valid_type_names(names, types)</summary>

```text
if primitive "empty"(names) then true else if "valid_type_spec"(primitive "get"(types, primitive "head"(names)), types) then "valid_type_names"(primitive "tail"(names), types) else false
```

</details>

<details>
<summary>parent_path(name, modules, path)</summary>

```text
if "contains"(primitive "keys"(modules), name) then if "contains"(path, name) then false else "parent_paths"(primitive "get"(primitive "get"(modules, name), "parents"), modules, primitive "cons"(name, path)) else false
```

</details>

<details>
<summary>parent_paths(items, modules, path)</summary>

```text
if primitive "empty"(items) then true else if "parent_path"(primitive "head"(items), modules, path) then "parent_paths"(primitive "tail"(items), modules, path) else false
```

</details>

<details>
<summary>valid_parents(names, modules)</summary>

```text
if primitive "empty"(names) then true else if "parent_path"(primitive "head"(names), modules, []) then "valid_parents"(primitive "tail"(names), modules) else false
```

</details>

<details>
<summary>valid_catalog(model)</summary>

```text
let modules = primitive "get"(model, "modules") in let types = primitive "get"(model, "types") in if "unique_names"("collect"(primitive "keys"(modules), modules, "elements")) then if "unique_names"("collect"(primitive "keys"(modules), modules, "functions")) then if "subset"(primitive "keys"(types), "collect"(primitive "keys"(modules), modules, "elements")) then if "subset"("collect"(primitive "keys"(modules), modules, "elements"), primitive "keys"(types)) then if "subset"(primitive "keys"(primitive "get"(model, "functions")), "collect"(primitive "keys"(modules), modules, "functions")) then if "subset"("collect"(primitive "keys"(modules), modules, "functions"), primitive "keys"(primitive "get"(model, "functions"))) then if "valid_type_names"(primitive "keys"(types), types) then if "valid_parents"(primitive "keys"(modules), modules) then true else false else false else false else false else false else false else false else false
```

</details>

<details>
<summary>validate_program(model)</summary>

```text
if "validate"(model) then "valid_functions"(primitive "keys"(primitive "get"(model, "functions")), primitive "get"(model, "functions"), primitive "get"(model, "primitives")) else false
```

</details>

</details>

