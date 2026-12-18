# MIFA

模組定義與協同運作框架。

## 現行規範

`framework/current/` 為 **0.1.5 開發候選**。

- `principles.json` 定義 L1、繼承、Mode、運算與 ID 指令准入規則。
- `modules/project.json` 定義 Project。
- `modules/feedback.json` 定義 Feedback、Issue 與統整。
- `modules/plan.json` 定義 Task、Check、四種 Type 與規劃流程。
- `modules/outcome.json` 定義 Aspect、Target 與進度。

繼承順序為 Project → Feedback → Plan → Outcome。Feedback 統整形成 Issue，僅 REPLAN 使用 Issue 規劃工作。Task 完成不自動認列 Target，亦不自動清除 Issue。

使用 Task ID（例如 `T03`）啟動或接續；使用 Function ID 加必要參數執行合法操作。所有指令均須通過現行流程與 Constraint。

## 閱讀器

[開啟 GitHub Pages 閱讀器](https://s10459020.github.io/MIFA/)。閱讀器載入現行規範。

## 更新紀錄

`framework/history/CHANGELOG.md` 保存版本摘要。僅維護最新規範。
