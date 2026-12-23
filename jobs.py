"""勞動市場緊俏程度與生產力拆解。輸出 data/jobs.json。"""
import json
import numpy as np
from growth import load, pr, yoy
from page import bars, emit, line, q2m, qb, qn, r, table, zm

# 勞動部「職位空缺概況調查」。沒有開放資料，每季公布後人工補一筆：(職缺數 萬個, 職缺率, 進入率, 退出率, 招募月數)
MOL = {"2025-06": (26.7, 3.0, 2.36, 2.33, 3.2), "2026-06": (29.6, 3.3, 2.42, 2.30, 3.1)}
LS = .55      # 勞動所得占比的假設，含自營作業者
MOL_URL, UNTIL = "https://www.mol.gov.tw/1607/1632/1633/99227/", "2027-04-10"
GRP = {"製造業": ["C.製造業"], "批發零售": ["G.批發及零售業"], "金融保險": ["K.金融及保險業"], "其他服務": ["H.運輸及倉儲業", "I.住宿及餐飲業", "J.出版影音及資通訊業", "M.專業、科學及技術服務業", "N.支援服務業", "L.不動產及住宅服務業", "R.藝術、娛樂及休閒服務業", "S.其他服務業", "P.教育業", "Q.醫療保健及社會工作服務業", "O.公共行政及國防；強制性社會安全"], "營建": ["F.營建工程業"]}
EM = {"製造業": ["製造業"], "批發零售": ["批發及零售業"], "金融保險": ["金融及保險業"], "其他服務": ["運輸及倉儲業", "住宿及餐飲業", "出版影音及資通訊業", "不動產業", "專業科學及技術服務業", "支援服務業", "醫療保健及社會工作服務業", "藝術娛樂及休閒服務業", "其他服務業", "教育業"], "營建": ["營建工程業"]}

