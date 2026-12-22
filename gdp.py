"""台灣 GDPNow：每次有新數據就重估當季實質 GDP 年增率。輸出 data/gdp.json，並把每天的估計記到 db/nowcast.csv。

作法：
  1. 起點是上一季的實質 GDP，加上「過去五年同一季的平均季增率」。
  2. 四個月指標（工業生產、實質出口、實質零售與餐飲、批發）也算「季增率減過去五年同季平均」，用迴歸修正第 1 步。
  3. 當季還沒公布的月份，用去年同月乘上最近兩個月的平均年增率補。
"""
import csv, datetime as dt, json, os, re
import numpy as np
from fetch import TZ
from growth import add, code, load, pr

N, WIN, RIDGE, FIRST = 5, 40, 5.0, "2007Q1"      # 常態年數、估計視窗（季）、收縮強度、第一個可用季
LAG = dict(ip=23, rx=8, ret=23, who=23); GLAG = 30   # 公布落後（下個月第幾天）；GDP 概估在季後第 30 天
NAME = dict(ip="工業生產", rx="實質出口", ret="零售與餐飲（扣物價）", who="批發營業額")
# 官方預測由人工更新，只用來對照。過了 until 就不再顯示
OFFICIAL = dict(q="2026Q4", v=10.42, year=13.28, date="2026-11-27", until="2027-02-10", src="主計總處，Newtalk 報導", url="https://newtalk.tw/news/view/2026-11-27/1074129")

def qm(q): y, k = int(q[:4]), int(q[5]); return [f"{y}-{3*k-2+i:02d}" for i in range(3)]
def qp(q, k=1): t = int(q[:4]) * 4 + int(q[5]) - 1 - k; return f"{t//4}Q{t%4+1}"
def rel(m, lag):
    y, k = int(m[:4]), int(m[5:]); y, k = (y + 1, 1) if k == 12 else (y, k + 1); return dt.date(y, k, 1) + dt.timedelta(days=lag - 1)

def build():
    ip, ex, tp, rt, cp = (load(k) for k in ("ip", "exports", "tprice", "retail", "cpi")); R = code(rt)
    cpi = next(v for k, v in cp.items() if "總指數" in k and "年增" not in k); div = lambda A, B: {m: A[m] / B[m] for m in A if B.get(m)}
    LV = dict(ip=code(ip)["C"], rx=div(ex["總計"], tp["出口物價｜美元｜總指數"]), ret=div(add(R["47_48"], R["56"]), cpi), who=R["45_46"])
    return LV, load("gdpexp")["實質值｜GDP"]

class Model:
    def __init__(s, LV, GL):
        s.LV, s.GL, s.g = LV, GL, {q: np.log(v) for q, v in GL.items()}; s.names = list(LV); s.cache = {}
        s.hist = {k: {q: np.log(sum(S[m] for m in qm(q))) for q in {f"{m[:4]}Q{(int(m[5:])+2)//3}" for m in S} if all(m in S for m in qm(q))} for k, S in LV.items()}
    def norm(s, H, q): return np.mean([H[qp(q, 4*j)] - H[qp(q, 4*j+1)] for j in range(1, N + 1)])
    def lq(s, k, q, asof):
        """asof=None：用資料庫裡現有的全部資料。"""
        S = s.LV[k]; av = [m for m in sorted(S) if m <= qm(q)[2] and (asof is None or rel(m, LAG[k]) <= asof)]; have = set(av); g = np.mean([S[m] / S[pr(m)] for m in av[-2:]])
        v = 0
        for m in qm(q): v += S[m] if m in have else S[pr(m)] * g
        return np.log(v)
    def feat(s, q, asof=0):
        o = []
        for k in s.names:
            H = s.hist[k]; o.append((H[q] if asof == 0 else s.lq(k, q, asof)) - (H[qp(q)] if qp(q) in H else s.lq(k, qp(q), asof)) - s.norm(H, q))
        return np.array(o)
    def fit(s, q):
        if q not in s.cache:
            tr = [p for p in sorted(s.GL) if FIRST <= p < q][-WIN:]; X = np.array([s.feat(p) for p in tr]); y = np.array([s.g[p] - s.g[qp(p)] - s.norm(s.g, p) for p in tr])
            mu, sd = X.mean(0), X.std(0); A = np.c_[np.ones(len(X)), (X - mu) / sd]; P = RIDGE * np.eye(A.shape[1]); P[0, 0] = 0
            s.cache[q] = mu, sd, np.linalg.solve(A.T @ A + P, A.T @ y)
        return s.cache[q]
    def est(s, q, asof=None, parts=False):
        mu, sd, b = s.fit(q); t = b[1:] * (s.feat(q, asof) - mu) / sd; base = s.g[qp(q)] + s.norm(s.g, q) - s.g[qp(q, 4)]; f = lambda x: (np.exp(x) - 1) * 100
        full = f(base + b[0] + t.sum())
        if not parts: return float(full)
        k = (full - f(base)) / (b[0] + t.sum()) if abs(b[0] + t.sum()) > 1e-9 else 100
        return float(full), float(f(base)), dict(zip(s.names, (t * k).tolist())), float(b[0] * k)

