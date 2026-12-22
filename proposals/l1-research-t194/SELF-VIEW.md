# L1 自述視圖

由 self.json 產生。欄位型別使用 L1 型別語法。

## 模組與型別

### 模型結構

```mermaid
classDiagram
  class System {
    Map~Meta_Module~ modules
  }
  class Module {
    Text_nullable extends
    Map~Meta_Component~ components
  }
  class Component {
    Map~Meta_TypeDefinition~ types
    Map~Meta_Function~ functions
  }
  class Function {
    Map~Text~ inputs
    Text result
    List~Meta_Expression~ requires
    List~Meta_Expression~ ensures
    List~Meta_Statement~ body
  }
  class TypeDefinition {
  }
  class RecordType {
    Meta_TypeKind kind
    Map~Text~ fields
  }
  class EnumType {
    Meta_TypeKind kind
    List~Text~ values
    Bool open
  }
  class EnumExtension {
    Meta_TypeKind kind
    List~Text~ values
  }
  class UnionType {
    Meta_TypeKind kind
    List~Text~ variants
  }
  class TypeKind {
    record
    enum
    enum_extension
    union
  }
  System --> Module
  Module --> Component
  Component --> Function
  Component --> TypeDefinition
  TypeDefinition --> EnumExtension : variant
  TypeDefinition --> EnumType : variant
  TypeDefinition --> RecordType : variant
  TypeDefinition --> UnionType : variant
  RecordType --> TypeKind
  EnumType --> TypeKind
  EnumExtension --> TypeKind
  UnionType --> TypeKind
```

### 運算式

```mermaid
classDiagram
  class Expression {
  }
  class Literal {
    Any literal
  }
  class Variable {
    Text var
  }
  class EnumValue {
    Tuple~Text_Text~ enum
  }
  class RecordValue {
    Tuple~Text_Map~Meta_Expression~~ record
  }
  class Field {
    Tuple~Meta_Expression_Text~ get
  }
  class Call {
    Tuple~Text_Map~Meta_Expression~~ call
  }
  class Operator {
    Tuple~Text_List~Meta_Expression~~ op
  }
  class Every {
    Tuple~Meta_Expression_Text_Meta_Expression~ all
  }
  class Is {
    Tuple~Meta_Expression_Text~ is
  }
  class As {
    Tuple~Meta_Expression_Text~ as
  }
  class ListValue {
    Tuple~Text_List~Meta_Expression~~ list
  }
  Expression --> As : variant
  Expression --> Call : variant
  Expression --> EnumValue : variant
  Expression --> Every : variant
  Expression --> Field : variant
  Expression --> Is : variant
  Expression --> ListValue : variant
  Expression --> Literal : variant
  Expression --> Operator : variant
  Expression --> RecordValue : variant
  Expression --> Variable : variant
  RecordValue --> Expression
  Field --> Expression
  Call --> Expression
  Operator --> Expression
  Every --> Expression
  Is --> Expression
  As --> Expression
  ListValue --> Expression
```

### 敘述

```mermaid
classDiagram
  class Statement {
  }
  class Let {
    Tuple~Text_Meta_Expression~ let
  }
  class Return {
    Meta_Expression return
  }
  class If {
    Tuple~Meta_Expression_List~Meta_Statement~_List~Meta_Statement~~ if
  }
  Statement --> If : variant
  Statement --> Let : variant
  Statement --> Return : variant
  If --> Statement
```

## 完整型別欄位

