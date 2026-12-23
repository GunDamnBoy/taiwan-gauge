"""台灣總體資料集 TW-MD／TW-QD：仿聖路易聯準銀行的 FRED-MD／FRED-QD。

輸出 data/twmd.csv（月，已季調）、twmd_nsa.csv（月，原始）、twqd.csv（季）、twmd_dict.csv（說明），以及頁面 data/twmd.json。
轉換碼與 FRED-MD 相同：1 原值，2 一階差分，5 對數差分，6 對數二階差分。
季節調整：先用迴歸扣掉春節與工作日，再用 STL（可隨時間改變的季節型態）。這不是官方的 X-13，數字會和官方季調略有不同。
"""
import calendar, csv, datetime as dt
import numpy as np
from scipy import stats
from statsmodels.tsa.seasonal import STL
from growth import load, pr, yoy
from page import bars, emit, line, qb, qn, r, table, zm

# 農曆正月初一
CNY = "1990-01-27 1991-02-15 1992-02-04 1993-01-23 1994-02-10 1995-01-31 1996-02-19 1997-02-07 1998-01-28 1999-02-16 2000-02-05 2001-01-24 2002-02-12 2003-02-01 2004-01-22 2005-02-09 2006-01-29 2007-02-18 2008-02-07 2009-01-26 2010-02-14 2011-02-03 2012-01-23 2013-02-10 2014-01-31 2015-02-19 2016-02-08 2017-01-28 2018-02-16 2019-02-05 2020-01-25 2021-02-12 2022-02-01 2023-01-22 2024-02-10 2025-01-29 2026-02-17 2027-02-06 2028-01-26 2029-02-13 2030-02-03 2031-01-23 2032-02-11 2033-01-31 2034-02-19 2035-02-08".split()
START = "1998-01"
# (代號, 名稱, 來源, 序列開頭, 轉換碼, 處理)。處理：F 流量（扣春節與工作日再季調）、S 只季調、N 不調、A 日資料取月平均、O 用官方季調值
G = [("產出", [("IP", "工業生產", "ip", "Z 工業", 5, "F"), ("IP_MFG", "製造業生產", "ip", "C 製造業", 5, "O"), ("IP_ICT", "資訊電子工業生產", "ip", "I2 ", 5, "O"), ("IP_MET", "金屬機電工業生產", "ip", "I1 ", 5, "O"), ("IP_CHE", "化學工業生產", "ip", "I3 ", 5, "O"), ("IP_CHIP", "電子零組件業生產", "ip", "26 ", 5, "O"), ("IP_COMP", "電腦電子光學業生產", "ip", "27 ", 5, "O"), ("IP_MACH", "機械設備業生產", "ip", "29 ", 5, "O"), ("IP_STEEL", "基本金屬業生產", "ip", "24 ", 5, "O"), ("SALES_MFG", "製造業銷售量指數", "ndc", "製造業銷售量", 5, "F"), ("POWER", "企業用電量", "ndc", "電力(企業)", 5, "F")]),
     ("勞動市場", [("UR", "失業率", "lfs", "失業率", 2, "S"), ("UR_2024", "20–24 歲失業率", "lfs", "失業率｜20", 2, "S"), ("EMP", "就業人數", "lfs", "就業人數", 5, "S"), ("LFPR", "勞動力參與率", "lfs", "勞動力參與率", 2, "S"), ("UNEMP_LOSS", "因業務緊縮失業人數", "lfs", "失業原因｜業務緊縮", 5, "S"), ("PAY", "受僱員工", "wages", "受僱員工｜工業及服務業", 5, "S"), ("PAY_MFG", "製造業受僱員工", "wages", "受僱員工｜製造業", 5, "S"), ("PAY_SRV", "服務業受僱員工", "wages", "受僱員工｜服務業", 5, "S"), ("PAY_CON", "營建業受僱員工", "empind", "受僱員工｜營建", 5, "S"), ("PAY_RET", "批發零售業受僱員工", "empind", "受僱員工｜批發", 5, "S"), ("WAGE", "經常性薪資", "wages", "經常性薪資｜工業及服務業", 5, "S"), ("WAGE_MFG", "製造業經常性薪資", "wages", "經常性薪資｜製造業", 5, "S"), ("WAGE_SRV", "服務業經常性薪資", "wages", "經常性薪資｜服務業", 5, "S"), ("OT", "加班工時", "ndc", "工業及服務業加班工時", 1, "F"), ("ENTRY", "受僱員工淨進入率", "ndc", "工業及服務業受僱員工淨進入率", 1, "S"), ("ULC", "製造業單位勞動成本", "ndc", "製造業單位產出勞動成本", 5, "F"), ("CLAIMS", "失業給付初次核付", "claims", "初次核付｜失業給付", 5, "F")]),
     ("消費、訂單與存貨", [("RETAIL", "零售營業額", "retail", "47_48 ", 5, "F"), ("WHOLE", "批發營業額", "retail", "45_46 ", 5, "F"), ("FOOD", "餐飲營業額", "retail", "56", 5, "F"), ("DEPT", "百貨公司營業額", "retail", "4711 ", 5, "F"), ("CVS", "便利商店營業額", "retail", "4713 ", 5, "F"), ("ORDERS", "外銷訂單", "orders", "外銷訂單金額", 5, "F"), ("ORD_ICT", "資通訊產品訂單", "ordergoods", "資訊與通信", 5, "F"), ("ORD_ELEC", "電子產品訂單", "ordergoods", "電子產品", 5, "F"), ("ORD_MACH", "機械訂單", "ordergoods", "機械", 5, "F"), ("ORD_STEEL", "基本金屬訂單", "ordergoods", "基本金屬", 5, "F"), ("ORD_PLAS", "塑橡膠訂單", "ordergoods", "塑膠", 5, "F"), ("INVENT", "製造業存貨", "ndc", "製造業存貨", 5, "S"), ("CARD", "信用卡簽帳金額", "cbccard", "簽帳金額", 5, "F"), ("CCI", "消費者信心", "cci", "總指數", 2, "N"), ("PMI", "製造業 PMI", "pmi", "PMI", 1, "N"), ("NMI", "非製造業 NMI", "pmi", "NMI", 1, "N")]),
     ("貿易", [("EXPORT", "出口", "exports", "總計", 5, "F"), ("EX_CHIP", "電子零組件出口", "exports", "電子零組件", 5, "F"), ("EX_ICT", "資通視聽產品出口", "exports", "資通與視聽", 5, "F"), ("EX_MACH", "機械出口", "exports", "機械", 5, "F"), ("EX_PLAS", "塑橡膠出口", "exports", "塑膠、橡膠", 5, "F"), ("IMPORT", "進口", "imports", "總計", 5, "F"), ("IM_MACH", "機械電機進口", "imports", "機械及電機", 5, "F"), ("IM_MIN", "礦產品進口", "imports", "礦產品", 5, "F"), ("IM_SEMI", "半導體設備進口", "ndc", "名目半導體", 5, "F"), ("TEU", "貨櫃量", "port", "貨櫃量｜國際商港", 5, "F")]),
     ("房市與營建", [("STARTS", "建築物開工面積", "ndc", "建築物開工", 5, "F"), ("HP_TPE", "臺北市房價指數", "tpehouse", "房價指數｜全市", 5, "S"), ("L_HOUSE", "購置住宅貸款", "loans", "消費者貸款-購置住宅貸款-原始值", 6, "S"), ("L_CONST", "建築貸款", "loans", "建築貸款-原始值", 6, "S"), ("NEW_MORT", "五大銀行新承做房貸", "newloan", "購屋貸款-金額", 5, "F")]),
     ("貨幣與信用", [("M1B", "M1B", "m2", "M1B", 6, "S"), ("M2", "M2", "m2", "M2", 6, "S"), ("LOAN", "全體銀行放款", "lend", "放款合計", 6, "S"), ("L_FIRM", "民營企業放款", "lend", "民營企業", 6, "S"), ("L_IND", "個人放款", "lend", "個人", 6, "S"), ("L_CAR", "汽車貸款", "loans", "消費者貸款-汽車貸款-原始值", 6, "S"), ("REVOLVE", "信用卡循環信用餘額", "cbccard", "循環信用餘額", 6, "S"), ("RES", "超額準備", "reserve", "超額準備-原始值", 2, "S"), ("BOUNCE", "退票金額比率", "bounce", "退票金額比率", 2, "S")]),
     ("利率與匯率", [("ONRATE", "隔夜拆款利率", "money", "金融業拆款", 2, "N"), ("CP30", "商業本票 1–30 天", "money", "商業本票-次級市場-1-30天", 2, "N"), ("CP90", "商業本票 31–90 天", "money", "商業本票-次級市場-31-90天", 2, "N"), ("RP30", "公債附條件 1–30 天", "money", "公債附條件交易利率-次級市場-1-30天", 2, "N"), ("GB10", "十年期公債", "bond", "十年期政府公債次級", 2, "N"), ("CB5", "五年期公司債", "bond", "公司債-5年期", 2, "N"), ("R_MORT", "新承做房貸利率", "newloan", "購屋貸款-利率", 2, "N"), ("R_WORK", "新承做週轉金利率", "newloan", "週轉金貸款-利率", 2, "N"), ("SP_CP", "商業本票減隔夜", "=", "CP90-ONRATE", 1, "N"), ("SP_TERM", "十年期減隔夜", "=", "GB10-ONRATE", 1, "N"), ("USDTWD", "新台幣兌美元", "fx", "NTD/USD", 5, "A"), ("FED", "美國政策利率", "fed", "聯準會", 2, "N")]),
     ("物價", [("CPI", "消費者物價", "cpi", "總指數", 6, "S"), ("CORE", "核心物價", "cpisp", "總指數(不含蔬果及能源)", 6, "S"), ("CPI_FOOD", "食物類物價", "cpi", "一.食物類", 6, "S"), ("CPI_RENT", "房租", "cpi", "1.房租", 6, "S"), ("CPI_OUT", "外食費", "cpi", "17.外食費", 6, "S"), ("CPI_ENER", "能源物價", "cpisp", "能源(", 6, "S"), ("IPI", "進口物價", "upprice", "進口｜總指數", 6, "N"), ("WPI_D", "內銷品物價", "upprice", "內銷｜總指數", 6, "N"), ("XPI_USD", "出口物價（美元）", "tprice", "出口物價｜美元｜總指數", 6, "N"), ("RAW", "內銷原材料物價", "upprice", "內銷｜一.原材料", 6, "N")]),
     ("股市與全球", [("TAIEX", "加權指數", "twse", "加權指數", 5, "A"), ("GSCPI", "全球供應鏈壓力", "gscpi", "全球", 1, "N"), ("IGREA", "全球實質活動", "igrea", "全球", 1, "N"), ("LEAD", "領先指標（不含趨勢）", "ndc", "領先指標不含趨勢", 5, "N")])]
