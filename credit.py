"""信用：放款動能與信用脈衝、家庭房貸、信用卡循環信用、調整後金融情勢。輸出 data/credit.json。"""
import json
import numpy as np
from growth import load, pr, yoy
from page import bars, due, emit, qb, qn, line, r, table, zm

def gdp4():
    """每個月對應的最近四季名目 GDP 合計（百萬元）。季資料公布前沿用上一季。"""
    G = load("gdp")["國內生產毛額GDP(名目值，百萬元)"]; qs = sorted(G)
    def f(m):
        q = f"{m[:4]}Q{(int(m[5:]) - 1) // 3 + 1}"; p = [x for x in qs if x <= q][-4:]; return sum(G[x] for x in p) if len(p) == 4 else None
    return f
def pay(P, rate, years=30): i = rate / 1200; n = years * 12; return P * i / (1 - (1 + i) ** -n)
def lead(X, N, H=(-12, -6, 0, 6, 12)): return {h: float(np.corrcoef([X[m] for m in X if pr(m, -h) in N], [N[pr(m, -h)] for m in X if pr(m, -h) in N])[0, 1]) for h in H}
def pctl(X, v, a="1998"): s = [x for m, x in X.items() if m >= a]; return 100 * np.mean([x <= v for x in s])

def main():
    L, H, J, B, W, gd = load("lend"), load("loans"), load("jcic"), load("bounce")["退票金額比率"], load("wages"), gdp4(); T = L["放款合計"]; now = max(T); y1 = pr(now)
    Y = {k: yoy(L[k]) for k in L}; own = {"房貸": "消費者貸款-購置住宅貸款-年增率", "建築貸款": "建築貸款-年增率", "其他個人消費貸款": "消費者貸款-其他個人消費性貸款-年增率", "汽車貸款": "消費者貸款-汽車貸款-年增率", "信用卡循環餘額": "消費者貸款-信用卡循環信用餘額-年增率"}; O = {k: H[v] for k, v in own.items()}
    fl = {m: (T[m] - T[pr(m)]) / gd(m) * 100 for m in T if pr(m) in T and gd(m)}; im = {m: fl[m] - fl[pr(m)] for m in fl if pr(m) in fl}; pi = pctl(im, im[now])
    G = json.load(open("data/growth.json", encoding="utf-8")); non = dict(zip(G["months"], G["series"]["non"])); lp = lead(Y["民營企業"], non); li = lead(im, non); F = json.load(open("data/finance.json", encoding="utf-8")); I = json.load(open("data/inflation.json", encoding="utf-8"))
    # 中小企業放款與製造業投資
    SM = load("npl")["中小企業放款"]; sy_ = yoy(SM); sm = max(SM); shr = {m: SM[m] * 1000 / L["民營企業"][m] * 100 for m in SM if m in L["民營企業"]}; CX = load("capex")["固定資產增購額"]; cq = sorted(CX); c4 = {q: sum(CX[qb(q, j)] for j in range(4)) / 1e4 for q in cq if qb(q, 3) in CX}; cy4 = {q: (c4[q] / c4[qb(q, 4)] - 1) * 100 for q in c4 if qb(q, 4) in c4}; cq = max(c4); eq = {f"{m[:4]}Q{int(m[5:]) // 3}": v for m, v in Y["民營企業"].items() if int(m[5:]) % 3 == 0}
    cl = {h: float(np.corrcoef([cy4[q] for q in cy4 if qb(q, -h) in eq], [eq[qb(q, -h)] for q in cy4 if qb(q, -h) in eq])[0, 1]) for h in range(-4, 5)}; hot = cy4[cq] > 10
    # 房貸
    mb, mc, mr = J["房貸餘額"], J["房貸人數"], J["房貸平均利率"]; jm = max(mb); avg = {m: mb[m] * 1e4 / mc[m] for m in mb}; ages = [("20–29 歲", "20-30"), ("30–39 歲", "30-40"), ("40–49 歲", "40-50"), ("50–59 歲", "50-60"), ("60 歲以上", "60以上")]
    nw = W["經常性薪資｜工業及服務業"]; p0 = pay(avg[jm] * 1e4, mr[jm]); wm = min(jm, max(nw)); w12 = np.mean([nw[pr(wm, j)] for j in range(12)]); b10 = pr(jm, 120); w10 = np.mean([nw[pr(b10, j)] for j in range(12)]); p10 = pay(avg[b10] * 1e4, mr[b10])
    new = {m: sum(J["新增房貸金額｜" + a][m] for _, a in ages) for m in mb}; n12 = lambda m: sum(new[pr(m, j)] for j in range(12)); ny = (n12(jm) / n12(pr(jm)) - 1) * 100; hh = {m: H["消費者貸款-小計-原始值"][m] / gd(m) * 100 for m in H["消費者貸款-小計-原始值"] if gd(m)}
    # 多重負債：房貸戶同時有信貸或車貸
    DX = load("debtx"); dxs = lambda b: {m: v / (v + DX[f"有房貸沒{b}｜人數"][m]) * 100 for m, v in DX[f"房貸與{b}都有｜人數"].items()}; X1, X2 = dxs("信貸"), dxs("車貸"); xm = max(X1); xy, x5 = pr(xm), "2019" + xm[4:]; xb = DX["房貸與信貸都有｜信貸餘額"][xm] * 1e4 / DX["房貸與信貸都有｜人數"][xm]; xb5 = DX["房貸與信貸都有｜信貸餘額"][x5] * 1e4 / DX["房貸與信貸都有｜人數"][x5]
    # 信用卡
    R = J["循環信用戶數占比"]; cm = max(R); r12 = {m: np.mean([R[pr(m, j)] for j in range(3)]) for m in R if pr(m, 2) in R}; A = {k: J["循環信用戶數占比｜" + k] for k in ("20–24 歲", "25–29 歲", "30–39 歲", "40–49 歲", "50–59 歲", "60 歲以上")}; b3 = np.mean([B[pr(now, j)] for j in range(3)]) if now in B else np.mean([B[m] for m in sorted(B)[-3:]]); bb = np.mean([v for m, v in B.items() if m >= "2012"])
    CB, KB = load("cbccard"), load("cardbk"); RV, SP = ({**KB[a], **CB[b]} for a, b in (("循環信用餘額", "循環信用餘額"), ("本月簽帳金額", "簽帳金額"))); vm = max(RV); ry, sy = yoy(RV), yoy(SP); vp = max(RV, key=RV.get); s3 = lambda m: sum(SP[pr(m, j)] for j in range(3)); sp3 = (s3(vm) / s3(pr(vm)) - 1) * 100
    DQ, WO = KB["逾期帳款比率"], {m: v / 100 for m, v in KB["本月轉銷呆帳金額"].items()}; WS, PS = ({m: sum(S[pr(m, j)] for j in range(12)) for m in S if pr(m, 11) in S} for S in (WO, KB["本月簽帳金額"])); wr = {m: WS[m] * 100 / PS[m] * 1e4 for m in WS}; dm = max(DQ); dy = DQ[dm] - DQ[pr(dm)]; dqs = "改善" if dy <= -.02 else "惡化" if dy >= .03 else "持平"; bad = DQ[dm] >= .35 or dy >= .05; bigs = [m for m in sorted(RV) if m in ry and pr(m) in RV]
    # 逾放比：房貸與建築貸款（月），各類個人貸款（年底）
    MG, NP = load("mortgage"), load("npl"); hr, cr = ({m: MG[k + "逾放"][m] / MG[k + "餘額"][m] * 100 for m in MG[k + "餘額"]} for k in ("房貸", "建築貸款")); mm = max(hr); my = pr(mm); lo = min(hr, key=hr.get); AL = NP["全體逾放比"]; gb = yoy(MG["建築貸款餘額"])[mm]; gn = yoy(MG["建築貸款逾放"])[mm]
    AN = {n: NP["年底逾放比｜" + k] for n, k in (("房貸", "房貸(含修繕)"), ("車貸", "車貸"), ("信貸與其他", "其他個人放款"), ("現金卡", "現金卡"), ("個人事業用途", "事業體用途(非法人組織)"))}; ye = sorted(AN["房貸"]); oth = AN["信貸與其他"]; hs = "持平" if abs(hr[mm] - hr[my]) < .006 else "上升" if hr[mm] > hr[my] else "下降"
    # 銀行體質
    BK_ = load("fscbank"); CA, T1, NPA, CV = (BK_[k] for k in ("本國銀行資本適足率", "本國銀行第一類資本比率", "本國銀行逾放比率", "本國銀行備抵呆帳覆蓋率")); cam = max(CA); cay = pr(cam); ROE = {m: v * 12 / int(m[5:]) for m, v in BK_["本國銀行淨值報酬率ROE"].items()}; rm_ = max(ROE); thin = CA[cam] < CA[cay] - .3
    # 調整後金融情勢：情勢指數扣掉景氣與通膨能解釋的部分
    fci = dict(zip(F["f"]["months"], F["f"]["series"]["fci"])); core = dict(zip(I["months"], I["series"]["core"])); C = load("cpisp"); cy = next(v for k, v in C.items() if "即核心物價" in k and k.endswith("年增率")); ai = dict(zip(G["months"], G["series"]["ai"]))
    M = [m for m in fci if m in non and m in cy]; X = np.array([[1, non[m], ai[m], cy[m]] for m in M]); y = np.array([fci[m] for m in M]); fit = np.array([m <= "2024-12" for m in M]); b = np.linalg.lstsq(X[fit], y[fit], rcond=None)[0]; res = {m: a - c for m, a, c in zip(M, y, X @ b)}; am = M[-1]; r2 = 1 - np.var((y - X @ b)[fit]) / np.var(y[fit]); la, lr = lead(fci, non), lead(res, non)
    boom = Y["放款合計"][now] >= 9; card_ok = R[cm] <= R[pr(cm, 12)] + .3 and not bad and hr[mm] < .1; ent = Y["民營企業"][now]
    past = [m for m in Y["放款合計"] if m >= "1998" and Y["放款合計"][m] >= 9]; before = [m for m in past if m < "2026"]; span = (before[0], before[-1]) if before else None
    h1 = ("企業借錢的速度是多年來最快" if pctl(Y["民營企業"], ent) >= 95 else "企業放款偏快" if ent > 8 else "放款成長溫和") + "，" + ("家庭還款還沒出問題" if card_ok else "信用卡壓力升高")
    O["信用卡循環餘額"] = ry
    ld = f"{zm(now)}全體銀行放款年增 {Y['放款合計'][now]:.1f}%，民營企業年增 {ent:.1f}%，房貸年增 {O['房貸'][now]:.1f}%。信用卡使用循環信用的人占 {R[cm]:.1f}%，一年前是 {R[pr(cm, 12)]:.1f}%。卡債逾期三個月以上的比率是 {DQ[dm]:.2f}%，一年前是 {DQ[pr(dm)]:.2f}%。"
    view = [["放款", f"這是企業主導的信用擴張。一年前民營企業放款年增 {Y['民營企業'][y1]:.1f}%，現在是 {ent:.1f}%，房貸只從 {O['房貸'][y1]:.1f}% 變成 {O['房貸'][now]:.1f}%，建築貸款還在{'減少' if O['建築貸款'][now] < 0 else '增加'}。" + (f"信用脈衝是 GDP 的 {im[now]:+.1f}%，在 1998 年以來排第 {pi:.0f} 百分位。") + (f"錢主要流向大企業：本國銀行對中小企業的放款只年增 {sy_[sm]:.1f}%。" if ent > sy_[sm] + 3 else "")],
            ["對景氣的意義", f"放款是落後指標，不能拿來預測景氣。民營企業放款和六個月前的非 AI 景氣相關 {lp[-6]:.2f}，和六個月後只有 {lp[6]:.2f}。" + ("所以現在的放款是在追認過去半年的擴張。我們判斷放款年增率半年內還會在 9% 以上，之後隨接單放慢。" + (f"支撐來自投資：製造業近四季增購固定資產 {c4[cq]:.1f} 兆元，年增 {cy4[cq]:.0f}%，而投資領先企業放款約一到兩季。" if hot else "") if boom else "放款會跟著過去半年的景氣走。")],
            ["家庭", f"每位房貸戶平均欠 {avg[jm]:.0f} 萬元，十年前是 {avg[b10]:.0f} 萬元。用 30 年攤還估算，月付額約占平均經常性薪資的 {p0 / w12 * 100:.0f}%，十年前約 {p10 / w10 * 100:.0f}%。" + ("循環信用戶數占比仍在下降，沒有還款壓力升高的跡象。" if R[cm] < R[pr(cm, 12)] else "循環信用戶數占比比一年前高，要注意。") + f"要留意的是多重負債：{X1[xm]:.1f}% 的房貸戶同時有信貸，2019 年同月是 {X1[x5]:.1f}%。這些人的信貸平均 {xb:.0f} 萬元，2019 年是 {xb5:.0f} 萬元。" + ("逾放比還低，但利率上升或失業增加時，這群人會最先受影響。" if X1[xm] > X1[xy] else "")],
            ["信用卡", f"逾期比率比一年前{dqs}。近 12 個月轉銷呆帳 {WS[dm]:.0f} 億元，一年前是 {WS[pr(dm)]:.0f} 億元，2022 年 10 月只有 {WS["2022-10"]:.0f} 億元。{"損失已經從高點回落，" if WS[dm] < WS[pr(dm)] else "損失還在增加，"}相當於簽帳金額的萬分之 {wr[dm]:.0f}，{"低於" if wr[dm] < wr[pr(dm, 120)] else "高於"}十年前的 {wr[pr(dm, 120)]:.0f}。循環信用餘額 {RV[vm] / 100:,.0f} 億元，年增 {ry[vm]:.1f}%，只有 {vp[:4]} 年卡債風暴高點的 {RV[vm] / RV[vp] * 100:.0f}%。" + (f"最近三個月簽帳金額年增 {sp3:.0f}%，遠快於循環餘額，多刷的錢大多有繳清或改成分期。" if sp3 > ry[vm] + 5 else "") + ("我們判斷半年內不會出現卡債問題。" if card_ok else "這是家庭還款壓力升高的訊號。")],
            ["不動產貸款", f"房貸逾放比 {hr[mm]:.3f}%，和一年前比{hs}，仍高於 {zm(lo)}的低點 {hr[lo]:.3f}%。逾放金額 {MG['房貸逾放'][mm] / 100:.0f} 億元。建築貸款逾放比 {cr[mm]:.3f}%，一年前是 {cr[my]:.3f}%；餘額年{'減' if gb < 0 else '增'} {abs(gb):.1f}%，逾放金額卻年{'減' if gn < 0 else '增'} {abs(gn):.0f}%。" .replace("卻", "卻" if gn > 5 else "") + (("變差的是建築貸款，不是房貸。" + ("央行說明，9 月的跳升來自 4 件個案，其中只有 1 件是建商，所以還不是建商全面出問題。" if mm < "2027-02" else "")) if cr[mm] > cr[my] + .01 and hs != "上升" else "") + (f"個人這一邊，要看的是信貸：年底逾放比從 {ye[-4][:4]} 年的 {oth[ye[-4]]:.2f}% 連升到 {ye[-1][:4]} 年的 {oth[ye[-1]]:.2f}%。" if all(oth[a] < oth[b] for a, b in zip(ye[-4:], ye[-3:])) else "")],
            ["銀行", f"本國銀行資本適足率 {CA[cam]:.2f}%，一年前是 {CA[cay]:.2f}%。第一類資本比率從 {T1[cay]:.2f}% 變成 {T1[cam]:.2f}%。" + ("放款成長比資本累積快，所以比率下降，但仍高於法定最低的 10.5%。我們判斷銀行還有能力放款，只是繼續這樣成長，明年會有更多銀行需要增資或發債。" if thin else "資本充足。") + f"逾放比 {NPA[max(NPA)]:.2f}%，備抵呆帳是逾放金額的 {CV[max(CV)] / 100:.1f} 倍。"],
            ["改變看法的條件", f"房貸逾放比升到 0.1% 以上，建築貸款逾放比升到 0.2% 以上，卡債逾期比率升到 0.35% 以上，信用卡循環戶數占比回升到 12.5% 以上，或退票比率連續三個月高於 0.6%。目前是 {hr[mm]:.3f}%、{cr[mm]:.3f}%、{DQ[dm]:.2f}%、{R[cm]:.1f}% 與 {b3:.2f}%。"]]
    ks = [m for m in sorted(T) if pr(m) in T]; js = sorted(mb); rs = sorted(r12); fm = M
    blocks = [line("銀行放款年增率", "全體銀行放款，分民營企業與個人。", ks, dict(tot=[Y["放款合計"][m] for m in ks], ind=[Y["個人"][m] for m in ks], ent=[Y["民營企業"][m] for m in ks]), dict(tot="合計", ind="個人", ent="民營企業"), 121, [["十年", 121], ["全部", len(ks)]], ref=0, d=1, step=5, cols=["s0", "s2", "s1"], after=f"公營事業年增 {Y['公營事業'][now]:.0f}%，但只占放款 {L['公營事業'][now] / T[now] * 100:.0f}%。"),
              line("信用脈衝", "一年新增放款占 GDP 的比率，再減去前一年的比率。正值代表借錢的速度在加快。", sorted(im), dict(imp=[im[m] for m in sorted(im)]), dict(imp="信用脈衝"), 121, [["十年", 121], ["全部", len(im)]], ref=0, d=1, step=5, unit="% GDP", after=f"和非 AI 景氣同月的相關是 {li[0]:.2f}，和六個月前的景氣是 {li[-6]:.2f}，和六個月後是 {li[6]:.2f}。它反映景氣，沒有領先。"),
              line("大企業與中小企業", "放款年增率。民營企業是全體銀行，中小企業是本國銀行。", sorted(sy_), dict(ent=[Y["民營企業"].get(m) for m in sorted(sy_)], sme=[sy_[m] for m in sorted(sy_)]), dict(ent="民營企業", sme="中小企業"), len(sy_), ref=0, d=1, step=5, cols=["s0", "s1"], after=f"中小企業放款相當於民營企業放款的 {shr[sm]:.0f}%，一年前是 {shr[pr(sm)]:.0f}%。兩者的銀行範圍略有不同，比率只看方向。"),
              line("製造業固定資產增購", "經濟部調查，近四季合計，單位是兆元。財務長調查問的是投資計畫，這裡用實際投資代替。", sorted(c4), dict(cx=[c4[q] for q in sorted(c4)]), dict(cx="固定資產增購"), len(c4), d=1, zero=True, step=1, unit=" 兆元", after=f"{qn(cq)}近四季年增 {cy4[cq]:.0f}%。它的年增率和同季企業放款的相關是 {cl[0]:.2f}，和一季後是 {cl[1]:.2f}，和兩季後是 {cl[2]:.2f}，所以有領先性，但樣本只有兩三個投資循環。"),
              bars("各類貸款年增率", f"{zm(now)}。", [[k, v[now], f"一年前 {v[y1]:.1f}%"] for k, v in O.items()], div=True),
              line("房貸與建築貸款逾放比", "本國銀行逾期三個月以上的放款占餘額的比率。", sorted(hr), dict(nall=[AL.get(m) for m in sorted(hr)], con=[cr[m] for m in sorted(hr)], hou=[hr[m] for m in sorted(hr)]), dict(nall="全體放款", con="建築貸款", hou="房貸"), len(hr), d=3, step=.05, r=54, zero=True, cols=["s0", "s2", "s1"], after="建築貸款的筆數少、金額大，一兩件個案就會讓比率跳動。央行說明，2024 年 10 月、2025 年 1 月與 2026 年 9 月的跳升都來自個案。"),
              table("各類個人貸款的年底逾放比", "聯徵中心，用餘額加權。", ["類別", *[y[:4] for y in ye[-4:]]], [[k, *[f"{v[y]:.3f}%" for y in ye[-4:]]] for k, v in AN.items()], (1, 2, 3, 4), after="統計範圍和上圖不同，水準不能直接比，只看方向。車貸只含銀行，租賃公司的車貸不在內。"),
              line("每位房貸戶平均欠款", "聯徵中心，全體銀行。單位是萬元。", js, dict(avg=[avg[m] for m in js]), dict(avg="平均餘額"), len(js), d=0, step=50, unit=" 萬元", after=f"房貸人數 {mc[jm] / 1e4:.0f} 萬人，平均利率 {mr[jm]:.2f}%。近十二個月新增房貸年增 {ny:.0f}%。消費者貸款合計占 GDP {hh[now]:.0f}%，一年前 {hh[y1]:.0f}%，下降是因為 GDP 成長太快。"),
              line("房貸戶同時有信貸或車貸的比率", "聯徵中心，占全部房貸戶的比率。", sorted(X1), dict(xc=[X2.get(m) for m in sorted(X1)], xl=[X1[m] for m in sorted(X1)]), dict(xc="同時有車貸", xl="同時有信貸"), len(X1), d=1, step=5, zero=True, after=f"{zm(xm)}有 {DX['房貸與信貸都有｜人數'][xm] / 1e4:.1f} 萬人同時有房貸與信貸，一年增加 {(DX['房貸與信貸都有｜人數'][xm] - DX['房貸與信貸都有｜人數'][xy]) / 1e4:.1f} 萬人。車貸只含銀行，不含租賃公司。"),
              bars("誰在借新房貸", f"{zm(jm)}新增房貸金額，各年齡占比。", [[a, J["新增房貸金額｜" + k][jm] / new[jm] * 100, k in ("30-40",)] for a, k in ages], d=0, after="、".join(f"{a}平均借 {J['新增房貸金額｜' + k][jm] * 1e4 / J['新增房貸人數｜' + k][jm]:.0f} 萬" for a, k in ages) + "。"),
              line("使用循環信用的人占比", "有信用卡的人當中，沒有全額繳清、用到循環信用的比率。三個月平均。", rs, dict(rev=[r12[m] for m in rs]), dict(rev="循環戶數占比"), len(rs), d=1, after="這比循環餘額好用：餘額會隨刷卡總額變大，戶數占比才看得出有多少人還不出來。"),
              line("卡債逾期比率", "逾期三個月以上的帳款占信用卡應收帳款的比率。", sorted(DQ), dict(dq=[DQ[m] for m in sorted(DQ)]), dict(dq="逾期比率"), 121, [["十年", 121], ["全部", len(DQ)]], d=2, zero=True, step=.1, after=f"2006 年卡債風暴的高點是 {max(DQ.values()):.2f}%。每年六、七月會突然下降，因為刷卡繳稅讓分母變大。所以要和去年同月比。"),
              line("信用卡轉銷呆帳", "銀行認定收不回來而打銷的卡債，近 12 個月合計，單位是億元。做法參考費城聯準銀行的大型銀行信用卡報告。", [m for m in sorted(WS) if m >= "2010-12"], dict(wo=[WS[m] for m in sorted(WS) if m >= "2010-12"]), dict(wo="轉銷呆帳"), 121, [["十年", 121], ["全部", len([m for m in WS if m >= "2010-12"])]], d=0, zero=True, step=20, unit=" 億元", after=f"逾期帳款打銷後就不再算逾期，所以逾期比率低不代表沒有損失，兩個要一起看。2024 年的跳升和逾期比率同時發生，目前兩者都在下降。"),
              line("循環信用餘額", "沒有繳清、開始計息的卡債。單位是千億元。央行資料，最新月份用銀行局資料補上。", bigs, dict(rv=[RV[m] / 1e5 for m in bigs]), dict(rv="循環信用餘額"), len(bigs), [["十年", 121], ["全部", len(bigs)]], d=2, zero=True, step=1, unit=" 千億元", after=f"高點是 {zm(vp)}的 {RV[vp] / 100:,.0f} 億元。{zm(vm)}單月簽帳 {SP[vm] / 100:,.0f} 億元，年增 {sy[vm]:.1f}%。"),
              table("各年齡的循環信用戶數占比", "年輕族群通常最先出現壓力。", ["年齡", zm(cm), "一年前", "三年前"], [[k, f"{v[cm]:.1f}%", f"{v[pr(cm)]:.1f}%", f"{v[pr(cm, 36)]:.1f}%"] for k, v in A.items()], (1, 2, 3)),
              line("銀行的資本適足率", "本國銀行自有資本占風險性資產的比率，每季公布。越低代表吸收損失的能力越薄。", sorted(CA), dict(t1=[T1[m] for m in sorted(CA)], ca=[CA[m] for m in sorted(CA)]), dict(t1="第一類資本", ca="資本適足率"), len(CA), d=1, step=1, cols=["s0", "s1"], after=f"淨值報酬率換算全年約 {ROE[rm_]:.1f}%，一年前 {ROE[pr(rm_)]:.1f}%。獲利在成長，可以補充資本。"),
              line("調整後金融情勢", "金融頁的情勢指數扣掉景氣與核心通膨能解釋的部分。正值代表比景氣該有的狀況更緊。做法參考芝加哥聯準銀行的 ANFCI。", fm, dict(raw=[fci[m] for m in fm], adj=[res[m] for m in fm]), dict(raw="原始", adj="調整後"), 121, [["十年", 121], ["全部", len(fm)]], ref=0, unit="", after=f"景氣與通膨只能解釋原始指數變動的 {r2 * 100:.0f}%。" + f"{zm(am)}調整後是 {res[am]:+.2f}，原始是 {fci[am]:+.2f}，{'比景氣該有的狀況緊' if res[am] > .15 else '比景氣該有的狀況鬆' if res[am] < -.15 else '和景氣該有的狀況差不多'}。和六個月後非 AI 景氣的相關：調整後 {lr[6]:.2f}，原始 {la[6]:.2f}。" + ("調整沒有提高預測力，所以主頁仍用原始指數。" if abs(lr[6]) <= abs(la[6]) + .03 else ""))]
    note = [f"房貸與建築貸款逾放來自金管會銀行局，由人每月讀一次，目前到 {zm(mm)}。一家銀行從 2016 年起申報錯誤，官方只修正 2021 年以後的數字，所以圖從 2021 年開始。" + due(mm, 65), f"卡債逾期、轉銷與簽帳來自銀行局統計資料庫，每天自動檢查，目前到 {zm(dm)}。銀行資本與獲利來自金管會統計指標。", "聯徵中心資料落後約四到五個月。", "房貸月付額用平均餘額、平均利率、30 年本息均攤估算，沒有考慮寬限期與家庭其他收入，只適合看趨勢。", "循環信用金額占應收帳款的比率在繳稅季會突然下降，所以沒有採用。"]
    emit("credit", now, h1, ld, [["放款年增", f"{Y['放款合計'][now]:.1f}%", f"一年前 {Y['放款合計'][y1]:.1f}%"], ["企業放款年增", f"{ent:.1f}%", f"一年前 {Y['民營企業'][y1]:.1f}%"], ["房貸年增", f"{O['房貸'][now]:.1f}%", f"逾放比 {hr[mm]:.2f}%"], ["卡債逾期比率", f"{DQ[dm]:.2f}%", f"一年前 {DQ[pr(dm)]:.2f}%"]], view, blocks, note, ["lend", "loans", "jcic", "debtx", "bounce", "wages", "gdp", "cbccard", "cardbk", "fscbank", "mortgage", "npl", "capex"],
         loan=r(Y["放款合計"][now], 1), ent=r(ent, 1), house=r(O["房貸"][now], 1), impulse=r(im[now], 1), rev=r(R[cm], 1), adj=r(res[am]), spark=dict(months=ks[-61:], tot=[r(Y["放款合計"][m]) for m in ks[-61:]], ent=[r(Y["民營企業"][m]) for m in ks[-61:]]))
    print("分位", pctl(Y["民營企業"], ent), pctl(Y["放款合計"], Y["放款合計"][now]), "過去≥9%", span, "br", b3, bb, b)

if __name__ == "__main__": main()
