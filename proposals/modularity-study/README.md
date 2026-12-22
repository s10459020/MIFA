# MIFA L1 模組化系統研究

## 範圍

本文件保存 L1 模組化系統的研究候選。L1 定義模組如何形成、互動與執行。L2 依規範描述具體系統，L3 保存執行個體資料。正式 L1 尚未變更。

## 規範候選 R6

### 形成與歸屬

模組承擔一項可獨立描述與驗收的責任。完成該責任所需的結構、行為及限制由模組擁有。每個內部定義恰有一個擁有者。共享契約以引用使用。

責任是否內聚仍需語意審查。工具可檢查歸屬及形式化限制，無法僅憑名稱判定責任合理性。

### 對外契約與內部實現

提供端點引用操作契約，並由內部行為實現。需求端點引用外部必須提供的契約。契約定義輸入、結果、前後條件及可觀察狀態。私有狀態可由內部實現使用，公開狀態須由端點明確映射。

```mermaid
classDiagram
    Module "1" *-- "*" ProvidedEndpoint
    Module "1" *-- "*" RequiredEndpoint
    Module "1" *-- "*" Behavior
    ProvidedEndpoint --> Contract
    RequiredEndpoint --> Contract
    ProvidedEndpoint --> Behavior : realized by
```

端點引用契約，行為實現提供端點。契約及行為各保存一次。只有具有順序限制的契約需要操作協定。

### 組合與相容

每個必要需求端點須連接至一個提供端點。連接屬於組合。依賴圖由連接推導。跨模組呼叫必須經已宣告的需求端點。

提供端須接受需求允許的輸入。對這些輸入，提供端允許的結果及公開狀態變化皆須符合需求。具操作協定時，需求允許的操作序列也須能由提供端接受。

有限域可逐一檢查。一般情況無法證明時回報未知，保守採用相同契約，或取得額外驗證證據。

### 執行

執行時解析連接，檢查輸入與順序，執行內部行為，再檢查結果、狀態與順序轉移。失敗須可辨識。執行資料與規範分開保存。

```mermaid
sequenceDiagram
    participant A as 呼叫模組
    participant B as 提供模組
    A->>B: 經需求端點呼叫
    B->>B: 檢查條件並執行
    B->>B: 驗證結果與公開狀態
    B-->>A: 回傳結果
```

此候選先規範同步呼叫。循環連接可存在，執行時仍須處理遞迴與終止。跨模組交易及外部副作用的完整語意尚未定義。

### 視圖

結構圖、活動圖及互動圖由同一模型推導。圖示不得新增獨立的規範事實。上述圖為概念圖，尚未完成 UML 合規驗證。

## 迭代紀錄

| 迭代 | 發現 | 調整 |
|---|---|---|
| R1–R3 | 公開可見性與直接引用不足以表達需求及提供的差異 | 分離契約、端點、內部實現與連接 |
| R4 | 型別一致仍可能有較強前置條件或錯誤效果 | 以公開狀態及結果關係檢查相容 |
| R5 | 單次相容仍可能在下一次操作失敗 | 檢查有限操作協定 |
| R6 | 獨立檢查無法保證實際呼叫遵守契約 | 在宣告式執行器整合載入檢查、順序、前後條件及失敗回滾 |

## 可重現驗證

```sh
python3 -m unittest discover -v
python3 integrated.py
```

`integrated.json` 保存契約、模組、行為與連接。`integrated.py` 載入並執行。庫存提供端允許零數量，需求端要求正數。訂單呼叫依序開啟、預留、關閉。成功時庫存由 2 變成 1。

40 項測試通過，包含原型測試與整合測試。整合測試涵蓋較強前置條件、錯誤狀態效果、協定不符、越序呼叫、巢狀失敗回滾、未宣告需求及非法表達式。

### 實驗限制

- 目前只支援有限整數域、確定性操作協定與同步直線行為。相容檢查逐一枚舉有限狀態及輸入。
- 執行器使用記憶體副本，整次呼叫成功才提交。此機制無法撤銷外部副作用。
- 協定檢查驗證可接受的操作序列，無法證明終止或時間限制。呼叫深度限制屬實驗執行器的防護。
- 尚未驗證完整分支、狀態機交互、並行、持久化、非同步及一般契約證明。
- 尚未完成 L1 自我執行、既有 L2 遷移與行為等價驗證。正式採用需依 MIFA 核可流程。

## 參考