Q = [("GDP", "實質 GDP（季調）", "gdpsa", "GDP", 5), ("PCE", "實質民間消費（季調）", "gdpsa", "民間消費", 5), ("GOV", "實質政府消費（季調）", "gdpsa", "政府消費", 5), ("INV", "實質資本形成（季調）", "gdpsa", "資本形成", 5), ("EXP", "實質輸出（季調）", "gdpsa", "輸出", 5), ("IMP", "實質輸入（季調）", "gdpsa", "輸入", 5), ("GDP_NSA", "實質 GDP（未季調）", "gdpexp", "實質值｜GDP", 5), ("GFCF_NSA", "實質固定投資（未季調）", "gdpexp", "實質值｜固定資本形成", 5), ("CAPEX", "製造業固定資產增購", "capex", "固定資產增購額", 5), ("REV", "製造業營業額", "capex", "營業額", 5), ("HP_TW", "全國房價指數", "housetw", "全國", 5)]

def wd(m): y, k = int(m[:4]), int(m[5:]); return sum(dt.date(y, k, d + 1).weekday() < 5 for d in range(calendar.monthrange(y, k)[1]))
def _cny():
    H, B = {}, {}
    for s in CNY:
        d = dt.date.fromisoformat(s)
        for i in range(-1, 6): m = (d + dt.timedelta(i)).isoformat()[:7]; H[m] = H.get(m, 0) + 1 / 7
        for i in range(-15, -1): m = (d + dt.timedelta(i)).isoformat()[:7]; B[m] = B.get(m, 0) + 1 / 14
    return H, B
