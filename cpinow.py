"""CPI 即時預測：官方公布前，用每天的油價與菜價估當月 CPI 年增率。輸出 data/cpinow.json，每日估計存 db/cpinow.csv（只增不改）。

總指數拆成核心、能源、蔬菜、水果四塊，各自估月變動，再用最近三年的隱含權數加總。
"""
import csv, datetime as dt, json, os, re
import numpy as np
from fetch import TZ
from growth import load, pr, yoy

CNY = {2005: "02-09", 2006: "01-29", 2007: "02-18", 2008: "02-07", 2009: "01-26", 2010: "02-14", 2011: "02-03", 2012: "01-23", 2013: "02-10", 2014: "01-31", 2015: "02-19", 2016: "02-08", 2017: "01-28", 2018: "02-16", 2019: "02-05",
       2020: "01-25", 2021: "02-12", 2022: "02-01", 2023: "01-22", 2024: "02-10", 2025: "01-29", 2026: "02-17", 2027: "02-06", 2028: "01-26", 2029: "02-13", 2030: "02-03"}
START = "2015-01"
r = lambda x, n=2: None if x is None or x != x else round(float(x), n)
mn = lambda t: re.sub(r"-(?=\d)", "−", t)
zh = lambda m: f"{int(m[5:])} 月"
nd = lambda m: (dt.date(int(m[:4]) + int(m[5:]) // 12, int(m[5:]) % 12 + 1, 1) - dt.date(int(m[:4]), int(m[5:]), 1)).days
prev = lambda m, n: [pr(m, j) for j in range(n, 0, -1)]
def dum(m): v = np.zeros(12); v[int(m[5:]) - 1] = 1; return v
def ridge(X, y, l): return np.linalg.solve(X.T @ X + np.diag(l), X.T @ y)
def cny(m):
    """春節前後 15 天有多少比例落在這個月。"""
    y = int(m[:4]); c = dt.date.fromisoformat(f"{y}-{CNY[y]}") if y in CNY else None
    return sum((c + dt.timedelta(i)).isoformat()[:7] == m for i in range(-7, 8)) / 15 if c else 0.

class Now:
    def __init__(s):
        C, SP = load("cpi"), load("cpisp"); s.T = C["總指數"]; s.core = next(v for k, v in SP.items() if "即核心物價" in k and "年增" not in k); s.S = dict(T=s.T, core=s.core, en=next(v for k, v in SP.items() if k.startswith("能源") and "年增" not in k), vg=C["7.蔬菜"], fr=C["9.水果"], oil=C["2.油料費"], el=C["(3)電費"], gs=C["(1)燃氣"])
        cut = min(max(v) for v in s.S.values())      # 總指數、核心與能源來自不同檔案，更新時間可能差一點，以都有的月份為準
        s.S = {k: {m: x for m, x in v.items() if m <= cut} for k, v in s.S.items()}; s.T, s.core = s.S["T"], s.S["core"]
        s.D = {k: {m: np.log(S[m] / S[pr(m, 1)]) * 100 for m in S if m >= "1999" and pr(m, 1) in S} for k, S in s.S.items()}; s.oil = load("oil")["95 無鉛汽油"]; s.W = load("produce"); s.mean = {}
        for k, n in (("vg", "蔬菜"), ("fr", "水果")):
            g = {}
            for d, v in s.W[n].items(): g.setdefault(d[:7], []).append((int(d[8:]), v))
            s.mean[k] = g
    def price(s, k, m, u=31): v = [x for d, x in s.mean[k].get(m, []) if d <= u]; return float(np.mean(v)) if v else None
    def oilavg(s, m, u=31):
        ds = sorted(d for d in s.oil if d <= f"{m}-{min(u, nd(m)):02d}"); return float(np.mean([s.oil[max(d for d in ds if d <= f"{m}-{i:02d}")] for i in range(1, nd(m) + 1)]))
    def f_core(s, m, last):
        H = [x for x in prev(pr(last, -1), 96) if x in s.D["core"]]; X = np.array([np.r_[dum(x), cny(x) - cny(pr(x, 1))] for x in H]); y = np.array([s.D["core"][x] for x in H]); mu = y.mean(); b = ridge(X, y - mu, np.r_[np.ones(12), .05]); e = y - mu - X @ b
        return mu + np.r_[dum(m), cny(m) - cny(pr(m, 1))] @ b + .5 * e[-12:].mean()
    def f_en(s, m, u, last):
        H = prev(pr(last, -1), 60); b = np.linalg.lstsq(np.array([[s.D[k][x] for k in ("oil", "el", "gs")] for x in H]), np.array([s.D["en"][x] for x in H]), rcond=None)[0]
        return b[0] * np.log(s.oilavg(m, u) / s.oilavg(pr(m, 1))) * 100 + b[1] * (s.D["el"].get(pr(m, 12), 0) if m[5:] in ("06", "10") else 0), b[0]
    def f_ag(s, k, m, u, last, use=True):
        H = [x for x in prev(pr(last, -1), 72) if x >= "2011-03"]; y = np.array([s.D[k][x] for x in H]); w = lambda x, q=31: np.log(s.price(k, x, q) / s.price(k, pr(x, 1))) * 100
        if not use or s.price(k, m, u) is None: return dum(m) @ ridge(np.array([dum(x) for x in H]), y, np.ones(12) * 2)
        return np.r_[dum(m), w(m, u), w(pr(m, 1))] @ ridge(np.array([np.r_[dum(x), w(x), w(pr(x, 1))] for x in H]), y, np.r_[np.ones(12) * 3, 0, 0])
    def weights(s, last): H = prev(pr(last, -1), 36); return np.linalg.lstsq(np.array([[s.D[k][x] for k in ("core", "en", "vg", "fr")] for x in H]), np.array([s.D["T"][x] for x in H]), rcond=None)[0]
    def step(s, m, u=31, last=None, use=True):
        last = last or pr(m, 1); p = np.array([s.f_core(m, last), s.f_en(m, u, last)[0], s.f_ag("vg", m, u, last, use), s.f_ag("fr", m, u, last, use)]); w = s.weights(last); return float(w @ p), p, w
    def yy(s, m, g, base=None): return ((base or s.T[pr(m, 1)]) * np.exp(g / 100) / s.T[pr(m, 12)] - 1) * 100

def main():
    N = Now(); yo, yc = yoy(N.T), yoy(N.core); L = max(N.T); m = pr(L, -1); m2 = pr(L, -2); now = dt.datetime.now(TZ); today = now.strftime("%Y-%m-%d"); u = 31 if today[:7] > m else now.day; have = [d for d, _ in N.mean["vg"].get(m, []) if d <= u]
    g, p, w = N.step(m, u); est = N.yy(m, g); lvl = N.T[L] * np.exp(g / 100); g2, p2, _ = N.step(m2, now.day if today[:7] == m2 else 31, L); est2 = N.yy(m2, g2, lvl); ec = (N.core[L] * np.exp(p[0] / 100) / N.core[pr(m, 12)] - 1) * 100
    MS = [x for x in sorted(N.T) if x >= START]; act = np.array([yo[x] for x in MS]); B = {k: np.array([N.yy(x, N.step(x, q, use=us)[0]) for x in MS]) for k, q, us in (("d10", 10, True), ("d20", 20, True), ("end", 31, True), ("no", 31, False))}; B["same"] = np.array([yo[pr(x, 1)] for x in MS])
    def sea(x): H = prev(x, 96); y = np.array([N.D["T"][q] for q in H]); return y.mean() + dum(x) @ ridge(np.array([dum(q) for q in H]), y - y.mean(), np.ones(12))
    B["sea"] = np.array([N.yy(x, sea(x)) for x in MS]); rm = lambda e: float(np.sqrt((e ** 2).mean())); rec = np.array([x >= "2022" for x in MS]); E = {k: [r(rm(v - act), 2), r(rm((v - act)[rec]), 2)] for k, v in B.items()}; stage = "end" if u >= 28 else "d20" if u >= 15 else "d10"; er = B[stage] - act; band = float(np.quantile(abs(er), .8))
    e2 = []
    for i, x in enumerate(MS[1:], 1): l = pr(x, 2); a = N.step(pr(x, 1), 20)[0]; e2.append(N.yy(x, N.step(x, 31, l, False)[0], N.T[l] * np.exp(a / 100)) - yo[x])
    band2 = float(np.quantile(abs(np.array(e2)), .8)); ecore = float(np.quantile(abs(np.array([(N.core[pr(x, 1)] * np.exp(N.f_core(x, pr(x, 1)) / 100) / N.core[pr(x, 12)] - 1) * 100 - yc[x] for x in MS])), .8)); hit = np.mean(np.sign(B[stage] - B["same"]) == np.sign(act - B["same"])) * 100
    # 為什麼和上個月不同：各塊的月變動，減去去年同月已經發生的
    ago = np.array([N.D[k][pr(m, 12)] for k in ("core", "en", "vg", "fr")]); NM = ("核心（扣蔬果與能源）", "能源", "蔬菜", "水果"); part = [dict(n=n, mom=r(p[i]), c=r(w[i] * p[i]), y=r(w[i] * (p[i] - ago[i])), w=r(w[i] * 100, 1)) for i, n in enumerate(NM)]
    pv, pf = (dict(now=r(N.price(k, m, u), 1), last=r(N.price(k, L), 1), ago=r(N.price(k, pr(m, 12)), 1)) for k in ("vg", "fr")); po = sorted(N.oil); o1 = N.oil[po[-1]]; fz = po[-1]
    for d in reversed(po):
        if N.oil[d] != o1: break
        fz = d
    oilw = w[1] * N.f_en(m, u, L)[1]; one = oilw * np.log((o1 + 1) / o1) * 100; oy = (N.oilavg(m, u) / N.oilavg(pr(m, 12)) - 1) * 100
    yr = m[:4]; idx = {**N.T, m: lvl}; full = np.mean([idx[f"{yr}-{k:02d}"] for k in range(1, 13)]) / np.mean([N.T[f"{int(yr) - 1}-{k:02d}"] for k in range(1, 13)]) * 100 - 100 if m[5:] == "12" else None
    # 每日存檔
    fn = "db/cpinow.csv"; old = list(csv.reader(open(fn, encoding="utf-8"))) if os.path.exists(fn) else [["date", "month", "est"]]
    if not any(x[0] == today and x[1] == m for x in old[1:]): old.append([today, m, f"{est:.3f}"]); csv.writer(open(fn, "w", encoding="utf-8", newline=""), lineterminator="\n").writerows(old)
    path = [dict(d=x[0], v=float(x[2])) for x in old[1:] if x[1] == m]
    sim = [dict(d=q, v=r(N.yy(m, N.step(m, q)[0]))) for q in (5, 10, 15, 20, 25, 30) if q <= max(have, default=0)]          # 用當時已有的價格重算，不是當時真的發布過
    dv = est - yo[L]; big = max(part, key=lambda x: abs(x["y"])); tv = (pv["now"] / pv["last"] - 1) * 100 if pv["now"] else 0
    h1 = f"{zh(m)} CPI 年增率估計 {est:.1f}%，" + ("和上個月差不多" if abs(dv) < .1 else f"比上個月{'低' if dv < 0 else '高'}")
    lead = f"八成區間 {est - band:.1f}% 到 {est + band:.1f}%。{zh(L)}實際是 {yo[L]:.2f}%。"
    sg = lambda v: f"{'+' if v >= 0 else '-'}{abs(v):.2f}"; P = lambda t: float(np.mean(est - er < t)) * 100; plow, p2 = P(yo[L]), P(2.); vy = part[2]["y"]
    view = [f"年增率估計比 {zh(L)}{'低' if dv < 0 else '高'} {abs(dv):.2f} 個百分點。拆開看：核心 {sg(part[0]['y'])}、能源 {sg(part[1]['y'])}、蔬菜 {sg(vy)}、水果 {sg(part[3]['y'])}。" + (f"北農菜價這個月{'跌' if tv < 0 else '漲'}了 {abs(tv):.0f}%，但去年同月也有類似變化，所以對年增率幾乎沒有影響。" if pv["now"] and abs(tv) >= 10 and abs(vy) < .04 else f"北農菜價這個月{'跌' if tv < 0 else '漲'}了 {abs(tv):.0f}%。" if pv["now"] else f"{zh(m)}還沒有批發價，蔬果暫用過去同月的平均。") + f"實際值低於 {zh(L)}的機率約 {plow:.0f}%，低於 2% 的機率約 {p2:.0f}%。",
            f"核心通膨估計 {ec:.1f}%，{zh(L)}是 {yc[L]:.1f}%。" + ("差距小於模型誤差，還不能說核心在降溫。央行看重核心，所以單月下降不足以改變升息方向。" if yc[L] - ecore < ec < yc[L] else "差距小於模型誤差，還不能說核心在升溫。" if yc[L] <= ec < yc[L] + ecore else "核心明顯降溫，央行升息的壓力會變小。" if ec < yc[L] else "核心明顯升溫，央行升息的壓力會變大。"),
            f"油價是接下來的上檔風險。95 無鉛從 {int(fz[5:7])} 月 {int(fz[8:])} 日起固定在 {o1:.1f} 元，比去年同月高 {oy:.0f}%。每調漲 1 元，CPI 會多 {one:.2f} 個百分點。" if (dt.date.fromisoformat(today) - dt.date.fromisoformat(fz)).days >= 42 and oy > 5 else f"95 無鉛目前 {o1:.1f} 元，月均比去年同月{'高' if oy >= 0 else '低'} {abs(oy):.0f}%。每調漲 1 元，CPI 會多 {one:.2f} 個百分點。",
            f"{zh(m2)}初估 {est2:.1f}%，但誤差約 ±{band2:.1f} 個百分點，參考性低。" + (f"今年春節在 {int(CNY[int(m2[:4])][:2])} 月 {int(CNY[int(m2[:4])][3:])} 日，去年在 {int(CNY[int(m2[:4]) - 1][:2])} 月 {int(CNY[int(m2[:4]) - 1][3:])} 日。1、2 月要合起來看。".replace("今年", f"{m2[:4]} 年").replace("去年", f"{int(m2[:4]) - 1} 年") if m2[5:] in ("01", "02") else "")]
    out = dict(updated=now.strftime("%Y-%m-%d %H:%M"), date=today, month=m, last=L, h1=h1, lead=lead, view=[mn(t) for t in view], est=r(est), band=r(band), prev=r(yo[L]), mom=r(g), core=r(ec), core_prev=r(yc[L]), core_band=r(ecore), next=dict(month=m2, est=r(est2), band=r(band2)), full=r(full), part=part, base=r(N.D["T"][pr(m, 12)]), veg=pv, fruit=pf, oil=dict(now=o1, since=fz, yoy=r(oy, 0), one=r(one)), days=max(have, default=0), days_in=nd(m), err=E, hit=r(hit, 0), plow=r(plow, 0), p2=r(p2, 0), stage=stage, n=len(MS), path=path, sim=sim,
        back=dict(months=MS, series=dict(act=[r(x) for x in act], est=[r(x) for x in B["d20"]])))
    json.dump(out, open("data/cpinow.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    print(h1, lead, *view, sep="\n"); print({k: out[k] for k in out if k not in ("back", "view")})

if __name__ == "__main__": main()
