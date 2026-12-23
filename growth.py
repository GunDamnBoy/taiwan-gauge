"""活動指數與產業擴散，AI 與非 AI 分開算。輸出 data/growth.json。

AI 供應鏈＝經濟部製造業細業 10 項（見 AI），另加出口、接單、批發、設備進口的對應項目。
權數：官方沒有公開細業權數，用官方上層指數反推（非負最小平方，五年一組）。重組誤差會寫進輸出。
"""
import datetime as dt, json, re, warnings
import numpy as np
from scipy.optimize import nnls
from fetch import latest, TZ
warnings.filterwarnings("ignore", category=RuntimeWarning)

AI = "2611 2613 2630 2691 2711 2719 2729 2740 2751 2928".split()
SPILL = "2599"                                       # 未分類其他金屬製品：可能含機殼、機櫃，官方沒有明說，所以留在非 AI，只在文字提醒
BASE = ("2008-01", "2024-12")                        # 標準化與權重的基準期。固定不動，歷史數字才不會每月變
WINS = [("2000-01", "2005-12"), ("2006-01", "2010-12"), ("2011-01", "2015-12"), ("2016-01", "2020-12"), ("2021-01", "2099-12")]
CON = [("2008-03", "2009-02"), ("2011-02", "2012-01"), ("2014-10", "2016-02"), ("2022-01", "2023-04")]   # 國發會認定的高峰、谷底
AIEX, AIOR = ("電子零組件", "資通與視聽產品"), ("電子產品", "資訊與通信產品")

def load(k):
    S = {}
    for (s, p), v in latest(k).items(): S.setdefault(s, {})[p] = v
    return S
def code(S): return {k.split()[0]: v for k, v in S.items()}
def pr(m, k=12): t = int(m[:4]) * 12 + int(m[5:]) - 1 - k; return f"{t//12}-{t%12+1:02d}"
def yoy(S): return {m: (S[m] / S[pr(m)] - 1) * 100 for m in S if S.get(pr(m))}
def dif(S): return {m: S[m] - S[pr(m)] for m in S if pr(m) in S}
def neg(S): return {m: -v for m, v in S.items()}
def add(*B): return {m: sum(b[m] for b in B) for m in B[0] if all(m in b for b in B)}
def sub(A, *B): return {m: A[m] - sum(b[m] for b in B) for m in A if all(m in b for b in B)}
def cny(S):
    """春節：一月與二月用兩個月的平均代替。"""
    o = dict(S)
    for m in S:
        if m[5:] in ("01", "02"):
            a, b = m[:4] + "-01", m[:4] + "-02"
            if a in S and b in S: o[m] = (S[a] + S[b]) / 2
    return o
def ma(S, k=3): return {m: float(np.mean([S[pr(m, j)] for j in range(k)])) for m in S if all(pr(m, j) in S for j in range(k))}

def weights(top, i2, i4, M):
    two = [c for c in i2 if len(c) == 2 and c.isdigit() and 8 <= int(c) <= 34]; out = []
    for a, z in WINS:
        ms = [m for m in M if a <= m <= z]; W = {}
        def fit(y, X):
            w, r = nnls(np.array([[x.get(m, 0) for x in X] for m in ms]), np.array([y[m] for m in ms])); return w
        for t, w in zip(two, fit(top, [i2[c] for c in two])):
            if ms[0] not in i2[t]: continue
            f = [c for c in i4 if c[:2] == t]; x = fit(i2[t], [i4[c] for c in f])
            for c, v in zip(f, x): W[c] = w * v / max(x.sum(), 1e-9)
        out.append(W)
    return out

def chain(cs, WS, i4, M):
    """年增率：每個月用該月所屬五年組的權數，當月與去年同月用同一組。"""
    o = {}
    for m in M:
        p = pr(m)
        if p < M[0]: continue
        W = next(w for w, (a, z) in zip(WS, WINS) if a <= m <= z)
        o[m] = (sum(W.get(c, 0) * i4[c].get(m, 0) for c in cs) / sum(W.get(c, 0) * i4[c].get(p, 0) for c in cs) - 1) * 100
    return o

