"""政策利率：實際緊縮程度、規則算出的利率、下次理監事會的機率。輸出 data/policy.json。"""
import datetime as dt, json, re
import numpy as np
from scipy.optimize import minimize
from fetch import TZ
from finance import RATE, month
from gdp import qp
from growth import load, ma, pr, yoy

FED = {"2026-12": 4.125}                       # 國際清算銀行還沒更新的月份，人工補
NEXT = "2027-03-18"                            # 下次理監事會。開完會要更新 NEXT、finance.py 的 RATE 與 overview.py 的 POLICY
N0, N1, GOAL = "2009-01", "2019-12", 2.0       # 市場利率的常態期間、通膨參考值（央行沒有正式目標）
STEP = .125
r = lambda x, n=2: None if x is None or x != x else round(float(x), n)
mn = lambda t: re.sub(r"-(?=\d)", "−", t)

def fit(X, y, l=1.):
    """三種結果（降、不動、升）的有序羅吉斯迴歸，加上收縮。"""
    k = X.shape[1]; P = lambda c, s: 1 / (1 + np.exp(np.clip(s - c, -40, 40)))
    def f(w):
        s = X @ w[:k]; a, b = w[k], w[k] + np.exp(w[k + 1]); lo, hi = P(a, s), 1 - P(b, s); return -np.log(np.clip(np.where(y < 0, lo, np.where(y > 0, hi, 1 - lo - hi)), 1e-9, 1)).sum() + l * (w[:k] ** 2).sum() / 2
    return minimize(f, np.r_[np.zeros(k), -1., .7], method="BFGS").x
def pred(w, x):
    k = len(x); s = x @ w[:k]; a, b = w[k], w[k] + np.exp(w[k + 1]); P = lambda c: 1 / (1 + np.exp(np.clip(s - c, -40, 40))); return np.array([P(a), P(b) - P(a), 1 - P(b)])

