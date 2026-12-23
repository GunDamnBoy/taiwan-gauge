"""勞動市場：水準與動能、就業警訊、分行業僱用與薪資。輸出 data/labor.json。"""
import datetime as dt, json, re
import numpy as np
from fetch import TZ
from growth import BASE, CON, add, cny, dif, load, ma, neg, pr, yoy

# 警訊三個燈：三個月平均與一年前比。門檻用台灣 2008 年以來的資料校準（樣本內），兩燈以上才算警訊
LIGHTS = [("u", "失業率上升", .1, "個百分點"), ("lay", "因歇業失業的人增加", 5, "%"), ("ui", "失業給付件數增加", 20, "%")]

def main():
    L, C, E, ndc, cp, ip, JS, LV = (load(k) for k in ("lfs", "claims", "empind", "ndc", "cpi", "ip", "jobserv", "leave"))
    N = lambda t: next(v for k, v in ndc.items() if t in k); cpi = next(v for k, v in cp.items() if "總指數" in k and "年增" in k)
    U, EM, LAY, YU, UI = L["失業率"], L["就業人數"], L["失業原因｜業務緊縮或歇業"], L["失業率｜20–24 歲"], C["初次核付｜失業給付"]
    LF = add(EM, L["失業人數"]); EE = E["受僱員工｜工業及服務業"]; OT, NE = N("加班工時"), N("淨進入率"); now, wm = max(U), max(EE)
    rat = lambda a, b: {m: a[m] / b[m] * 100 for m in a if m in b}
    W, TW = yoy(E["經常性薪資｜工業及服務業"]), yoy(E["總薪資｜工業及服務業"]); W3, P3 = ma(W), ma(cpi); RW = {m: W3[m] - P3[m] for m in W3 if m in P3}
    m0 = [m for m in sorted(U) if BASE[0] <= m]
    def score(items):
        """每項換成標準分數後平均。缺值的月份用有值的項目，至少要六成。"""
        X = np.array([[s.get(m, np.nan) for s in items.values()] for m in m0]); b = np.array([m <= BASE[1] for m in m0])
        Z = np.clip((X - np.nanmean(X[b], 0)) / np.nanstd(X[b], 0), -3, 3); ok = (~np.isnan(Z)).mean(1) >= .6
        for i in range(max(1, len(Z) - 2), len(Z)): Z[i] = np.where(np.isnan(Z[i]), Z[i - 1], Z[i])   # 最近兩個月還沒公布的項目沿用上一期，指數才不會因缺項跳動
        return {m: float(np.nanmean(z)) for m, z, k in zip(m0, Z, ok) if k}, {n: dict(zip(m0, Z[:, i])) for i, n in enumerate(items)}
    y12 = lambda S: ma(S, 12)
    level, ZL = score({"失業率（反向）": neg(y12(U)), "青年失業率（反向）": neg(y12(YU)), "因歇業失業占勞動力（反向）": neg(y12(rat(LAY, LF))), "失業給付占受僱員工（反向）": neg(y12(rat(UI, EE))), "加班工時": y12(OT), "員工淨進入率": y12(NE)})
    mom, ZM = score({"受僱員工": ma(yoy(EE)), "就業人數": ma(yoy(EM)), "失業率變化（反向）": neg(ma(dif(U))), "因歇業失業（反向）": neg(ma(yoy(LAY))), "失業給付（反向）": neg(ma(yoy(UI))), "加班工時": ma(cny(yoy(OT))), "實質經常性薪資": RW, "求供倍數變化": ma(dif(JS["求供倍數｜有效"]))})
    lm = [m for m in m0 if m in level and m in mom]; ln = lm[-1]
    sig = dict(u=ma(dif(U)), lay=ma(yoy(LAY)), ui=ma(yoy(UI))); latest = {k: max(v) for k, v in sig.items()}
    lights = [dict(id=k, n=n, th=th, unit=u, v=sig[k][latest[k]], m=latest[k], on=sig[k][latest[k]] >= th) for k, n, th, u in LIGHTS]
    am = [m for m in sorted(sig["u"]) if m >= BASE[0]]; grid = {k: [None if m not in sig[k] else int(sig[k][m] >= th) for m in am] for k, _, th, _ in LIGHTS}
    cnt = [sum(grid[k][i] or 0 for k in grid) for i in range(len(am))]; spells = []
    for m, c in zip(am, cnt):
        if c >= 2:
            if spells and pr(m, 1) == spells[-1][1]: spells[-1][1] = m
            else: spells.append([m, m])
    # 廣度：失業給付比一年前多一成以上的縣市與行業（每月平均不到 50 件的不算，避免雜訊）
    def breadth(kind):
        S = {k: v for k, v in C.items() if f"｜{kind}｜" in k and max(v) == max(UI) and len(v) >= 190}; S = {k: v for k, v in S.items() if np.mean([v[m] for m in sorted(v)[-36:]]) >= 50}
        Y = {k: yoy(ma(v, 6)) for k, v in S.items()}; ms = [m for m in sorted(UI) if m >= "2012-06"]
        return {m: float(np.mean([Y[k][m] >= 10 for k in Y if m in Y[k]]) * 100) for m in ms}, len(S)
    bi, ni = breadth("行業"); bc, nc = breadth("縣市"); bm = sorted(bi)
    ind = sorted((dict(n=k[5:], d=(v[wm] - v[pr(wm)]) / 1000, y=yoy(v)[wm], w=ma(yoy(E["經常性薪資｜" + k[5:]]))[wm], pay=E["經常性薪資｜" + k[5:]][wm]) for k, v in E.items() if k.startswith("受僱員工｜") and "工業及服務業" not in k and wm in v), key=lambda x: -x["d"])
    tot = (EE[wm] - EE[pr(wm)]) / 1000
    b21 = lambda S: {m: v / np.mean([S[f"2021-{i:02d}"] for i in range(1, 13)]) * 100 for m, v in S.items()}
    PR, ME = ma(b21({k.split()[0]: v for k, v in ip.items()}["C"]), 12), ma(b21(E["受僱員工｜製造業"]), 12); pm = [m for m in sorted(PR) if m >= "2019-01" and m in ME]
    # 失業給付：製造業與服務業分開看，加上今年累計
    key = lambda n: n.replace("、", ""); cu = {key(k.split("｜")[2]): v for k, v in C.items() if "｜行業｜" in k and max(v) == max(UI)}; um = max(UI)
    s3 = lambda v, m: sum(v.get(pr(m, j), 0) for j in range(3)); g3 = lambda v: (s3(v, um) / s3(v, pr(um)) - 1) * 100
    SV = [v for k, v in cu.items() if not re.match("農林|礦業|製造|電力|用水|營建", k)]; svc = (sum(s3(v, um) for v in SV) / sum(s3(v, pr(um)) for v in SV) - 1) * 100; mfg = g3(cu["製造業"])
    ytd = lambda y: sum(v for m, v in UI.items() if m[:4] == y and m[5:] <= um[5:]); cy = (ytd(um[:4]) / ytd(str(int(um[:4]) - 1)) - 1) * 100; bnow, bavg = bi[bm[-1]], float(np.mean(list(bi.values())))
    for x in ind: x["ui"] = g3(cu[x["n"]]) if x["n"] in cu and s3(cu[x["n"]], um) >= 150 else None
    cool = svc > 5 and bnow >= 50
    def since(S):
        """同月份比，上一次低於或等於現在是哪一年。"""
        y = [m for m in S if m[5:] == now[5:] and m < now and S[m] <= S[now]]; return int(max(y)[:4]) if y else None
    su, sl = since(U), since(LAY); dE, dLF = EM[now] - EM[pr(now)], LF[now] - LF[pr(now)]; n_on = sum(x["on"] for x in lights); rw = RW[wm]; w = W3[wm]; tw = ma(TW, 12)[wm]
    # 求才：公立就業服務機構。水準受管道使用習慣影響，只看和一年前的變化
    OR, OP, SK = JS["求供倍數｜有效"], JS["求才人數｜有效"], JS["求職人數｜有效"]; jm = max(OR); oy = yoy(OP); d3 = ma(dif(OR)); o3 = ma(oy); run = 0
    while pr(jm, run) in oy and OR[pr(jm, run)] < OR[pr(jm, run + 12)]: run += 1
    loose = all(d3[pr(jm, k)] <= -.08 for k in range(3)); jl = max((m for m in OR if m < jm and OR[m] <= OR[jm]), default=None)
    ep = []
    for m in sorted(o3):
        if o3[m] <= -5:
            if ep and pr(m, 1) == ep[-1][1]: ep[-1][1] = m
            else: ep.append([m, m])
    du9 = {a: sig["u"].get(pr(a, -9)) for a, _ in ep}; ep = [a for a, _ in ep if du9[a] is not None and a < "2025"]; bad = [a for a in ep if du9[a] >= .3]
    from jobs import MOL as VA; vk = max(VA)
    LW = LV["實際實施人數｜月中"]; LE = LV["事業單位家數｜月中"]; lw = max(LW)
    lv, mo, mo6 = level[ln], mom[ln], mom[pr(ln, 6)]
    tight = lv > .5; low = f"是 {su} 年以來同月最低" if su and int(now[:4]) - su >= 5 else "與近年相近"
    h1 = "就業警訊亮起" if n_on >= 2 else ("就業市場仍偏緊，但正在轉鬆" if tight and loose else "就業市場仍很緊，服務業開始降溫" if tight and cool else "就業市場很緊，僱用持續增加" if tight and mo > 0 else "就業市場很緊，成長放慢" if tight else "就業市場轉弱" if mo < -.5 else "就業市場接近長期平均")
    lead = f"失業率 {U[now]:.2f}%，{low}。就業人數一年來{'增加' if dE > 0 else '減少'} {abs(dE)/10:.1f} 萬人，勞動力{'增加' if dLF > 0 else '減少'} {abs(dLF)/10:.1f} 萬人。" + (f"公立就業服務的求供倍數降到 {OR[jm]:.2f}，是 {jl[:4]} 年 {int(jl[5:])} 月以來最低。" if loose and jl and int(jm[:4]) - int(jl[:4]) >= 3 else "")
    view = [f"因歇業或業務緊縮而失業的有 {LAY[now]/10:.1f} 萬人" + (f"，{f'是 {sl} 年以來同月最低' if int(now[:4]) - sl >= 5 else '與近年相近'}" if sl else "") + f"，企業沒有大量裁員。但失業給付今年累計年增 {cy:.0f}%。" + f"近三個月服務業年增 {svc:.0f}%，製造業年增 {mfg:.0f}%。{ni} 個行業裡，{bnow:.0f}% 近半年比一年前多一成以上，縣市是 {bc[bm[-1]]:.0f}%。",
            f"{int(jm[5:])} 月公立就業服務機構每位求職者分到 {OR[jm]:.2f} 個職缺，一年前是 {OR[pr(jm)]:.2f}。求才人數年增 {oy[jm]:+.0f}%，求職人數年增 {yoy(SK)[jm]:+.0f}%。" + (f"這個比率已經連續 {run} 個月低於一年前。" if run >= 3 else "") + f"但求才減少不等於失業會大增：2024 年以前，求才人數年減 5% 以上有 {len(ep)} 段，只有 {'、'.join(a[:4] for a in bad)} 年那次失業率隨後明顯上升。" + (f"企業職缺調查到 {vk[:4]} 年 {int(vk[5:])} 月仍在增加，方向相反，但資料較舊。" if VA[vk][0] > VA.get(pr(vk), (1e9,))[0] else "") + f"減班休息只有 {LW[lw]:,.0f} 人，一年前是 {LW[pr(lw)]:,.0f} 人。",
            (f"我們判斷就業會放慢，但不會急跌。壓力在服務業，不在製造業，和非 AI 復甦面窄的現象一致。企業先少開職缺，而不是裁員。" if cool and n_on < 2 else "我們判斷就業正在惡化，企業會先減少加班與新聘。" if n_on >= 2 else "我們判斷就業會維持穩定。")
            + f"經常性薪資近三個月年增 {w:.1f}%，扣掉物價只剩 {rw:.1f}%。含獎金的總薪資近一年平均年增 {tw:.1f}%，成長多半在獎金。" + ("所以薪資目前不會推升通膨。" if w < 3.5 else "薪資成長已經偏快，要留意傳到服務價格。"),
            f"三個警訊燈目前亮 {n_on} 個。亮兩個以上，或求才人數三個月平均年減超過 10%（目前 {o3[jm]:.0f}%），我們就轉為保守。經常性薪資年增超過 3.5%，代表缺工開始推升成本，我們會上調通膨看法。"]
    r = lambda v: None if v is None or v != v else round(float(v), 3); mn = lambda t: re.sub(r"-(?=\d)", "−", t); z3 = lambda Z, m: [dict(n=k, z=r(v.get(m, np.nan))) for k, v in Z.items()]
    wmths = [m for m in sorted(W3) if m >= "2015-01" and m in P3]; today = dt.datetime.now(TZ); print("廣度", [(m, round(bi[m]), round(bc[m])) for m in bm[-14:]], round(bavg))
    out = dict(updated=today.strftime("%Y-%m-%d %H:%M"), month=now, wage_month=wm, ui_month=max(UI), h1=mn(h1), lead=mn(lead), view=[mn(t) for t in view], con=CON, months=lm, series=dict(level=[r(level[m]) for m in lm], mom=[r(mom[m]) for m in lm]), items=dict(level=z3(ZL, ln), mom=z3(ZM, ln)),
        u=U[now], u_prev=U[pr(now)], since=su, lay=LAY[now], dE=r(dE), dLF=r(dLF), wage=r(w), real=r(rw), total=r(tw), lights=[{**x, "v": r(x["v"]), "on": bool(x["on"])} for x in lights], alarm=dict(months=am, grid=grid, cnt=cnt, spells=spells),
        breadth=dict(months=bm, series=dict(bi=[r(bi[m]) for m in bm], bc=[r(bc[m]) for m in bm]), ni=ni, nc=nc), ind=[{k: (v if k == "n" else r(v)) for k, v in x.items()} for x in ind], ind_total=r(tot), ind_up=sum(x["d"] > 0 for x in ind),
        gap=dict(months=pm, series=dict(prod=[r(PR[m]) for m in pm], emp=[r(ME[m]) for m in pm])), pay=dict(months=wmths, series=dict(wage=[r(W3[m]) for m in wmths], cpi3=[r(P3[m]) for m in wmths])),
        svc=r(svc), mfg=r(mfg), ytd=r(cy), cool=bool(cool), bavg=r(bavg),
        jobserv=dict(months=[m for m in sorted(OR) if pr(m, 2) in OR], series=dict(jr=[r(np.mean([OR[pr(m, j)] for j in range(3)])) for m in sorted(OR) if pr(m, 2) in OR])), job=dict(m=jm, v=OR[jm], p=OR[pr(jm)], new=JS["求供倍數｜新登記"][jm], new_p=JS["求供倍數｜新登記"][pr(jm)], loose=bool(loose)),
        leave=dict(months=sorted(LW), series=dict(lvn=[LW[m] / 1000 for m in sorted(LW)])), lv=dict(m=lw, v=LW[lw], p=LW[pr(lw)], firms=LE[lw], firms_p=LE[pr(lw)]))
    json.dump(out, open("data/labor.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    print(now, h1); print(lead); print(*view, sep="\n"); print({k: out[k] for k in ("items", "lights", "wage", "real", "total", "ind_total", "ind_up")}, spells, "水準", r(lv), "動能", r(mo), r(mo6), "廣度", r(bi[bm[-1]]), r(bc[bm[-1]]), ni, nc, "生產/僱用", out["gap"]["series"]["prod"][-1], out["gap"]["series"]["emp"][-1])
    if __name__ == "__main__": print([(m, r(level[m]), r(mom[m])) for m in lm if m[5:] in ("06", "12")])

if __name__ == "__main__": main()
