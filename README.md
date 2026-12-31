# 稜線 Ridgeline｜台灣景氣監測（原名：台灣景氣儀表）

> 僅供內部研究參考，非商業用途。資料版權屬各原始機構，請勿轉載。

把美國地區聯準銀行的指標做成台灣版，使用政府、研究機構與交易所的公開資料。導覽分七組：總覽；景氣（活動指數、GDP 預估、高頻、循環、展望、全球）；就業（就業狀況、緊俏與生產力）；物價（通膨、物價結構）；金融（金融情勢、政策利率、信用、房市）；預期；圖冊。

| 檔案 | 用途 |
|---|---|
| `fetch.py` | 抓第一批 40 個來源，寫進 `db/`。只增不改，官方修正舊數字時會多一列並記下日期 |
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
| `fetch2.py` | 第二批來源，由 `fetch.py` 自動載入。需要 xlrd、pdfplumber |
| `page.py` | 第二批頁面的共用格式：`line`、`bars`、`table`、`emit`。頁面由 `app.js` 的 `page()` 依區塊清單畫出 |
| `price.py` | 物價結構：核心趨勢、供需拆解、循環與非循環、動能擴散、上游物價 |
| `mix.py` | 政策鬆緊：貨幣、信用、房市管制、財政四面向 |
| `revenue.py` | 上市櫃月營收的廣度與集中度、企業營收領先模型 |
| `food.py` | 餐飲月報：生意、價格、成本、開店關店、上市餐飲公司 |
| `native.py` | 台灣自編指數：景氣過熱、央行壓力、訂單存貨領先，每次更新都重算檢驗 |
| `rates.py` | 期限溢酬、兩種自然利率、公司債壓力、機構利率預測、決議意外、長短天期利差 |
| `early.py` | 數據意外指數、零售與失業率的提前估計、勞保版就業 |
| `jobs.py` | 健保投保單位、職缺與失業、薪資推估、生產力拆解、總要素生產力 |
| `credit.py` | 放款、中小企業放款、製造業投資、信用脈衝、房貸與逾放、信用卡、調整後金融情勢 |
| `housing.py` | 全國與六都房價、兩季預測、房貸負擔率、GSADF 泡沫檢定、臺北市負擔拆解。臨界值快取在 `db/gsadf.json` |
| `daily.py` | 混頻景氣指數、因子版 GDP、每週資料檢查 |
| `world.py` | 全球供應鏈壓力、全球實質活動、中國景氣、PMI 分項 |
| `mood.py`、`txo.py`、`tone.py` | 消費者信心、選擇權隱含機率、央行與新聞語氣、台灣褐皮書 |
| `atlas.py` | 常用指標的圖冊 |
| `twmd.py` | 台灣總體資料集 TW-MD／TW-QD：統一代號、轉換碼與季節調整，輸出 `data/twmd*.csv`、`data/twqd.csv` |
| `overview.py` | 總覽：合成各主題結論，輸出 `data/index.json`（首頁與 daily-desk 卡片共用） |
| `ridge.py` | 首頁稜線的資料，輸出 `data/ridge.json`。只給畫面用，不影響預測 |
| `home.js`、`ridge.js` | 首頁的文字與 3D 稜線。內頁頁首的稜線背景在 `app.js` 的 `ridgeBg` |
| `classic.html`、`classic.css` | 2026-12-30 改版前的首頁 |
| `index.html`、`growth.html`、`gdp.html`、`labor.html`、`finance.html`、`inflation.html`、`cycle.html`、`outlook.html`、`policy.html` | 第一批九個頁面，第二批的頁面只是外殼。共用 `app.css`、`app.js` |

本機執行：`python fetch.py && python items.py`，再依 `.github/workflows/update.yml` 的順序執行各模組，再用 `python -m http.server` 開頁面。

