"""高頻：混頻景氣指數（每週格點、每天更新）、因子版 GDP 預估、純高頻指數的檢查。輸出 data/daily.json。

混頻指數參考費城聯準銀行的 ADS 與紐約聯準銀行的 Staff Nowcast：一個看不見的景氣狀態，
由季、月、週資料共同估計。每筆資料放在它所屬期間的最後一週，沒有資料的週就跳過。
"""
import datetime as dt, json
import numpy as np
from fetch import TZ
from gdp import build, qm, qp
from growth import load, pr, yoy
from page import bars, emit, line, q2m, qn, r, table

START = dt.date(2008, 1, 6)
HF = ["加權指數", "臺北捷運運量", "尖峰用電"]      # 不進指數：股市每週一筆會壓過其他資料，指數會變成股價年增率
LAG = {"製造業生產": 23, "實質出口": 8, "零售與餐飲": 23, "批發": 23, "受僱員工": 45, "失業率（反向）": 23, "失業給付（反向）": 40, "貨櫃量": 25, "製造業 PMI": 2, "加權指數": 0, "臺北捷運運量": 25, "尖峰用電": 2, "GDP": 30}
FQ = {"加權指數": "週", "臺北捷運運量": "週", "尖峰用電": "週", "GDP": "季"}
d0 = dt.date.fromisoformat
def eom(m): y, k = int(m[:4]), int(m[5:7]); return (dt.date(y + k // 12, k % 12 + 1, 1) - dt.timedelta(1))
def wk(d): return (d - START).days // 7

def series():
    """回傳 {名稱: {參考日: 數值}}。月資料的參考日是月底，季資料是季底。"""
    LV, GL = build(); M = {"製造業生產": yoy(LV["ip"]), "實質出口": yoy(LV["rx"]), "零售與餐飲": yoy(LV["ret"]), "批發": yoy(LV["who"]), "受僱員工": yoy(load("wages")["受僱員工｜工業及服務業"]), "貨櫃量": yoy(load("port")["貨櫃量｜國際商港"]), "製造業 PMI": load("pmi")["PMI"]}
    U = load("lfs")["失業率"]; M["失業率（反向）"] = {m: U[pr(m)] - U[m] for m in U if pr(m) in U}; C = load("claims")["初次核付｜失業給付"]; M["失業給付（反向）"] = {m: -v for m, v in yoy(C).items()}
    for k in ("製造業生產", "實質出口", "零售與餐飲", "批發", "貨櫃量", "失業給付（反向）"):       # 春節錯月：一、二月取平均
        S = M[k]
        for y in {m[:4] for m in S}:
            a, b = y + "-01", y + "-02"
            if a in S and b in S: S[a] = S[b] = (S[a] + S[b]) / 2
            elif a in S and b not in S: del S[a]
    D = {k: {eom(m): v for m, v in S.items()} for k, S in M.items()}; D["GDP"] = {eom(qm(q)[2]): (GL[q] / GL[qp(q, 4)] - 1) * 100 for q in GL if qp(q, 4) in GL}
    T = {d0(k): v for k, v in load("twse")["加權指數"].items()}; ds = sorted(T); W = {}
    for d in ds:
        if d.weekday() >= 4 or d == ds[-1]:
            p = [x for x in range(355, 372) if d - dt.timedelta(x) in T]
            if p: W[d] = (T[d] / T[d - dt.timedelta(min(p, key=lambda x: abs(x - 364)))] - 1) * 100
    D["加權指數"] = W
    for k, S in (("臺北捷運運量", load("mrt")["臺北捷運日運量"]), ("尖峰用電", load("power")["尖峰負載"])):
        S = {d0(a): v for a, v in S.items()}; o = {}
        for d in sorted(S):
            if d.weekday() == 6 or d == max(S):
                a = [S.get(d - dt.timedelta(i)) for i in range(28)]; b = [S.get(d - dt.timedelta(364 + i)) for i in range(28)]
                if None not in a and None not in b: o[d] = (sum(a) / sum(b) - 1) * 100
        D[k] = o
    return D

def kf(Z, lam, R, rho, smooth=True):
    """Z：{序列: [(週, 標準化數值)]}。狀態變異數固定為 1。回傳平滑狀態、變異數、相鄰共變異。"""
    T = max(t for S in Z.values() for t, _ in S) + 1; ob = [[] for _ in range(T)]
    for k, S in Z.items():
        for t, y in S:
            if t >= 0: ob[t].append((lam[k], R[k], y))
    q = 1 - rho * rho; a, P = 0., 1.; A = np.zeros(T); V = np.zeros(T); Ap = np.zeros(T); Vp = np.zeros(T)
    for t in range(T):
        if t: a, P = rho * a, rho * rho * P + q
        Ap[t], Vp[t] = a, P
        for l, rr, y in ob[t]: g = P * l / (l * l * P + rr); a += g * (y - l * a); P *= 1 - g * l
        A[t], V[t] = a, P
    if not smooth: return A, V, None
    S, Q, C = A.copy(), V.copy(), np.zeros(T)
    for t in range(T - 2, -1, -1): J = V[t] * rho / Vp[t + 1]; S[t] = A[t] + J * (S[t + 1] - Ap[t + 1]); Q[t] = V[t] + J * J * (Q[t + 1] - Vp[t + 1]); C[t + 1] = J * Q[t + 1]
    return S, Q, C

def em(Z, it=40):
    lam = {k: .7 for k in Z}; R = {k: .5 for k in Z}; rho = .97
    for _ in range(it):
        S, Q, C = kf(Z, lam, R, rho); e2 = S * S + Q
        for k, O in Z.items():
            t = np.array([a for a, _ in O]); y = np.array([b for _, b in O]); lam[k] = float((y @ S[t]) / e2[t].sum()); R[k] = max(float(np.mean((y - lam[k] * S[t]) ** 2 + lam[k] ** 2 * Q[t])), .05)
        rho = float(min(.995, ((S[1:] * S[:-1] + C[1:]).sum()) / e2[:-1].sum()))
    return lam, R, rho

def main():
    D = series(); now = dt.datetime.now(TZ).date(); mu, sd = {}, {}
    for k, S in D.items(): v = np.array([x for d, x in S.items() if d >= START]); mu[k], sd[k] = float(np.median(v)), float(v.std())
    def Zs(asof=None, drop=()): return {k: [(wk(d), (x - mu[k]) / sd[k]) for d, x in sorted(S.items()) if d >= START and (asof is None or d + dt.timedelta(LAG[k]) <= asof)] for k, S in D.items() if k not in drop and k not in HF}
    Z = Zs(); lam, R, rho = em(Z); T = wk(now) + 1; S, Q, _ = kf(Z, lam, R, rho); S = np.r_[S, S[-1] * rho ** np.arange(1, T - len(S) + 1)] if len(S) < T else S; days = [START + dt.timedelta(7 * i + 6) for i in range(len(S))]
    idx = {d.isoformat(): x for d, x in zip(days, S)}; last = S[-1]; w13 = S[-14]; sdS = float(np.sqrt(Q[-1]))
    # 權重：每個序列一筆新資料能帶來多少資訊
    info = {k: lam[k] ** 2 / R[k] for k in lam}; fit = {k: float(np.corrcoef([S[t] for t, _ in Z[k]], [y for _, y in Z[k]])[0, 1]) for k in Z}
    # 因子版 GDP：每季用季底後 25 天能看到的資料
    G = D["GDP"]; gq = sorted(d for d in G if d >= dt.date(2012, 1, 1)); lin = lambda A, e: mu["GDP"] + sd["GDP"] * lam["GDP"] * A[wk(e)]
    def now_gdp(e, off, use=("all",)):
        asof = e + dt.timedelta(off); z = Zs(asof); z["GDP"] = [(t, y) for t, y in z["GDP"] if t < wk(e)]; A, _, _ = kf(z, lam, R, rho); w = wk(e); A = np.r_[A, A[-1] * rho ** np.arange(1, w - len(A) + 2)] if len(A) <= w else A; return lin(A, e)
    bt = [now_gdp(e, 25) for e in gq]; act = [G[e] for e in gq]; P = json.load(open("data/gdp.json", encoding="utf-8")); rw = [G[max(d for d in G if d < e)] for e in gq]; rm = lambda a, i0=0: float(np.sqrt(np.mean((np.array(a[i0:]) - np.array(act[i0:])) ** 2))); k23 = next(i for i, e in enumerate(gq) if e >= dt.date(2023, 1, 1)); u = P["use"][1]
    ce = eom(qm(P["q"])[2]); cur = now_gdp(ce, (now - ce).days)
    # 純高頻：只用每週都有的資料，檢查有沒有用
    GR = json.load(open("data/growth.json", encoding="utf-8")); non, allx = dict(zip(GR["months"], GR["series"]["non"])), {}
    def mon(k): o = {}; [o.setdefault(d.isoformat()[:7], []).append(x) for d, x in D[k].items()]; return {m: float(np.mean(v)) for m, v in o.items()}
    gy = {q2m(f"{d.year}Q{(d.month + 2) // 3}"): v for d, v in G.items()}; hf = []
    for k in HF:
        m = mon(k); a = [(m[x], non[x]) for x in m if x in non]; b = [(np.mean([m[pr(q, -j)] for j in range(3)]), v) for q, v in gy.items() if all(pr(q, -j) in m for j in range(3))]; hf.append((k, len(a), np.corrcoef(*zip(*a))[0, 1], np.corrcoef(*zip(*b))[0, 1] if len(b) > 8 else None, max(D[k])))
    ix = {}; [ix.setdefault(d[:7], []).append(x) for d, x in idx.items()]; ix = {m: float(np.mean(v)) for m, v in ix.items()}; cgdp = np.corrcoef([np.mean([ix[pr(q, -j)] for j in range(3)]) for q in gy if all(pr(q, -j) in ix for j in range(3))], [v for q, v in gy.items() if all(pr(q, -j) in ix for j in range(3))])[0, 1]
    dirn = "升溫" if last - w13 > .15 else "降溫" if last - w13 < -.15 else "持平"; hist = np.array([S[i] for i, d in enumerate(days)]); pc = 100 * float(np.mean(hist <= last)); pk = days[int(np.argmax(S))]
    better = rm(bt) < u["all"]
    # 近期新資料的影響：拿掉最近一筆再估一次
    def drop1(k):
        z = {a: list(b) for a, b in Z.items()}; z[k] = z[k][:-1]; A, _, _ = kf(z, lam, R, rho); A = np.r_[A, A[-1] * rho ** np.arange(1, T - len(A) + 1)] if len(A) < T else A; return last - A[-1]
    imp = sorted(((k, drop1(k), max(D[k])) for k in Z), key=lambda x: -abs(x[1]))
    h1 = f"整體景氣{'仍在高檔' if last > 1.5 else '高於平均' if last > .3 else '接近平均' if last > -.3 else '低於平均'}，最近三個月{dirn}"
    ld = f"景氣指數 {last:+.1f}（0 是長期平均），三個月前是 {w13:+.1f}。因子版模型估計 {P["q"]} GDP 年增 {cur:.1f}%，主模型是 {P['est']:.1f}%。"
    gap = cur - P["est"]
    view = [["目前位置", f"指數在 2008 年以來排第 {pc:.0f} 百分位，最高點在 {pk.year} 年 {pk.month} 月。" + (f"最近三個月從 {w13:+.1f} 變成 {last:+.1f}，{'成長還在加快' if dirn == '升溫' else '動能已經過了高點，但離平均還很遠' if dirn == '降溫' and last > 1 else '動能減弱' if dirn == '降溫' else '沒有明顯變化'}。")],
            ["GDP 交叉檢查", f"兩個模型差 {abs(gap):.1f} 個百分點。" + ("因子版落在主模型的七成區間之內，兩者大致一致。" if P["lo"] <= cur <= P["hi"] else f"因子版{'較低' if gap < 0 else '較高'}，因為它假設各指標同步變動，把 AI 出口的極端值當成一部分雜訊。") + f"2012 年以來，因子版在公布前一週的誤差是 {rm(bt):.2f} 個百分點，主模型是 {u['all']:.2f}。所以{'因子版較準' if better else '我們仍以主模型為準'}。"],
            ["高頻資料有沒有用", f"股市每天都有，和 GDP 的相關是 {hf[0][3]:.2f}，但它反映預期，不是產出。如果放進指數，每週一筆的股價會壓過其他資料，指數等於股價年增率，所以排除。捷運和 GDP 的相關是 {hf[1][3]:.2f}，而且運量落後約三週才公布。" + f"用電只有 {hf[2][1]} 個月的歷史。我們判斷台灣目前做不出可靠的每週經濟指數，月資料仍是主力。"],
            ["改變看法的條件", "指數三個月內下降超過 0.8，或因子版和主模型差距擴大到 5 個百分點以上。"]]
    ks = [d.isoformat() for d in days]; n5 = 262
    blocks = [line("混頻景氣指數", f"一個指數合併 {len(Z)} 種月、季資料，每天有新數據就重算。0 是長期平均，1 是一個標準差。", ks, dict(x=list(S)), dict(x="景氣指數"), n5, [["五年", n5], ["全部", len(ks)]], ref=0, d=1, unit="", lab="d", legend_ref="長期平均", after=f"和 GDP 年增率的相關係數是 {cgdp:.2f}。目前估計的誤差約 ±{sdS:.1f}。做法參考費城聯準銀行的 ADS 指數。"),
              line("因子版 GDP 預估", "每一季只用公布前一週看得到的資料，不含當季 GDP。", [q2m(f"{e.year}Q{(e.month + 2) // 3}") for e in gq], dict(act=act, est=bt), dict(act="實際", est="因子版估計"), len(gq), ref=0, d=1, step=5, lab="q"),
              table("哪個 GDP 模型比較準", "誤差是均方根，單位是百分點，越低越好。", ["模型", "2012 年以來", "2023 年以來"], [["因子版（公布前一週）", f"{rm(bt):.2f}", f"{rm(bt, k23):.2f}"], ["主模型（公布前一週）", f"{u['all']:.2f}", f"{u['rec']:.2f}"], ["直接用上季值", f"{rm(rw):.2f}", f"{rm(rw, k23):.2f}"]], (1, 2), after="因子版的權重用全部樣本估計，誤差略為樂觀。主模型每季只用過去資料重估，比較嚴格。"),
              bars("各指標的資訊量", "一筆新資料能讓估計變準多少，以最高者為 100。", [[k, 100 * v / max(info.values()), v == max(info.values())] for k, v in sorted(info.items(), key=lambda x: -x[1])], unit="", d=0),
              table("最近一筆資料的影響", "把最近一筆拿掉重算，指數會差多少。", ["指標", "頻率", "最新資料", "影響"], [[k, FQ.get(k, "月"), d.isoformat().replace("-", "/")[:10 if k in FQ and k != "GDP" else 7], f"{v:+.2f}"] for k, v, d in imp], (3,)),
              table("每週資料的檢查", "和月、季資料的相關係數。", ["資料", "月數", "對非 AI 指數", "對 GDP", "最新"], [[k, str(n), f"{a:.2f}", "—" if b is None else f"{b:.2f}", d.isoformat()[5:].replace("-", "/")] for k, n, a, b, d in hf], (1, 2, 3), after="電力資料由台電網站取得，GitHub 的主機連不上，要從其他電腦補抓，所以可能中斷。")]
    note = ["指數用年增率計算，反映成長快慢，不是產出水準。", "2026 年的數值遠超過歷史範圍，權重會受影響。解讀時看方向，不要看確切大小。", "一、二月用兩個月平均，避開春節錯月。"]
    emit("daily", now.isoformat(), h1, ld, [["景氣指數", f"{last:+.1f}", f"三個月前 {w13:+.1f}"], ["歷史百分位", f"{pc:.0f}", "2008 年以來"], ["因子版 GDP", f"{cur:.1f}%", f"主模型 {P['est']:.1f}%"], ["和 GDP 的相關", f"{cgdp:.2f}", "年增率"]], view, blocks, note, ["ip", "exports", "tprice", "retail", "wages", "port", "pmi", "lfs", "claims", "twse", "mrt", "power", "gdpexp"],
         idx=r(last), idx13=r(w13), gdp_f=r(cur, 1), spark=dict(months=ks[-157:], x=[r(v) for v in S[-157:]]))
    print({k: (round(lam[k], 2), round(R[k], 2), round(fit[k], 2)) for k in lam}, rho, rm(bt), rm(rw), u, cur, hf)

if __name__ == "__main__": main()
