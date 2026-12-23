"""候選模型的後台記錄。每天用同一批資料，把線上版和候選版的估計並排存進 db/shadow.csv。網站不讀這個檔。

python3 shadow.py          記下今天的估計（同一天只記一次）
python3 shadow.py score    已經有答案的月份與季，比較兩個版本的誤差
"""
import csv, datetime as dt, json, os, sys
import numpy as np
from fetch import TZ
from growth import load
sys.path.insert(0, "shadow")
import cpi_v2, gdp_lab, gdp_v2, lab

FN = "db/shadow.csv"

def store():
    S = lab.Store.__new__(lab.Store); S.G = {}; ok = lambda n: "年增率" not in n
    for g, ks in dict(cpi=("cpi", "cpisp"), price=("upprice", "tprice"), wage=("wages",), oil=("oil",), farm=("produce",), fx=("fx",)).items():
        S.G[g] = {n: sorted((p, v) for p, v in x.items() if p >= "1999" or g not in ("cpi", "price", "wage")) for k in ks for n, x in load(k).items() if ok(n)}
    S.K = {g: {n: [p for p, _ in x] for n, x in G.items()} for g, G in S.G.items()}; S.truth = dict(S.G["cpi"]["總指數"]); return S

def gdp_view(q):
    """資料庫裡現有的全部資料，月資料到這一季為止，GDP 到上一季為止。"""
    end = gdp_lab.qm(q)[2]; S = {k: load(k) for k in ("ip", "exports", "imports", "orders", "retail", "tprice", "upprice", "cpi")}; cut = lambda *ks: {n: {m: v for m, v in x.items() if "2000-01" <= m <= end} for k in ks for n, x in S[k].items() if "年增" not in n}
    G = {n.replace("實質值｜", ""): {p: v for p, v in x.items() if "2000Q1" <= p < q} for n, x in load("gdpexp").items() if n.startswith("實質值｜")}
    return gdp_lab.View(q, dt.datetime.now(TZ).strftime("%Y-%m-%d"), 0, gdp=G, price=cut("tprice", "upprice"), **{k: cut(k) for k in ("ip", "exports", "imports", "orders", "retail", "cpi")})

def rows(): return list(csv.DictReader(open(FN, encoding="utf-8"))) if os.path.exists(FN) else []

def cpi(now):
    S = store(); today = now.strftime("%Y-%m-%d"); m = lab.pr(max(S.truth), -1); u = 31 if today[:7] > m else now.day; live = json.load(open("data/cpinow.json", encoding="utf-8"))
    if live["month"] != m: raise ValueError("線上版的月份和資料庫不同")
    return m, live["est"], (S.truth[lab.pr(m)] * np.exp(cpi_v2.predict(S.view(m, u)) / 100) / S.truth[lab.pr(m, 12)] - 1) * 100

def gdp(now):
    live = json.load(open("data/gdp.json", encoding="utf-8")); q = gdp_lab.qp(max(load("gdpexp")["實質值｜GDP"]), -1)
    if live["q"] != q: raise ValueError("線上版的季別和資料庫不同")
    return q, live["est"], gdp_v2.predict(gdp_view(q))

def main():
    now = dt.datetime.now(TZ); today = now.strftime("%Y-%m-%d"); R = rows()
    for k, f in (("cpi", cpi), ("gdp", gdp)):
        try: t, a, b = f(now)
        except Exception as e: print(f"::warning::後台記錄 {k} 今天不記：{e}"); continue
        R = [r for r in R if not (r["date"] == today and r["item"] == k)] + [dict(date=today, item=k, target=t, live=f"{a:.3f}", new=f"{b:.3f}")]; print(f"後台記錄 {k} {t}：線上 {a:.2f}%，候選 {b:.2f}%")
    w = csv.DictWriter(open(FN, "w", encoding="utf-8", newline=""), ["date", "item", "target", "live", "new"], lineterminator="\n"); w.writeheader(); w.writerows(R)

def score():
    C, G = dict(load("cpi")["總指數"]), load("gdpexp")["實質值｜GDP"]; ans = dict(cpi=lambda t: (C[t] / C[lab.pr(t, 12)] - 1) * 100 if t in C else None, gdp=lambda t: (G[t] / G[gdp_lab.qp(t, 4)] - 1) * 100 if t in G else None)
    for k in ans:
        R = [r for r in rows() if r["item"] == k and ans[k](r["target"]) is not None]; ts = sorted({r["target"] for r in R})
        if not ts: print(k, "還沒有可以對答案的期別"); continue
        E = {c: [np.sqrt(np.mean([(float(r[c]) - ans[k](t)) ** 2 for r in R if r["target"] == t])) for t in ts] for c in ("live", "new")}
        for i, t in enumerate(ts): print(k, t, f"實際 {ans[k](t):.2f}%", *(f"{c} 誤差 {E[c][i]:.3f}" for c in E))
        print(k, f"共 {len(ts)} 期，均方根誤差：", {c: round(float(np.sqrt(np.mean(np.square(v)))), 3) for c, v in E.items()})

if __name__ == "__main__": score() if sys.argv[1:] == ["score"] else main()
