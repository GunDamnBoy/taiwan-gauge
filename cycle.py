"""景氣收縮機率。輸出 data/cycle.json。

問題一：現在是否已經在收縮（生產動能＋金融情勢）。問題二：一年內會不會開始收縮（成長水準＋動能）。
收縮期採國發會認定的高峰與谷底，是「成長低於趨勢」，不等於 GDP 負成長。歷史機率一律用留一循環交叉驗證。
"""
import datetime as dt, json, re
import numpy as np
from fetch import TZ
from finance import month
from growth import load, pr, yoy, dif, neg, sub, ma, cny

# 國發會認定的高峰、谷底，以及高峰認定日。新的認定公布時由人工補上
PK = [("1984-05", "1985-08", None), ("1989-05", "1990-08", None), ("1995-02", "1996-03", None), ("1997-12", "1998-12", "2000-06"), ("2000-09", "2001-09", "2004-12"), ("2004-03", "2005-02", "2008-04"),
      ("2008-03", "2009-02", "2009-03"), ("2011-02", "2012-01", "2014-11"), ("2014-10", "2016-02", "2016-01"), ("2022-01", "2023-04", "2023-03")]
PROV = "2026-08"            # 官方還沒認定，先當成擴張的最後月份。依據是國發會同時指標（不含趨勢）到 2026-10 還在上升。人工往後移
B, START, ON = ("1986-01", "2024-12"), "1988-05", .5
gap = lambda a, b: (int(b[:4]) - int(a[:4])) * 12 + int(b[5:7]) - int(a[5:7])
inc = lambda m: any(a < m <= b for a, b, _ in PK)
cyc = lambda m: sum(m > b for _, b, _ in PK)
r = lambda x, n=2: None if x is None or x != x else round(float(x), n)
mn = lambda t: re.sub(r"-(?=\d)", "−", t)
zh = lambda m: f"{m[:4]} 年 {int(m[5:])} 月"

def Z(S, c=4):
    b = np.array([S[m] for m in S if B[0] <= m <= B[1]]); return {m: float(np.clip((v - b.mean()) / b.std(), -c, c)) for m, v in S.items()}
def av(L, need):
    ms = sorted(set().union(*L)); return {m: float(np.mean([s[m] for s in L if m in s])) for m in ms if sum(m in s for s in L) >= need}
def fit(X, y, l=1.):
    X = np.c_[np.ones(len(X)), X]; w = np.zeros(X.shape[1]); R = np.diag([0] + [l] * (X.shape[1] - 1))
    for _ in range(50):
        p = 1 / (1 + np.exp(-X @ w)); W = p * (1 - p) + 1e-6; s = np.linalg.solve(X.T @ (X * W[:, None]) + R, X.T @ (y - p) - R @ w); w = w + s
        if abs(s).max() < 1e-8: break
    return w
prob = lambda w, X: 1 / (1 + np.exp(-np.c_[np.ones(len(X)), X] @ w))
def auc(p, y): a, b = p[y == 1], p[y == 0]; return float(np.mean([(x > b).mean() + .5 * (x == b).mean() for x in a]))
def calib(p, y, h=.1):
    """校準：歷史上分數相近的月份，真正發生的比例（高斯加權，寬度 0.1）。"""
    def f(v): w = np.exp(-.5 * ((p - v) / h) ** 2); return float((w * y).sum() / w.sum())
    return f