def main():
    po = {**load("policy")["重貼現率"], **RATE}; nl, mo, bo, rs, n = map(load, ("newloan", "money", "bond", "reserve", "ndc")); us = {**FED, **load("fed")["聯準會政策利率中點"]}; days = sorted(po); at = lambda d: po[max(x for x in days if x <= d)]
    now = dt.datetime.now(TZ); today = now.strftime("%Y-%m-%d"); cur = today[:7]; ms = [f"{y}-{m:02d}" for y in range(1990, int(cur[:4]) + 1) for m in range(1, 13)]; ms = [m for m in ms if m <= cur]
    R = {m: at(min(m + "-31", today)) for m in ms}; A = {m: float(np.mean([at(f"{m}-{d:02d}") for d in range(1, 29)])) for m in ms}; rate = at(today)
    core = yoy(next(v for k, v in load("cpisp").items() if "即核心物價" in k and "年增" not in k)); I = json.load(open("data/inflation.json", encoding="utf-8")); trim = I["series"]["trim"][-1]; un = next(v for k, v in n.items() if "失業率" in k); N = json.load(open("data/gdp.json", encoding="utf-8")); gd = dict(load("gdp")["經濟成長率(%)"]); gd.setdefault(N["q"], N["est"])
    med5 = lambda S: (lambda k: {m: float(np.median([S[x] for x in k[max(0, i - 4):i + 1]])) for i, m in enumerate(k)})(sorted(S))     # 公司債每月發行檔數少，取最近五筆的中位數
    mean = lambda S, a, b: float(np.mean([v for m, v in S.items() if a <= m <= b]))
    # 一、有效利率：市場利率比常態多出來的部分，加回政策利率
    V = dict(房貸=("銀行放款", nl["購屋貸款-利率"]), 企業週轉金=("銀行放款", nl["週轉金貸款-利率"]), 企業資本支出=("銀行放款", nl["資本支出貸款-利率"]), 商業本票=("票券", mo["商業本票-次級市場-31-90天(%)"]), 十年期公債=("債券", bo["十年期政府公債次級市場利率(%)"]), 五年期公司債=("債券", med5(bo["公司債-5年期(%)"])))
    sp = {k: {m: S[m] - A[m] for m in S if m in A} for k, (_, S) in V.items()}
    def prem(a, b, w=None):
        mu = {k: mean(s, a, b) for k, s in sp.items()}; G = {}
        for k, (g, _) in V.items(): G.setdefault(g, []).append(k)
        o = {}
        for m in A:
            v = {g: np.mean([sp[k][m] - mu[k] for k in ks if m in sp[k]]) for g, ks in G.items() if any(m in sp[k] for k in ks)}
            if len(v) == 3: o[m] = (sum((w or {}).get(g, 1) * x for g, x in v.items()) / sum((w or {}).get(g, 1) for g in v), v)
        return o, mu
    pm, mu = prem(N0, N1); em = max(pm); add, grp = pm[em]; alt = [prem(a, b)[0][em][0] for a, b in (("2005-01", "2019-12"), ("2012-01", "2019-12"), ("2016-07", "2019-12"))]; wt = prem(N0, N1, dict(銀行放款=7, 票券=1, 債券=2))[0][em][0]
    es = [m for m in sorted(pm) if m >= "2005-01"]; items = [dict(n=k, g=V[k][0], v=r(V[k][1][max(V[k][1])]), sp=r(sp[k][max(sp[k])]), mu=r(mu[k]), x=r(sp[k][max(sp[k])] - mu[k]), m=max(sp[k])) for k in V]
    rr = {m: rs["應提準備-原始值"][m] / rs["應提準備之存款合計-原始值"][m] * 100 for m in rs["應提準備-原始值"]}; rm_ = max(rr); real = {m: A[m] - core[m] for m in A if m in core}; rn = mean(real, N0, N1); cm = max(core); rc = rate - core[cm]
    # 二、規則
    um = max(un); ubar = float(np.mean([un[pr(um, j)] for j in range(120)])); gap = 2 * (ubar - un[um]); pi = core[cm]; ty = lambda rs_, p, g, b: rs_ + p + .5 * (p - GOAL) + b * g; t1, t2, t0 = ty(rn, pi, gap, .5), ty(rn, pi, gap, 1.), ty(0, pi, gap, .5); tr = 3.; gy = gd[max(gd)]
    rules = [dict(n="標準泰勒規則", v=r(t1), d="通膨、失業率，中性實質利率用 2009–2019 年平均"), dict(n="更重視就業的規則", v=r(t2), d="同上，就業的權數加倍"), dict(n="中性利率設為零", v=r(t0), d="假設台灣的中性實質利率已降到 0%"), dict(n="慢慢調整的規則", v=r(.85 * rate + .15 * t1), d="每季只往標準規則走 15%")]
    c3 = ma(core, 3); gdp_rule = ty(rn, pi, gy - tr, .5); hist = {}
    for m in c3:
        if m >= "2005-01" and pr(m, 119) in un and m in un: hist[m] = ty(rn, c3[m], 2 * (np.mean([un[pr(m, j)] for j in range(120)]) - un[m]), .5)
    hm = [m for m in es if m in hist]; dev = {a: mean({m: A[m] - hist[m] for m in hist}, a, b) for a, b in (("2009-01", "2019-12"), ("2022-01", max(hist)))}
    # 三、下次會議
    # 月底開會、次月 1 日生效的決議，要算在開會那一季，所以看次月 1 日的利率
    Q = [f"{y}-{k:02d}" for y in range(1999, int(cur[:4]) + 1) for k in (3, 6, 9, 12)]; Q = [q for q in Q if q <= cur]; RM = lambda q: at(min(pr(q, -1) + "-01", today)); dec = {q: float(np.sign(round(RM(q) - RM(pr(q, 3)), 4))) for q in Q}; ld = lambda S, m: S[m] if m in S else S[max(S)]; gq = lambda q: qp(f"{q[:4]}Q{int(q[5:]) // 3}")
    def feat(q, lag): return dict(lag=lag, core=ld(core, pr(q, 1)) - GOAL, us=ld(us, q) - ld(us, pr(q, 6)), gdp=float(np.clip(gd.get(gq(q), gy) - 4, -6, 6)) / 3)
    KS = (["lag"], ["lag", "us", "gdp"], ["lag", "core", "us", "gdp"]); QS = Q[2:]; F = {q: feat(q, dec[pr(q, 3)]) for q in QS}; Y = np.array([dec[q] for q in QS]); X = [np.array([[F[q][k] for k in ks] for q in QS]) for ks in KS]
    bt = []
    for i, q in enumerate(QS):
        if q < "2007": continue
        p = np.mean([pred(fit(x[:i], Y[:i]), x[i]) for x in X], 0); a = pred(fit(X[0][:i], Y[:i]), X[0][i]); b = [np.mean(Y[:i] == v) for v in (-1, 0, 1)]; bt.append((q, Y[i], *p, a[int(Y[i]) + 1], b[int(Y[i]) + 1], p[int(Y[i]) + 1]))
    ll = lambda c: float(-np.mean(np.log(np.clip([x[c] for x in bt], 1e-3, 1)))); acc = np.mean([np.argmax(x[2:5]) - 1 == x[1] for x in bt]); same = np.mean([dec[pr(x[0], 3)] == x[1] for x in bt]); W = [fit(x, Y) for x in X]
    def nxt(q, lag, c=None): f = feat(q, lag); f["core"] = f["core"] if c is None else c - GOAL; return np.mean([pred(w, np.array([f[k] for k in ks])) for w, ks in zip(W, KS)], 0)
    q1 = NEXT[:7]; q2 = pr(q1, -3); lag = dec[max(Q)]; p1 = nxt(q1, lag); each = [float(pred(w, np.array([feat(q1, lag)[k] for k in ks]))[2]) for w, ks in zip(W, KS)]; any2 = 1 - p1[1] * (1 - nxt(q2, 0.)[2]) - p1[0] * (1 - nxt(q2, -1.)[2]); aft = [dec[q] for q in QS if dec[pr(q, 3)] > 0]; rep = float(np.mean([x > 0 for x in aft]))
    # 四、過去升息循環：前四季都沒有升息，之後第一次升息
    stk = dict(next(v for k, v in n.items() if "股價指數" in k)); TW = load("twse")["加權指數"]; [stk.setdefault(m, v) for m, v in month(sorted(TW), [TW[x] for x in sorted(TW)]).items()]; cyc = []; seq = [d for a, d in zip(days, days[1:]) if po[d] > po[a]]
    for d in seq:
        if d < "1999" or any(pr(d[:7], 12) < x[:7] < d[:7] for x in seq): continue
        run = [d]
        for x in seq:
            if x > run[-1] and pr(x[:7], 4) <= run[-1][:7]: run.append(x)
        m = d[:7]; s = lambda k: r((stk[pr(m, -k)] / stk[m] - 1) * 100, 0) if pr(m, -k) in stk else None; b0 = po[max(x for x in days if x < d)]; cyc.append(dict(d=d, n=len(run), frm=b0, to=po[run[-1]], s6=s(6), s12=s(12)))
    done = cyc[:-1] if cyc and cyc[-1]["d"][:7] == cur or cyc[-1]["s6"] is None else cyc
    # 文字
    up = p1[2] * 100; O = json.load(open("data/outlook.json", encoding="utf-8")); c2 = O["cpi"]["p2"]; nm = f"{int(NEXT[5:7])} 月 {int(NEXT[8:])} 日"; tight = rc > rn; stale = today >= NEXT; eff = A[em] + add
    call = "再升半碼" if up >= 50 else "不動" if p1[1] >= .5 else "方向不明"; tgt = rate + STEP; soft = O["cpi"]["v"][3] < GOAL
    h1 = f"市場利率偏緊，但扣掉通膨後{'仍然偏緊' if tight else '仍然寬鬆'}" if add >= .2 else f"政策利率{'偏緊' if tight else '仍然寬鬆'}，市場利率大致正常"
    lead = f"重貼現率 {rate:g}%，有效利率約 {eff + rate - A[em]:.1f}%，實質利率 {rc:.1f}%。" + ("" if stale else f"模型估計 {nm}理監事會再升半碼的機率約 {up:.0f}%。")
    view = [f"市場利率比 2009 到 2019 年的常態多出 {add:.2f} 個百分點，約等於多升 {add / STEP:.0f} 次半碼。但負擔不平均：票券多 {grp['票券']:.2f}，債券多 {grp['債券']:.2f}，銀行放款只多 {grp['銀行放款']:.2f}。靠發票券和公司債借錢的企業最有感，房貸戶與一般貸款戶感受不大。",
            f"央行說基調偏緊，但實質利率看不出來。重貼現率減核心通膨是 {rc:.1f}%，2009 到 2019 年平均是 {rn:.1f}%。" + f"四種規則算出的利率在 {min(x['v'] for x in rules):.1f}% 到 {max(x['v'] for x in rules):.1f}%，都高於現在的 {rate:g}%。" if not tight else f"重貼現率減核心通膨是 {rc:.1f}%，高於 2009 到 2019 年平均的 {rn:.1f}%，政策確實偏緊。"]
    if not stale:
        view.append((f"我們判斷 2027 年上半年會再升一次半碼，到 {tgt:g}%，然後停下來。" if up >= 40 and soft and q2[:4] == "2027" else f"我們判斷下次會議{call}。") + f"{nm}的機率約 {up:.0f}%，到 {int(q2[5:])} 月底前至少升一次的機率約 {any2 * 100:.0f}%。" + (f"不會連續升很多次，因為 CPI 一年後的中位數是 {O['cpi']['v'][3]:.1f}%，低於 2%，而且下半年成長會放慢。" if soft else ""))
        lo, hi = nxt(q1, lag, 1.8)[2], nxt(q1, lag, 2.8)[2]; view.append(f"模型主要靠央行的慣性：核心通膨是 1.8% 或 2.8%，下次升息機率都在 {min(lo, hi) * 100:.0f}% 到 {max(lo, hi) * 100:.0f}%。所以它看不到突發狀況。我們會因為三件事改變看法：CPI 連續兩個月低於 2%、退票增加、股市再大跌。任何一件發生，央行都可能先停下來。")
    out = dict(updated=now.strftime("%Y-%m-%d %H:%M"), date=today, h1=mn(h1), lead=mn(lead), view=[mn(t) for t in view], rate=rate, eff=r(eff), eff_now=r(eff + rate - A[em]), em=em, add=r(add), alt=[r(min(alt + [add])), r(max(alt + [add]))], wt=r(wt), grp={k: r(v) for k, v in grp.items()}, items=items, rr=r(rr[rm_]), rr_m=rm_, rr0=r(mean(rr, N0, N1)), real=r(rc), real_trim=r(rate - trim), real_n=r(rn), core=r(pi), core_m=cm, un=un[um], ubar=r(ubar), rules=rules, gdp_rule=r(gdp_rule, 1), gy=r(gy, 1), dev=[r(x) for x in dev.values()],
        next=NEXT, stale=stale, p=[r(x * 100, 0) for x in p1], each=[r(min(each) * 100, 0), r(max(each) * 100, 0)], any2=r(any2 * 100, 0), rep=r(rep * 100, 0), rep_n=len(aft), rep_dn=r(100 * np.mean([x < 0 for x in aft]), 0), since=max(d for d in days if d <= today), ll=[r(ll(7), 3), r(ll(5), 3), r(ll(6), 3)], acc=r(acc * 100, 0), same=r(same * 100, 0), nbt=len(bt), bt=[[x[0], r(x[2], 4), r(x[4], 4)] for x in bt], cyc=cyc, fed=ld(us, cur),
        a=dict(months=es, series=dict(pol=[r(A[m]) for m in es], eff=[r(A[m] + pm[m][0]) for m in es])), b=dict(months=hm, series=dict(pol=[r(A[m]) for m in hm], rule=[r(hist[m]) for m in hm])))
    json.dump(out, open("data/policy.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    print(h1, lead, *view, sep="\n"); print({k: out[k] for k in out if k not in ("a", "b", "view")})

if __name__ == "__main__": main()
