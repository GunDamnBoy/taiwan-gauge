"""餐飲月報：生意、價格、成本、店家與上市餐飲公司。架構參考高盛的美國餐飲月報，全部改用台灣公開資料。輸出 data/food.json。"""
import csv, datetime as dt
import numpy as np
from fetch import TZ
from growth import cny, code, load, ma, pr, yoy
from page import bars, emit, line, qb, r, table, zm

# 上市櫃餐飲公司。海外占比高的（-KY）另外標示，不算進合計
CO = ["王品", "八方雲集", "漢來美食", "安心", "三商餐飲", "瓦城", "六角", "亞洲藏壽司", "豆府", "揚秦", "築間", "全家餐飲", "金色三麥", "王座", "新天地", "聯發國際", "御嵿", "美食-KY", "雅茗-KY"]
COST = dict(食材=35, 人事=30, 店租=10, 水電燃氣=5)      # 占營業額的比率，是我們的假設，只用來加權

def main():
    now = dt.datetime.now(TZ).strftime("%Y-%m-%d"); rt = code(load("retail")); C, E, EM, H, N, LR = map(load, ("cpi", "entsale", "empind", "hours", "nhiunit", "listrev")); s = lambda S, m, k=12: sum(S.get(pr(m, j), 0) for j in range(k)); out = yoy(C["17.外食費"])
    # 生意：經濟部營業額，扣掉外食物價，再扣掉店數成長
    A = yoy(cny(rt["56"])); real = {m: A[m] - out[m] for m in A if m in out}; r3, a3 = ma(real), ma(A); cnt = yoy(E["家數｜餐飲業"]); per = {m: r3[m] - cnt[m] for m in r3 if m in cnt}; m = max(per); y = pr(m)
    two = lambda S: yoy({q: S[q] + S[pr(q, 1)] for q in S if int(q[5:]) % 2 == 0 and pr(q, 1) in S}); T, O = two(E["銷售額｜餐飲業"]), two(rt["56"]); b = [q for q in sorted(T) if q in O]; gap = float(np.mean([T[q] - O[q] for q in b if q <= "2024"])); g0 = T[b[-1]] - O[b[-1]]; perT = {q: T[q] - np.mean([out[q], out[pr(q, 1)]]) - cnt[q] for q in b if q in cnt}
    # 價格：外食與在家吃
    W = {}
    for x in csv.reader(open("db/cpi_items.csv", encoding="utf-8")):
        if x[1].isdigit() and x[3]: W.setdefault(x[0], {})[x[2]] = float(x[3])
    items = list(W[max(W)]); i0, i1, i2 = (next(i for i, k in enumerate(items) if k.startswith(t)) for t in ("中式早點", "其他家外食物", "其他休閒食品")); w = list(W[max(W)].values()); wo, wf = sum(w[i0:i1 + 3]), sum(w[:i2 + 1]); fd = yoy(C["一.食物類"]); home = {k: (wf * fd[k] - wo * out[k]) / (wf - wo) for k in fd if k in out}; h3, o3 = ma(home), ma(out); pm = max(out)
    # 成本
    wage = ma(yoy(cny(EM["總薪資｜住宿及餐飲業"])), 6); rent = yoy(C["1.房租"]); el = next(v for k, v in C.items() if "水電燃氣" in k and "年增" not in k); el = yoy(el); part = {"食材": h3, "人事": wage, "店租": rent, "水電燃氣": el}; ck = sorted(set.intersection(*[set(v) for v in part.values()], set(o3))); cost = {k: sum(COST[i] * part[i][k] for i in COST) / sum(COST.values()) for k in ck}; sq = {k: o3[k] - cost[k] for k in ck}; cn = max(sq)
    emp = yoy(EM["受僱員工｜住宿及餐飲業"]); en = max(emp)
    # 店家
    op, cl = N["新成立｜56"], N["停歇業｜56"]; nm = max(op); ns = [k for k in sorted(op) if k >= "2018-08"]; net = {k: s(op, k) - s(cl, k) for k in ns}
    dn = lambda k: s(N["新成立｜" + k], nm) - s(N.get("停歇業｜" + k, {}), nm); ta = dn("總計"); RK = sorted((k[4:] for k in N if k.startswith("新成立｜") and k[4:].isdigit() and s(N[k], nm) >= 100), key=lambda k: -dn(k))
    # 上市公司
    X = {}
    for k, S in LR.items():
        t, mk, ind, cd, n = k.split("｜")
        if n in CO: X.setdefault(n, {})[t] = S
    lm = max(max(v["當月"]) for v in X.values()); R = [(n, X[n]["當月"][lm], X[n]["去年同月"][lm], X[n]["今年累計"][lm], X[n]["去年累計"][lm]) for n in CO if n in X and lm in X[n]["當月"] and X[n]["去年同月"].get(lm)]; R.sort(key=lambda v: -v[1]); tw = [v for v in R if "-KY" not in v[0]]; tg = (sum(v[1] for v in tw) / sum(v[2] for v in tw) - 1) * 100; ty = (sum(v[3] for v in tw) / sum(v[4] for v in tw) - 1) * 100; upn = sum(v[1] > v[2] for v in tw)
    # 對總體消費有沒有領先性
    pc = load("gdpexp")["實質年增｜民間消費"]; rq = lambda q: [real[k] for k in (f"{q[:4]}-{int(q[-1]) * 3 - j:02d}" for j in range(3)) if k in real]; cc = lambda h, f: float(np.corrcoef(*zip(*[(np.mean(rq(q)), pc[qb(q, -h)]) for q in pc if q >= "2012" and f(q) and len(rq(q)) == 3 and qb(q, -h) in pc]))[0, 1]); ca, cb = cc(0, lambda q: True), cc(0, lambda q: not "2020" <= q < "2024")
    sg = lambda v, d=1: f"{v:+.{d}f}".replace("-", "−"); adj = perT[b[-1]] - gap; mid = (per[m] + adj) / 2; flat = abs(mid) < 1.5
    h1 = ("餐飲成長主要來自漲價與開店，" if a3[m] > 0 and r3[m] < a3[m] / 2 else "餐飲營業額" + ("成長，" if a3[m] > 0 else "減少，")) + ("每家店的生意大致持平" if flat else "每家店的生意變好" if mid > 0 else "每家店的生意變少"); h1 += "，毛利受壓" if sq[cn] < -.3 else ""
    ld = f"近三個月餐飲營業額年增 {a3[m]:.1f}%，外食物價漲 {o3[m]:.1f}%，所以實質只增 {r3[m]:.1f}%。同時店數多了 {cnt[m]:.1f}%。"
    view = [["生意", f"平均每家店的實質營業額年{'減' if per[m] < 0 else '增'} {abs(per[m]):.1f}%，一年前是 {sg(per[y])}%。" + (f"但財政部的稅籍資料比較樂觀，餐飲業銷售額年增 {T[b[-1]]:.1f}%，每家店實質{'增' if perT[b[-1]] >= 0 else '減'} {abs(perT[b[-1]]):.1f}%。過去稅籍資料平均就比經濟部高 {gap:.1f} 個百分點，現在差 {g0:.1f}。" if T[b[-1]] > O[b[-1]] + 1 else f"財政部稅籍銷售額年增 {T[b[-1]]:.1f}%，和經濟部接近。") + f"扣掉長期差距再取兩者中間，每家店實質{'增' if mid >= 0 else '減'} {abs(mid):.1f}%，" + ("所以我們判斷生意大致持平。" if flat else "所以我們判斷生意在變好。" if mid > 0 else "所以我們判斷生意在變差。")],
            ["價格與成本", f"外食物價年增 {out[pm]:.1f}%，在家吃的食物是 {home[pm]:.1f}%，外食漲得比較快，民眾會更在意價格。" + f"依我們的成本權數，餐飲業成本年增 {cost[cn]:.1f}%，售價漲幅比成本{'高' if sq[cn] >= 0 else '低'} {abs(sq[cn]):.1f} 個百分點，所以毛利{'還守得住' if sq[cn] >= 0 else '受到壓縮'}。人事成本年增 {wage[cn]:.1f}%。"],
            ["開店與關店", f"近 12 個月有 {s(op, nm):,.0f} 家餐飲業新成立健保投保單位，{s(cl, nm):,.0f} 家停歇業，淨增 {net[nm]:,.0f} 家，前一年淨增 {net[pr(nm)]:,.0f} 家。住宿餐飲業受僱員工年增 {emp[en]:.1f}%。" + (f"全體產業淨減 {-ta:,.0f} 家，餐飲業的淨增排在 {len(RK)} 個行業的第 {RK.index('56') + 1} 名。" if ta < 0 < net[nm] else "")],
            ["上市公司", f"{len(tw)} 家以台灣為主的上市櫃餐飲公司，{zm(lm)}營收合計年{"增" if tg >= 0 else "減"} {abs(tg):.1f}%，今年累計年{"增" if ty >= 0 else "減"} {abs(ty):.1f}%。只有 {upn} 家比去年高。" + ("大品牌也有明顯落差，代表市場在分化。" if upn < len(tw) * .7 else "多數品牌都在成長。")],
            ["改變看法的條件", f"兩份資料的中間值超過 +1.5% 或低於 −1.5%，或售價漲幅低於成本 1 個百分點以上。目前是 {sg(mid)}% 與 {sg(sq[cn])}。"]]
    ms = [k for k in sorted(r3) if k >= "2005" and k in o3]; ps = sorted(per); k3 = {k: ma(yoy(cny(rt[c])))for k, c in (("fdr", "5611"), ("fdd", "5631"))}; ks = [k for k in sorted(k3["fdr"]) if k >= "2010" and k in k3["fdd"]]; hs = [k for k in sorted(h3) if k >= "2005" and k in o3]
    blocks = [line("營業額扣掉漲價之後", "餐飲業營業額年增率，三個月平均。實質是扣掉外食物價。", ms, dict(fdn=[a3[k] for k in ms], fdx=[r3[k] for k in ms]), dict(fdn="名目", fdx="實質"), 61, [["五年", 61], ["全部", len(ms)]], ref=0, d=1, step=10, after=f"檢驗：實質營業額和同一季民間消費成長的相關是 {ca:.2f}，但扣掉疫情期間只有 {cb:.2f}。所以餐飲只在消費劇烈變動時有代表性，平時不能拿來推估整體消費。".replace("-", "−")),
              line("平均每家店的實質營業額", "年增率。用營業額扣掉外食物價，再扣掉店數成長。", ps, dict(fdt=[perT.get(k, perT.get(pr(k, -1))) for k in ps], fdp=[per[k] for k in ps]), dict(fdp="經濟部營業額", fdt="財政部稅籍銷售額"), 61, [["五年", 61], ["全部", len(ps)]], ref=0, d=1, step=10, cols=["s0", "s1"], after=f"店數是財政部稅籍登記的餐飲業家數。稅籍銷售額兩個月合計一次，2013 年起平均比經濟部高 {gap:.1f} 個百分點，2025 年起差距變大，原因還不清楚。所以兩條線要一起看。"),
              line("餐館與飲料店", "營業額年增率，三個月平均。", ks, dict(fdd=[k3["fdd"][k] for k in ks], fdr=[k3["fdr"][k] for k in ks]), dict(fdd="飲料店", fdr="餐館"), 61, [["五年", 61], ["全部", len(ks)]], ref=0, d=1, step=10, cols=["s2", "s1"]),
              line("外食和在家吃，哪個漲得快", "物價年增率，三個月平均。在家吃是食物類扣掉外食費。", hs, dict(fdh=[h3[k] for k in hs], fdo=[o3[k] for k in hs]), dict(fdh="在家吃", fdo="外食"), 121, [["十年", 121], ["全部", len(hs)]], ref=0, d=1, step=2, after="外食漲得比較快時，民眾傾向減少外食。在家吃的權數用主計總處最新權數估算。"),
              bars("餐飲業的成本壓力", f"{zm(cn)}年增率。", [["外食售價", o3[cn], "三個月平均"]] + [[k, part[k][cn], f"假設占營業額 {COST[k]}%"] for k in COST], d=1, div=True, after="成本占比是我們的假設，不是官方統計。人事用住宿餐飲業總薪資，六個月平均。店租用住宅房租代替，因為沒有店面租金的公開月資料。"),
              bars("主要食材價格", f"{zm(pm)}消費者物價年增率。", [[n, yoy(C[k])[pm]] for n, k in (("豬牛羊肉", "(1)生鮮家畜"), ("雞鴨肉", "(2)生鮮家禽"), ("蛋", "4.蛋類"), ("水產品", "5.水產品"), ("蔬菜", "7.蔬菜"), ("食用油", "12.食用油"), ("米", "(1)米類及其製品"))], d=1, div=True),
              line("新成立與停歇業", "餐飲業健保投保單位，近 12 個月合計，千家。只含有僱人的店家。", ns, dict(fdc=[s(cl, k) / 1000 for k in ns], fds=[s(op, k) / 1000 for k in ns]), dict(fdc="停歇業", fds="新成立"), len(ns), d=1, step=2, cols=["s2", "s1"], after="2017 年 8 月有一次集中註銷，所以圖從 2018 年 8 月開始。來源是健保署每月公布的名單，我們只計算家數，不保存店家資料。"),
              table("上市櫃餐飲公司營收", f"{zm(lm)}，依營收排序。", ["公司", "營收（億元）", "年增", "今年累計年增"], [[n, f"{a / 1e5:.1f}", f"{(a / c - 1) * 100:+.1f}%".replace("-", "−"), f"{(d / e - 1) * 100:+.1f}%".replace("-", "−") if e else "—"] for n, a, c, d, e in R], (1, 2, 3), after="合併營收，部分公司包含海外。名稱有 KY 的公司以海外為主，沒有算進合計。這是公開資料整理，不是投資建議。")]
    note = ["高盛的月報還有手機定位來客數、刷卡金額、App 用戶與購買意願調查，這些都要付費，台灣沒有公開資料，所以這裡沒有。只參考它的架構，沒有使用它的數字。", "經濟部的營業額是抽樣調查，財政部的銷售額是報稅資料，兩者範圍不同。", "住宿與餐飲的薪資、員工資料合在一起公布，沒辦法只看餐飲。"]
    emit("food", now, h1, ld, [["每店實質營業額", f"{sg(mid)}%", "兩份官方資料的中間值"], ["外食物價", f"{out[pm]:.1f}%", f"在家吃 {home[pm]:.1f}%"], ["店家淨增", f"{net[nm]:,.0f}", "近 12 個月"], ["上市餐飲營收", f"{sg(tg)}%", zm(lm)]], view, blocks, note, ["retail", "cpi", "entsale", "nhiunit", "empind", "listrev", "gdpexp"], per=r(per[m], 1), spark=dict(months=ps[-61:], per=[r(per[k], 1) for k in ps[-61:]]))
    print("權數", round(wo, 2), round(wf, 2), "稅籍差", round(gap, 1), round(g0, 1), [(q, round(T[q] - O[q], 1)) for q in b[-12:]], "perT", round(perT[b[-1]], 1), "缺", [n for n in CO if n not in X])

if __name__ == "__main__": main()
