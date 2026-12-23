"""展望風險：未來四季 GDP 與一年後 CPI 的整個可能範圍，不是單一預測。輸出 data/outlook.json。

GDP：三種公式（歷史分配、加金融情勢、再加目前成長率）乘三種樣本長度，共九組。每組套上歷史上真實發生過的整段誤差路徑，再全部合併。單一設定的中位數差很多，不能只用一組。
CPI：三個簡單分配（20 年歷史、核心通膨、GDP 成長）的分位數平均。單一模型都沒有明顯贏過歷史分配。
"""
import datetime as dt, json, re
import numpy as np
from cycle import conditions
from fetch import TZ
from gdp import qm, qp
from growth import CON, load, pr, yoy

WINS, COLS, YCAP, OOS = (60, 80, 200), ([0], [0, 2], [0, 1, 2]), 10, "2004Q1"    # 樣本長度（季）、公式用到的欄位（常數、成長率、金融情勢）、成長率上限（超過就當成這個數字，避免外插）、樣本外起點
TA = np.array([.05, .1, .25, .5, .75, .9, .95])
r = lambda x, n=1: None if x is None or x != x else round(float(x), n)
mn = lambda t: re.sub(r"-(?=\d)", "−", t)
nxt = lambda q, h=1: qp(q, -h)
ql = lambda q: f"{q[:4]} 年第{'一二三四'[int(q[5]) - 1]}季"
qs = lambda q: f"{int(q[:4])}Q{q[5]}"
pin = lambda y, p: np.maximum(TA * (y - p), (TA - 1) * (y - p))
ols = lambda X, y: np.linalg.lstsq(X, y, rcond=None)[0]

class GDP:
    def __init__(s, G, FC, qn):
        s.g = {q: np.log(v) for q, v in G.items()}; s.qn, s.G = qn, G; s.y = {q: (s.g[q] - s.g[qp(q, 4)]) * 100 for q in s.g if qp(q, 4) in s.g}; s.fc = FC; s.sc = {}
        s.T = [q for q in sorted(s.g) if q >= "1988Q2" and q in FC and nxt(q, 4) in s.g and nxt(q, 4) < qn]; s.S = np.array([[s.cum(q, h) for h in range(1, 5)] for q in s.T]); s.X = np.array([s.x(q) for q in s.T])
    def seas(s, t):
        """最近五年的同季平均季增，扣掉平均。只用 t 以前的資料。"""
        if t not in s.sc:
            d = {}
            for i in range(20): q = qp(t, i); d.setdefault(int(q[5]), []).append(s.g[q] - s.g[qp(q)])
            m = {k: np.mean(v) for k, v in d.items()}; a = np.mean(list(m.values())); s.sc[t] = {k: v - a for k, v in m.items()}
        return s.sc[t]
    def sea(s, t, h): e = s.seas(t); return sum(e[int(nxt(t, j)[5])] for j in range(1, h + 1))
    def cum(s, t, h): return (s.g[nxt(t, h)] - s.g[t] - s.sea(t, h)) * 100
    def x(s, q, fc=None): return [1., min(s.y[q], YCAP), s.fc[q] if fc is None else fc]
    def one(s, t, tr, c, fc=None):
        X, S = s.X[tr][:, c], s.S[tr]; b = ols(X, S); return np.array(s.x(t, fc))[c] @ b + (S - X @ b)
    def paths(s, t, tr, fc=None):
        """九組合併。每組各取 60 條路徑，權重才會相同。"""
        o = []
        for w in WINS:
            for c in COLS: P = s.one(t, tr[-w:], c, fc); o.append(P[np.linspace(0, len(P) - 1, 60).round().astype(int)])
        return np.concatenate(o)
    def yoy(s, t, P, err=(0,)):
        """把累計成長路徑換成四季年增率與下一個完整四季的平均。err 是起點估計誤差（%）。"""
        o = []
        for e in err:
            L = {q: s.g[q] + (e / 100 if q == t else 0) for q in (qp(t, i) for i in range(8))}
            for p in P:
                for h in range(1, 5): L[nxt(t, h)] = L[t] + s.sea(t, h) + p[h - 1] / 100
                o.append([(np.exp(L[nxt(t, h)] - L[qp(t, 4 - h)]) - 1) * 100 for h in range(1, 5)] + [(sum(np.exp(L[nxt(t, h)]) for h in range(1, 5)) / sum(np.exp(L[qp(t, i)]) for i in range(4)) - 1) * 100])
        return np.array(o)