## 注意
- `build.py` 的分組 `G` 用 110 年基期的品項編號。主計總處下次改基期時要重新核對。
- `cpi_items.csv` 從 2014-02 起。2013 年與 2014-01 的附件格式不同，沒有收錄。
- 版本庫的 `seen` 在 2026-12-22 以前沒有意義，那天是第一次匯入。之後才是真正的公布日。
- 頁面只讀 `data/`，任何來源失敗都沿用舊值並顯示異常。
- `db/_status.json` 記錄每個來源的 HTTP 狀態碼（`http`）、Cloudflare 快取標記（`cache`）與檔案日期（`file`，多個檔取最舊的）。標記是 `STALE` 時 `stale` 為 true，代表 Cloudflare 連不到源站，拿到的是過期快取。數字照收，但不算正常。檔案日期比上次更舊時不採用，避免舊數字被當成官方修正。
- 經濟部 `service.moea.gov.tw` 從 2026-12-26 起不穩定。`fetch.py` 的 `PACE` 讓每次請求至少隔 12 秒，同一個檔案只抓一次，回 403 或 429 就停止，當次不再抓。不要繞過網站的阻擋。

- `growth.py` 的 `AI` 是 AI 供應鏈的細業代碼。`BASE` 是固定基準期，改了歷史數字會全部重算。
- `overview.py` 的 `POLICY` 由人工更新。過了 `until` 日期就不再顯示。
- 求供倍數、減班休息、每人工時、單位勞動成本與季調 CPI 由 `fetch2.py` 的 `nstat()` 從主計總處總體統計資料庫自動抓取。求供倍數只用變化，不用水準。
- 信用卡逾期、轉銷與循環餘額（`cardbk`）來自銀行局統計資料庫，銀行資本、獲利與股市規模（`fscbank`）來自金管會統計指標，都可以自動抓。
- 新增房貸改用聯徵中心的季統計（`jcicq`），比月檔早約一季公布。房價預測用「下一季的房貸」配「這一季的房價」，樣本外誤差比同季配對小 13% 到 20%。多重負債來自 `debtx`。
- 消費者信心的作答比例（`ccidist`）每月只讀最新一份 PDF。歷史由 119 份報告一次建檔，並用作答比例還原指數核對過。
- `gdp.py` 的 `OFFICIAL`（主計總處預測）由人工更新，過期自動隱藏，只用來對照。
- `finance.py` 的 `RATE`（央行升降息）與 `FC`（機構預測）由人工更新。央行公開檔的利率常落後好幾個月。
- `cycle.py` 的 `PK`（國發會高峰與谷底）與 `PROV`（暫定擴張到哪個月）由人工更新。
- `db/oil.csv` 每天存中油現值。歷史牌價端點不穩定，抓得到時會自動補齊。`db/power.csv` 是台電每日尖峰負載，2023 年起。官方檔保留近三年。油價用在 CPI 即時預測，電力目前只存檔，留給每日景氣指數。
- `db/nhiunit.csv` 是健保投保單位的新成立與停歇業家數。
- 台電與健保署不回應 GitHub 主機，所以由 Mac mini 每天 17:10 執行 `mac/feed.sh`，有新數字才推送。安裝：把程式庫 clone 到 `~/taiwan-gauge-feed`，再執行 `bash ~/taiwan-gauge-feed/mac/install.sh`。這個資料夾每次都會還原成 GitHub 的版本，不要在裡面改程式。紀錄在 `~/Library/Logs/taiwan-gauge-feed.log`。電力超過 12 天、健保超過 60 天沒有新的一期，來源明細會標示「久未更新」。
- 每次理監事會後要更新三處：`finance.py` 的 `RATE`、`policy.py` 的 `NEXT`、`overview.py` 的 `POLICY`。`policy.py` 的 `FED` 只在國際清算銀行還沒更新時補。
- `cpinow.py` 的 `CNY` 是春節日期，已填到 2030 年。
- `db/nowcast.csv` 是真正的即時紀錄，不要重建或刪除。
- 加新主題：寫一支輸出 `data/<主題>.json` 的程式、一個頁面，再改 `app.js` 的 `NAV` 與 `overview.py` 的 `topics`。

