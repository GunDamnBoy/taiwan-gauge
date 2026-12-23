"""台灣自編指數：景氣過熱、央行壓力、訂單存貨領先。輸出 data/native.json。

三個指數都是等權平均，沒有估計權數。每個組成先換成標準分數，只用當時以前十年的資料（最少四年），上下限三個標準差。
檢驗在每次更新時重算：高峰示警、升降息方向、兩季後 GDP 的逐季外推。
"""
import datetime as dt
import numpy as np
from cycle import PK, auc, inc
from fetch import TZ
from finance import RATE
from growth import cny, dif, load, ma, pr, sub, yoy
from page import bars, emit, line, qb, r, table, zm

HOT = .75          # 過熱門檻，檢驗前先定好
HIKE = ["2004-10", "2010-06", "2022-03", "2024-03", "2026-12"]     # 每一輪升息的第一次。新一輪開始時人工補上

def rz(S, k=120, c=3):
    ks = sorted(S); v = np.array([S[m] for m in ks]); o = {}
    for i in range(47, len(ks)): w = v[max(0, i - k + 1):i + 1]; o[ks[i]] = float(np.clip((v[i] - w.mean()) / (w.std() + 1e-9), -c, c))
    return o
def comp(L, need=None): return {m: float(np.mean([s[m] for s in L if m in s])) for m in sorted(set().union(*L)) if sum(m in s for s in L) >= (need or len(L))}
def d6(S): return {m: S[m] - S[pr(m, 6)] for m in S if pr(m, 6) in S}
y3 = lambda S: ma(yoy(cny(S)))

def build():
    n = load("ndc"); g = lambda t: next(v for k, v in n.items() if t in k); og, m2, js, up = map(load, ("ordergoods", "m2", "jobserv", "upprice")); a, b = og["資訊與通信產品"], og["電子產品"]; tech = {m: a[m] + b[m] for m in a if m in b}; fed = load("fed")["聯準會政策利率中點"]; hl = load("loans")["消費者貸款-購置住宅貸款-年增率"]
    heat = {"資金與股市動能": comp([rz(sub(yoy(m2["M1B"]), yoy(m2["M2"]))), rz(yoy(g("股價指數"))), rz(y3(tech))]), "加班與徵才": comp([rz(y3(g("加班工時"))), rz(ma(js["求供倍數｜新登記"])), rz(ma(g("淨進入率"), 12))], 2), "出口報價": rz(ma(yoy(load("tprice")["出口物價｜美元｜總指數"])))}
    cb = {"房貸年增": rz(hl), "聯準會半年變動": rz(d6(fed)), "進口與生產成本": comp([rz(ma(yoy(S))) for S in (up["進口｜消費用品"], up["內銷｜二.中間產品"], up["內銷｜2.消費用品"], g("單位產出勞動成本"))], 3)}
    off = rz(d6(g("領先指標不含趨勢"))); od = {"外銷訂單減存貨": rz(sub(y3(load("orders")["外銷訂單金額"]), ma(yoy(g("製造業存貨價值"))))), "官方領先指標": off}
    return heat, cb, od, hl