H, B = _cny()
def sa(S, log, flow):
    """季節調整。回傳 {月: 調整後數值}。太短或不連續就原樣回傳。"""
    k = sorted(S)
    if len(k) < 60 or pr(k[-1], len(k) - 1) != k[0]: return dict(S), None
    y = np.array([S[m] for m in k], float); log = log and (y > 0).all(); y = np.log(y) if log else y; e = np.zeros(len(y))
    if flow:
        w = np.array([.5] + [1] * 11 + [.5]) / 12; t = np.convolve(y, w, "valid"); d = y[6:-6] - t; K = k[6:-6]; mo = lambda m: int(m[5:]) - 1
        F = lambda m: [H.get(m, 0), B.get(m, 0), wd(m)]; av = np.array([np.mean([F(f"{y_}-{j + 1:02d}") for y_ in range(1995, 2031)], 0) for j in range(12)]); X = np.array([[*np.eye(12)[mo(m)], *(np.array(F(m)) - av[mo(m)])] for m in K])
        ok = np.abs(d - np.median(d)) < 6 * np.median(np.abs(d - np.median(d))) + 1e-9; b = np.linalg.lstsq(X[ok], d[ok], rcond=None)[0][12:]; e = np.array([(np.array(F(m)) - av[mo(m)]) @ b for m in k])
    s = STL(y - e, period=12, seasonal=13, robust=True).fit(); z = y - e - s.seasonal; return dict(zip(k, np.exp(z) if log else z)), log