def main():
    N = json.load(open("data/gdp.json", encoding="utf-8")); F = json.load(open("data/finance.json", encoding="utf-8")); G = dict(load("gdpexp")["實質值｜GDP"]); qn = N["q"]; G[qn] = G[qp(qn, 4)] * (1 + N["est"] / 100)
    _, live, pub, last = conditions(); FQ = {}
    for q in G:
        v = [live[m] for m in qm(q) if m in live]
        if v: FQ[q] = float(np.mean(v))
    M = GDP(G, FQ, qn); n = len(M.T); all_ = list(range(n)); err = np.array([-1.28, -.52, 0, .52, 1.28]) * N["band"] / 1.036; now = M.yoy(qn, M.paths(qn, all_), err); Q = np.quantile(now, TA, axis=0); hs = [nxt(qn, h) for h in range(1, 5)]; Y = int(hs[-1][:4]); full = hs[0][5] == "1"
    # 樣本外：每季只用當時已知的結果
    R, U, A, H = [], [], [], []
    for i, q in enumerate(M.T):
        tr = [j for j in range(n) if nxt(M.T[j], 4) <= q]
        if q < OOS: continue
        act = M.yoy(q, M.S[[i]])[0]; p = np.quantile(M.yoy(q, M.paths(q, tr)), TA, axis=0); u = np.quantile(M.yoy(q, M.S[tr[-80:]]), TA, axis=0); R.append([pin(act[h], p[:, h]).sum() for h in range(5)]); U.append([pin(act[h], u[:, h]).sum() for h in range(5)]); A.append([[act[h] < p[k, h] for h in range(5)] for k in range(7)]); H.append((nxt(q, 4), p[1, 3], p[3, 3], p[5, 3], act[3]))
    R, U, A = map(np.array, (R, U, A)); gain = (1 - R.mean(0) / U.mean(0)) * 100; cov = A.mean(0)
    P = lambda f: float(np.mean(f)) * 100; yr = now[:, 4]; q4 = now[:, 3]; neg_ = P((now[:, :4] < 0).any(1)); base = [q for q in M.y if "2005" <= q[:4] <= "2024"]
    each = np.array([np.median(M.yoy(qn, M.one(qn, all_[-w:], c)), 0) for w in WINS for c in COLS]); boom = [np.expm1(M.S[i, 3] / 100) * 100 for i, q in enumerate(M.T) if M.y[q] > 7.5]
    sc = []
    for t, v in (("現在", None), ("金融情勢回到平常", 0.), ("再緊一個標準差", min(2., FQ[qn] + 1)), ("像 2008 年底那麼緊", 2.)):
        w = M.yoy(qn, M.paths(qn, all_, v), err); sc.append(dict(n=t, lo=r(np.quantile(w[:, 3], .1)), mid=r(np.median(w[:, 3])), neg=r(P((w[:, :4] < 0).any(1)), 0)))
    inst = [dict(n=x["n"], v=x["g1"], p=r(P(yr < x["g1"]), 0)) for x in F["fc"]["rows"]] if F.get("fc") and full and F["fc"]["year"] == Y else []; med = F["fc"]["med1"] if inst else None
    # CPI
    C = yoy(next(v for k, v in load("cpisp").items() if "即核心物價" in k and "年增" not in k)); I = {m: v for m, v in yoy(load("cpi")["總指數"]).items() if m <= max(C)}; gy = {m: float(np.clip(M.y[q], -4, YCAP)) for q in M.y for m in qm(q)}; im = max(I); MS = [m for m in sorted(I) if m >= "1988-05" and pr(m, -12) in I and m in C and m in gy]; yv = np.array([I[pr(m, -12)] for m in MS]); feats = (((), 240), ((C,), 120), ((gy,), 240))
    if im not in gy: gy[im] = gy[max(gy)]
    def cq(m, tr, fs=feats):
        o = []
        for ks, w in fs: t = tr[-w:]; Z = np.array([[1.] + [k[MS[j]] for k in ks] for j in t]); b = ols(Z, yv[t]); o.append(np.array([1.] + [k[m] for k in ks]) @ b + (yv[t] - Z @ b))
        return o
    g99 = np.linspace(.005, .995, 199); mix = lambda o: np.mean([np.quantile(x, g99) for x in o], 0); cn = mix(cq(im, list(range(len(MS))))); CQ = np.interp(TA, g99, cn); cr, cu, ca, ch = [], [], [], []
    for i, m in enumerate(MS):
        if m < "2004-01": continue
        tr = [j for j in range(len(MS)) if pr(MS[j], -12) <= m]; p = np.interp(TA, g99, mix(cq(m, tr))); u = np.quantile(yv[tr[-240:]], TA); cr.append(pin(yv[i], p).sum()); cu.append(pin(yv[i], u).sum()); ca.append(yv[i] < p); ch.append((pr(m, -12), p[1], p[3], p[5], yv[i]))
    cg = (1 - np.mean(cr) / np.mean(cu)) * 100; cc = np.mean(ca, 0); c2, c3, c1 = P(cn > 2), P(cn > 3), P(cn < 1); cm = pr(im, -12); CT = f"{cm[:4]} 年 {int(cm[5:])} 月"
    # 文字
    wide = Q[5, 3] - Q[1, 3]; yn = f"{Y} 年" if full else "未來四季"; bias = cov[3, 3] * 100
    h1 = f"{yn}成長" + (f"多半落在 {Q[1, 4]:.1f}% 到 {Q[5, 4]:.1f}%") + ("，年底的下檔風險變大" if Q[1, 3] < 1 and Q[1, 0] > Q[1, 3] + 3 else "")
    lead = f"{ql(hs[-1])}的年增率，十次裡有一次會低於 {Q[1, 3]:.1f}%。未來四季出現負成長的機率約 {neg_:.0f}%。CPI 一年後高於 2% 的機率約 {c2:.0f}%。"
    view = [f"{yn} GDP 的中位數是 {Q[3, 4]:.1f}%，八成區間是 {Q[1, 4]:.1f}% 到 {Q[5, 4]:.1f}%。" + (f"機構預測的中位數 {med:.2f}% 落在第 {P(yr < med):.0f} 百分位，" + ("比我們樂觀。" if P(yr < med) > 60 else "比我們保守。" if P(yr < med) < 40 else "和我們接近。") if med else "") + (f"模型過去偏樂觀，實際結果有 {bias:.0f}% 的時候低於中位數。所以我們的判斷是 {Q[2, 4]:.1f}% 到 {Q[3, 4]:.1f}%，看中位數以下。" if bias >= 58 else ""),
            f"年增率會逐季下降：{'、'.join(f'{ql(q)[-3:]} {Q[3, i]:.1f}%' for i, q in enumerate(hs))}。主要是基期墊高。前兩季受 {Y - 1} 年下半年的高水準支撐，下檔風險集中在{ql(hs[-1])[-3:]}，八成區間是 {Q[1, 3]:.1f}% 到 {Q[5, 3]:.1f}%。",
            f"通膨的風險{'偏向上檔' if CQ[5] - CQ[3] > CQ[3] - CQ[1] + .2 else '偏向下檔' if CQ[3] - CQ[1] > CQ[5] - CQ[3] + .2 else '兩邊差不多'}。{CT} CPI 年增率的中位數是 {CQ[3]:.1f}%，高於 3% 的機率約 {c3:.0f}%，低於 1% 的機率約 {c1:.0f}%。" + ("高於 2% 的機率接近一半，所以央行還不能宣布通膨結束，但也沒有連續升息的急迫性。" if 35 <= c2 <= 55 and c3 < 25 else "高於 2% 的機率過半，央行仍有升息壓力。" if c2 > 55 else "通膨多半會回到 2% 以下，央行沒有升息壓力。"),
            f"會改變看法的是金融情勢。如果再緊一個標準差，{ql(hs[-1])}的一成下檔會從 {sc[0]['lo']:.1f}% 降到 {sc[2]['lo']:.1f}%，未來四季出現負成長的機率會從 {sc[0]['neg']:.0f}% 升到 {sc[2]['neg']:.0f}%。金融情勢主要影響最壞的情況，對中位數影響不大。"]
    ch.sort(); bins = np.arange(np.floor(np.quantile(yr, .005)), np.ceil(np.quantile(yr, .995)) + 1); hist = [dict(a=int(a), p=r(P((yr >= a) & (yr < a + 1)), 1)) for a in bins[:-1]]
    run = 0
    for x in reversed(H):
        if x[4] <= x[3]: break
        run += 1
    hq = [q for q in sorted(M.y) if q >= "2019Q1"]; out = dict(updated=dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M"), date=last, q=qn, ql=ql(qn), year=yn, full=full, h1=mn(h1), lead=mn(lead), view=[mn(t) for t in view], con=CON, est=N["est"], fc=r(FQ[qn], 2), ta=TA.tolist(),
        fan=[dict(q=q, v=[r(x) for x in Q[:, i]]) for i, q in enumerate(hs)], yq=[r(x) for x in Q[:, 4]], past=[dict(q=q, v=r((np.exp(M.y[q] / 100) - 1) * 100)) for q in hq], hist=hist, each=dict(q4=[r(each[:, 3].min()), r(each[:, 3].max())], y=[r(each[:, 4].min()), r(each[:, 4].max())], n=len(each)), run=dict(n=run, frm=H[-run][0] if run else None), boom=dict(n=len(boom), med=r(np.median(boom)), min=r(min(boom)), neg=int(sum(x < 0 for x in boom))), neg=r(neg_, 0), low3=r(P(yr < 3), 0), med=med, inst=inst, sc=sc,
        gain=[r(x) for x in gain], cov=[[r(x * 100, 0) for x in row] for row in cov], n=len(R), back=dict(months=[f"{q[:4]}-{int(q[5]) * 3 - 2:02d}" for q, *_ in H], series=dict(lo=[r(x[1]) for x in H], mid=[r(x[2]) for x in H], hi=[r(x[3]) for x in H], act=[r(x[4]) for x in H])),
        cpi=dict(m=im, to=cm, now=r(I[im], 2), v=[r(x, 1) for x in CQ], p2=r(c2, 0), p3=r(c3, 0), p1=r(c1, 0), gain=r(cg), cov=[r(x * 100, 0) for x in cc], back=dict(months=[x[0] for x in ch], series=dict(lo=[r(x[1], 2) for x in ch], mid=[r(x[2], 2) for x in ch], hi=[r(x[3], 2) for x in ch], act=[r(x[4], 2) for x in ch])), inst=F["fc"]["cpi1"] if F.get("fc") else None))
    json.dump(out, open("data/outlook.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    print(h1, lead, *view, sep="\n"); print({k: out[k] for k in out if k not in ("back", "view", "con", "past", "cpi")}); print({k: v for k, v in out["cpi"].items() if k != "back"})

if __name__ == "__main__": main()