class Model:
    def __init__(s, FE, ks, k):
        """k=0：當月是否在收縮。k>0：目前擴張，k 個月內是否出現高峰。"""
        s.ks, s.k = ks, k; s.all = [m for m in sorted(FE[ks[0]]) if m >= START and all(m in FE[q] for q in ks)]; s.F = {m: [FE[q][m] for q in ks] for m in s.all}
        s.ms = [m for m in s.all if (m <= PROV if not k else not inc(m) and pr(m, -k) <= PROV)]; hit = lambda m: inc(m) if not k else any(m <= a <= pr(m, -k) for a, _, _ in PK)
        s.X, s.y = np.array([s.F[m] for m in s.ms]), np.array([float(hit(m)) for m in s.ms]); c = np.array([cyc(m) for m in s.ms]); s.lo, s.ba = np.zeros(len(s.y)), np.zeros(len(s.y))
        for q in set(c): t = c != q; s.lo[~t] = prob(fit(s.X[t], s.y[t]), s.X[~t]); s.ba[~t] = s.y[t].mean()
        s.w = fit(s.X, s.y); s.cal = calib(s.lo, s.y); L = dict(zip(s.ms, s.lo)); s.hist = {m: float(L[m]) if m in L else float(prob(s.w, np.array([s.F[m]]))[0]) for m in s.all}
    def now(s, x): return float(prob(s.w, np.array([x]))[0])
    def score(s): return dict(auc=r(auc(s.lo, s.y)), skill=r((1 - ((s.lo - s.y) ** 2).mean() / ((s.ba - s.y) ** 2).mean()) * 100, 0))
    def live(s):
        """逐月外推：標籤只用三年前已經確定的。"""
        R = []
        for i, m in enumerate(s.ms):
            t = [j for j in range(len(s.ms)) if s.ms[j] <= pr(m, 36 + s.k)]
            if m >= "2000-01" and s.y[t].sum() >= 10: R.append((prob(fit(s.X[t], s.y[t]), s.X[i:i + 1])[0], s.y[i], s.y[t].mean()))
        R = np.array(R); return dict(auc=r(auc(R[:, 0], R[:, 1])), skill=r((1 - ((R[:, 0] - R[:, 1]) ** 2).mean() / ((R[:, 2] - R[:, 1]) ** 2).mean()) * 100, 0))

def conditions():
    """1988 年起的長版金融情勢：股價、貨幣、利率三組。回傳月均股價、每月標準分數（到最新月份，還沒公布的利率與貨幣沿用上次）、只用已公布數據的版本。"""
    n, mo, bo, m2, tw = map(load, ("ndc", "money", "bond", "m2", "twse")); g = lambda t: next(v for k, v in n.items() if t in k); stk = dict(g("股價指數")); D = tw["加權指數"]; d = sorted(D)
    for m, v in month(d, [D[x] for x in d]).items(): stk.setdefault(m, v)              # 國發會還沒公布的月份用交易所日資料的月均
    cp, g10 = mo["商業本票-次級市場-31-90天(%)"], bo["十年期政府公債次級市場利率(%)"]; dd = {m: (stk[m] / max(stk[pr(m, j)] for j in range(12)) - 1) * 100 for m in stk if pr(m, 11) in stk}
    part = [av([Z(neg(yoy(stk))), Z(neg(dd))], 2), av([Z(neg(yoy(g("M1B")))), Z(neg(yoy(m2["M2"])))], 1), av([Z(dif(cp)), Z(dif(g10))], 1)]; f0 = av(part, 3); b = np.array([f0[m] for m in f0 if B[0] <= m <= B[1]])
    fz = lambda v: float(np.clip((v - b.mean()) / b.std(), -2, 2)); pub = {m: fz(v) for m, v in f0.items()}; live = dict(pub); m = pr(max(f0), -1)
    while m <= d[-1][:7]: live[m] = fz(np.mean([p[m] if m in p else p[max(p)] for p in part])); m = pr(m, -1)
    return stk, live, pub, d[-1]

def spells(ms):
    o = []
    for m in ms:
        if o and gap(o[-1][1], m) <= 3: o[-1][1] = m
        else: o.append([m, m])
    return o