- 第二批的人工欄位：`jobs.py` 的 `MOL`（勞動部職缺，每季）、`world.py` 的 `SUB`（PMI 分項，每月）、`mood.py` 的 `CATHAY` 與 `BOOK`（國泰調查、褐皮書）。後三個過期會自動隱藏。
- 自編指數頁的人工欄位：`native.py` 的 `HIKE`（每一輪升息的第一次，新一輪開始時補）。`cycle.py` 的 `PK` 更新後會自動套用。
- 政策鬆緊頁的人工欄位：`mix.py` 的 `CAP`（央行信用管制的貸款成數上限，每次修正要新增一列）。
- `listrev`（上市櫃月營收）只有最新一期，歷史靠每天存檔累積。證交所與櫃買中心網站的其他資料不可用程式抓取，只能用政府資料開放平臺授權的檔案。
- 利率頁的人工欄位：`rates.py` 的 `VIEW`（各機構利率預測，每次理監事會後）與 `POLL`（路透調查）。`jobs.py` 的 `AI`（AI 使用調查，每年）。過了 `until` 會自動隱藏。
- 櫃買中心每日殖利率曲線的使用條款禁止程式下載與轉載，不可接入。
- `twmd.py` 的 `CNY` 是春節日期，已填到 2035 年。要加序列就改 `G`。
- `price.py` 的 `W` 是 40 個中類的權數，主計總處換基期時要重算。
- `tone.py` 的詞表改了，要刪掉 `db/cbctext.csv` 重抓，否則新舊口徑混在一起。新聞語氣沒有歷史可以重抓，詞表不要改。
- `manual/orders.csv` 是外銷訂單的備援。經濟部已公布新聞稿、但 `orders` 或 `ordergoods` 還抓不到新檔時，先下載同一頁的「新聞稿全部附表」Excel，再跑 `python manual/read_orders.py <檔案.xlsx>` 填一列，單位億美元。新聞稿 PDF 只列 7 種貨品，不夠用。Excel 沒有單獨列紡織品與運輸工具，這兩種留空，等官方檔補上，網站目前沒有用到。上線後觸發一次更新就會寫進 `db/`。填錯單位、漏填或合計不合會整批擋下。官方檔更新後自動改用官方數字。`_status.json` 的 `manual` 列出目前還靠人工補值的月份。
- 內政部與金管會的網站不開放程式存取，所以由人用瀏覽器讀取，存在 `manual/`：`houseidx.csv`（全國與六都房價指數，每季）、`burden.csv`（房貸負擔率，每季）、`mortgage.csv`（房貸與建築貸款逾放，每月，官方會回頭修正，要整份重讀）。更新後跑 `python fetch.py housetw cardfsc mortgage`。逾期未更新時，頁面會自己提示。
- `housing.py` 的 `OPINION`（2027 年看法）由人填寫，過期自動隱藏。

## 進度
第一批 10 個模組與第二批都已上線。

## 首頁的預測

首頁由 `overview.py` 的 `forecasts()` 產生，只顯示可信度「中」以上的預測；中低與低的（升息機率、景氣收縮、房價、台股大跌）只存檔，不顯示。每天的值存進 `db/forecasts.csv`（id, question, value, seen），值有變才加一列。滿一週後，首頁會顯示較早的數字，之後也用這個檔對答案。失業率預測沒有比沿用上月準，所以不放。

## 後台記錄

`shadow.py` 每天把候選模型和線上版的估計並排存進 `db/shadow.csv`，網站不顯示。目前有 CPI（`shadow/cpi_v2.py`）與本季 GDP（`shadow/gdp_v2.py`），都是 2026-12-23 的自動實驗產出。至少累積一年再用 `python3 shadow.py score` 比較，決定要不要換。