def main():
    now = dt.datetime.now(TZ).strftime("%Y-%m-%d"); heat, cb, od, hl = build(); H, C, O = (comp(list(x.values())) for x in (heat, cb, od)); hm, cm, om = max(H), max(C), max(O)
    # 過熱：擴張期間高於門檻的區段，和之後的高峰對照
    ep = []; gap = lambda a, b: (int(b[:4]) - int(a[:4])) * 12 + int(b[5:]) - int(a[5:])
    for m in sorted(H):
        if H[m] >= HOT and not inc(m):
            if ep and pr(m, 1) == ep[-1][1]: ep[-1][1] = m
            else: ep.append([m, m])
    pks = [a for a, _, _ in PK if a >= min(H)]; pre = {a: max((H[pr(a, j)] for j in range(13) if pr(a, j) in H and not inc(pr(a, j))), default=None) for a in pks}; hit = [a for a in pks if pre[a] is not None and pre[a] >= HOT]
    done = [(a, b, next((p for p in pks if p >= a), None)) for a, b in ep]; open_ = [x for x in done if x[2] is None]; clos = [x for x in done if x[2]]; lead = [gap(a, p) for a, _, p in clos]; false = [x for x, l in zip(clos, lead) if l > 18]; last_pk = "2025-08"
    ms = [m for m in H if m <= last_pk and not inc(m)]; ha = auc(np.array([H[m] for m in ms]), np.array([float(any(m <= p <= pr(m, -12) for p in pks)) for m in ms])); hp = 100 * np.mean([v <= H[hm] for v in H.values()]); alarm = open_[-1] if open_ and open_[-1][1] == hm else None
    # 央行：一年後的重貼現率比現在高或低
    po = {**load("policy")["重貼現率"], **RATE}; D = sorted(po); at = lambda d: po[max(x for x in D if x <= d)]; end = now[:7]; pol = {m: at(min(m + "-28", now)) for m in C}
    def dirc(a, b, sg): ms = [m for m in C if a <= m <= b and pr(m, -12) <= end]; y = np.array([float((at(pr(m, -12) + "-28" if pr(m, -12) < end else now) - pol[m]) * sg > 0) for m in ms]); return auc(np.array([C[m] * sg for m in ms]), y) if 3 < y.sum() < len(y) - 3 else None
    up1, up2, dn1, dn2 = dirc("2000-01", "2011-12", 1), dirc("2012-01", "2099", 1), dirc("2000-01", "2011-12", -1), dirc("2012-01", "2099", -1)
    hk = [(d, next((hl[pr(d, j)], pr(d, j)) for j in range(1, 5) if pr(d, j) in hl)) for d in HIKE if d <= end]; hb = [v for d, (v, _) in hk[:-1]]; hc = hl[max(hl)]; ci = {k: v[max(v)] for k, v in cb.items()}; top = max(ci, key=ci.get)
    # 領先：兩季後的 GDP 年增率，逐季外推，基準是只用當季 GDP
    G = load("gdpexp")["實質年增｜GDP"]; mq = lambda m: f"{m[:4]}Q{int(m[5:]) // 3}"; off = od["官方領先指標"]
    def oos(S):
        ms = [m for m in sorted(S) if m[5:] in ("03", "06", "09", "12") and m >= "1989-02" and mq(m) in G and qb(mq(m), -2) in G]; o = {}
        for m in ms:
            tr = [w for w in ms if qb(mq(w), -2) <= mq(m)]
            if m < "2000" or len(tr) < 28: continue
            e = []
            for f in (lambda w: [1, G[mq(w)]], lambda w: [1, G[mq(w)], S[w]]): X = np.array([f(w) for w in tr]); b = np.linalg.solve(X.T @ X + np.diag([0] + [1] * (X.shape[1] - 1)), X.T @ np.array([G[qb(mq(w), -2)] for w in tr])); e.append(G[qb(mq(m), -2)] - float(np.array(f(m)) @ b))
            o[m] = e
        return o
    def gain(o, a="2000", b="2099"): e = np.array([v for m, v in o.items() if a <= m < b]); q = np.sqrt((e ** 2).mean(0)); return 100 * (1 - q[1] / q[0])
    eo, ef = oos(O), oos(off); PER = [("2000 年以來", "2000", "2099"), ("2000–2011", "2000", "2012"), ("2012–2019", "2012", "2020"), ("2020 年以後", "2020", "2099")]; gg = [(n, gain(eo, a, b), gain(ef, a, b)) for n, a, b in PER]
    # 文字
    dl = pr(alarm[0], -max(lead)) if alarm and lead else None; late = dl and pr(hm, -1) <= dl
    sm = lambda v: "強" if v > .5 else "弱" if v < -.5 else "中等"; sg = lambda v: f"{round(v, 3) + (1e-9 if v > 0 else -1e-9):+.2f}".replace("-", "−"); hot, press = alarm is not None, C[cm]; weak = hc < min(hb)
    h1 = ("景氣已進入過熱區" if hot else "景氣還沒過熱") + ("，但訂單仍撐得住" if hot and O[om] > .5 else "，訂單也在轉弱" if O[om] < -.5 else "") + ("，央行壓力偏向升息" if press > .3 else "，央行壓力偏向降息" if press < -.3 else "，央行壓力中性")
    ld = f"這一頁不是搬美國的指標，是用台灣的公開資料自己編的。過熱指數 {sg(H[hm])}，央行壓力指數 {sg(press)}，訂單存貨領先指數 {sg(O[om])}。0 代表過去十年的平均。"
    view = [["景氣過熱", f"{zm(hm)}是 {sg(H[hm])}，高於歷史上 {hp:.0f}% 的月份。" + (f"從{zm(alarm[0])}起超過門檻 {HOT}，已經連續 {gap(alarm[0], hm) + 1} 個月。過去 {len(clos)} 次超過門檻，{max(lead)} 個月內都出現高峰。" + (f"照這個時間推算，這次高峰最晚落在{zm(dl)}前後。所以我們判斷景氣在循環後段，之後的半年走弱風險高。" if late else "這次已經超過過去最長的時間，門檻的參考價值下降。") if hot and clos and not false else f"門檻是 {HOT}，目前還沒超過。" if not hot else "")],
            ["央行壓力", f"{zm(cm)}是 {sg(press)}，一年前是 {sg(C[pr(cm)])}。推力主要來自{top}（{sg(ci[top])}），房貸是 {sg(ci['房貸年增'])}。" + (f"過去 {len(hb)} 輪升息開始前，房貸年增都在 {min(hb):.1f}% 以上，現在只有 {hc:.1f}%。所以我們判斷這輪升息的次數會比較少。" if weak else f"房貸年增 {hc:.1f}%，和過去升息前的水準相當，要留意連續升息。")],
            ["訂單存貨領先", f"{zm(om)}是 {sg(O[om])}，半年前是 {sg(O[pr(om, 6)])}，動能{sm(O[om])}。" + ("訂單成長比存貨快，廠商不必急著減產，所以未來兩季的 GDP 仍有支撐。" if od["外銷訂單減存貨"][om] > .3 else "存貨成長追上訂單，未來兩季的生產有下修風險。" if od["外銷訂單減存貨"][om] < -.3 else "訂單與存貨的成長差不多。")],
            ["三個合起來看", (f"訂單還在，但過熱已經亮燈。所以未來兩季 GDP 仍有支撐，{zm(dl)}之後的風險明顯升高。央行有理由再升息，但沒有房市這個推力，不會連續升很多次。" if hot and late and O[om] > .3 and weak else "過熱亮燈而且訂單轉弱，反轉的時間可能提前。" if hot and O[om] < 0 else "三個指數沒有同時指向同一個方向，維持各頁原本的判斷。")],
            ["改變看法的條件", f"過熱指數跌回 {HOT} 以下，代表降溫。房貸年增超過 {min(hb):.1f}%，代表央行可能連續升息。訂單存貨領先指數轉負，代表反轉提前。目前是 {sg(H[hm])}、{hc:.1f}% 與 {sg(O[om])}。"]]
    ser = lambda S, a: [m for m in sorted(S) if m >= a]; hs, cs, os_ = ser(H, "1992-01"), ser(C, "2000-05"), ser(O, "1992-01"); D2 = lambda d: [[k, v[max(v)], zm(max(v))] for k, v in d.items()]
    blocks = [line("景氣過熱指數", f"資金與股市動能、加班與徵才、出口報價的平均。超過 {HOT} 算過熱。", hs, dict(nheat=[H[m] for m in hs]), dict(nheat="過熱指數"), 121, [["十年", 121], ["全部", len(hs)]], ref=HOT, d=1, step=1, legend_ref="過熱門檻", after=f"高指數的月份之後一年內出現高峰，判斷準確度是 {ha:.2f}（0.5 等於亂猜，1 是完美）。循環日期採國發會認定。"),
              table("過去每次超過門檻之後", "只計算擴張期間。領先月數從第一次超過門檻算到景氣高峰。", ["開始", "景氣高峰", "領先"], [[a.replace("-", "/"), p.replace("-", "/") if p else "還沒出現", f"{gap(a, p)} 個月" if p else f"已 {gap(a, hm) + 1} 個月"] for a, _, p in done], (2,), after=f"{min(H)[:4]} 年以來有 {len(pks)} 次高峰，事前示警 {len(hit)} 次。沒有抓到的是 {'、'.join(p.replace('-', '/') for p in pks if p not in hit)}。所以亮燈要重視，沒亮燈不代表安全。"),
              bars("過熱指數的組成", "標準分數。0 是過去十年的平均。", D2(heat), unit="", d=2, div=True),
              line("央行壓力指數", "房貸年增、聯準會半年變動、進口與生產成本的平均。正值偏向升息。", cs, dict(ncb=[C[m] for m in cs]), dict(ncb="壓力指數"), 121, [["十年", 121], ["全部", len(cs)]], ref=0, d=1, step=1, after=f"判斷一年內會不會升息的準確度，2000 到 2011 年是 {up1:.2f}，2012 年以後是 {up2:.2f}。判斷降息是 {dn1:.2f} 與 {dn2:.2f}。它只能看方向，算不準幅度，也沒有改善下次理監事會的預測，所以政策利率頁的機率模型沒有採用。"),
              bars("央行壓力指數的組成", "標準分數。正值偏向升息。", D2(cb), unit="", d=2, div=True),
              table("每輪升息前的房貸年增率", "第一次升息前最新一個月的數字。", ["第一次升息", "房貸年增"], [[d.replace("-", "/"), f"{v:.1f}%"] for d, (v, _) in hk], (1,), after="我們預測一年後的重貼現率時，單一資料裡最有用的是房貸年增，比核心通膨有用。"),
              line("訂單存貨領先指數", "外銷訂單年增減去製造業存貨年增，再和官方領先指標平均。", os_, dict(nofl=[off.get(m) for m in os_], nord=[O[m] for m in os_]), dict(nofl="只用官方領先指標", nord="訂單存貨領先"), 121, [["十年", 121], ["全部", len(os_)]], ref=0, d=1, step=1),
              table("預測兩季後 GDP，誤差減少多少", "和只用當季 GDP 相比，每季只用當時以前的資料。", ["期間", "本指數", "官方領先指標"], [[n, f"{a:+.0f}%".replace("-", "−"), f"{b:+.0f}%".replace("-", "−")] for n, a, b in gg], (1, 2), after="正值代表預測變準。" + ("全期和官方領先指標差不多。" if abs(gg[0][1] - gg[0][2]) < 3 else "全期比官方領先指標好。" if gg[0][1] > gg[0][2] else "全期比官方領先指標差。") + ("2020 年以後比官方指標好，所以我們多放了訂單與存貨。" if gg[3][1] > gg[3][2] + 3 else "2020 年以後沒有比官方指標好。") + ("2012 到 2019 年反而變差，所以它不是每個時期都有效。" if gg[2][1] < 0 else "")),
              table("試過但不採用的", "2026 年 12 月 23 日的檢驗結果。", ["候選指數", "不採用的原因"], [["晶片設備與機械進口", "對兩季與四季後 GDP 沒有穩定幫助"], ["內需熱度（外食、薪資、零售、徵才）", "預測不了核心通膨與利率"], ["服務物價黏性", "加進利率預測後反而變差"], ["科技與非科技訂單的落差", "對景氣沒有預測力"], ["訂單廣度", "樣本太短，還不能判斷"], ["所有候選指數對核心通膨", "沒有一個能穩定改善一年後的預測"]], ())]
    note = ["我們試了二十多種組合才留下這三個，所以歷史準確度會偏樂觀。景氣高峰次數很少，也不適合精細的統計推論。", "過熱門檻與組成的平均方式都沒有調整過，換成七年或十五年的比較期間，過熱指數的準確度差不多。", "歷史資料是修正後的版本，和當時看到的數字可能不同。官方領先指標每月會回頭修正，這一點影響最大。", "這些指數是研究用的參考，不是官方統計。"]
    emit("native", now, h1, ld, [["景氣過熱", sg(H[hm]), f"{zm(hm)}，門檻 {HOT}"], ["央行壓力", sg(press), f"一年前 {sg(C[pr(cm)])}"], ["訂單存貨領先", sg(O[om]), f"半年前 {sg(O[pr(om, 6)])}"], ["房貸年增", f"{hc:.1f}%", f"過去升息前至少 {min(hb):.1f}%"]], view, blocks, note, ["orders", "ordergoods", "ndc", "m2", "jobserv", "tprice", "upprice", "loans", "fed", "policy", "gdpexp"],
         over=dict(since=alarm[0] if alarm else None, by=dl if late else None), hl=r(hc, 1), hl_min=r(min(hb), 1), heat=r(H[hm]), cbp=r(press), lead_=r(O[om]), spark=dict(months=hs[-61:], heat=[r(H[m]) for m in hs[-61:]]))
    print("區段", done, "命中", hit, "AUC", ha, "漏", [(p, pre[p]) for p in pks if p not in hit], "升息前", hk, "領先", gg, "百分位", hp)

if __name__ == "__main__": main()
