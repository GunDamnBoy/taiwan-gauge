"""即時估計：數據意外、零售、失業率、勞保版就業。輸出 data/early.json。"""
import datetime as dt
import numpy as np
from fetch import TZ
from growth import cny, code, dif, load, ma, pr, yoy
from page import bars, emit, line, qb, qn, r, table, zm

W = 84       # 每個數據用過去 84 個月估計「照慣性應該是多少」

def surprises():
    ip, rt = code(load("ip")), code(load("retail")); N = load("ndc"); g = lambda t: next(v for k, v in N.items() if t in k); core = next(v for k, v in load("cpisp").items() if "即核心物價" in k and "年增" not in k); L = load("lfs"); A, J, P = "活動", "就業", "物價"
    S = {"製造業生產": (A, yoy(ip["C"])), "電子零組件生產": (A, yoy(ip["26"])), "零售": (A, yoy(rt["47_48"])), "餐飲": (A, yoy(rt["56"])), "批發": (A, yoy(rt["45_46"])), "出口": (A, yoy(load("exports")["總計"])), "進口": (A, yoy(load("imports")["總計"])), "外銷訂單": (A, yoy(load("orders")["外銷訂單金額"])), "用電": (A, yoy(g("電力"))), "製造業銷售量": (A, yoy(g("製造業銷售量"))),
         "開工面積": (A, yoy(g("建築物開工"))), "製造業 PMI": (A, load("pmi")["PMI"]), "非製造業 NMI": (A, load("pmi")["NMI"]), "消費者信心": (A, load("cci")["總指數"]), "失業率（反向）": (J, {m: -v for m, v in dif(L["失業率"]).items()}), "受僱員工": (J, yoy(load("empind")["受僱員工｜工業及服務業"])), "失業給付（反向）": (J, {m: -v for m, v in yoy(load("claims")["初次核付｜失業給付"]).items()}), "經常性薪資": (J, yoy(load("wages")["經常性薪資｜工業及服務業"])),
         "CPI": (P, yoy(load("cpi")["總指數"])), "核心 CPI": (P, yoy(core)), "進口物價": (P, yoy(load("upprice")["進口｜總指數"]))}
    raw = {"製造業 PMI", "非製造業 NMI", "消費者信心", "失業率（反向）"}; Z = {}
    for k, (grp, y) in S.items():
        y = y if grp == P or k in raw else cny(y); ks = sorted(y); e = {}
        for i, m in enumerate(ks):
            tr = [q for q in ks[max(0, i - W):i] if pr(q, 1) in y and pr(q, 2) in y]
            if len(tr) < 36 or pr(m, 1) not in y or pr(m, 2) not in y: continue
            X = np.array([[1, y[pr(q, 1)], y[pr(q, 2)]] for q in tr]); t = np.array([y[q] for q in tr]); b = np.linalg.lstsq(X, t, rcond=None)[0]; e[m] = float(np.clip((y[m] - b @ [1, y[pr(m, 1)], y[pr(m, 2)]]) / (t - X @ b).std(), -3, 3))
        Z[k] = e
    ms = sorted({m for e in Z.values() for m in e}); I = {}
    for grp in (A, J, P): ks = [k for k in S if S[k][0] == grp]; I[grp] = ma({m: float(np.mean([Z[k][m] for k in ks if m in Z[k]])) for m in ms if sum(m in Z[k] for k in ks) >= max(2, len(ks) // 3)})
    return {k: v[0] for k, v in S.items()}, Z, I

def rolling(y, f, start, n0):
    """逐月外推：每個月只用之前的資料。回傳模型誤差的平方平均根與每月預測。"""
    ms = [m for m in sorted(y) if None not in f(m)]; o = {}
    def go(m, tr):
        A = np.array([f(q) for q in tr]); sd = A.std(0) + 1e-9; sd[0] = 1; Z = A / sd; R = np.eye(A.shape[1]); R[0, 0] = 0; return float(np.array(f(m)) / sd @ np.linalg.solve(Z.T @ Z + R, Z.T @ np.array([y[q] for q in tr])))
    for m in ms:
        tr = [q for q in ms if q < m]
        if m >= start and len(tr) >= n0: o[m] = go(m, tr)
    return o, lambda m: go(m, ms)

def main():
    now = dt.datetime.now(TZ).strftime("%Y-%m-%d"); G, Z, I = surprises(); act, job, pri = I["活動"], I["就業"], I["物價"]; gy = load("gdpexp")["實質年增｜GDP"]
    def co(h): z = [(act[f"{q[:4]}-{int(q[-1]) * 3:02d}"], gy[qb(q, -h)] - gy[qb(q, 1 - h)]) for q in gy if f"{q[:4]}-{int(q[-1]) * 3:02d}" in act and qb(q, -h) in gy and qb(q, 1 - h) in gy]; return float(np.corrcoef(*zip(*z))[0, 1])
    # 活動意外的最新月份要有過半數據公布
    af = [k for k in G if G[k] == "活動"]; full = max(m for m in act if sum(m in Z[k] for k in af) >= 10); an = max(act); part = sum(an in Z[k] for k in af); last = sorted(((k, max(Z[k]), Z[k][max(Z[k])], G[k]) for k in Z), key=lambda x: -x[2]); c0, c1 = co(0), co(1)
    # 零售
    y = cny(yoy(code(load("retail"))["47_48"])); g = {}; [g.setdefault(d[:7], []).append(v) for d, v in load("mrt")["臺北捷運日運量"].items()]; mr = cny(yoy({m: sum(v) for m, v in g.items() if len(v) >= 28})); rl = max(y); rn = pr(rl, -1)
    f = lambda m: [1, y.get(pr(m, 1)), y.get(pr(m, 2)), mr.get(m)]; hist, go = rolling(y, f, "2020-01", 36); a3 = lambda m: float(np.mean([y[pr(m, j)] for j in (1, 2, 3)])); rm = lambda e: float(np.sqrt(np.mean(np.square(e)))); k = [m for m in hist]; k4 = [m for m in k if m >= "2024-01"]
    em, e3, eb = ([rm([p(m) - y[m] for m in q]) for q in (k, k4)] for p in (lambda m: hist[m], a3, lambda m: (hist[m] + a3(m)) / 2)); have = rn in mr; est = (go(rn) + a3(rn)) / 2 if have else a3(rn)
    # 失業率
    U = load("lfs")["失業率"]; d = dif(U); ul = max(U); un = pr(ul, -1); ue = U[pr(un)] + d[ul]; ks = [m for m in d if m >= "2023-01" and pr(m, 1) in d]; ux = rm([d[m] - d[pr(m, 1)] for m in ks]); hit = float(np.mean([abs(d[m] - d[pr(m, 1)]) <= .0301 for m in ks]))
    # 勞保版就業
    E = yoy(load("empind")["受僱員工｜工業及服務業"]); L = load("laborins"); p = yoy(L["勞退提繳人數"]); q = yoy({m: sum(L["勞保人數｜" + n][m] for n in ("產業勞工及交通公用事業之員工", "公司、行號之員工", "新聞、文化、公益及合作事業之員工")) for m in L["勞保人數｜總計"]}); bad = lambda m: "2019-01" <= m <= "2019-12" or "2022-05" <= m <= "2023-05"
    F = {}
    for st in ("2008-07", "2015-01"): t = [m for m in E if m >= st and m in p and m in q and not bad(m)]; X = np.array([[1, p[m], q[m]] for m in t]); yy = np.array([E[m] for m in t]); b = np.linalg.lstsq(X, yy, rcond=None)[0]; F[st] = (b, float((yy - X @ b).std()), 1 - (yy - X @ b).var() / yy.var())
    b, se, r2 = F["2015-01"]; fx = {m: float(b @ [1, p[m], q[m]]) for m in p if m in q and m >= "2015-01"}; lm = max(m for m in fx if m in E); alt = float(F["2008-07"][0] @ [1, p[lm], q[lm]]); gap = fx[lm] - E[lm]; ok = abs(gap) <= 2 * se
    w = lambda v: "比慣性好" if v > .2 else "比慣性差" if v < -.2 else "和慣性差不多"; bs, ws = last[0], last[-1]; hot = act[full]
    h1 = f"近期景氣數據{w(hot)}" + ("，就業沒有跟上" if hot > .2 and job[max(job)] < .2 else ""); ld = f"活動意外指數{zm(full)}是 {hot:+.2f}，正值代表數據優於慣性。就業是 {job[max(job)]:+.2f}，物價是 {pri[max(pri)]:+.2f}。"
    view = [["數據意外", f"活動數據{w(hot)}。" + (f"但 {int(an[5:])} 月先公布的 {part} 項把指數拉到 {act[an]:+.2f}，動能在減弱。" if an > full and act[an] < hot - .15 else "") + f"最好的是{bs[0]}（{bs[2]:+.1f}），最差的是{ws[0]}（{ws[2]:+.1f}）。物價意外偏高不必過度解讀，過去它和之後的核心通膨幾乎沒有關係。"],
            ["零售", f"我們估計{zm(rn)}零售業營業額年增 {est:.1f}%，前一個月是 {y[rl]:.1f}%。" + (f"臺北捷運運量年{'增' if mr[rn] >= 0 else '減'} {abs(mr[rn]):.1f}%，民眾外出活動{'沒有明顯升溫' if mr[rn] < 4 else '升溫'}。" if have else "") + (f"最新一個月突然{'降溫' if y[rl] < est else '升溫'}，這個估計靠三個月平均，反應較慢，可能偏{'高' if y[rl] < est else '低'}。" if abs(est - y[rl]) >= 3 else "消費溫和成長，沒有過熱。" if 0 <= est < 8 else "消費在萎縮。" if est < 0 else "消費偏熱。")],
            ["失業率", f"我們估計{zm(un)}失業率是 {ue:.2f}%，前一個月是 {U[ul]:.2f}%。"],
            ["就業有沒有低估", f"勞保與勞退資料推估的受僱員工年增 {fx[lm]:.1f}%，官方調查是 {E[lm]:.1f}%。" + ("兩者在誤差範圍內，所以官方數字沒有明顯低估就業，就業偏弱是真的。" if ok else f"差距 {gap:+.1f} 個百分點，超過正常誤差，官方數字之後可能修正。")],
            ["改變看法的條件", f"活動意外指數轉為負值並連續兩個月，或零售估計跌破 1%。目前是 {act[an]:+.2f} 與 {est:.1f}%。"]]
    am = [m for m in sorted(act) if m >= "2006"]; em_ = [m for m in sorted(fx)]; yk = [m for m in sorted(y) if m >= "2015-06"]
    blocks = [line("數據意外指數", "每個數據和「照過去慣性應有的數字」相比，換成標準差，取三個月平均。做法參考聖路易聯準銀行。", am, dict(jo=[job.get(m) for m in am], ac=[act[m] for m in am]), dict(ac="活動", jo="就業"), 61, [["五年", 61], ["全部", len(am)]], ref=0, d=1, step=.5, cols=["s2", "s1"], after=f"美國用媒體的經濟學家預測當基準，台灣沒有完整的公開預測，所以改用數據自己的慣性。活動意外和同一季 GDP 年增率變化的相關是 {c0:.2f}，和下一季只有 {c1:.2f}。它能告訴我們現在好不好，不能預測未來。"),
              bars("各項最新數據的意外", "單位是標準差。正值代表比慣性好，物價則代表比慣性高。", [[n, v, f"{t}，{m.replace('-', '/')}"] for n, m, v, t in last], unit="", d=1, div=True),
              line("零售業營業額", "年增率。一月與二月合併計算。", yk + [rn], dict(re=[y[m] for m in yk] + [None], rx=[hist.get(m) and (hist[m] + a3(m)) / 2 for m in yk] + [est]), dict(re="官方", rx="我們的估計"), 61, [["五年", 61], ["全部", len(yk) + 1]], ref=0, d=1, step=10, after=f"估計值是捷運運量模型與三個月平均的中間值。2020 年以來，誤差是 {eb[0]:.1f} 個百分點，單用三個月平均是 {e3[0]:.1f}。2024 年以來分別是 {eb[1]:.1f} 與 {e3[1]:.1f}。所以捷運只在消費劇烈變動時有用，平時沒有幫助。電子發票張數也試過，沒有幫助。"),
              table("失業率用什麼預測最準", "目標是當月失業率，2023 年以來每月外推的結果。", ["方法", "結果"], [["沿用上月的年變化", f"誤差 {ux:.3f} 個百分點"], ["落在 ±0.03 以內的比率", f"{hit * 100:.0f}%"], ["加入失業給付", "沒有更準"], ["加入求供倍數", "沒有更準"], ["加入減班休息人數", "沒有更準"]], (1,), after="台灣失業率每月變化很小，領先資料的雜訊反而更大。所以我們採用最簡單的方法。"),
              line("受僱員工：官方調查與勞保推估", "年增率。勞保推估用勞退提繳人數與受僱者勞保人數計算。做法參考費城聯準銀行。", em_, dict(le=[E.get(m) for m in em_], lx=[fx[m] for m in em_]), dict(le="官方調查", lx="勞保推估"), 61, [["五年", 61], ["全部", len(em_)]], ref=0, d=1, step=1, after=f"推估的正常誤差是 ±{se:.1f} 個百分點。改用 2008 年以來的樣本，最新一期是 {alt:.1f}%。2019 年與 2022 年 5 月到 2023 年 5 月因制度變動，估計係數時排除。勞退提繳人數自己年增 {p[lm]:.1f}%，比就業快，但它也受納保範圍影響，不能直接當成就業成長。")]
    note = ["數據意外是用修正後的資料計算，和當時第一次公布的數字可能不同。", "零售與失業率的估計，會在官方數字公布後自動換到下一個月。"]
    emit("early", now, h1, ld, [["活動意外", f"{hot:+.2f}", zm(full)], ["就業意外", f"{job[max(job)]:+.2f}", zm(max(job))], ["零售估計", f"{est:.1f}%", f"{zm(rn)}年增"], ["失業率估計", f"{ue:.2f}%", zm(un)]], view, blocks, note, ["ip", "retail", "exports", "orders", "pmi", "cci", "lfs", "empind", "wages", "mrt", "laborins", "jobserv", "leave", "cpi"],
         act=r(hot), job=r(job[max(job)]), retail=r(est, 1), retail_m=rn, unemp=r(ue), unemp_m=un, spark=dict(months=am[-61:], act=[r(act[m]) for m in am[-61:]]))

if __name__ == "__main__": main()
