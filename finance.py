"""金融與預期：金融壓力指數（日）、金融情勢指數（月）、機構預測彙整。輸出 data/finance.json。

壓力指數＝股市、匯市、信用三組的歷史百分位平均，0 到 100，越高越緊張。
情勢指數＝利率、股價、資金三組的標準分數平均，正值代表比平常緊。方向依經濟意義事先決定，沒有配適權數。
"""
import datetime as dt, json, re
import numpy as np
from fetch import TZ
from page import clean, line, table
from growth import load, pr, yoy, dif, neg, sub, ma, BASE, CON

# 以下人工填寫。央行的公開檔常落後好幾個月，升降息當週要補一筆
RATE = {"2026-12-18": 2.125}
# 機構、2026 GDP、2027 GDP、2026 CPI、2027 CPI、發布日、前次 2027 GDP、來源
FC = [("央行", 13.50, 7.08, 2.07, 2.02, "2026-12-17", 5.82, "https://focustaiwan.tw/business/202612170026"),
      ("摩根士丹利", 13.5, 8.7, 2.0, 2.1, "2026-12-16", None, "https://news.pchome.com.tw/finance/pinview/20261216/index-79740771610472317003.html"),
      ("台綜院", 13.25, 6.25, None, None, "2026-12-16", None, "https://ec.ltn.com.tw/article/breakingnews/5674502"),
      ("國泰台大團隊", 13.1, 5.1, None, None, "2026-12-15", 5.1, "https://www.ctee.com.tw/news/20261216700172-439901"),
      ("主計總處", 13.28, 6.51, 2.07, 1.96, "2026-11-27", 6.04, "https://newtalk.tw/news/view/2026-11-27/1074129"),
      ("渣打", 12.8, 7.5, 2.1, 2.1, "2026-11-10", 6.5, "https://www.taipeitimes.com/News/biz/archives/2026/11/11/2003867504"),
      ("台經院", 12.34, 6.45, 2.05, 1.94, "2026-11-09", None, "https://www.moneydj.com/kmdj/news/newsviewer.aspx?a=ba2c5ba1-6327-4681-b505-b4bc437471ae"),
      ("中經院", 12.16, 5.97, 2.06, 1.89, "2026-10-16", 3.71, "https://udn.com/news/story/7238/9819751"),
      ("IMF", 10.7, 4.3, 2.0, 1.8, "2026-10-13", None, "https://www.ctee.com.tw/news/20261014700055-430102"),
      ("亞洲開發銀行", 11, 5, 2.0, None, "2026-09-23", None, "https://focustaiwan.tw/business/202609230009")]
EV = [("2008 年金融海嘯", "2008-09", "2009-03"), ("2011 年歐債危機", "2011-08", "2011-12"), ("2015 年人民幣貶值", "2015-07", "2015-09"), ("2018 年第四季", "2018-10", "2018-12"),
      ("2020 年疫情", "2020-03", "2020-04"), ("2022 年快速升息", "2022-07", "2022-10"), ("2024 年 8 月", "2024-08", "2024-08"), ("2025 年 4 月關稅", "2025-04", "2025-04")]
TIGHT = .3