def main():
    LV, GL = build(); M = Model(LV, GL); yoy = {q: (GL[q] / GL[qp(q, 4)] - 1) * 100 for q in GL if qp(q, 4) in GL}
    last = max(GL); q = qp(last, -1); now = dt.datetime.now(TZ); today = now.date(); est, base, part, const = M.est(q, None, True)
    qend = rel(qm(q)[2], 1); G0 = rel(qm(last)[2], GLAG)                         # 上一季 GDP 公布後，才算這一季的估計
    # 回測：每一季都只用當時已公布的月份。階段＝距離季底的天數，和今天同一個位置
    ev = [p for p in sorted(GL) if "2012Q1" <= p]; off = (today - qend).days; off = max(-60, min(off, GLAG - 5))
    end = lambda p: rel(qm(p)[2], 1); st = {"now": off, "final": 25}; B = {k: [M.est(p, end(p) + dt.timedelta(days=d)) for p in ev] for k, d in st.items()}
    act = [yoy[p] for p in ev]; rw = [yoy[qp(p)] for p in ev]; sn = [(np.exp(M.g[qp(p)] + M.norm(M.g, p) - M.g[qp(p, 4)]) - 1) * 100 for p in ev]
    rm = lambda a, c=lambda p: True: float(np.sqrt(np.mean([(x - y) ** 2 for x, y, p in zip(a, act, ev) if c(p)]))); rec = lambda p: p >= "2023Q1"
    use = [dict(n=n, all=rm(a), pre=rm(a, lambda p: p < "2020Q1"), rec=rm(a, rec)) for n, a in (("本模型（現在這個時點）", B["now"]), ("本模型（公布前一週）", B["final"]), ("直接用上季值", rw), ("只用季節常態", sn))]
    err = sorted(abs(x - y) for x, y, p in zip(B["now"], act, ev) if p >= "2019Q1"); band = float(np.quantile(err, .7))
    # 估計值的變化：依公布時程重建。每個公布日歸因給當天公布的指標
    ds = sorted({rel(m, LAG[k]) for k in LV for m in qm(q) + qm(last) if m in LV[k]} - {d for d in ()}); ds = [d for d in ds if G0 < d <= today]
    path = [dict(d=str(G0), v=M.est(q, G0), why="上一季 GDP 公布")]
    for d in ds:
        ks = [(k, m) for k in LV for m in LV[k] if rel(m, LAG[k]) == d]; v = M.est(q, d); path.append(dict(d=str(d), v=v, why="、".join(f"{int(m[5:])} 月{NAME[k]}" for k, m in ks)))
    if abs(path[-1]["v"] - est) > .005: path.append(dict(d=str(today), v=est, why="提早公布或修正的數據"))
    for a, b in zip(path, path[1:]): b["dv"] = b["v"] - a["v"]
    yq = [f"{q[:4]}Q{i}" for i in range(1, 5)]; prev = sum(GL[qp(x, 4)] for x in yq); full = None
    if all(x in GL or x == q for x in yq): full = (sum(GL.get(x, GL[qp(q, 4)] * (1 + est / 100)) for x in yq) / prev - 1) * 100
    # 每日紀錄：只增不改，之後用來檢查真正的即時表現
    f = "db/nowcast.csv"; log = list(csv.reader(open(f, encoding="utf-8")))[1:] if os.path.exists(f) else []
    log = [r for r in log if r[0] != str(today)] + [[str(today), q, f"{est:.3f}"]]
    with open(f, "w", encoding="utf-8", newline="") as h: w = csv.writer(h, lineterminator="\n"); w.writerow(["date", "quarter", "estimate"]); w.writerows(log)
    done = {}
    for d, p, v in log:
        if p in yoy: done[p] = dict(q=p, d=d, est=float(v), act=yoy[p])
    miss = {NAME[k]: [int(m[5:]) for m in qm(q) if m not in LV[k]] for k in LV}; got = sum(3 - len(v) for v in miss.values())
    of = OFFICIAL if OFFICIAL["q"] == q and str(today) < OFFICIAL["until"] else None; hi = max(part, key=lambda k: part[k]); lo = min(part, key=lambda k: part[k])
    ql = lambda p: f"{p[:4]} 年第{'一二三四'[int(p[5])-1]}季"; lt = yoy[last]
    h1 = f"第{'一二三四'[int(q[5])-1]}季 GDP 估計年增 {est:.1f}%" + (f"，{'高於' if est - of['v'] > .5 else '低於' if est - of['v'] < -.5 else '接近'}官方預測" if of else f"，比上季{'快' if est > lt + .3 else '慢' if est < lt - .3 else '差不多'}")
    lead = f"上季是 {lt:.2f}%。七成區間是 {est-band:.1f}% 至 {est+band:.1f}%，依過去的誤差計算。" + (f"主計總處在 {int(of['date'][5:7])} 月 {int(of['date'][8:])} 日的預測是 {of['v']:.2f}%。" if of else "")
    view = [f"只看季節常態，{ql(q)}的成長率是 {base:.1f}%。四個月指標把估計推到 {est:.1f}%。推力最大的是{NAME[hi]}（{part[hi]:+.1f} 個百分點）" + (f"，拖累的是{NAME[lo]}（{part[lo]:+.1f} 個百分點）。" if part[lo] < -.05 else "。")]
    if of:
        d = est - of["v"]
        view.append((f"我們判斷第{'一二三四'[int(q[5])-1]}季會{'高於' if d > 0 else '低於'}官方的 {of['v']:.2f}%。" + ("官方預測遠在七成區間之外，信心中等偏高。" if abs(d) > 1.5 * band else "官方預測剛好落在七成區間之外，信心中等。" if abs(d) > band else f"但官方預測仍在七成區間內，信心只有中等。") if abs(d) > .5 else "我們的估計和官方接近，沒有不同看法。") + (f"照這個估計，{q[:4]} 年全年成長 {full:.1f}%，官方是 {of['year']:.2f}%。" if full and q[5] == "4" else "") + (f"成長率比上季低，主因是去年同季基期高（{yoy[qp(q,4)]:.1f}%），不代表景氣反轉。" if est < lt - .3 and yoy[qp(q, 4)] > yoy[qp(last, 4)] + 1 else ""))
    else: view.append(f"我們判斷這一季成長{'加快' if est > lt + .3 else '放慢' if est < lt - .3 else '持平'}。" + (f"照這個估計，{q[:4]} 年全年成長 {full:.1f}%。" if full else ""))
    # 敏感度：還沒公布的月份，年增率比目前假設差一個「常見的意外幅度」時，估計會變多少
    def surprise(k):
        Y = {m: LV[k][m] / LV[k][pr(m)] for m in LV[k] if LV[k].get(pr(m))}; e = [abs(Y[m] - (Y[pr(m, 1)] + Y[pr(m, 2)]) / 2) for m in Y if m >= "2012-01" and pr(m, 2) in Y and m[5:] not in ("01", "02", "03")]; return float(np.quantile(e, .7))
    def shock(k):
        S = LV[k]; av = sorted(S)[-2:]; g = np.mean([S[m] / S[pr(m)] for m in av]); L2 = dict(LV); L2[k] = {**S, **{m: S[pr(m)] * (g - surprise(k)) for m in qm(q) if m not in S}}
        return Model(L2, GL).est(q) - est
    sens = {k: shock(k) for k in LV if any(m not in LV[k] for m in qm(q))}; big = min(sens, key=sens.get) if sens else None
    nxt = [(rel(m, LAG[k]), NAME[k], int(m[5:])) for k in LV for m in qm(q) if m not in LV[k]]; up = [x for x in nxt if x[0] == max(today + dt.timedelta(days=1), min(nxt)[0])] if nxt else []; nd = min(nxt)[0] if nxt else None
    view.append((f"還缺 {len(nxt)} 筆月資料。下一次更新大約在 {max(nd, today).month} 月 {max(nd, today).day} 日，有 {'、'.join(f'{m} 月{n}' for d, n, m in nxt if d == nd)}。" if nxt else "這一季的月資料已經到齊。") + (f"影響最大的是{NAME[big]}：還沒公布的月份，年增率如果都比假設低 {surprise(big)*100:.0f} 個百分點，估計會下修約 {abs(sens[big]):.1f} 個百分點。" if big else "") + f"GDP 概估預計在季後約 30 天公布，到時會直接檢查這個估計準不準。")
    r = lambda v: None if v is None else round(float(v), 3); mn = lambda t: re.sub(r"-(?=\d)", "−", t)
    si = ev.index("2019Q1"); mq = lambda p: qm(p)[0]
    out = dict(updated=now.strftime("%Y-%m-%d %H:%M"), q=q, ql=ql(q), last=last, h1=mn(h1), lead=mn(lead), view=[mn(t) for t in view], est=r(est), lo=r(est - band), hi=r(est + band), band=r(band), prev=r(lt), base=r(base), const=r(const), part=[dict(n=NAME[k], v=r(v)) for k, v in sorted(part.items(), key=lambda x: -x[1])], full=r(full), official=of,
        path=[dict(d=p["d"], v=r(p["v"]), dv=r(p.get("dv")), why=p["why"]) for p in path], got=got, total=12, miss=miss, sens=[dict(n=NAME[k], s=r(surprise(k) * 100), v=r(v)) for k, v in sorted(sens.items(), key=lambda x: x[1])],
        bt=dict(months=[mq(p) for p in ev[si:]], series=dict(act=[r(x) for x in act[si:]], now=[r(x) for x in B["now"][si:]], final=[r(x) for x in B["final"][si:]])), use=[{k: (v if k == "n" else r(v)) for k, v in u.items()} for u in use], ne=len(ev), log=[dict(q=x["q"], d=x["d"], est=r(x["est"]), act=r(x["act"])) for x in done.values()],
        spark=dict(months=[mq(p) for p in sorted(yoy)[-16:]], gdp=[r(yoy[p]) for p in sorted(yoy)[-16:]]))
    json.dump(out, open("data/gdp.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    print(q, h1); print(lead); print(*view, sep="\n"); print({k: out[k] for k in ("part", "const", "band", "full", "path", "use", "miss")}, off)

if __name__ == "__main__": main()
