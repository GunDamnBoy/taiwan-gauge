"""經濟指標圖冊：把常用的官方數字排成小圖，不做判斷。輸出 data/atlas.json。"""
import numpy as np
from growth import code, load, pr, yoy
from page import emit, r, qb

def main():
    L = {k: load(k) for k in "exports orders ip retail pmi ndc lfs wages empind cpi cpisp money bond policy twse fx loans m2 newloan imports gdpexp claims card port upprice tpehouse gscpi cci lend housetw cbccard cardbk mortgage jobserv hours ulc leave cpisa".split()}; ip, rt = code(L["ip"]), code(L["retail"])
    def mon(S): o = {}; [o.setdefault(d[:7], []).append(v) for d, v in S.items()]; return {m: float(np.mean(v)) for m, v in o.items()}
    pol = L["policy"]["重貼現率"]; pk = sorted(pol); from finance import RATE; pol = {**pol, **RATE}; pk = sorted(pol); ms = [m for m in sorted(L["lfs"]["失業率"]) if m >= "2005"]; ms += [m for m in [pr(ms[-1], -1)] if max(pk) <= m + "-31" and max(L["twse"]["加權指數"])[:7] >= m]; pm = {m: pol[max(d for d in pk if d <= m + "-31")] for m in ms}; tb = L["exports"]["總計"]; ti = L["imports"]["總計"]
    G = [("景氣", [("GDP 年增率", L["gdpexp"]["實質年增｜GDP"], "%", 1), ("民間消費年增率", L["gdpexp"]["實質年增｜民間消費"], "%", 1), ("固定投資年增率", L["gdpexp"]["實質年增｜固定資本形成"], "%", 1), ("製造業生產年增率", yoy(ip["C"]), "%", 1), ("零售營業額年增率", yoy(rt["47_48"]), "%", 1), ("餐飲營業額年增率", yoy(rt["56"]), "%", 1), ("製造業 PMI", L["pmi"]["PMI"], "", 1), ("非製造業 NMI", L["pmi"]["NMI"], "", 1)]),
         ("貿易", [("出口年增率", yoy(tb), "%", 1), ("進口年增率", yoy(ti), "%", 1), ("貿易順差", {m: (tb[m] - ti[m]) / 100 for m in tb if m in ti}, " 億美元", 0), ("外銷訂單年增率", yoy(L["orders"]["外銷訂單金額"]), "%", 1), ("貨櫃量年增率", yoy(L["port"]["貨櫃量｜國際商港"]), "%", 1), ("全球供應鏈壓力", L["gscpi"]["全球供應鏈壓力"], "", 1)]),
         ("就業與薪資", [("失業率", L["lfs"]["失業率"], "%", 2), ("就業人數年增率", yoy(L["lfs"]["就業人數"]), "%", 2), ("受僱員工年增率", yoy(L["wages"]["受僱員工｜工業及服務業"]), "%", 2), ("經常性薪資年增率", yoy(L["wages"]["經常性薪資｜工業及服務業"]), "%", 1), ("失業給付初次核付", L["claims"]["初次核付｜失業給付"], " 件", 0), ("求供倍數（公立就服）", L["jobserv"]["求供倍數｜有效"], "", 2), ("減班休息人數（月中）", L["leave"]["實際實施人數｜月中"], " 人", 0), ("製造業每小時產出年增率", yoy(L["ulc"]["勞動生產力｜製造業"]), "%", 1), ("製造業單位勞動成本年增率", yoy(L["ulc"]["單位產出勞動成本｜製造業"]), "%", 1)]),
         ("物價", [("CPI 年增率", yoy(L["cpi"]["總指數"]), "%", 2), ("核心 CPI 年增率", yoy(next(v for n, v in L["cpisp"].items() if "即核心物價" in n and "年增" not in n)), "%", 2), ("季調 CPI 近三個月年率", {m: ((v / L["cpisa"]["總指數（季調）"][pr(m, 3)]) ** 4 - 1) * 100 for m, v in L["cpisa"]["總指數（季調）"].items() if pr(m, 3) in L["cpisa"]["總指數（季調）"]}, "%", 2), ("房租年增率", yoy(L["cpi"]["1.房租"]), "%", 2), ("外食費年增率", yoy(L["cpi"]["17.外食費"]), "%", 2), ("進口物價年增率", yoy(L["upprice"]["進口｜總指數"]), "%", 1)]),
         ("金融", [("重貼現率", pm, "%", 3), ("十年期公債", L["bond"]["十年期政府公債次級市場利率(%)"], "%", 2), ("商業本票 31–90 天", L["money"]["商業本票-次級市場-31-90天(%)"], "%", 2), ("加權指數（月均）", mon(L["twse"]["加權指數"]), "", 0), ("美元兌新台幣（月均）", mon(L["fx"]["NTD/USD"]), "", 2), ("M1B 年增率", yoy(L["m2"]["M1B"]), "%", 1), ("M2 年增率", yoy(L["m2"]["M2"]), "%", 1), ("銀行放款年增率", yoy(L["lend"]["放款合計"]), "%", 1)]),
         ("家庭與房市", [("房貸年增率", L["loans"]["消費者貸款-購置住宅貸款-年增率"], "%", 1), ("新承做房貸利率", L["newloan"]["購屋貸款-利率"], "%", 2), ("全國房價年增率", {q: (v / L["housetw"]["全國"][qb(q, 4)] - 1) * 100 for q, v in L["housetw"]["全國"].items() if qb(q, 4) in L["housetw"]["全國"]}, "%", 1), ("臺北市房價年增率", yoy(L["tpehouse"]["房價指數｜全市"]), "%", 1), ("房貸逾放比", {m: L["mortgage"]["房貸逾放"][m] / v * 100 for m, v in L["mortgage"]["房貸餘額"].items()}, "%", 3), ("循環信用餘額年增率", yoy({**L["cardbk"]["循環信用餘額"], **L["cbccard"]["循環信用餘額"]}), "%", 1), ("信用卡簽帳年增率", yoy({**L["cardbk"]["本月簽帳金額"], **L["cbccard"]["簽帳金額"]}), "%", 1), ("消費者信心指數", L["cci"]["總指數"], "", 1)])]
    out, up = [], 0
    for g, S in G:
        rows = []
        for n, s, u, d in S:
            q = "Q" in max(s); k = sorted(s)[-(24 if q else 73):]; b = qb(k[-1], 4) if q else pr(k[-1]); h = [v for m, v in s.items() if m >= "2010"]
            rows.append(dict(n=n, u=u, d=d, m=[k[0], k[-1]], v=[r(s[x], 3) for x in k], p=r(s.get(b), 3), pc=r(100 * np.mean([v <= s[k[-1]] for v in h]), 0)))
        out.append(dict(t="atlas", h=g, sub=None, rows=rows, wide=True))
    n = sum(len(b["rows"]) for b in out); hi = [x["n"] for b in out for x in b["rows"] if x["pc"] >= 95]; lo = [x["n"] for b in out for x in b["rows"] if x["pc"] <= 5]
    emit("atlas", max(x["m"][1] for b in out for x in b["rows"] if "Q" not in x["m"][1]), f"{n} 個常用指標，一頁看完", "每張小圖是最近六年。灰字是一年前的數字，以及目前在 2010 年以來的百分位。", [["圖表", str(n), "官方與研究機構資料"], ["在歷史高檔", str(len(hi)), "95 百分位以上"], ["在歷史低檔", str(len(lo)), "5 百分位以下"], ["起算年", "2010", "百分位的比較基準"]],
         [["在歷史高檔", "、".join(hi) or "沒有"], ["在歷史低檔", "、".join(lo) or "沒有"]], out, ["這一頁只排列數字，不做判斷。各主題的看法在其他分頁。"], ["gdpexp", "ip", "retail", "pmi", "exports", "imports", "orders", "lfs", "wages", "jobserv", "leave", "ulc", "cpi", "cpisa", "money", "bond", "twse", "fx", "m2", "lend", "loans", "housetw", "tpehouse", "cbccard", "cardbk", "cci"], vt="值得注意", highs=hi, lows=lo)

if __name__ == "__main__": main()