def callmkt():
    """拆款市場：隔夜利率、高低差、一到兩週期利率與成交金額。做法參考紐約聯準銀行的參考利率。"""
    A = load("call")["隔夜拆款加權平均"]; X = load("callx"); M = load("money"); rp = M["公債附條件交易利率-次級市場-1-30天(%)"]
    def mm(S): g = {}; [g.setdefault(d[:7], []).append(v) for d, v in S.items()]; return {m: float(np.mean(v)) for m, v in g.items()}
    a, hi, lo, w2, q = mm(A), mm(X["隔夜最高"]), mm(X["隔夜最低"]), mm(X["兩週"]), mm(X["成交金額"]); ms = [m for m in sorted(a) if m in w2 and m in rp]; n = ms[-1]; y = pr(n); rg = {m: hi[m] - lo[m] for m in ms}; pc = 100 * np.mean([rg[m] <= rg[n] for m in ms]); up = w2[n] - w2[y]; d = max(A)
    txt = f"{n[:4]} 年 {int(n[5:])} 月隔夜平均 {a[n]:.3f}%，一年前 {a[y]:.3f}%。兩週期 {w2[n]:.2f}%，一年前 {w2[y]:.2f}%。" + ("隔夜利率沒變，兩週期卻變貴，我們的解讀是銀行對較長天期的資金比較保守，也反映升息預期。" if up > .08 and abs(a[n] - a[y]) < .05 else "")
    return [line("拆款市場利率", "銀行彼此借錢的利率，月平均。附條件交易是用公債當擔保的 1 到 30 天利率。", ms, dict(on=[a[m] for m in ms], w2=[w2[m] for m in ms], rp=[rp[m] for m in ms]), dict(on="隔夜", w2="兩週", rp="公債附條件"), 121, [["十年", 121], ["全部", len(ms)]], d=2, step=.5, zero=True, after=txt),
            table("市場有沒有卡住", "隔夜最高與最低利率的差距。差距突然拉大，代表有銀行借不到錢。", ["月份", "隔夜", "高低差", "兩週", "日均成交"], [[m.replace("-", "/"), f"{a[m]:.3f}%", f"{rg[m]:.3f}", f"{w2[m]:.2f}%", f"{q[m] / 100:,.0f} 億"] for m in ms[:-7:-1] + ["2020-03", "2008-10"]], (1, 2, 3, 4), after=f"目前的差距比 2005 年以來 {100 - pc:.0f}% 的月份都小，市場運作正常。2008 年 10 月是 {rg['2008-10']:.2f} 個百分點。" if pc < 50 else f"目前的差距在 2005 年以來排第 {pc:.0f} 百分位。" + ("市場出現壓力。" if pc >= 90 else "")),
            f"拆款資料每個交易日一筆，央行每月公布一次，目前到 {d.replace('-', '/')}。升降息的影響要等下一次公布才看得到。"]

def mktcap():
    """股市規模：上市市值占 GDP、本益比、周轉率。做法參考 FRED 的市值占 GDP。"""
    B = load("fscbank"); T = load("twse")["加權指數"]; me = {}; [me.__setitem__(d[:7], T[d]) for d in sorted(T)]
    A = {m: v * 100 for m, v in B["上市股市市值占GDP比重"].items()}; ms = sorted(A); n = ms[-1]; y = pr(n); d = max(T); est = A[n] * T[d] / me[n]; k = [m for m in ms if pr(m, -12) in me and m in me]; c = float(np.corrcoef([A[m] for m in k], [me[pr(m, -12)] / me[m] - 1 for m in k])[0, 1]); md = lambda S: float(np.median([S[m] for m in S]))
    R = [("市值占 GDP", A, "{:.0f}%"), ("本益比", B["上市本益比"], "{:.1f} 倍"), ("月周轉率", {m: v * 100 for m, v in B["上市股市周轉率"].items()}, "{:.1f}%"), ("外資持股占市值", {m: v * 100 for m, v in B["上市外資持有股票占市值比重"].items()}, "{:.1f}%")]
    return [line("上市股票市值占 GDP", "數字越高，股市漲跌對財富與消費的影響越大。", ms, dict(cap=[A[m] for m in ms]), dict(cap="市值占 GDP"), len(ms), d=0, zero=True, step=100, after=f"金管會公布到 {n[:4]} 年 {int(n[5:])} 月。之後加權指數變動 {(T[d] / me[n] - 1) * 100:+.0f}%，用指數推估目前約 {est:.0f}%。"),
            table("股市的規模與熱度", f"金管會，{n[:4]} 年 {int(n[5:])} 月。", ["項目", "最新", "一年前", "2016 年起中位數"], [[a, f.format(S[n]), f.format(S[y]), f.format(md(S))] for a, S, f in R], (1, 2, 3), after=f"市值占 GDP 和之後一年股價報酬的相關是 {c:+.2f}，所以不能當賣出訊號。"),
            f"我們的用法是衡量衝擊大小：以推估的 {est:.0f}% 計算，股市每跌一成，帳面財富減少約 GDP 的 {est / 10:.0f}%，一年前是 {A[y] / 10:.0f}%。同樣的跌幅，現在對消費與信心的影響更大。"]