- [OMG UML 2.5.1](https://www.omg.org/spec/UML/2.5.1/About-UML) 提供元件、介面、連接與行為的建模語彙。
- [OMG SysML 1.6](https://www.omg.org/spec/SysML/1.6/About-SysML) 描述埠與連接。
- [OMG OCL 2.4](https://www.omg.org/spec/OCL/2.4) 描述前後條件及執行前狀態。
- [OMG fUML 1.5](https://www.omg.org/spec/FUML/) 定義 UML 子集的執行語意。

候選借用上述概念。尚未通過任何完整標準的合規驗證。

## T186 自述與形成驗證 R7

### 驗證結果

`self-model.json` 使用自身的 Core::Model 與型別定義描述結構。啟動檢查器以這份定義驗證模型本身及 `formation-model.json`。12 個型別都可由根型別到達。此結果證明結構可自述，尚未證明執行器能以自身規範執行自己。

形成案例包含庫存提供端、訂單需求端、行為與連接。`formation_run.py` 將模型轉為有限執行模型，使用獨立的 `execution-profile.json` 提供測試域及初始狀態。執行得到庫存變化與呼叫軌跡。刻意修改行為效果時，結構檢查可通過，執行後置條件會拒絕。

### 精簡結果

- 無公開狀態的契約與端點可省略空狀態及映射。
- 不儲存依賴清單，從連接推導。
- 行為實現以端點與操作名稱定位，避免另存重複對照。
- 執行初始值及有限測試域放在測試設定，與 L1 定義分離。

### 模型結構

<!-- self-view:start -->
```mermaid
classDiagram
    class Core_Behavior {
    }
    class Core_Binding {
        +Text consumer
        +Text requires
        +Text provider
        +Text provides
    }
    class Core_Contract {
        +Map~Text~ state
    }
    class Core_Endpoint {
        +Text contract
        +Map~Text~ view
    }
    class Core_Field {
        +Text type
        +Bool optional
    }
    class Core_Model {
    }
    class Core_Module {
        +Map~Text~ state
        +Map~Text~ requires
    }
    class Core_Operation {
        +Map~Text~ inputs
        +Text result
        +Text pre
        +Text post
    }
    class Core_Protocol {
        +Text initial
    }
    class Core_Step {
        +Text kind
        +Text target
        +Text value
        +Map~Text~ args
        +Text bind
    }
    class Core_Transition {
        +Text source
        +Text operation
        +Text target
    }
    class Core_Type {
    }
    Core_Behavior "1" *-- "*" Core_Step : steps
    Core_Contract "1" *-- "*" Core_Operation : operations
    Core_Contract "1" *-- "0..1" Core_Protocol : protocol
    Core_Model "1" *-- "*" Core_Module : modules
    Core_Model "1" *-- "*" Core_Binding : bindings
    Core_Module "1" *-- "*" Core_Type : types
    Core_Module "1" *-- "*" Core_Contract : contracts
    Core_Module "1" *-- "*" Core_Endpoint : provides
    Core_Module "1" *-- "*" Core_Behavior : behaviors
    Core_Protocol "1" *-- "*" Core_Transition : transitions
    Core_Type "1" *-- "*" Core_Field : fields
```
<!-- self-view:end -->

### 模組連接

<!-- composition-view:start -->
```mermaid
classDiagram
    class Stock
    class Order
    Order ..> Stock : inventory
```
<!-- composition-view:end -->

視圖由 `self_views.py` 從模型產生。圖中的依賴來自連接。

### 完整性界線

54 項測試通過。測試包含自述、缺少定義、錯誤歸屬映射、未宣告需求、缺少或重複連接、遺漏實現與執行違約。可到達性可找出未使用的型別，無法單憑結構判定語意冗餘或責任內聚性。

自述檢查依賴 Python 啟動檢查器。行為運算、條件求值及連接驗證仍由執行器實作。尚未完成 L1 對自身執行語意的完整描述與自我執行，也尚未驗證一般型別、完整控制流程及現行 L2 遷移。不能認列 L1 已完整。

### 重現

```sh
python3 self_check.py
python3 formation_run.py
python3 self_views.py
python3 -m unittest discover -v
```

`build_self.py` 產生研究用模型檔。正式採用前需統一模型與執行語意，並依核可流程更新 L1。

## R10 執行語意自述

[執行語意與啟動核心研究](bootstrap/README.md) 已加入可解譯自身執行入口的有限模型。R10 已加入同步分支、迴圈、早期回傳與控制流程檢查。完整 L1 仍有一般契約、控制流程與外部執行語意缺口。

## R11 執行邊界

[例外、非同步與持久化研究](bootstrap/README.md#t190-執行邊界研究-r11) 記錄同步核心與環境責任的分界及反例。