def main():
    n, mo, bo, gd = map(load, ("ndc", "money", "bond", "gdp")); g = lambda t: next(v for k, v in n.items() if t in k)
    G, FN = (json.load(open(f"data/{k}.json", encoding="utf-8")) for k in ("gdp", "finance")); un = g("失業率")
    stk, liv, fc, dl = conditions(); d = [dl]
    Y = lambda S: ma(yoy(cny(S)), 3); act = {"工業生產": Y(g("工業生產指數")), "製造業銷售量": Y(g("製造業銷售量")), "企業用電": Y(g("電力")), "加班工時": ma(dif(cny(g("加班"))), 3)}
    A = av([Z(v) for v in act.values()], 3); lvl = Z(A, 2); mom = Z({m: A[m] - A[pr(m, 6)] for m in A if pr(m, 6) in A}, 2); am = max(mom)
    cp, g10 = mo["商業本票-次級市場-31-90天(%)"], bo["十年期政府公債次級市場利率(%)"]; fnow = liv[max(liv)]; FE = dict(lvl=lvl, mom=mom, fc=fc)
    N, E = Model(FE, ["mom", "fc"], 0), Model(FE, ["lvl", "mom"], 12); pn, pe = N.now([mom[am], fnow]), E.now([lvl[am], mom[am]]); cn, ce = N.cal(pn), E.cal(pe); c9 = N.cal(N.now([mom[am], fc[am]]))
    # 對照：其他常見指標
    SP = Z({m: g10[m] - cp[m] for m in g10 if m in cp}); ld = g("領先指標綜合"); LD = Z({m: (ld[m] / ld[pr(m, 6)] - 1) * 100 for m in ld if pr(m, 6) in ld}); FE.update(sp=SP, ld=LD)
    cmp_ = [dict(n="本頁的模型", now=N.score(), a=E.score())] + [dict(n=t, now=Model(FE, [k], 0).score(), a=Model(FE, [k], 12).score()) for k, t in (("ld", "領先指標六個月變化"), ("fc", "只看金融情勢"), ("lvl", "只看成長水準"), ("sp", "十年期公債減商業本票"))]
    # 示警紀錄與偵測速度
    sg = spells([m for m in E.all if not inc(m) and E.hist[m] >= ON]); warn = []
    for a, z_ in sg:
        nx = next((p for p, _, _ in PK if p >= a), None); warn.append(dict(a=a, b=z_, max=r(max(E.hist[m] for m in E.all if a <= m <= z_) * 100, 0), peak=nx, gap=gap(a, nx) if nx else None))
    done = [w for w in warn if w["gap"] is not None]; miss = [p for p, _, _ in PK if p >= "1989" and not any(w["a"] <= p and pr(p, 12) <= w["b"] for w in warn)]; w0 = warn[-1] if warn and warn[-1]["gap"] is None and gap(warn[-1]["b"], am) <= 3 else None
    ok12, ok18 = sum(w["gap"] <= 12 for w in done), sum(w["gap"] <= 18 for w in done); det = []
    for p, t, o in PK[1:]:
        q = next((m for m in N.all if pr(p, 8) <= m <= t and N.hist[m] >= ON and N.hist.get(pr(m, -1), 0) >= ON), None); det.append(dict(peak=p, ours=gap(p, q) if q else None, off=gap(p, o) if o else None))
    lagO = [x["off"] for x in det if x["off"] is not None]; lagM = [x["ours"] for x in det if x["ours"] is not None and x["off"] is not None]
    gq = gd["經濟成長率(%)"]; Q = lambda m: f"{m[:4]}Q{(int(m[5:]) + 2) // 3}"; past = []
    for p, t, _ in PK:
        s = [v for k, v in gq.items() if Q(p) <= k <= Q(t)]; past.append(dict(p=p, t=t, k=gap(p, t), avg=r(np.mean(s), 1), low=r(min(s), 1), du=r(un[t] - un[p], 1), stk=r((min(stk[m] for m in stk if p <= m <= t) / stk[p] - 1) * 100, 0)))
    nneg = sum(x["low"] < 0 for x in past); age = gap(PK[-1][1], am); exps = [gap(a[1], b_[0]) for a, b_ in zip(PK, PK[1:])]
    # 情境
    sc = [dict(n=t, v=r(E.cal(E.now([l, x])) * 100, 0)) for t, l, x in (("現在", lvl[am], mom[am]), ("動能明顯轉強（高一個標準差）", lvl[am], min(2, mom[am] + 1)), ("動能明顯轉弱（低一個標準差）", lvl[am], mom[am] - 1), ("成長水準回到長期平均", 0, mom[am]))]
    sn = [dict(n=t, v=r(N.cal(N.now([x, f])) * 100, 0)) for t, x, f in (("現在", mom[am], fnow), ("動能低一個標準差", mom[am] - 1, fnow), ("金融情勢再緊一個標準差", mom[am], min(2, fnow + 1)), ("兩個同時發生", mom[am] - 1, min(2, fnow + 1)))]
    # 文字
    n5, e5 = cn * 100, ce * 100; F = FN["fc"]; K = json.load(open("data/outlook.json", encoding="utf-8")); q4 = K["fan"][-1]["v"][3] if F and K["fan"][-1]["q"][:4] == str(F["year"]) else F and F["qs"][3]; h1 = ("景氣很可能已經開始收縮" if cn >= .6 else "景氣可能接近高峰，一年內轉為收縮的風險高" if cn >= .35 and ce >= .5 else "還在擴張，但一年內轉為收縮的風險高" if ce >= .5 else "還在擴張，轉為收縮的風險中等" if ce >= .3 else "還在擴張，轉為收縮的風險低")
    lead = f"已經在收縮的機率約 {n5:.0f}%，一年內開始收縮的機率約 {e5:.0f}%。" + (f"但示警從 {zh(w0['a'])}亮到現在，景氣還沒轉弱，所以時點很不確定。" if w0 and gap(w0["a"], am) > 12 else "")
    view = [f"生產動能{'持平' if abs(mom[am]) < .4 else '上升' if mom[am] > 0 else '下降'}（{mom[am]:+.1f} 個標準差），金融情勢{'偏緊' if fnow > .3 else '偏鬆' if fnow < -.3 else '接近平常'}（{fnow:+.1f}）。只用 {int(am[5:])} 月當時的數據，已在收縮的機率是 {c9 * 100:.0f}%。加上最新股市後是 {n5:.0f}%" + ("，升高幾乎都來自股市下跌，生產還沒有轉弱。" if cn - c9 > .1 and mom[am] > -.5 else "。") + f"目前擴張 {age} 個月，過去平均是 {np.mean(exps):.0f} 個月。",
            f"成長率比平常高 {lvl[am]:.1f} 個標準差，" + ("動能又沒有跟著上升，過去這個組合多半接近高峰。" if mom[am] < .5 else "動能還在上升，離高峰通常還有一段時間。" if lvl[am] > .5 else "離過熱還遠。") + f"過去 {len(done)} 次示警，{ok12} 次在 12 個月內出現高峰，{ok18} 次在 18 個月內。" + (f"這次已經 {gap(w0['a'], am)} 個月，比那 {ok18} 次都久。" if w0 and gap(w0["a"], am) > 18 else ""),
            f"收縮不等於衰退。國發會的定義是成長低於趨勢，過去 {len(PK)} 次收縮只有 {nneg} 次出現 GDP 負成長的季度。" + (f"我們認為下一次收縮比較可能在 {F['year']} 年下半年開始，因為第四季年增率的中位數只有 {q4:.1f}%，遠低於現在的 {G['est']:.0f}%。這種放慢就符合收縮的定義，不需要衰退。" if F and ce >= .5 and cn < .6 and q4 < G["est"] / 2 else ""),
            f"要提高警覺：動能降到 −1 以下，而且金融情勢升到 +1 以上。那時「已在收縮」的機率會升到約 {N.cal(N.now([-1, max(1, fnow)])) * 100:.0f}%。要放心：生產動能重新升到 +1 以上，一年內的機率會降到約 {E.cal(E.now([lvl[am], 1])) * 100:.0f}%。"]
    ms = N.all; em = [m for m in E.all]; items = [dict(n=k, m=max(v), v=r(v[max(v)], 1), p=r(v[pr(max(v), 6)], 1), unit="小時" if k == "加班工時" else "%") for k, v in act.items()]
    out = dict(updated=dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M"), month=am, date=d[-1], h1=h1, lead=mn(lead), view=[mn(t) for t in view], con=[[a, z_] for a, z_, _ in PK], now=r(n5, 0), now0=r(c9 * 100, 0), year=r(e5, 0), now_raw=r(pn * 100, 0), year_raw=r(pe * 100, 0), base_now=r(N.y.mean() * 100, 0), base_year=r(E.y.mean() * 100, 0), age=age, age_avg=r(np.mean(exps), 0),
        z=dict(lvl=r(lvl[am]), mom=r(mom[am]), fc=r(fnow)), items=items, a=dict(months=ms, series=dict(pnow=[r(N.hist[m] * 100, 0) for m in ms])), b=dict(months=em, series=dict(pyear=[None if inc(m) else r(E.hist[m] * 100, 0) for m in em])), warn=warn, miss=miss, det=det, lag_off=r(np.median(lagO), 0), lag_our=r(np.median(lagM), 0), n_det=len(lagM), n_off=len(lagO),
        past=past, nneg=nneg, cmp=cmp_, live=[N.live(), E.live()], sc=sc, sn=sn, prov=PROV)
    json.dump(out, open("data/cycle.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    print(h1, lead, *view, sep="\n"); print({k: out[k] for k in out if k not in ("a", "b", "view", "con")})

if __name__ == "__main__": main()