def main():
    V, L, W, E, G, I = load("vacancy"), load("lfs"), load("wages"), load("empind"), load("gdpexp")["實質年增｜GDP"], load("gdpind"); un, ur = L["失業人數"], L["失業率"]; v = {m: x / 1e4 for m, x in V["職缺數｜工業及服務業"].items()}; vr = dict(V["職缺率｜工業及服務業"])
    for m, x in MOL.items(): v[m], vr[m] = x[0], x[1]
    R = {m: v[m] * 10 / un[m] for m in v}; vm = sorted(R); now = vm[-1]; nw = yoy(W["經常性薪資｜工業及服務業"]); wm = max(nw)
    # 緊俏程度與之後一年的經常性薪資
    X = [m for m in vm if all(pr(m, -h) in nw for h in range(1, 13))]; x = np.array([R[m] for m in X]); y = np.array([np.mean([nw[pr(m, -h)] for h in range(1, 13)]) for m in X]); b = np.polyfit(x, y, 1); cc = np.corrcoef(x, y)[0, 1]; imp = np.polyval(b, R[now]); se = float(np.std(y - np.polyval(b, x))); cur = np.mean([nw[pr(wm, j)] for j in range(6)])
    late = [i for i, m in enumerate(X) if m >= "2010"]; cc2 = np.corrcoef(x[late], y[late])[0, 1]; nap = float(np.sqrt(np.mean((y - np.array([np.mean([nw[pr(m, j)] for j in range(12)]) if all(pr(m, j) in nw for j in range(12)) else np.nan for m in X])) ** 2)))
    top = [m for m in vm if R[m] >= R[now] and m < now]; since = max(top)[:4] if top else vm[0][:4]
    # 貝弗里奇曲線：同樣的失業率，職缺率有沒有變高
    z = np.array([ur[m] for m in vm]); k = [i for i, m in enumerate(vm) if "2010" <= m < "2025"]; bb = np.polyfit(z[k], [vr[vm[i]] for i in k], 1); shift = vr[now] - np.polyval(bb, ur[now])
    # 生產力
    qa = lambda S, q: np.mean([S[f"{q[:4]}-{int(q[-1]) * 3 - 2 + j:02d}"] for j in range(3)]); has = lambda S, q: all(f"{q[:4]}-{int(q[-1]) * 3 - 2 + j:02d}" in S for j in range(3)); emp, tw = L["就業人數"], E["總薪資｜工業及服務業"]; g = lambda S, q: (qa(S, q) / qa(S, qb(q, 4)) - 1) * 100
    qs = [q for q in sorted(G) if q >= "2001Q1" and has(tw, qb(q, 4)) and has(tw, q) and has(emp, q)]; eg = {q: g(emp, q) for q in qs}; pg = {q: ((1 + G[q] / 100) / (1 + eg[q] / 100) - 1) * 100 for q in qs}; wg = {q: g(tw, q) for q in qs}; ulc = {q: wg[q] - pg[q] for q in qs}; Q = qs[-1]; p5 = np.mean([pg[q] for q in qs if "2010Q1" <= q <= "2019Q4"])
    # 成長拆解：資本用永續盤存法估計，工時＝就業人數×（160＋加班工時）
    iv = load("gdpexp")["實質值｜固定資本形成"]; ot = load("ndc")["工業及服務業加班工時(小時)"]; iq = sorted(iv); K, k = {}, sum(iv[q] for q in iq[:4]) / 4 / .04
    for q in iq: k = k * .98 + iv[q]; K[q] = k
    hrs = lambda q: qa(emp, q) * (160 + qa(ot, q)); TF = {}
    for q in qs:
        if has(ot, q) and has(ot, qb(q, 4)): l = LS * (hrs(q) / hrs(qb(q, 4)) - 1) * 100; c = (1 - LS) * (K[qb(q)] / K[qb(q, 5)] - 1) * 100; TF[q] = (G[q], l, c, G[q] - l - c)
    tq = sorted(TF); tn = tq[-1]; av = lambda a, b: np.mean([TF[q] for q in tq if a <= q <= b], 0); PD = [("2001–2009", av("2001Q1", "2009Q4")), ("2010–2019", av("2010Q1", "2019Q4")), ("2020–2024", av("2020Q1", "2024Q4")), (f"近四季（到 {tn}）", av(tq[-4], tn))]; t4 = {q: np.mean([TF[qb(q, j)][3] for j in range(4)]) for q in tq if qb(q, 3) in TF}
    tot = E["受僱員工｜工業及服務業"]; rows = []
    for n in GRP:
        c = sum(I[a].get(Q, 0) for a in GRP[n]); e = sum(qa(E["受僱員工｜" + a], Q) for a in EM[n]) - sum(qa(E["受僱員工｜" + a], qb(Q, 4)) for a in EM[n]); rows.append((n, c, 100 * e / qa(tot, qb(Q, 4))))
    ex = pg[Q] - (rows[0][1] - rows[0][2]); exm = [((G[q] - I["C.製造業"][q]) - eg[q]) for q in qs[-4:]]
    tight = R[now] >= np.quantile([R[m] for m in vm if m >= "2010"], .8)
    h1 = ("勞動市場偏緊，薪資還會加速" if tight and imp > cur + .2 else "勞動市場偏緊" if tight else "勞動市場不緊")
    ld = f"{zm(now)}每位失業者對應 {R[now]:.2f} 個職缺，是 {since} 年以來最高。{qn(Q)}每位就業者的產出年增 {pg[Q]:.1f}%，就業人數只增 {eg[Q]:.1f}%。"
    view = [["緊俏程度", f"職缺 {v[now]:.1f} 萬個，一年增加 {v[now] - v[pr(now)]:.1f} 萬個，職缺率 {vr[now]:.1f}%。{"失業人數沒有增加，所以" if un[now] <= un[pr(now)] * 1.01 else ""}每位失業者對應的職缺從 {R[pr(now)]:.2f} 個升到 {R[now]:.2f} 個。" + (f"和 2010 到 2024 年的常態相比，同樣的失業率下職缺率高出 {shift:.1f} 個百分點，代表找人比過去難。" if shift > .2 else "")],
            ["薪資", f"過去緊俏程度和之後一年的經常性薪資成長，相關係數是 {cc:.2f}。依這個關係，未來一年經常性薪資年增 {imp:.1f}%（誤差約 ±{se:.1f}），高於最近半年平均的 {cur:.1f}%。" if imp > cur + .1 else f"依過去的關係，未來一年經常性薪資年增約 {imp:.1f}%，和最近半年平均的 {cur:.1f}% 差不多。"],
            ["生產力", f"{Q} 的產出成長幾乎全部來自生產力，不是多僱人。製造業貢獻 GDP 成長 {rows[0][1]:.1f} 個百分點，但製造業受僱員工對總人數的貢獻只有 {rows[0][2]:+.1f} 個百分點。所以景氣很熱，就業卻不強。扣掉製造業，其餘部分的產出減就業約 {np.mean(exm):.1f} 個百分點（近四季平均）。拆解來看，近四季平均成長 {PD[3][1][0]:.1f}%，其中工時貢獻 {PD[3][1][1]:.1f}、資本貢獻 {PD[3][1][2]:.1f}，剩下 {PD[3][1][3]:.1f} 個百分點歸給總要素生產力。我們判斷這不是效率突然變好，而是 AI 產品的規格與價值提高，所以不能當成長期趨勢。"],
            ["對通膨的意義", f"總薪資年增 {wg[Q]:.1f}%，低於生產力的 {pg[Q]:.1f}%，整體單位勞動成本在下降。這個數字被 AI 產業拉低，不適用於服務業。我們判斷薪資上漲會先反映在外食與個人服務的價格。"],
            ["改變看法的條件", f"每位失業者對應的職缺跌破 0.6 個，或經常性薪資年增率跌破 2.5%。目前是 {R[now]:.2f} 個與 {nw[wm]:.1f}%。"]]
    q5 = qs
    blocks = [line("每位失業者對應幾個職缺", "數字越高，雇主越難找人。1997 到 2024 年是主計總處調查，2025 年起是勞動部調查，兩者只能大致銜接。", vm, dict(vu=[R[m] for m in vm]), dict(vu="職缺÷失業人數"), len(vm), d=2, step=.2, unit=" 個", after=f"調查每年二到四次，圖上每個點的間隔不一。最新一期的招募時間平均 {MOL[now][4]:.1f} 個月。" if now in MOL else None),
              line("職缺率與失業率", "兩條線靠近或交叉，代表勞動市場變緊。", vm, dict(u=[ur[m] for m in vm], v=[vr[m] for m in vm]), dict(u="失業率", v="職缺率"), len(vm), d=1, after=f"2010 年以後只看近期樣本，緊俏程度和之後一年薪資成長的相關是 {cc2:.2f}。用這個關係預測薪資，平均誤差 {se:.2f} 個百分點；直接用過去一年平均，誤差是 {nap:.2f}。"),
              line("生產力與薪資", "生產力是實質 GDP 除以就業人數的年增率。薪資是每人總薪資年增率，含獎金。", [q2m(q) for q in q5], dict(w=[wg[q] for q in q5], p=[pg[q] for q in q5]), dict(w="總薪資", p="生產力"), 41, [["十年", 41], ["全部", len(q5)]], ref=0, d=1, step=5, lab="q", cols=["s2", "s1"], after=f"2010 到 2019 年生產力平均年增 {p5:.1f}%。"),
              table("成長從哪裡來", "年平均，單位是百分點。做法參考舊金山聯準銀行的總要素生產力。", ["期間", "GDP", "工時", "資本", "總要素生產力"], [[n, *[f"{x:.1f}" for x in v]] for n, v in PD], (1, 2, 3, 4), after=f"假設勞動所得占 {LS * 100:.0f}%，資本每年折舊約 8%。勞動占比改成五成或六成，近四季的總要素生產力只變動 {abs(PD[3][1][2] / (1 - LS) - PD[3][1][1] / LS) * .05:.1f} 個百分點。"),
              line("總要素生產力成長", "近四季平均。工時與資本都解釋不了的成長。", [q2m(q) for q in sorted(t4)], dict(tfp=[t4[q] for q in sorted(t4)]), dict(tfp="總要素生產力"), len(t4), ref=0, d=1, step=4, lab="q", after="沒有扣掉產能利用率的變化，所以景氣好時會偏高，景氣差時會偏低。"),
              bars("各行業對 GDP 成長的貢獻", f"{qn(Q)}，單位是百分點。", [[n, c, f"受僱員工貢獻 {e:+.2f} 個百分點"] for n, c, e in rows], unit="", d=1, div=True, after="受僱員工貢獻＝該行業一年增加的人數，占全體受僱員工的比率。產出貢獻大、人數貢獻小，代表成長靠生產力。"),
              table("進入與退出", "進入率與退出率是當月新進、離職人次占受僱員工的比率。", ["時間", "職缺數", "職缺率", "進入率", "退出率", "招募月數"], [[m.replace("-", "/"), f"{x[0]:.1f} 萬", f"{x[1]:.1f}%", f"{x[2]:.2f}%", f"{x[3]:.2f}%", f"{x[4]:.1f}"] for m, x in MOL.items()], (1, 2, 3, 4, 5), after="來源是勞動部職位空缺概況調查。")]
    note = ["職缺調查落後約三個月，且 2025 年換了主辦機關，跨年度比較要保守。", "生產力與薪資那張圖用就業人數計算。成長拆解另外用了加班工時，但正常工時沒有月資料，假設固定每月 160 小時。", "勞動部的數字由人工填寫，下一次更新在 2027 年 3 月底前後。"]
    emit("jobs", now, h1, ld, [["職缺÷失業", f"{R[now]:.2f}", f"一年前 {R[pr(now)]:.2f}"], ["職缺率", f"{vr[now]:.1f}%", f"失業率 {ur[now]:.1f}%"], ["薪資預估", f"{imp:.1f}%", f"最近半年 {cur:.1f}%"], ["生產力年增", f"{pg[Q]:.1f}%", f"就業 {eg[Q]:+.1f}%，{Q}"]], view, blocks, note, ["vacancy", "lfs", "wages", "empind", "gdpexp", "gdpind", "ndc"],
         vu=r(R[now]), wage_next=r(imp, 1), prod=r(pg[Q], 1), src_url=MOL_URL, spark=dict(months=vm[-24:], vu=[r(R[m]) for m in vm[-24:]]))

if __name__ == "__main__": main()
