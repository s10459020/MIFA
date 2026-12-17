# MIFA

模組定義與協同運作框架。

## 現行規範

`framework/current/` 為 **0.1.2 開發候選**。正式歷史保留於 `framework/history/`。

- `principles.json` 定義 L1、繼承、Mode 開關及運算規則。
- `modules/project.json` 定義 Project。
- `modules/plan.json` 定義 Plan、Task、Check 與 planning。
- `modules/outcome.json` 定義 Outcome、Aspect、Target 與成果進度。

## Plan 與 Outcome

Outcome 繼承 Plan，重用 Check。Target 可透過 `registered_check` 關聯 Check，Task 透過 `task_check` 關聯 Check。兩種關係分別維護。

Outcome 的 Basic 模式不要求關聯 Check；Verified 模式在認列 Target 時要求至少一個 Check 且全部為 DONE。Check 後續變更不會自動更新 Target。Task 與 Target 目前沒有直接關係，相關擴充仍在研究。

## 閱讀器

[開啟 GitHub Pages 閱讀器](https://s10459020.github.io/MIFA/)。閱讀器直接載入現行規範，依結構、ID、流程與 Mode 對應生成視圖。

## 版本

0.1.2 為開發候選，尚未建立發布包。先前正式版 [0.1.0 ZIP](https://github.com/s10459020/MIFA/releases/download/v0.1.0/MIFA-0.1.0.zip) 保留既有下載位置。