def pc(C, M):
    """第一主成分。基準期內平均 0、標準差 1；缺值的月份用有值的項目算，至少要六成。"""
    ks = list(C); ms = [m for m in M if m >= BASE[0]]; X = np.array([[cny(C[k]).get(m, np.nan) for k in ks] for m in ms]); b = np.array([m <= BASE[1] for m in ms])
    Z = np.clip((X - np.nanmean(X[b], 0)) / np.nanstd(X[b], 0), -4, 4)
    w, v = np.linalg.eigh(np.ma.corrcoef(np.ma.masked_invalid(Z[b]), rowvar=False).filled(0)); l = v[:, -1] * np.sign(v[:, -1].sum())
    F = np.array([np.nansum(z * l) / np.abs(l[~np.isnan(z)]).sum() if (~np.isnan(z)).mean() >= .6 else np.nan for z in Z]); F = (F - np.nanmean(F[b])) / np.nanstd(F[b])
    return {m: x for m, x in zip(ms, F) if x == x}, {k: dict(zip(ms, Z[:, i])) for i, k in enumerate(ks)}, w[-1] / w.sum()

def main():
    ip, i4raw, ex, og, ndc, wg, cl, pm, rt = map(load, ("ip", "ip4", "exports", "ordergoods", "ndc", "wages", "claims", "pmi", "retail"))
    i2, i4, R = code(ip), code(i4raw), code(rt); nm = {k.split()[0]: k.split(" ", 1)[1].replace("製造業", "") for k in list(i4raw) + list(ip)}
    fin = max(max(v) for v in i4.values()); M = [m for m in sorted(i2["C"]) if m <= fin]; four = list(i4); non = [c for c in four if c not in AI]; WS = weights(i2["C"], i2, i4, M); W = WS[-1]
    N = lambda t: next(v for k, v in ndc.items() if t in k); ch = lambda cs: chain(cs, WS, i4, M); grp = lambda s: [c for c in non if c[:2] in s.split()]
    exA, exN = add(*(ex[k] for k in AIEX)), sub(ex["總計"], *(ex[k] for k in AIEX)); od = load("orders")["外銷訂單金額"]
    pA, pN = ch(AI), ch(non)
    CA = {"AI 生產": pA, "AI 出口": yoy(exA), "AI 接單": yoy(add(*(og[k] for k in AIOR))), "機械器具批發": yoy(R["464"]), "半導體設備進口": yoy(N("半導體設備進口"))}
    G = {"製造": {"金屬機電生產": ch(grp("24 25 28 29 30 31 34")), "化學生產": ch(grp("13 15 16 17 18 19 20 21 22")), "民生生產": ch(grp("08 09 10 11 12 14 23 32 33")), "其他電子生產": ch(grp("26 27")), "企業用電": yoy(N("用電量")), "加班工時": yoy(N("加班工時"))},
         "貿易": {"非 AI 出口": yoy(exN), "非 AI 接單": yoy(sub(od, *(og[k] for k in AIOR))), "其他批發": yoy(sub(R["45_46"], R["464"])), "貨櫃量": yoy(load("port")["貨櫃量｜國際商港"])},
         "消費與服務": {"零售（扣汽機車）": yoy(sub(R["47_48"], R["484"])), "汽機車零售": yoy(R["484"]), "餐飲": yoy(R["56"]), "非製造業 NMI": {m: v - 50 for m, v in pm["NMI"].items()}},
         "就業": {"服務業僱用": yoy(wg["受僱員工｜服務業"]), "製造業僱用": yoy(wg["受僱員工｜製造業"]), "失業率（反向）": neg(dif(N("失業率"))), "失業給付（反向）": neg(yoy(cl["初次核付｜失業給付"]))},
         "營建": {"建築開工": yoy(N("開工樓地板"))}}
    CN = {k: v for g in G.values() for k, v in g.items()}
    A, _, sA = pc(CA, M); B, Z, sB = pc(CN, M); T, _, _ = pc({**CA, **CN}, M); A3, B3, T3 = ma(A), ma(B), ma(T)
    now = max(m for m in B3 if m in A3 and m in T3); M = [m for m in M if m <= now]      # 各來源公布時間不同，以三個指數都算得出來的月份為準
    gz = lambda ks, m: float(np.nanmean([[Z[k].get(pr(m, j), np.nan) for j in range(3)] for k in ks]))
    groups = [dict(g=k, now=gz(v, now), prev=gz(v, pr(now)), items=[dict(n=i, z=gz([i], now)) for i in v]) for k, v in G.items()]
    # 產業擴散：三個月平均年增率為正的細業占比（家數，不加權）
    Y = {c: cny(yoy(i4[c])) for c in four}
    def diffuse(cs):
        o = {}
        for m in M:
            v = [np.mean([Y[c][pr(m, j)] for j in range(3)]) for c in cs if all(pr(m, j) in Y[c] for j in range(3))]
            if len(v) > .8 * len(cs): o[m] = float(np.mean(np.array(v) > 0) * 100)
        return o
    D, DA = diffuse(non), diffuse(AI)
    s3 = lambda c, m: np.mean([i4[c].get(pr(m, j), 0) for j in range(3)])
    def contrib(cs, m=now):
        den = sum(W.get(c, 0) * s3(c, pr(m)) for c in cs)
        return sorted(((W.get(c, 0) * (s3(c, m) - s3(c, pr(m))) / den * 100, c, (s3(c, m) / s3(c, pr(m)) - 1) * 100 if s3(c, pr(m)) else 0) for c in cs), reverse=True)
    g3 = lambda cs, m=now: sum(x[0] for x in contrib(cs, m)); mv = contrib(non); hi, lo = mv[0], mv[-1]
    def level(cs):
        s = {m: sum(W.get(c, 0) * i4[c].get(m, 0) for c in cs) for m in M if m >= "2018-01"}; b = np.mean([v for m, v in s.items() if m[:4] == "2021"]); return ma({m: v / b * 100 for m, v in s.items()}, 12)
    LA, LN = level(AI), level(non); lm = [m for m in LA if m >= "2019-01"]
    XA, XN = ma(exA), ma(exN); xm = [m for m in XN if m >= "2019-01"]; xn = xm[-1]
    im = [m for m in sorted(B3) if m in A3 and m in T3 and m in D]
    # 有沒有用：和 GDP 成長率的相關、能不能分辨官方收縮期。對照組是現成的單一指標
    gdp = load("gdp")["經濟成長率(%)"]; con = lambda m: any(a < m <= z for a, z in CON); qk = lambda m: f"{m[:4]}Q{(int(m[5:])+2)//3}"
    def use(n, S):
        S = {m: v for m, v in S.items() if m >= BASE[0]}; Q = {}
        for m, v in S.items(): Q.setdefault(qk(m), []).append(v)
        def cr(z): k = [q for q in Q if len(Q[q]) == 3 and q in gdp and q <= z]; return float(np.corrcoef([np.mean(Q[q]) for q in k], [gdp[q] for q in k])[0, 1])
        s = ma(S); a = [v for m, v in s.items() if con(m) and m <= BASE[1]]; b = [v for m, v in s.items() if not con(m) and m <= BASE[1]]
        return dict(n=n, c1=cr("2023Q4"), c2=cr("9999"), auc=float(np.mean([[x < y for y in b] for x in a]) * 100))
    uses = [use("總指數", T), use("AI 指數", A), use("非 AI 指數", B), use("工業生產年增率", cny(yoy(i2["C"]))), use("國發會同時指標年增率", yoy(N("同時指標綜合指數"))), use("PMI", pm["PMI"])]
    gi = load("gdpind"); gq = max(gi["GDP"]); gc = sorted(((v[gq], k.split(".", 1)[-1]) for k, v in gi.items() if k[1:2] == "."), reverse=True)
    top3 = gc[:3]; share = sum(x for x, _ in top3) / gi["GDP"][gq] * 100
    pv = lambda S, k: S[pr(now, k)]
    b, b6, d = B3[now], pv(B3, 6), D[now]; near = [D[m] for m in im if m <= "2024-12" and abs(B3[m] - b) <= .3]; usual = float(np.mean(near)) if len(near) >= 12 else None
    pn, pa = g3(non), g3(AI)
    lv = "高於" if b > .2 else "低於" if b < -.2 else "接近"; dirn = "回升" if b - b6 > .3 else "走弱" if b - b6 < -.3 else "持平"; broad = d >= 60; job = next(g for g in groups if g["g"] == "就業")["now"]
    h1 = f"扣掉 AI，景氣{lv}長期平均" + ("，復甦面還很窄" if b > .2 and not broad else "，而且多數產業在成長" if b > .2 else f"，近半年{dirn}")
    lead = f"非 AI 活動指數是 {b:+.2f}，半年前是 {b6:+.2f}。0 代表 2008 至 2024 年的平均。AI 指數是 {A3[now]:+.2f}，兩者差距仍然很大。"
    view = [f"非 AI 製造業生產近三個月年增 {pn:.1f}%，AI 供應鏈年增 {pa:.0f}%。非 AI 裡面差異很大：「{nm[hi[1]]}」貢獻 {hi[0]:+.1f} 個百分點，「{nm[lo[1]]}」貢獻 {lo[0]:+.1f} 個百分點。" + ("前者可能包含伺服器機殼，我們懷疑其中有 AI 需求外溢。" if hi[1] == SPILL else "")
            + f"{len(non)} 個非 AI 細業裡，{d:.0f}% 在成長。" + (f"過去非 AI 指數在相近水準時，這個比率平均是 {usual:.0f}%。" if usual else "")]
    if b > .2 and not broad: view.append(f"我們判斷非 AI 景氣會維持在平均附近或略高，但不會變成全面復甦。理由有兩個。第一，力道集中在貿易，出口與接單是金額，含有漲價成分。第二，就業成長{'仍低於平均' if job < -.1 else '只在平均附近' if job < .3 else '已經跟上'}（{job:+.2f}）。最大的風險是 AI 需求轉弱，因為過去兩個指數多半同向變動。")
    elif b > .2: view.append("我們判斷非 AI 景氣會繼續擴張。成長的產業超過六成，這種復甦比較不依賴單一產業。")
    elif b < -.2: view.append(f"我們判斷台灣是兩極化的景氣。GDP 數字由 AI 撐住，多數產業感受不到。非 AI 指數近半年{dirn}。")
    else: view.append(f"非 AI 景氣接近平均，方向{dirn}。我們判斷短期沒有衰退，也沒有明顯復甦。")
    view.append(f"成長的細業占比升破 60%，代表復甦擴散，我們會更樂觀。非 AI 指數跌回 0 以下，代表景氣又只剩 AI。目前分別是 {d:.0f}% 與 {b:+.2f}。")
    h1, lead, *view = [re.sub(r"-(?=\d)", "−", re.sub(r"[+-]0\.00", "0.00", t)) for t in (h1, lead, *view)]
    r = lambda v: round(float(v), 3); hm = [pr(now, k) for k in range(11, -1, -1)]; Y2 = {c: ma(cny(yoy(i2[c]))) for c in i2 if len(c) == 2 and c.isdigit() and 8 <= int(c) <= 34}
    off = yoy(i2["C"]); tot = ch(four)
    out = dict(updated=dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M"), month=now, h1=h1, lead=lead, view=view, months=im, con=CON,
        series=dict(ai=[r(A3[m]) for m in im], non=[r(B3[m]) for m in im], all=[r(T3[m]) for m in im], diff=[r(D[m]) for m in im]), diff_ai=r(DA[now]), diff_avg=r(np.mean([D[m] for m in im])), usual=usual and r(usual),
        level=dict(months=lm, series=dict(ai=[r(LA[m]) for m in lm], non=[r(LN[m]) for m in lm])),
        exports=dict(months=xm, series=dict(ai=[r(XA[m] / 1000) for m in xm], non=[r(XN[m] / 1000) for m in xm])), ex_month=xn, ex_share=r(XA[xn] / (XA[xn] + XN[xn]) * 100), ex_ai=r((XA[xn] / XA[pr(xn)] - 1) * 100), ex_non=r((XN[xn] / XN[pr(xn)] - 1) * 100),
        prod=dict(ai=r(pa), non=r(pn)), groups=[dict(g=g["g"], now=r(g["now"]), prev=r(g["prev"]), items=[dict(n=i["n"], z=r(i["z"])) for i in g["items"]]) for g in groups],
        up=[dict(n=nm[c], c=r(x), y=r(y)) for x, c, y in mv[:6]], down=[dict(n=nm[c], c=r(x), y=r(y)) for x, c, y in mv[::-1][:6]],
        heat=dict(months=hm, rows=[dict(n=nm[c], ai=c in ("26", "27"), v=[r(Y2[c][m]) for m in hm]) for c in sorted(Y2, key=lambda c: -Y2[c][now])]),
        gdp=dict(q=gq, total=r(gi["GDP"][gq]), share=r(share), rows=[dict(n=n, c=r(x)) for x, n in gc[:6]]),
        use=[{k: (v if k == "n" else r(v)) for k, v in u.items()} for u in uses], var=[r(sA * 100), r(sB * 100)], n_non=len(non), n_ai=len(AI), ai_names=[nm[c] for c in AI], w_ai=r(sum(W.get(c, 0) for c in AI) / sum(W.values()) * 100),
        recon=dict(mine=r(tot[now]), official=r(off[now]), mean_abs=r(np.mean([abs(tot[m] - off[m]) for m in tot if m >= "2008-01"]))))
    json.dump(out, open("data/growth.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    print(now, h1); print(lead); print(*view, sep="\n"); print({k: out[k] for k in ("groups", "up", "down", "gdp", "use", "var", "recon", "prod", "ex_month", "ex_share", "ex_ai", "ex_non", "w_ai", "diff_avg", "diff_ai", "usual")})

if __name__ == "__main__": main()