| 型別 | 定義 |
|---|---|
| Meta.System | modules Map<Meta.Module> |
| Meta.Module | extends Text?, components Map<Meta.Component> |
| Meta.Component | types Map<Meta.TypeDefinition>, functions Map<Meta.Function> |
| Meta.Function | inputs Map<Text>, result Text, requires List<Meta.Expression>, ensures List<Meta.Expression>, body List<Meta.Statement> |
| Meta.TypeKind | record, enum, enum_extension, union |
| Meta.TypeDefinition | Meta.RecordType, Meta.EnumType, Meta.EnumExtension, Meta.UnionType |
| Meta.RecordType | kind Meta.TypeKind, fields Map<Text> |
| Meta.EnumType | kind Meta.TypeKind, values List<Text>, open Bool |
| Meta.EnumExtension | kind Meta.TypeKind, values List<Text> |
| Meta.UnionType | kind Meta.TypeKind, variants List<Text> |
| Meta.Expression | Meta.Literal, Meta.Variable, Meta.EnumValue, Meta.RecordValue, Meta.Field, Meta.Call, Meta.Operator, Meta.Every, Meta.Is, Meta.As, Meta.ListValue |
| Meta.Literal | literal Any |
| Meta.Variable | var Text |
| Meta.EnumValue | enum Tuple<Text,Text> |
| Meta.RecordValue | record Tuple<Text,Map<Meta.Expression>> |
| Meta.Field | get Tuple<Meta.Expression,Text> |
| Meta.Call | call Tuple<Text,Map<Meta.Expression>> |
| Meta.Operator | op Tuple<Text,List<Meta.Expression>> |
| Meta.ListValue | list Tuple<Text,List<Meta.Expression>> |
| Meta.Every | all Tuple<Meta.Expression,Text,Meta.Expression> |
| Meta.Is | is Tuple<Meta.Expression,Text> |
| Meta.As | as Tuple<Meta.Expression,Text> |
| Meta.Statement | Meta.Let, Meta.Return, Meta.If |
| Meta.Let | let Tuple<Text,Meta.Expression> |
| Meta.Return | return Meta.Expression |
| Meta.If | if Tuple<Meta.Expression,List<Meta.Statement>,List<Meta.Statement>> |

## 行為

### Meta.acyclic

```mermaid
flowchart TD
  N0["回傳結果"]
  N1["契約失敗"]
  N2["return false"]
  N2 --> N0
  N3["return true"]
  N3 --> N0
  N4["return Meta.acyclic(model=model, cursor=coalesce(at(model.modules, cursor).extends, #quot;#quot;), seen=append(seen, cursor))"]
  N4 --> N0
  N5{"eq(at(model.modules, cursor).extends, null)"}
  N5 -->|是| N3
  N5 -->|否| N4
  N6["return false"]
  N6 --> N0
  N7{"has(model.modules, cursor)"}
  N7 -->|是| N5
  N7 -->|否| N6
  N8{"contains(seen, cursor)"}
  N8 -->|是| N2
  N8 -->|否| N7
  N9["輸入型別檢查"]
  N9 --> N8
```

<details><summary>完整運算式</summary>

```text
{
  "inputs": {
    "model": "Meta.System",
    "cursor": "Text",
    "seen": "List<Text>"
  },
  "result": "Bool",
  "requires": [],
  "ensures": [],
  "body": [
    {
      "if": [
        {
          "op": [
            "contains",
            [
              {
                "var": "seen"
              },
              {
                "var": "cursor"
              }
            ]
          ]
        },
        [
          {
            "return": {
              "literal": false
            }
          }
        ],
        [
          {
            "if": [
              {
                "op": [
                  "has",
                  [
                    {
                      "get": [
                        {
                          "var": "model"
                        },
                        "modules"
                      ]
                    },
                    {
                      "var": "cursor"
                    }
                  ]
                ]
              },
              [
                {
                  "if": [
                    {
                      "op": [
                        "eq",
                        [
                          {
                            "get": [
                              {
                                "op": [
                                  "at",
                                  [
                                    {
                                      "get": [
                                        {
                                          "var": "model"
                                        },
                                        "modules"
                                      ]
                                    },
                                    {
                                      "var": "cursor"
                                    }
                                  ]
                                ]
                              },
                              "extends"
                            ]
                          },
                          {
                            "literal": null
                          }
                        ]
                      ]
                    },
                    [
                      {
                        "return": {
                          "literal": true
                        }
                      }
                    ],
                    [
                      {
                        "return": {
                          "call": [
                            "Meta.acyclic",
                            {
                              "model": {
                                "var": "model"
                              },
                              "cursor": {
                                "op": [
                                  "coalesce",
                                  [
                                    {
                                      "get": [
                                        {
                                          "op": [
                                            "at",
                                            [
                                              {
                                                "get": [
                                                  {
                                                    "var": "model"
                                                  },
                                                  "modules"
                                                ]
                                              },
                                              {
                                                "var": "cursor"
                                              }
                                            ]
                                          ]
                                        },
                                        "extends"
                                      ]
                                    },
                                    {
                                      "literal": ""
                                    }
                                  ]
                                ]
                              },
                              "seen": {
                                "op": [
                                  "append",
                                  [
                                    {
                                      "var": "seen"
                                    },
                                    {
                                      "var": "cursor"
                                    }
                                  ]
                                ]
                              }
                            }
                          ]
                        }
                      }
                    ]
                  ]
                }
              ],
              [
                {
                  "return": {
                    "literal": false
                  }
                }
              ]
            ]
          }
        ]
      ]
    }
  ]
}
```

