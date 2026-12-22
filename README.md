# 台灣景氣儀表（taiwan-gauge）

把美國地區聯準銀行的指標做成台灣版，全部使用政府公開資料。目前上線：總覽、景氣、GDP 預估、就業、金融與預期、通膨、景氣收縮機率、展望風險、政策利率。

| 檔案 | 用途 |
|---|---|
| `fetch.py` | 抓 38 個來源，寫進 `db/`。只增不改，官方修正舊數字時會多一列並記下日期 |
| `items.py` | 每月抓 CPI 368 個查價項目的權數、指數、變動率（主計總處新聞稿附件） |
| `cpi_items.py` | 解析查價項目試算表 |
| `build.py` | 通膨：輸出 `data/inflation.json` |
| `growth.py` | 景氣：活動指數、產業擴散、AI 與非 AI 拆分，輸出 `data/growth.json` |
| `labor.py` | 就業：水準與動能、警訊燈、分行業僱用與薪資，輸出 `data/labor.json` |
| `gdp.py` | GDP 預估：重估當季 GDP 年增率，輸出 `data/gdp.json`，每天的估計記到 `db/nowcast.csv` |
| `finance.py` | 金融與預期：壓力指數、情勢指數、機構預測彙整，輸出 `data/finance.json` |
| `cycle.py` | 景氣收縮機率：現在是否在收縮、一年內會不會開始，輸出 `data/cycle.json` |
| `outlook.py` | 展望風險：未來四季 GDP 與一年後 CPI 的分配，輸出 `data/outlook.json` |
| `policy.py` | 政策利率：有效利率、利率規則、下次理監事會的機率，輸出 `data/policy.json` |
| `cpinow.py` | CPI 即時預測，輸出 `data/cpinow.json`，每日估計存 `db/cpinow.csv` |
| `overview.py` | 總覽：合成各主題結論，輸出 `data/index.json`（首頁與 daily-desk 卡片共用） |
| `index.html`、`growth.html`、`gdp.html`、`labor.html`、`finance.html`、`inflation.html`、`cycle.html`、`outlook.html`、`policy.html` | 九個頁面。共用 `app.css`、`app.js` |

本機執行：`python fetch.py && python items.py && python build.py && python growth.py && python labor.py && python gdp.py && python finance.py && python cycle.py && python outlook.py && python policy.py && python overview.py`，再用 `python -m http.server` 開頁面。

## 注意
- `build.py` 的分組 `G` 用 110 年基期的品項編號。主計總處下次改基期時要重新核對。
- `cpi_items.csv` 從 2014-02 起。2013 年與 2014-01 的附件格式不同，沒有收錄。
- 版本庫的 `seen` 在 2026-12-22 以前沒有意義，那天是第一次匯入。之後才是真正的公布日。
- 頁面只讀 `data/`，任何來源失敗都沿用舊值並顯示異常。

- `growth.py` 的 `AI` 是 AI 供應鏈的細業代碼。`BASE` 是固定基準期，改了歷史數字會全部重算。
- `overview.py` 的 `POLICY` 由人工更新。過了 `until` 日期就不再顯示。
- `labor.py` 的 `MANUAL`（求供倍數、減班休息）由人工更新，過期自動隱藏，不參與計算。
- `gdp.py` 的 `OFFICIAL`（主計總處預測）由人工更新，過期自動隱藏，只用來對照。
- `finance.py` 的 `RATE`（央行升降息）與 `FC`（機構預測）由人工更新。央行公開檔的利率常落後好幾個月。
- `cycle.py` 的 `PK`（國發會高峰與谷底）與 `PROV`（暫定擴張到哪個月）由人工更新。
- `db/oil.csv` 每天存中油現值。歷史牌價端點不穩定，抓得到時會自動補齊。`db/power.csv` 是台電每日尖峰負載，2023 年起。台電不回應 GitHub 主機，要在其他電腦執行 `python fetch.py power` 後推送，官方檔保留近三年。油價用在 CPI 即時預測，電力目前只存檔，留給每日景氣指數。
- 每次理監事會後要更新三處：`finance.py` 的 `RATE`、`policy.py` 的 `NEXT`、`overview.py` 的 `POLICY`。`policy.py` 的 `FED` 只在國際清算銀行還沒更新時補。
- `cpinow.py` 的 `CNY` 是春節日期，已填到 2030 年。
- `db/nowcast.csv` 是真正的即時紀錄，不要重建或刪除。
- 加新主題：寫一支輸出 `data/<主題>.json` 的程式、一個頁面，再改 `app.js` 的 `NAV` 與 `overview.py` 的 `topics`。

## 接下來的模組
最初規劃的 10 個模組都已完成。第二批候選見總表「台灣可行性」。
