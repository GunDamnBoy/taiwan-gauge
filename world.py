"""全球：供應鏈壓力、全球實質經濟活動、中國景氣、台灣製造業 PMI 分項。輸出 data/world.json。"""
import datetime as dt
import numpy as np
from fetch import TZ
from growth import load, pr, yoy
from page import bars, emit, line, q2m, qn, r, table, zm

# PMI 分項沒有開放資料，每月初人工更新。(名稱, 本月, 上月)；過了 until 就不顯示
SUB = dict(m="2026-11", until="2027-02-05", url="https://www.cier.edu.tw/focus-ch/33967/", rows=[("新增訂單", 56.6, 63.2), ("未完成訂單", 51.9, None), ("供應商交貨時間", 65.0, None), ("原物料價格", 75.0, None), ("客戶存貨", 50.2, None), ("非製造業：未來六個月展望", 47.0, 56.2), ("非製造業：未完成訂單", 50.1, None)])

def main():
    g, k, C = load("gscpi")["全球供應鏈壓力"], load("igrea")["全球實質經濟活動"], load("ccat"); cq = C["中國景氣追蹤"]; c = {q2m(q): v for q, v in cq.items()}; ex, P, I = load("exports"), load("pmi")["PMI"], load("pmiind")
    tot = ex["總計"]; non = {m: tot[m] - ex["電子零組件"][m] - ex["資通與視聽產品"][m] for m in tot}; X, Xn = yoy(tot), yoy(non); core = yoy(next(v for q, v in load("cpisp").items() if "即核心物價" in q and "年增" not in q)); imp = yoy(load("upprice")["進口｜總指數"])
    def cc(A, B, h, a="2002"): ms = [m for m in A if m >= a and pr(m, -h) in B]; return float(np.corrcoef([A[m] for m in ms], [B[pr(m, -h)] for m in ms])[0, 1])
    gm, km, qm_, pm = max(g), max(k), max(cq), max(P); g0, k0, c0, p0 = g[gm], k[km], cq[qm_], P[pm]; g12, k12 = g[pr(gm)], k[pr(km)]; ks = 100 * np.mean([v <= k0 for m, v in k.items() if m >= "2000"]); gs = 100 * np.mean([v <= g0 for v in g.values()]); peak = max(g, key=g.get)
    late = (int(gm[:4]) * 4 + (int(gm[5:]) - 1) // 3) - (int(qm_[:4]) * 4 + int(qm_[-1]) - 1); im = max(I["臺灣製造業PMI"]); ind = sorted(((n, v[im], v[pr(im, 3)]) for n, v in I.items() if "臺灣" not in n), key=lambda x: -x[1]); up = sum(v > 50 for _, v, _ in ind); drop = p0 - max(P[pr(pm, j)] for j in range(1, 7))
    # 供應鏈壓力高過 1 之後，一年內核心通膨的變化
    hot = [m for m in g if g[m] >= 1 and m < "2022-07" and pr(m, -12) in core]; ch = np.mean([core[pr(m, -12)] - core[m] for m in hot]); em = max(X); show = dt.datetime.now(TZ).strftime("%Y-%m-%d") < SUB["until"]; S = dict((a, b) for a, b, _ in SUB["rows"])
    h1 = ("供應鏈壓力偏高" if g0 >= 1 else "供應鏈壓力略高" if g0 >= .5 else "供應鏈壓力不大") + "，" + ("全球需求仍強" if ks >= 80 else "全球需求中等" if ks >= 40 else "全球需求偏弱")
    ld = f"全球供應鏈壓力指數 {g0:+.1f}（0 是平均），比一年前高 {g0 - g12:.1f}。全球實質經濟活動在 2000 年以來排第 {ks:.0f} 百分位。台灣製造業 PMI {p0:.1f}，比近半年高點低 {-drop:.1f}。"
    view = [["對物價", f"供應鏈壓力高於 1 時，核心通膨一年後平均高 {ch:.1f} 個百分點，但樣本幾乎都在 2020 到 2022 年。" + f"它和一年後核心通膨的相關是 {cc(g, core, 12):.2f}。目前約是 {zm(peak)}高點（{g[peak]:.1f}）的 {g0 / g[peak] * 100:.0f}%。我們判斷它會讓 2027 年核心通膨降得比較慢，不會重演 2022 年。"],
            ["對出口", f"全球活動指數和半年後非 AI 出口的相關是 {cc(k, Xn, 6):.2f}，目前的讀數支持非 AI 出口在 2027 年上半年維持成長。{zm(em)}非 AI 出口年增 {Xn[em]:.0f}%，總出口年增 {X[em]:.0f}%。"],
            ["製造業", f"六大產業有 {up} 個高於 50。{ind[0][0]} {ind[0][1]:.1f} 最高，{ind[-1][0]} {ind[-1][1]:.1f} 最低。" + (f"新增訂單從 63.2 降到 {S['新增訂單']:.1f}，非製造業對未來六個月的展望跌破 50，只有 {S['非製造業：未來六個月展望']:.1f}。高點已經過了，但還在擴張。" if show else "")],
            ["改變看法的條件", f"供應鏈壓力升破 2，或 PMI 跌破 50。目前是 {g0:.1f} 與 {p0:.1f}。"]]
    ms = sorted(g); kk = sorted(m for m in k if m >= "2000"); qs = sorted(cq); ps = sorted(P); fm = lambda x: f"{x:.2f}"; im_ = sorted(I["電子暨光學"])
    blocks = [line("全球供應鏈壓力指數", "紐約聯準銀行編製，合併運費、交貨時間與存貨。0 是平均，1 是一個標準差。", ms, dict(g=[g[m] for m in ms]), dict(g="供應鏈壓力"), 121, [["十年", 121], ["全部", len(ms)]], ref=0, d=1, unit="", legend_ref="平均"),
              line("全球實質經濟活動", "達拉斯聯準銀行編製，用海運運價推估全球工業需求。正值代表高於長期趨勢。", kk, dict(k=[k[m] for m in kk]), dict(k="全球實質活動"), 121, [["十年", 121], ["全部", len(kk)]], ref=0, d=0, step=50, unit="", after="2008 與 2021 年的高點之後都轉弱。它和台灣非 AI 出口的關係比和總出口更密切，因為 AI 伺服器不靠海運。"),
              line("中國景氣追蹤", "舊金山聯準銀行用八種非 GDP 資料估計中國景氣，標準化。0 是趨勢成長。", [q2m(q) for q in qs], dict(gdp=[C["中國 GDP（標準化）"].get(q) for q in qs], c=[cq[q] for q in qs]), dict(gdp="官方 GDP", c="景氣追蹤"), 41, [["十年", 41], ["全部", len(qs)]], ref=0, d=1, unit="", lab="q", after=f"最新只到 {qn(qm_)}，落後 {late} 季，只能當背景。它和半年後台灣非 AI 出口的相關是 {cc(c, Xn, 6):.2f}，更新的話會是有用的指標。"),
              line("台灣製造業 PMI", "中經院。50 以上代表擴張。", ps, dict(p=[P[m] for m in ps]), dict(p="PMI"), 121, [["十年", 121], ["全部", len(ps)]], ref=50, d=1, step=5, unit="", legend_ref="50"),
              bars("六大產業 PMI", f"{zm(im)}，和 50 的差距。", [[n, v - 50, f"{v:.1f}，三個月前 {o:.1f}"] for n, v, o in ind], unit="", d=1, div=True),
              *([table("PMI 分項", f"{zm(SUB['m'])}。", ["項目", "本月", "上月"], [[a, f"{b:.1f}", "—" if o is None else f"{o:.1f}"] for a, b, o in SUB["rows"]], (1, 2), after="沒有開放資料，由人工依中經院新聞稿填寫。原物料價格 75.0 代表多數廠商的進貨成本還在上升。")] if show else []),
              table("這些指標能不能預測台灣", "和台灣非 AI 出口、核心通膨的相關係數。", ["指標", "出口同月", "出口半年後", "通膨一年後"], [[n, fm(cc(A, Xn, 0)), fm(cc(A, Xn, 6)), fm(cc(A, core, 12))] for n, A in (("供應鏈壓力", g), ("全球實質活動", k), ("中國景氣追蹤", c), ("台灣 PMI", P))], (1, 2, 3), after="數字越接近 1 關係越強。台灣自己的 PMI 對非 AI 出口最有用。")]
    note = ["三個國際指數由美國聯準銀行編製，我們直接引用，沒有重算。© Federal Reserve Bank of New York. Content from the New York Fed subject to the Terms of Use at newyorkfed.org.", "全球實質活動以海運運價為基礎，戰爭或港口壅塞也會推高它，不一定代表需求強。", "PMI 各產業的歷史只從 2024 年 3 月開始。"]
    emit("world", gm, h1, ld, [["供應鏈壓力", f"{g0:+.1f}", f"一年前 {g12:+.1f}"], ["全球實質活動", f"{ks:.0f}", "2000 年以來百分位"], ["製造業 PMI", f"{p0:.1f}", f"上月 {P[pr(pm, 1)]:.1f}"], ["非 AI 出口", f"{Xn[em]:+.0f}%", f"總出口 {X[em]:+.0f}%"]], view, blocks, note, ["gscpi", "igrea", "ccat", "pmi", "pmiind", "exports", "cpisp"],
         gscpi=r(g0), igrea_pct=r(ks, 0), pmi=p0, spark=dict(months=ms[-61:], g=[r(g[m]) for m in ms[-61:]]))

if __name__ == "__main__": main()