</details>

### Meta.check

```mermaid
flowchart TD
  N0["回傳結果"]
  N1["契約失敗"]
  N2["return and(all(m in values(model.modules), and(or(eq(m.extends, null), has(model.modules, coalesce(m.extends, #quot;#quot;…"]
  N2 --> N0
  N3["輸入型別檢查"]
  N3 --> N2
```

<details><summary>完整運算式</summary>

```text
{
  "inputs": {
    "model": "Meta.System"
  },
  "result": "Bool",
  "requires": [],
  "ensures": [],
  "body": [
    {
      "return": {
        "op": [
          "and",
          [
            {
              "all": [
                {
                  "op": [
                    "values",
                    [
                      {
                        "get": [
                          {
                            "var": "model"
                          },
                          "modules"
                        ]
                      }
                    ]
                  ]
                },
                "m",
                {
                  "op": [
                    "and",
                    [
                      {
                        "op": [
                          "or",
                          [
                            {
                              "op": [
                                "eq",
                                [
                                  {
                                    "get": [
                                      {
                                        "var": "m"
                                      },
                                      "extends"
                                    ]
                                  },
                                  {
                                    "literal": null
                                  }
                                ]
                              ]
                            },
                            {
                              "op": [
                                "has",
                                [
                                  {
                                    "get": [
                                      {
                                        "var": "model"
                                      },
                                      "modules"
                                    ]
                                  },
                                  {
                                    "op": [
                                      "coalesce",
                                      [
                                        {
                                          "get": [
                                            {
                                              "var": "m"
                                            },
                                            "extends"
                                          ]
                                        },
                                        {
                                          "literal": ""
                                        }
                                      ]
                                    ]
                                  }
                                ]
                              ]
                            }
                          ]
                        ]
                      },
                      {
                        "all": [
                          {
                            "op": [
                              "values",
                              [
                                {
                                  "get": [
                                    {
                                      "var": "m"
                                    },
                                    "components"
                                  ]
                                }
                              ]
                            ]
                          },
                          "c",
                          {
                            "all": [
                              {
                                "op": [
                                  "values",
                                  [
                                    {
                                      "get": [
                                        {
                                          "var": "c"
                                        },
                                        "types"
                                      ]
                                    }
                                  ]
                                ]
                              },
                              "t",
                              {
                                "op": [
                                  "or",
                                  [
                                    {
                                      "op": [
                                        "and",
                                        [
                                          {
                                            "is": [
                                              {
                                                "var": "t"
                                              },
                                              "Meta.RecordType"
                                            ]
                                          },
                                          {
                                            "op": [
                                              "eq",
                                              [
                                                {
                                                  "get": [
                                                    {
                                                      "as": [
                                                        {
                                                          "var": "t"
                                                        },
                                                        "Meta.RecordType"
                                                      ]
                                                    },
                                                    "kind"
                                                  ]
                                                },
                                                {
                                                  "enum": [
                                                    "Meta.TypeKind",
                                                    "record"
                                                  ]
                                                }
                                              ]
                                            ]
                                          }
                                        ]
                                      ]
                                    },
                                    {
                                      "op": [
                                        "and",
                                        [
                                          {
                                            "is": [
                                              {
                                                "var": "t"
                                              },
                                              "Meta.EnumType"
                                            ]
                                          },
                                          {
                                            "op": [
                                              "eq",
                                              [
                                                {
                                                  "get": [
                                                    {
                                                      "as": [
                                                        {
                                                          "var": "t"
                                                        },
                                                        "Meta.EnumType"
                                                      ]
                                                    },
                                                    "kind"
                                                  ]
                                                },
                                                {
                                                  "enum": [
                                                    "Meta.TypeKind",
                                                    "enum"
                                                  ]
                                                }
                                              ]
                                            ]
                                          },
                                          {
                                            "op": [
                                              "unique",
                                              [
                                                {
                                                  "get": [
                                                    {
                                                      "as": [
                                                        {
                                                          "var": "t"
                                                        },
                                                        "Meta.EnumType"
                                                      ]
                                                    },
                                                    "values"
                                                  ]
                                                }
                                              ]
                                            ]
                                          }
                                        ]
                                      ]
                                    },
                                    {
                                      "op": [
                                        "and",
                                        [
                                          {
                                            "is": [
                                              {
                                                "var": "t"
                                              },
                                              "Meta.EnumExtension"
                                            ]
                                          },
                                          {
                                            "op": [
                                              "eq",
                                              [
                                                {
                                                  "get": [
                                                    {
                                                      "as": [
                                                        {
                                                          "var": "t"
                                                        },
                                                        "Meta.EnumExtension"
                                                      ]
                                                    },
                                                    "kind"
                                                  ]
                                                },
                                                {
                                                  "enum": [
                                                    "Meta.TypeKind",
                                                    "enum_extension"
                                                  ]
                                                }
                                              ]
                                            ]
                                          },
                                          {
                                            "op": [
                                              "unique",
                                              [
                                                {
                                                  "get": [
                                                    {
                                                      "as": [
                                                        {
                                                          "var": "t"
                                                        },
                                                        "Meta.EnumExtension"
                                                      ]
                                                    },
                                                    "values"
                                                  ]
                                                }
                                              ]
                                            ]
                                          }
                                        ]
                                      ]
                                    },
                                    {
                                      "op": [
                                        "and",
                                        [
                                          {
                                            "is": [
                                              {
                                                "var": "t"
                                              },
                                              "Meta.UnionType"
                                            ]
                                          },
                                          {
                                            "op": [
                                              "eq",
                                              [
                                                {
                                                  "get": [
                                                    {
                                                      "as": [
                                                        {
                                                          "var": "t"
                                                        },
                                                        "Meta.UnionType"
                                                      ]
                                                    },
                                                    "kind"
                                                  ]
                                                },
                                                {
                                                  "enum": [
                                                    "Meta.TypeKind",
                                                    "union"
                                                  ]
                                                }
                                              ]
                                            ]
                                          },
                                          {
                                            "op": [
                                              "unique",
                                              [
                                                {
                                                  "get": [
                                                    {
                                                      "as": [
                                                        {
                                                          "var": "t"
                                                        },
                                                        "Meta.UnionType"
                                                      ]
                                                    },
                                                    "variants"
                                                  ]
                                                }
                                              ]
                                            ]
                                          }
                                        ]
                                      ]
                                    }
                                  ]
                                ]
                              }
                            ]
                          }
                        ]
                      }
                    ]
                  ]
                }
              ]
            },
            {
              "all": [
                {
                  "op": [
                    "keys",
                    [
                      {
                        "get": [
                          {
                            "var": "model"
                          },
                          "modules"
                        ]
                      }
                    ]
                  ]
                },
                "cursor",
                {
                  "call": [
                    "Meta.acyclic",
                    {
                      "model": {
                        "var": "model"
                      },
                      "cursor": {
                        "var": "cursor"
                      },
                      "seen": {
                        "list": [
                          "Text",
                          []
                        ]
                      }
                    }
                  ]
                }
              ]
            }
          ]
        ]
      }
    }
  ]
}
```

</details>

### Meta.component_count

```mermaid
flowchart TD
  N0["回傳結果"]
  N1["契約失敗"]
  N2["return len(module.components)"]
  N2 --> N0
  N3["輸入型別檢查"]
  N3 --> N2
```

<details><summary>完整運算式</summary>

```text
{
  "inputs": {
    "module": "Meta.Module"
  },
  "result": "Int",
  "requires": [],
  "ensures": [],
  "body": [
    {
      "return": {
        "op": [
          "len",
          [
            {
              "get": [
                {
                  "var": "module"
                },
                "components"
              ]
            }
          ]
        ]
      }
    }
  ]
}
```

</details>
