# MIFA L1 重整候選

此分支為審查候選。正式採用與版本標記待核可。

## 來源與責任

- `framework/current/principles.json` 保存 L1 規則。版本由 Git 發布標記識別，發布狀態由發布流程管理。
- `framework/current/l1.schema.json` 驗證 L1 形狀。模組由 `modules/` 探索，名稱與父依賴由各模組宣告。
- 表達式、效果與型別建構子的簽章以 `parameters` 有序列宣告名稱、型別及選用性。位置參數順序直接取此序列。
- 閱讀器由 Schema 產生類別與關聯視圖。帶有 `x-uml-activity` 的順序欄位產生活動順序圖。圖表保留原始定義，未宣告的分支不予推導。
- 驗證器在記憶體內建立檢查用投影；投影不保存於規範。

## 遷移

舊版 L1 的 version、status、modules、structure 與 representation 欄位移除。簽章 inputs、order、optional 合併為 parameters。L2 文件維持原樣。舊版讀取器及驗證器需同步更新。

## 驗證

執行 `python3 tools/validate_l1.py`、`python3 -m unittest discover -s tools -p 'test_*.py'` 與 `node tools/test_reader.cjs`。以 `python3 tools/build_reader.py <新目錄>` 建置網站。
