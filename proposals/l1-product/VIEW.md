# L1 模組化系統

## 系統形成

```mermaid
flowchart TD
  F0["讀取模組與型別宣告"]
  F1["解析型別及行為作用域"]
  F2["核對提供介面與行為簽章"]
  F3["核對需求連接與介面相容性"]
  F4["驗證初始狀態並形成系統"]
  F0 --> F1
  F1 --> F2
  F2 --> F3
  F3 --> F4
```

## 模組內部與外部

```mermaid
flowchart LR
  A["行為流程"] --> B["需求介面"]
  B --> C["系統連接"]
  C --> D["提供介面"]
  D --> E["擁有者行為"]
  E --> F["擁有者狀態"]
```

## 模組結構

```mermaid
classDiagram
  class System {
    Map~Model_Module~ modules
    List~Model_Link~ links
  }
  class Module {
    Map~Model_Type~ types
    Map~Model_Interface~ provides
    Map~Model_Interface~ requires
    Map~Model_Behavior~ behaviors
    Map~Text~ state
  }
  class Type {
    Map~Text~ fields_optional
    List~Text~ values_optional
  }
  class Interface {
    Map~Model_Signature~ operations
  }
  class Signature {
    Map~Text~ inputs
    Text result
  }
  class Behavior {
    Map~Text~ inputs
    Text result
    Text entry
    Map~Text~ locals
    Map~Model_Node~ nodes
  }
  class Node {
    Text kind
    Model_Expr value_optional
    Text target_optional
    Text next_optional
    Text yes_optional
    Text no_optional
    Text port_optional
    Text operation_optional
    Map~Model_Expr~ arguments_optional
  }
  class Expr {
    Text kind
    Any value_optional
    Text name_optional
    List~Model_Expr~ args_optional
    Map~Model_Expr~ fields_optional
    Model_Expr source_optional
    Model_Expr test_optional
  }
  class Link {
    Text consumer
    Text require
    Text provider
    Text provide
  }
  System --> Module
  System --> Link
  Module --> Type
  Module --> Interface
  Module --> Interface
  Module --> Behavior
  Interface --> Signature
  Behavior --> Node
  Node --> Expr
  Node --> Expr
  Expr --> Expr
  Expr --> Expr
  Expr --> Expr
  Expr --> Expr
```

## 行為節點

| 節點 | 執行語意 |
|---|---|
| let | 將求值結果寫入本行為的區域變數。 |
| set | 更新目前模組擁有的狀態欄位。 |
| branch | 依布林結果選擇後續節點。 |
| call | 透過已連接的需求介面呼叫提供端，並可將結果綁定至區域變數。 |
| return | 檢查結果型別並結束本次行為。 |
| fail | 中止呼叫並丟棄本次交易的狀態變更。 |

## 執行順序

```mermaid
flowchart TD
  I0["核對輸入與狀態"]
  I1["進入行為節點"]
  I2["求值、分支、更新或透過介面呼叫"]
  I3["核對回傳型別與最終狀態"]
  I4["提交狀態並回傳結果"]
  I0 --> I1
  I1 --> I2
  I2 --> I3
  I3 --> I4
```

## 模型中的行為流程

### Model.check

```mermaid
flowchart TD
  N0["start · return"]
```

