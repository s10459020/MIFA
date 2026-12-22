# 多來源形成與執行

## 模組形成

```mermaid
classDiagram
  class Base
  class A
  class B
  class C
  A --|> Base : extends
  B --|> Base : extends
  C --|> A : extends
  C --|> B : extends
```

## C 的有效構件

| 成員 | 宣告來源 |
|---|---|
| sys2.TaskType | Base |
| sys2.Counter | Base |
| sys1.fun_bar | A |
| sys1.fun_foo | A |
| sys2.advance | Base |
| sys2.echo_type | Base |
| sys2.fun_add | Base |
| sys2.fun_add2 | B |
| sys2.is_research | Base |
| sys4.advance | C |
| sys4.run | C |

## 列舉值來源

| 型別 | 值 | 來源 |
|---|---|---|
| sys2.TaskType | IMPLEMENTATION | A |
| sys2.TaskType | REPLAN | C |
| sys2.TaskType | RESEARCH | Base |
| sys2.TaskType | REVIEW | B |

## 函式流程

### sys1.fun_bar

```mermaid
flowchart TD
  N0["回傳結果"]
  N1["檢查回傳型別"]
  N1 --> N0
  N2["return add(x, 2)"]
  N2 --> N1
  N3["輸入型別檢查"]
  N3 --> N2
```

### sys1.fun_foo

```mermaid
flowchart TD
  N0["回傳結果"]
  N1["檢查回傳型別"]
  N1 --> N0
  N2["return add(x, 1)"]
  N2 --> N1
  N3["輸入型別檢查"]
  N3 --> N2
```

### sys2.advance

```mermaid
flowchart TD
  N0["回傳結果"]
  N1["契約失敗"]
  N2{"eq(result.value, add(counter.value, delta))"}
  N2 -->|是| N0
  N2 -->|否| N1
  N3["檢查回傳型別"]
  N3 --> N2
  N4["return sys2.Counter{value=add(counter.value, delta)}"]
  N4 --> N3
  N5{"not(lt(delta, 0))"}
  N5 -->|是| N4
  N5 -->|否| N1
  N6["輸入型別檢查"]
  N6 --> N5
```

### sys2.echo_type

```mermaid
flowchart TD
  N0["回傳結果"]
  N1["檢查回傳型別"]
  N1 --> N0
  N2["return value"]
  N2 --> N1
  N3["輸入型別檢查"]
  N3 --> N2
```

### sys2.fun_add

```mermaid
flowchart TD
  N0["回傳結果"]
  N1["檢查回傳型別"]
  N1 --> N0
  N2["return add(x, y)"]
  N2 --> N1
  N3["輸入型別檢查"]
  N3 --> N2
```

### sys2.fun_add2

```mermaid
flowchart TD
  N0["回傳結果"]
  N1["檢查回傳型別"]
  N1 --> N0
  N2["return add(add(x, y), 2)"]
  N2 --> N1
  N3["輸入型別檢查"]
  N3 --> N2
```

### sys2.is_research

```mermaid
flowchart TD
  N0["回傳結果"]
  N1["檢查回傳型別"]
  N1 --> N0
  N2["return eq(value, sys2.TaskType.RESEARCH)"]
  N2 --> N1
  N3["輸入型別檢查"]
  N3 --> N2
```

### sys4.advance

```mermaid
flowchart TD
  N0["回傳結果"]
  N1["檢查回傳型別"]
  N1 --> N0
  N2["return sys2.advance(counter=counter, delta=delta)"]
  N2 --> N1
  N3["輸入型別檢查"]
  N3 --> N2
```

### sys4.run

```mermaid
flowchart TD
  N0["回傳結果"]
  N1["檢查回傳型別"]
  N1 --> N0
  N2["return sys2.fun_add2(x=c, y=z)"]
  N2 --> N1
  N3["c = sys2.fun_add(x=b, y=y)"]
  N3 --> N2
  N4["b = sys1.fun_bar(x=a)"]
  N4 --> N3
  N5["a = sys1.fun_foo(x=x)"]
  N5 --> N4
  N6["輸入型別檢查"]
  N6 --> N5
```