def month(ds, x):
    g = {}
    for a, b in zip(ds, x):
        if b == b: g.setdefault(a[:7], []).append(b)
    return {k: float(np.mean(v)) for k, v in g.items()}
def roll(x, n=20): return np.array([np.nan if i < n else np.std(x[i - n + 1:i + 1]) * 252 ** .5 for i in range(len(x))])
def pct(x, base):
    s = np.sort(base[~np.isnan(base)]); return np.array([np.nan if v != v else np.searchsorted(s, v, "right") / len(s) * 100 for v in x])
def carry(days, ds, x):
    """把另一組日期的數字接到交易日上，只用當天以前已有的。"""
    o, j = [], -1
    for q in days:
        while j + 1 < len(ds) and ds[j + 1] <= q: j += 1
        o.append(x[j] if j >= 0 else np.nan)
    return np.array(o)
def z(S):
    b = np.array([S[m] for m in S if BASE[0] <= m <= BASE[1]]); return {m: float(np.clip((v - b.mean()) / b.std(), -4, 4)) for m, v in S.items() if m >= BASE[0]}
def avg(*L): return {m: float(np.mean([s[m] for s in L])) for m in L[0] if all(m in s for s in L)}
def corr(S, T, h, a="2008", b="2099"):
    ms = [m for m in S if pr(m, -h) in T and a <= m <= b]; return float(np.corrcoef([S[m] for m in ms], [T[pr(m, -h)] for m in ms])[0, 1])
r = lambda x, n=2: None if x is None or x != x else round(float(x), n)
md = lambda d: f"{int(d[5:7])}/{int(d[8:])}"
mn = lambda t: re.sub(r"-(?=\d)", "−", t)

