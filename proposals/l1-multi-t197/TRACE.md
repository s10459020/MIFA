# 實測呼叫順序

```mermaid
sequenceDiagram
  participant user as 呼叫者
  participant p0 as sys1
  participant p1 as sys2
  participant p2 as sys4
  user->>p2: run {"x": 1, "y": 2, "z": 3}
  p2->>p0: fun_foo {"x": 1}
  p0-->>p2: 2
  p2->>p0: fun_bar {"x": 2}
  p0-->>p2: 4
  p2->>p1: fun_add {"x": 4, "y": 2}
  p1-->>p2: 6
  p2->>p1: fun_add2 {"x": 6, "y": 3}
  p1-->>p2: 11
  p2-->>user: 11
```

此圖由參考執行器的實際呼叫紀錄產生。