def seas_p(S, log):
    """殘餘季節性：最近十年月變動對月份虛擬變數的 F 檢定 p 值。"""
    k = sorted(S)[-121:]; y = np.array([S[m] for m in k]); y = np.log(y) if log and (y > 0).all() else y; d = np.diff(y); g = [d[[i for i, m in enumerate(k[1:]) if int(m[5:]) == j]] for j in range(1, 13)]; return float(stats.kruskal(*g)[1]) if np.std(d) > 0 else 1.
def trans(S, c):
    p = lambda m: pr(m, 1) if "-" in m else qb(m); L = {m: np.log(v) for m, v in S.items() if v > 0} if c in (5, 6) else S
    if c == 1: return dict(S)
    D = {m: v - L[p(m)] for m, v in L.items() if p(m) in L}; return {m: v - D[p(m)] for m, v in D.items() if p(m) in D} if c == 6 else D

def main():
    raw, adj, info, chk = {}, {}, [], []
    for g, L in G:
        for i, n, src, key, c, how in L:
            if src == "=": a, b = key.split("-"); S = {m: raw[a][m] - raw[b][m] for m in raw[a] if m in raw[b]}
            else:
                D = load(src); k = key if key in D else next(x for x in D if x.startswith(key) and not x.endswith("年增率") and "-年增率" not in x); S = D[k]
                if how == "A": o = {}; [o.setdefault(d[:7], []).append(v) for d, v in S.items()]; S = {m: float(np.mean(v)) for m, v in o.items()}
            S = {m: v for m, v in S.items() if m >= START}; raw[i] = S; p0 = p1 = None
            if how == "O":
                off = load("ipsa"); off = next(v for x, v in off.items() if x.startswith(key.split()[0] + " ")); mine = sa(S, True, True)[0]; g_ = lambda D: {m: np.log(D[m] / D[pr(m, 1)]) * 100 for m in D if pr(m, 1) in D and D[m] > 0 and D[pr(m, 1)] > 0}; x_, y_ = g_(mine), g_(off); c_ = [m for m in x_ if m in y_ and m >= "2005"]
                chk.append((n, float(np.corrcoef([x_[m] for m in c_], [y_[m] for m in c_])[0, 1]), float(np.corrcoef([g_(S)[m] for m in c_], [y_[m] for m in c_])[0, 1]))); adj[i] = {m: v for m, v in off.items() if m >= START}; p0, p1 = seas_p(S, True), seas_p(adj[i], True)
            elif how in "FS": adj[i], lg = sa(S, c in (5, 6), how == "F"); p0, p1 = seas_p(S, c in (5, 6)), seas_p(adj[i], c in (5, 6))
            else: adj[i] = S
            info.append(dict(id=i, name=n, group=g, src=src, code=c, how=how, first=min(S), last=max(S), p0=p0, p1=p1))
    ms = sorted({m for S in raw.values() for m in S}); num = lambda v: "" if v is None else f"{v:.8g}"
    for f, X in (("twmd", adj), ("twmd_nsa", raw)):
        with open(f"data/{f}.csv", "w", encoding="utf-8-sig", newline="") as h:
            w = csv.writer(h, lineterminator="\n"); w.writerow(["period"] + [x["id"] for x in info]); w.writerow(["名稱"] + [x["name"] for x in info]); w.writerow(["Transform:"] + [x["code"] for x in info]); [w.writerow([m] + [num(X[x["id"]].get(m)) for x in info]) for m in ms]
    import json; st = json.load(open("db/_status.json", encoding="utf-8")); org = lambda s: f"{st[s]['org']}：{st[s]['name']}" if s in st else "自行計算"
    with open("data/twmd_dict.csv", "w", encoding="utf-8-sig", newline="") as h:
        w = csv.writer(h, lineterminator="\n"); w.writerow(["代號", "名稱", "群組", "來源", "轉換碼", "處理", "開始", "最新", "調整前季節性p值", "調整後季節性p值"]); H_ = dict(F="扣春節與工作日後季調", S="季調", N="不調整", A="日資料取月平均", O="官方季調")
        [w.writerow([x["id"], x["name"], x["group"], org(x["src"]), x["code"], H_[x["how"]], x["first"], x["last"], *["" if v is None else f"{v:.3f}" for v in (x["p0"], x["p1"])]]) for x in info]
    qd = {i: load(s)[k] for i, _, s, k, _ in Q}; qs = sorted(q for q in {q for S in qd.values() for q in S} if q >= "1998Q1")
    with open("data/twqd.csv", "w", encoding="utf-8-sig", newline="") as h:
        w = csv.writer(h, lineterminator="\n"); w.writerow(["period"] + [x[0] for x in Q]); w.writerow(["名稱"] + [x[1] for x in Q]); w.writerow(["Transform:"] + [x[4] for x in Q]); [w.writerow([q] + [num(qd[x[0]].get(q)) for x in Q]) for q in qs]
    # 品質檢查與共同因子
    sx = [x for x in info if x["p1"] is not None]; bad = [x for x in sx if x["p1"] < .01]; had = [x for x in sx if x["p0"] < .01]
    T = {x["id"]: trans(adj[x["id"]], x["code"]) for x in info}; t0 = "2002-01"; end = sorted(max(S) for S in T.values())[len(T) // 4]; W = [m for m in ms if t0 <= m <= end]; ids = [i for i in T if min(T[i]) <= t0 and sum(m in T[i] for m in W) >= len(W) - 3]
    X = np.array([[T[i].get(m, np.nan) for i in ids] for m in W]); med = np.nanmedian(X, 0); q1, q3 = np.nanpercentile(X, [25, 75], 0); X = np.where(np.abs(X - med) > 10 * (q3 - q1), np.nan, X); Z = (X - np.nanmean(X, 0)) / np.nanstd(X, 0); Z = np.nan_to_num(Z); U, D_, Vt = np.linalg.svd(Z, full_matrices=False); share = D_ ** 2 / (D_ ** 2).sum() * 100; f1 = U[:, 0] * D_[0]; f1 *= np.sign(Vt[0][ids.index("IP_MFG")]) ; f1 /= f1.std(); fm = {m: float(np.mean(f1[max(0, j - 2):j + 1])) for j, m in enumerate(W)}
    gy = load("gdpexp")["實質年增｜GDP"]; f12 = {m: float(np.mean(f1[j - 11:j + 1])) for j, m in enumerate(W) if j >= 11}; z = [(f12[f"{q[:4]}-{int(q[-1]) * 3:02d}"], v) for q, v in gy.items() if f"{q[:4]}-{int(q[-1]) * 3:02d}" in f12]; cg = float(np.corrcoef(*zip(*z))[0, 1]); top = sorted(zip(ids, Vt[0] * np.sign(Vt[0][ids.index("IP_MFG")])), key=lambda x: -abs(x[1]))[:8]; nm = {x["id"]: x["name"] for x in info}; now = W[-1]
    base = "data/"; nM, nQ = len(info), len(Q)
    h1 = f"{nM} 個月資料、{nQ} 個季資料，一次下載"
    ld = f"仿照聖路易聯準銀行的 FRED-MD，把台灣的總體資料整理成同一個格式。每個序列都有代號與轉換碼，需要季調的都已調整，每天更新。"
    view = [["怎麼用", "第三列是轉換碼：1 原值，2 一階差分，5 對數差分，6 對數二階差分。讀進 Python 或 R 之後照著轉換，就能直接跑因子模型或預測模型。"],
            ["季調品質", f"{len(sx)} 個序列有季節調整，其中 {len(chk)} 個用經濟部的官方數字，其餘由我們計算。調整前有 {len(had)} 個有明顯季節性，調整後剩 {len(bad)} 個" + (f"：{'、'.join(x['name'] for x in bad[:6])}。用這幾個要小心。" if bad else "。") + f"拿製造業 {len(chk)} 個序列驗證，我們算的月增率和官方的相關平均是 {np.mean([c[1] for c in chk]):.2f}，沒季調的只有 {np.mean([c[2] for c in chk]):.2f}。"],
            ["共同因子", f"第一個共同因子解釋 {share[0]:.0f}% 的變動，前三個合計 {share[:3].sum():.0f}%。第一因子的一年平均和 GDP 年增率相關 {cg:.2f}。" + ("解釋力不高，代表台灣各部門的步調差異很大，不能只看一個景氣指數。" if share[0] < 20 else "")],
            ["限制", "多數序列的季節調整用 STL，不是官方的 X-13。每次更新會重算整段歷史，所以舊數字會有小幅變動。要做即時回測，請用網站程式庫裡只增不改的原始紀錄。"]]
    blocks = [table("下載", "CSV 檔，UTF-8 編碼，Excel 可以直接打開。", ["檔案", "內容"], [[["TW-MD（月）", base + "twmd.csv"], f"{nM} 個序列，已季調，{ms[0].replace('-', '/')} 起"], [["TW-MD 原始值", base + "twmd_nsa.csv"], "同樣的序列，沒有季調"], [["TW-QD（季）", base + "twqd.csv"], f"{nQ} 個序列，GDP 各項是官方季調，{qs[0]} 起"], [["說明檔", base + "twmd_dict.csv"], "代號、來源、轉換碼、季調檢定"]]),
              table("九個群組", "分組方式參考 FRED-MD。", ["群組", "序列數", "例子"], [[g, str(len(L)), "、".join(x[1] for x in L[:3])] for g, L in G], (1,)),
              line("第一個共同因子", "把所有序列轉換並標準化後取共同變動，三個月平均。0 是長期平均。", W, dict(f1=[fm[m] for m in W]), dict(f1="共同因子"), 121, [["十年", 121], ["全部", len(W)]], ref=0, d=1, step=1, unit="", after=f"用 {len(ids)} 個 2002 年起完整的序列計算，到 {zm(now)}。這只是檢查資料集用的，景氣判斷以活動指數頁為準。"),
              bars("第一因子由誰主導", "因子權重，正負代表同向或反向。", [[nm[i], float(v)] for i, v in top], unit="", d=2, div=True)]
    note = ["轉換碼由我們依 FRED-MD 的分類方式指定。", "來源都是政府、央行、交易所與研究機構的公開資料，使用時請標示原始出處。", "2009 年以後才開始的序列（失業給付、PMI、消費者信心等）沒有放進共同因子。"]
    emit("twmd", max(x["last"] for x in info), h1, ld, [["月資料", str(nM), "個序列"], ["季資料", str(nQ), "個序列"], ["起始", START[:4], "年"], ["殘留季節性", f"{len(bad)} 個", f"調整前 {len(had)} 個"]], view, blocks, note, sorted({x["src"] for x in info if x["src"] != "="} | {x[2] for x in Q} | {"ipsa"}), vt="使用說明")
    print("驗證", [(a, round(b, 2), round(c, 2)) for a, b, c in chk]); print("殘留", [(x["name"], x["how"], round(x["p0"], 4), round(x["p1"], 4)) for x in bad], "end", end, "ids", len(ids), "share", share[:4].round(1), top)

if __name__ == "__main__": main()
