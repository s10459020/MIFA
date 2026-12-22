# 繼承與執行視圖

## 模組形成

```mermaid
classDiagram
  class A
  class B
  B --|> A : extends
```

## B 的有效構件

^ 表示繼承成員。宣告來源列於下表。

```mermaid
classDiagram
  class sys2 {
    ^ TaskType
    ^ Counter
    ^ fun_add(Int x, Int y) Int
    ^ echo_type(sys2.TaskType value) sys2.TaskType
    ^ is_research(sys2.TaskType value) Bool
    ^ advance(sys2.Counter counter, Int delta) sys2.Counter
    fun_add2(Int x, Int y) Int
  }
  class sys1 {
    fun_foo(Int x) Int
    fun_bar(Int x) Int
    B_in(Int x, Int y, Int z) Int
    advance(sys2.Counter counter, Int delta) sys2.Counter
  }
```

| 成員 | 原始宣告 |
|---|---|
| sys2.TaskType | A |
| sys2.Counter | A |
| sys2.fun_add | A |
| sys2.echo_type | A |
| sys2.is_research | A |
| sys2.advance | A |
| sys1.fun_foo | B |
| sys1.fun_bar | B |
| sys1.B_in | B |
| sys1.advance | B |
| sys2.fun_add2 | B |

sys2.TaskType 的原始值為 RESEARCH，B 擴充 REVIEW。

## 函式流程

### sys2.fun_add

```mermaid
flowchart TD
  N0["回傳結果"]
  N1["契約失敗"]
  N2["return add(x, y)"]
  N2 --> N0
  N3["輸入型別檢查"]
  N3 --> N2
```

### sys2.echo_type

```mermaid
flowchart TD
  N0["回傳結果"]
  N1["契約失敗"]
  N2["return value"]
  N2 --> N0
  N3["輸入型別檢查"]
  N3 --> N2
```

### sys2.is_research

```mermaid
flowchart TD
  N0["回傳結果"]
  N1["契約失敗"]
  N2["return eq(value, sys2.TaskType.RESEARCH)"]
  N2 --> N0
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
  N3["return sys2.Counter{value=add(counter.value, delta)}"]
  N3 --> N2
  N4{"not(lt(delta, 0))"}
  N4 -->|是| N3
  N4 -->|否| N1
  N5["輸入型別檢查"]
  N5 --> N4
```

### sys2.fun_add2

```mermaid
flowchart TD
  N0["回傳結果"]
  N1["契約失敗"]
  N2["return add(add(x, y), 2)"]
  N2 --> N0
  N3["輸入型別檢查"]
  N3 --> N2
```

### sys1.fun_foo

```mermaid
flowchart TD
  N0["回傳結果"]
  N1["契約失敗"]
  N2["return add(x, 1)"]
  N2 --> N0
  N3["輸入型別檢查"]
  N3 --> N2
```

### sys1.fun_bar

```mermaid
flowchart TD
  N0["回傳結果"]
  N1["契約失敗"]
  N2["return add(x, 2)"]
  N2 --> N0
  N3["輸入型別檢查"]
  N3 --> N2
```

### sys1.B_in

```mermaid
flowchart TD
  N0["回傳結果"]
  N1["契約失敗"]
  N2["return sys2.fun_add2(x=c, y=z)"]
  N2 --> N0
  N3["c = sys2.fun_add(x=b, y=y)"]
  N3 --> N2
  N4["b = sys1.fun_bar(x=a)"]
  N4 --> N3
  N5["a = sys1.fun_foo(x=x)"]
  N5 --> N4
  N6["輸入型別檢查"]
  N6 --> N5
```

### sys1.advance

```mermaid
flowchart TD
  N0["回傳結果"]
  N1["契約失敗"]
  N2["return sys2.advance(counter=counter, delta=delta)"]
  N2 --> N0
  N3["輸入型別檢查"]
  N3 --> N2
```
