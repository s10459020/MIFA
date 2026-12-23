# 單檔模組格式與語意

## 文件

每個 UTF-8 YAML 檔案定義一個模組。檔名須符合 ASCII 識別字規則。extends 預設為空序列。components 保存本地構件。型別、函式、關係、不變條件與工作指引分別位於 types、functions、relations、invariants、guidance。缺少的集合視為空集合。

禁止重複鍵、錨點、別名與明示標籤。模組搜尋範圍為指定的 modules 目錄。來源須存在且不可重複或循環。直接來源順序不提供優先權。

## 型別

record 使用 fields 保存具名欄位及型別文字。enum 使用 values 與 open。union 使用 variants 引用型別。enum_extension 使用 values 擴充同名且允許擴充的列舉。共同來源的相同定義保留一次，獨立同名定義須解決衝突。

基本型別為 Text、Int、Bool、Null、Number、ID、PositiveInt、Any 與 FlowResult。ID 為非空字串。PositiveInt 為大於零的整數。T? 允許 null。List<T>、Map<T>、Ref<T> 分別表示序列、具名映射及狀態內的實例參照。記錄須符合欄位與型別。聯集依結構判定。

## 函式

函式包含 inputs、result、body。requires、ensures、redefines 預設為空序列。description 預設為空字串。visibility 預設為 public，flow 表示須由允許的流程呼叫。redefines 列出被取代的直接有效宣告來源模組。重定義須保留輸入、結果、前後條件與可見性。後代同名函式的可到達工作及檢驗能力不得超過直接來源。

呼叫先檢查輸入與前條件，於狀態副本執行，檢查結果、後條件、型別、關係基數及不變條件，再交付新狀態。失敗不交付該次操作的變更。流程中已完成的子操作依序保留。

## 運算式

運算式為 YAML 文字值，使用受限的運算語法。常值字串在運算式內使用引號，例如 "'ACTIVE'"。變數可用名稱或 input.名稱。欄位使用 task.state。算術與比較使用 +、-、*、==、!=、<、>、<=、>=。布林使用 and、or、not。括號指定優先順序。布林運算依序短路。

純函式呼叫使用限定名稱與具名引數，例如 Task.is_ready(task=task)。僅含 let、if、return 的公開函式可作為運算式呼叫。執行器限制巢狀呼叫深度。現行候選在執行時檢查值型別，尚無完整靜態型別推導。

狀態查詢使用 size、collect、nonblank、incoming_count、all、sum、acyclic、percent、merge。關係名稱與屬性名稱使用字串常值。all 與 sum 的條件參數為運算式文字，於每個終點以 item 綁定求值。percent 的分母為零時回傳 null。merge 合併 JSON 物件文字並依 Section ID 保序去重，衝突時拒絕。

## 敘述

每個敘述只有一個種類鍵。let 保存區域值映射。if 包含 condition、then 與可省略的 else。return 保存運算式。create 包含 type、attrs、bind。set 為目標路徑與值運算式。link 與 unlink 為關係名稱、起點、終點。delete 保存參照運算式。

perform 包含 bind、capability、instruction、args、result。工作指令可自由敘述。結果型別為包含 tag 與 value 的記錄，tag 為 done、failed 或 unknown。verify 包含 bind、capability、criteria、target、context、result。判準須非空且不重複。檢驗結果 tag 為 pass、fail 或 unknown。宿主回傳須綁定目標與背景，並逐項提供 criterion、verdict、evidence。evidence 包含非空 reference 與 finding。工作與檢驗能力分別授權。格式錯誤或證據不足時回傳 unknown。

## 流程

flow 包含 entry 與 steps。每個步驟以名稱索引。kind 為 read、perform、verify、call 或 end。read 僅提供 sources 所列型別及關係的快照。perform 需要授權能力，宿主回傳 done 與合法分支名稱。verify 需要獨立能力與綁定快照及背景的逐項證據。call 只允許選取 allowed 中的函式，並檢查條件及函式准入。end 回傳 DONE、BLOCKED 或 UNKNOWN。超過執行預算時回傳 UNKNOWN。

宿主以 callable(kind, request, snapshot, context) 提供 read、perform、verify、select。流程 select 回傳函式名稱與引數映射。一般 verify 回傳 target、context、checks。流程 verify 使用 state_digest 與 context_digest 綁定快照及背景，並回傳 checks。宿主負責確認證據真實性與授權範圍。預設無宿主與授權時，語意流程回傳 UNKNOWN 或 BLOCKED。

## 閱讀視圖

reader.py 從同一份形成結果產生模組來源、型別引用、關係及流程圖。圖形布局由 Graphviz 決定。HTML 保留函式描述及原始結構供展開檢查。產生的圖不作為獨立規範來源。
