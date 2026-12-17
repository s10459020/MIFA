# MIFA

模組定義與協同運作框架。

## 目錄

- `framework/current/principles.json`：現行原則與模組清單
- `framework/current/modules/`：現行模組規範
- `framework/history/`：歷史版本原件
- `reader/`：規範閱讀器
- `docs/index.html`：GitHub Pages 發布檔
- `.github/workflows/pages.yml`：發布檔驗證

現行探索版為 **0.0.0.8**。閱讀器直接讀取 `framework/current/`，不進行版本搜尋。各專案的 L3 實例由各專案保存。

Pages 發佈來源為 `main /docs`。首頁 `docs/index.html` 是閱讀器的單檔發布版本，直接讀取現行 JSON。修改 reader 後需同步產生該檔；工作流程檢查兩者一致。
