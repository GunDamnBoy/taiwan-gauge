"""候選模型的後台記錄。每天用同一批資料，把線上版和候選版的估計並排存進 db/shadow.csv。網站不讀這個檔。

python3 shadow.py          記下今天的估計（同一天只記一次）
python3 shadow.py score    已經有答案的月份，比較兩個版本的誤差
"""
import csv, datetime as dt, json, os, sys
import numpy as np
from fetch import TZ
from growth import load
sys.path.insert(0, "shadow")
import cpi_v2, lab

FN = "db/shadow.csv"

def store():
    S = lab.Store.__new__(lab.Store); S.G = {}; ok = lambda n: "年增率" not in n
    for g, ks in dict(cpi=("cpi", "cpisp"), price=("upprice", "tprice"), wage=("wages",), oil=("oil",), farm=("produce",), fx=("fx",)).items():
        S.G[g] = {n: sorted((p, v) for p, v in x.items() if p >= "1999" or g not in ("cpi", "price", "wage")) for k in ks for n, x in load(k).items() if ok(n)}
    S.K = {g: {n: [p for p, _ in x] for n, x in G.items()} for g, G in S.G.items()}; S.truth = dict(S.G["cpi"]["總指數"]); return S

def rows(): return list(csv.DictReader(open(FN, encoding="utf-8"))) if os.path.exists(FN) else []

def main():
    S = store(); now = dt.datetime.now(TZ); today = now.strftime("%Y-%m-%d"); m = lab.pr(max(S.truth), -1); u = 31 if today[:7] > m else now.day
    live = json.load(open("data/cpinow.json", encoding="utf-8"))
    if live["month"] != m: raise SystemExit("線上版的月份和資料庫不同，今天不記")
    est = (S.truth[lab.pr(m)] * np.exp(cpi_v2.predict(S.view(m, u)) / 100) / S.truth[lab.pr(m, 12)] - 1) * 100; R = [r for r in rows() if not (r["date"] == today and r["item"] == "cpi")]
    R.append(dict(date=today, item="cpi", target=m, live=f"{live['est']:.3f}", new=f"{est:.3f}")); w = csv.DictWriter(open(FN, "w", encoding="utf-8", newline=""), ["date", "item", "target", "live", "new"], lineterminator="\n"); w.writeheader(); w.writerows(R)
    print(f"後台記錄 CPI {m}：線上 {live['est']:.2f}%，候選 {est:.2f}%")

def score():
    S = store(); R = [r for r in rows() if r["target"] in S.truth]; ts = sorted({r["target"] for r in R}); E = {k: [np.sqrt(np.mean([(float(r[k]) - S.yoy(t)) ** 2 for r in R if r["target"] == t])) for t in ts] for k in ("live", "new")}
    if not ts: print("還沒有可以對答案的月份"); return
    for i, t in enumerate(ts): print(t, f"實際 {S.yoy(t):.2f}%", *(f"{k} 誤差 {E[k][i]:.3f}" for k in E))
    print(f"共 {len(ts)} 個月，均方根誤差：", {k: round(float(np.sqrt(np.mean(np.square(v)))), 3) for k, v in E.items()})

if __name__ == "__main__": score() if sys.argv[1:] == ["score"] else main()