def main():
    T, F = load("twse")["加權指數"], load("fx")["NTD/USD"]; mo, bo, nl, ln, bn, mq, mg, po, hl = map(load, "money bond newloan lend bounce m2 margind policy loans".split())
    I, G, Q = (json.load(open(f"data/{k}.json", encoding="utf-8")) for k in ("inflation", "growth", "gdp"))
    trim, non, ai = dict(zip(I["months"], I["series"]["trim"])), *(dict(zip(G["months"], G["series"][k])) for k in ("non", "ai"))
    # 壓力指數
    d = sorted(T); P = np.array([T[x] for x in d]); fd = sorted(F); X = np.array([F[x] for x in fd]); D, FD = np.array(d), np.array(fd)
    vol = roll(np.r_[0, np.diff(np.log(P))] * 100); dd = np.array([(P[i] / P[max(0, i - 249):i + 1].max() - 1) * 100 for i in range(len(P))])
    fv = roll(np.r_[0, np.diff(np.log(X))] * 100); dep = np.array([np.nan if i < 60 else (X[i] / X[i - 60] - 1) * 100 for i in range(len(X))])
    cp = sub(mo["商業本票-次級市場-31-90天(%)"], mo["金融業拆款(%)"]); cpd = {m: cp[m] - np.mean([cp[pr(m, j)] for j in range(1, 37)]) for m in cp if all(pr(m, j) in cp for j in range(1, 37))}
    bc = ma(bn["退票金額比率"], 3); b, fb = ((x >= BASE[0]) & (x <= "2024-12-31") for x in (D, FD)); A = dict(svol=pct(vol, vol[b]), dd=pct(-dd, -dd[b]), fvol=carry(d, fd, pct(fv, fv[fb])), fdep=carry(d, fd, pct(dep, dep[fb])))
    for k, S in (("cp", cpd), ("bounce", bc)):
        ks = sorted(S); v = np.array([S[m] for m in ks]); A[k] = carry(d, [pr(m, -1) + "-28" for m in ks], pct(v, v[[BASE[0] <= m <= BASE[1] for m in ks]]))
    grp = dict(stock=(A["svol"] + A["dd"]) / 2, fx=(A["fvol"] + A["fdep"]) / 2, credit=(A["cp"] + A["bounce"]) / 2); st = np.mean(list(grp.values()), 0); ok = (D >= "2008-04-15") & ~np.isnan(st); s = st[-1]; rank = (st[ok & b] < s).mean() * 100
    sm = month(D[ok], st[ok]); inev = lambda m: any(x <= m <= y for _, x, y in EV)
    def auc(S): p, q = ([S[m] for m in S if inev(m) == f and "2008-04" <= m <= "2026-09"] for f in (True, False)); return np.mean([[(x > y) + .5 * (x == y) for y in q] for x in p])
    events = []
    for n, x, y in EV + [("這次", "2026-10", d[-1][:7])]:
        i = np.where((D >= x) & (D <= y + "-31") & ok)[0]; k = i[np.argmax(st[i])]; events.append(dict(n=n, s=r(st[i].max(), 0), dd=r(dd[i].min(), 0), vol=r(np.nanmax(vol[i]), 0), dep=r(np.nanmax(carry(d, fd, dep)[i]), 1)))
    cross = [i for i in range(60, len(d)) if ok[i] and st[i] >= 75 and not (st[max(0, i - 60):i] >= 75).any()]
    after = [dict(d=d[i], s=r(st[i], 0), dd=r(dd[i], 0), ret=r((P[i + 120] / P[i] - 1) * 100, 1) if i + 120 < len(P) else None) for i in cross]
    # 情勢指數
    lr, g10 = nl["合計-利率"], bo["十年期政府公債次級市場利率(%)"]; px = month(d, P); dm = month(d, dd); M1, M2 = yoy(mq["M1B"]), yoy(mq["M2"]); rate12, cp12, g12 = dif(lr), dif(cp), dif(g10)
    gz = dict(rate=avg(z(rate12), z(g12), z(cp12)), price=avg(z(neg(yoy(px))), z(neg(dm))), money=avg(z(neg(M1)), z(neg(M2)))); fci = avg(*gz.values()); last = max(fci); now_m = d[-1][:7]; full = dict(fci); gg = {k: dict(v) for k, v in gz.items()}; m = pr(last, -1)
    while m <= now_m:                                          # 還沒公布的利率與資金沿用最新值，股價用當月
        for k in ("rate", "money"): gg[k].setdefault(m, gg[k][pr(m, 1)])
        full[m] = float(np.mean([gg[k][m] for k in gg])); m = pr(m, -1)
    fms = sorted(full); f0 = full[now_m]; f2 = full[pr(now_m, 2)]; hist = np.array([fci[x] for x in fci if x <= BASE[1]]); jump = np.array([fci[x] - fci[pr(x, 2)] for x in fci if pr(x, 2) in fci])
    sd = np.std([rate12[x] for x in rate12 if BASE[0] <= x <= BASE[1]]); hike = .125 / sd / 9; use = []
    for n, lo, hi in (("寬鬆（−0.3 以下）", -9, -TIGHT), ("中性", -TIGHT, TIGHT), ("偏緊（0.3 以上）", TIGHT, 9)):
        k = [x for x in sorted(fci) if lo <= fci[x] < hi and pr(x, -6) in non]; y = np.array([non[pr(x, -6)] for x in k]); use.append(dict(n=n, k=len(k), ep=sum(pr(x, 1) not in k for x in k), mean=r(y.mean()), neg=r((y < 0).mean() * 100, 0), weak=r((y < -.3).mean() * 100, 0)))
    zs = dict(fci=fci, m1b=z(neg(M1)), stk=z(neg(yoy(px))), rate=z(rate12)); cmp_ = [dict(n=n, all=r(corr(zs[k], non, 6)), a=r(corr(zs[k], non, 6, b="2015-12")), b=r(corr(zs[k], non, 6, a="2016-01"))) for k, n in (("fci", "金融情勢指數"), ("m1b", "只看 M1B 年增率"), ("stk", "只看股價年增率"), ("rate", "只看放款利率變化"))]
    er = [[], []]                                              # 逐月外推：加入情勢指數，數值預測有沒有變準
    for x in sorted(fci):
        if x < "2014-01" or x not in non or pr(x, -6) not in non: continue
        tr = [q for q in fci if q in non and pr(q, -6) <= x]; y = np.array([non[pr(q, -6)] for q in tr])
        for j, (H, h) in enumerate((([[1, non[q]] for q in tr], [1, non[x]]), ([[1, non[q], fci[q]] for q in tr], [1, non[x], fci[x]]))): er[j].append(np.dot(np.linalg.lstsq(np.array(H), y, rcond=None)[0], h) - non[pr(x, -6)])
    rm = [float(np.sqrt(np.mean(np.square(e)))) for e in er]
    pm = [np.mean([v[x] for x in v if BASE[0] <= x <= BASE[1]]) for v in (yoy(px), dm)]; ps = [np.std([v[x] for x in v if BASE[0] <= x <= BASE[1]]) for v in (yoy(px), dm)]; hy = .9 * P[-250:].max() / px[pr(now_m)] * 100 - 100
    back = float(np.mean([gg["rate"][now_m], gg["money"][now_m], (np.clip(-(hy - pm[0]) / ps[0], -4, 4) + np.clip(-(-10 - pm[1]) / ps[1], -4, 4)) / 2]))
    # 資金價格與數量
    R = {k: v for k, v in {**po["重貼現率"], **RATE}.items()}; at = lambda day: R[max(k for k in R if k <= day)]; rate = at(d[-1]); y1 = f"{int(d[-1][:4]) - 1}{d[-1][4:]}"; t1 = I["months"][-1]
    lm = lambda S: max(S); price = [dict(n="央行重貼現率", v=r(rate, 3), p=r(at(y1), 3), m=max(k for k in R if k <= d[-1]))] + [dict(n=n, v=r(S[lm(S)]), p=r(S[pr(lm(S))]), m=lm(S)) for n, S in (("五大銀行新放款利率", lr), ("新承做房貸利率", nl["購屋貸款-利率"]), ("商業本票 31–90 天", mo["商業本票-次級市場-31-90天(%)"]), ("十年期公債", g10), ("商業本票減隔夜拆款", cp))]
    price.append(dict(n="重貼現率減截尾平均通膨", v=r(rate - trim[t1]), p=r(at(pr(t1) + "-28") - trim[pr(t1)]), m=t1))
    L = {k: yoy(ln[k]) for k in ("民營企業", "個人")}; hz, bd = hl["消費者貸款-購置住宅貸款-年增率"], hl["建築貸款-年增率"]; md_ = mg["上市融資餘額（萬張）"]; pk = max(md_, key=md_.get); le = max(md_)
    ya = max((k for k in md_ if k <= f"{int(le[:4]) - 1}-12-31" and k[:7] <= pr(le[:7])), default=None); vol_ = [dict(n=n, v=r(S[lm(S)], 1), p=r(S[pr(lm(S))], 1), m=lm(S)) for n, S in (("銀行對民營企業放款", L["民營企業"]), ("房貸", hz), ("建築貸款", bd), ("M1B", M1), ("M2", M2))]
    margin = dict(d=le, v=r(md_[le], 0), pk=pk, pv=r(md_[pk], 0), chg=r((md_[le] / md_[pk] - 1) * 100, 0), yd=ya, yoy=r((md_[le] / md_[ya] - 1) * 100, 0) if ya else None)
    # 預測：2027 年墊高效果。季節形取最近五年，扣掉平均季增
    g = dict(load("gdpexp")["實質值｜GDP"]); q0 = Q["q"]; Y = int(q0[:4]) + 1; pq = lambda q, n=1: (lambda t: f"{t // 4}Q{t % 4 + 1}")(int(q[:4]) * 4 + int(q[5]) - 1 - n); g[q0] = g[pq(q0, 4)] * (1 + Q["est"] / 100); fc = None
    if q0[5] == "4":
        dq = [np.mean([np.log(g[f"{y}Q{i}"] / g[pq(f"{y}Q{i}")]) for y in range(Y - 5, Y)]) for i in range(1, 5)]; mu = np.mean(dq); base = sum(g[f"{Y - 1}Q{i}"] for i in range(1, 5))
        def path(a):
            h = dict(g)
            for i in range(1, 5): h[f"{Y}Q{i}"] = h[pq(f"{Y}Q{i}")] * np.exp(dq[i - 1] - mu + np.log(1 + a / 100))
            return (sum(h[f"{Y}Q{i}"] for i in range(1, 5)) / base - 1) * 100, [(h[f"{Y}Q{i}"] / g[f"{Y - 1}Q{i}"] - 1) * 100 for i in range(1, 5)]
        grid = np.arange(-1, 3.01, .01); full_y = np.array([path(a)[0] for a in grid]); need = lambda t: float(grid[np.abs(full_y - t).argmin()]); med = float(np.median([x[2] for x in FC])); qa = [q for q in g if "2012" <= q[:4] <= "2019"]
        norm = (np.exp(np.mean([np.log(g[q] / g[pq(q)]) for q in qa])) - 1) * 100; hi, lo = max(FC, key=lambda x: x[2]), min(FC, key=lambda x: x[2]); cb = next(x for x in FC if x[0] == "央行")
        fc = dict(year=Y, rows=[dict(n=a, g0=b_, g1=c, c0=e, c1=f_, d=h, prev=i, url=u, old=(dt.date.fromisoformat(d[-1]) - dt.date.fromisoformat(h)).days > 120) for a, b_, c, e, f_, h, i, u in sorted(FC, key=lambda x: -x[2])], med0=r(np.median([x[1] for x in FC])), med1=r(med), hi=[hi[0], hi[2]], lo=[lo[0], lo[2]], cpi1=r(np.median([x[4] for x in FC if x[4] is not None])),
                  ours=r((base / sum(g[f"{Y - 2}Q{i}"] for i in range(1, 5)) - 1) * 100, 1), carry=r(path(0)[0], 1), need=r(need(med), 1), need_cb=r(need(cb[2]), 1), cb=cb[2], cb_prev=cb[6], norm=r(norm, 1), recent=r((np.exp(mu) - 1) * 100, 1), qs=[r(x, 1) for x in path(need(med))[1]], quarter=Q["ql"], est=Q["est"])
    # 文字
    lv = "偏高" if s >= 70 else "中等" if s >= 50 else "偏低"; dv = f0 - f2; fw = "偏緊" if f0 >= TIGHT else "寬鬆" if f0 <= -TIGHT else "中性"; mv = "正在快速變緊" if dv >= .4 else "正在快速放鬆" if dv <= -.4 else fw + "，變化不大"
    credit = A["bounce"][-1] < 60; heavy = [n for k, n in (("stock", "股市"), ("fx", "匯率"), ("credit", "信用")) if grp[k][-1] >= 70]
    h1 = f"金融壓力{lv}，資金環境{mv}"; dp = {k: (gg[k][now_m] - gg[k][pr(now_m, 2)]) / 3 for k in gg}; top = max(dp, key=lambda k: abs(dp[k])); NM = dict(rate="利率", price="股價", money="資金")
    lead = f"壓力指數 {s:.0f}，比 {rank:.0f}% 的日子高" + (f"，主要來自{'與'.join(heavy)}" if heavy else "") + "。" + ("企業短期借款變貴，但退票沒有增加，所以目前是股市重估，還不是信用危機。" if credit and A["cp"][-1] >= 80 else "退票沒有增加，信用面還穩。" if credit else "退票也在增加，要留意信用面。")
    view = [f"股市離一年高點 {dd[-1]:.0f}%，20 日年化波動率 {vol[-1]:.0f}%。上市融資餘額從 {md(pk)} 的 {margin['pv']:,.0f} 萬張變成 {margin['v']:,.0f} 萬張（{margin['chg']:+.0f}%）" + ("，槓桿正在退。" if margin["chg"] <= -10 else "。") + f"情勢指數兩個月內從 {f2:+.2f} 變成 {f0:+.2f}，" + (f"變化{'幾乎全部' if last < now_m else '主要'}來自{NM[top]}" + (f"，因為利率與資金的數據只到 {int(last[5:])} 月。" if last < now_m else "。") if abs(dv) >= .2 and dp[top] / dv > .5 else "變化不大。") + f"半碼升息如果完全反映到放款利率，指數只會多 {hike:.2f}，影響遠小於股市下跌。",
            ("我們判斷，如果情勢指數站上 0.3，非 AI 產業半年後會轉弱。" if -TIGHT < f0 < TIGHT and dv >= .4 else "我們判斷，非 AI 產業半年後會轉弱。" if f0 >= TIGHT else "我們判斷，資金環境半年內仍支持非 AI 產業。" if f0 <= -TIGHT else "我們判斷，資金環境對景氣沒有明顯影響。") + f"過去偏緊的 {use[2]['k']} 個月裡，有 {use[2]['neg']:.0f}% 在半年後低於長期平均，寬鬆時是 {use[0]['neg']:.0f}%。" + f"目前非 AI 指數是 {non[max(non)]:+.2f}。方向可信度中等，因為偏緊的時段只有 {use[2]['ep']} 段。",
            "會改變看法的訊號：退票金額比率升破 0.6%，代表壓力傳到信用面。" + f"目前三個月平均是 {bc[max(bc)]:.2f}%。" + f"反過來，股市如果回到離高點 10%，情勢指數會降到 {back:+.2f}。"]
    if fc: view.append(f"{Y} 年 GDP 預測中位數是 {fc['med1']:.2f}%。照我們對 {fc['quarter']}的估計，就算 {Y} 年經季節調整後每季零成長，全年也有 {fc['carry']:.1f}%。要達到中位數，每季只要成長 {fc['need']:.1f}%" + (f"，接近 2012 至 2019 年的平均 {fc['norm']:.1f}%" if abs(fc["need"] - fc["norm"]) < .3 else f"，2012 至 2019 年的平均是 {fc['norm']:.1f}%") + f"。所以我們認為 6% 上下做得到，但不保險，可能範圍請看「展望」頁。照這個中位數推算，成長會前高後低，第一季約 {fc['qs'][0]:.0f}%，第四季約 {fc['qs'][3]:.0f}%。")
    raw = dict(svol=f"年化 {vol[-1]:.0f}%", dd=f"{dd[-1]:.0f}%", fvol=f"年化 {fv[-1]:.1f}%", fdep=f"{dep[-1]:+.1f}%", cp=f"高 {cpd[max(cpd)]:.2f} 個百分點", bounce=f"{bc[max(bc)]:.2f}%"); nm = dict(svol="股市 20 日波動率", dd="股市離一年高點", fvol="匯率 20 日波動率", fdep="美元兌台幣 60 日變動", cp="商業本票利差比三年平均", bounce="退票金額比率")
    ms = sorted(sm); out = dict(updated=dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M"), date=d[-1], month=last, now=now_m, h1=mn(h1), lead=mn(lead), view=[mn(t) for t in view], con=CON, tight=TIGHT, stress=r(s, 0), level=lv, rank=r(rank, 0), fci=r(f0), fci2=r(f2), fci_word=fw, jump=r((jump < dv).mean() * 100, 0), dp={k: r(v) for k, v in dp.items()}, hike=r(hike),
        parts=[dict(n=nm[k], v=r(A[k][-1], 0), raw=mn(raw[k])) for k in A], groups={k: r(v[-1], 0) for k, v in grp.items()}, gnow={k: r(gg[k][now_m]) for k in gg}, gold={k: r(gg[k][pr(now_m, 2)]) for k in gg},
        s=dict(months=ms, series=dict(stress=[r(sm[m], 1) for m in ms])), f=dict(months=fms, series=dict(fci=[r(full[m]) for m in fms])), events=events, after=after, auc=[r(auc(sm)), r(auc({m: v for m, v in month(d, A["dd"]).items() if m >= "2008-04"}))], use=use, cmp=cmp_, ai6=r(corr(fci, ai, 6)), rmse=[r(x) for x in rm], price=price, loans=vol_, margin=margin, index=r(P[-1], 0), dd=r(dd[-1], 1), vol=r(vol[-1], 0), rate=rate, fc=fc)
    out["ex"] = clean(callmkt()); out["ex2"] = clean(mktcap())
    json.dump(out, open("data/finance.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    print(h1, lead, *view, sep="\n"); print({k: out[k] for k in out if k not in ("s", "f", "view", "fc", "con")}); print(fc)

if __name__ == "__main__": main()
