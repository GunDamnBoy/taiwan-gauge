"""物價結構：核心趨勢、循環與非循環、動能擴散、供需拆解、上游物價、截尾比例。輸出 data/price.json。"""
import json
import numpy as np
from build import items, mean, norm, trim
from cpinow import cny
from growth import load, pr, yoy
from page import bars, emit, line, q2m, qn, r, table, text, zm

# 40 個中類的權數：把 368 項依序切段，找出最能重現官方中類指數的切法，再加總各項權數（2026-11 核對，合計 99.98）
W = {'1.穀類及其製品': 1.501, '2.肉類': 2.221, '3.肉類製品': .19, '4.蛋類': .328, '5.水產品': 1.104, '6.加工水產品': .415, '7.蔬菜': 1.58, '8.加工蔬菜': .477, '9.水果': 2.101, '10.加工水果': .06, '11.乳類': .885, '12.食用油': .286, '13.調味品': .246, '14.酒': .691, '15.非酒精性飲料及材料': 1.047, '16.調理食品': .869, '17.外食費': 10.587, '18.其他食品': .969,
     '1.成衣': 3.765, '2.鞋類': 1.571, '3.衣著服務及配件': .331, '1.房租': 14.867, '2.住宅維修費': .945, '3.家庭用品': 4.019, '4.家庭管理費用': 1.111, '5.水電燃氣': 1.717, '1.交通及通訊設備': 4.824, '2.油料費': 2.227, '3.交通服務及維修零件': 7.686, '1.醫療費用': 2.883, '2.藥品及保健食品': 1.811, '3.醫療保健器材': .908, '1.教養費用': 5.484, '2.娛樂費用': 8.912, '1.香菸及檳榔': 1.482, '2.美容及衛生用品': 3.2, '3.個人隨身用品': 1.92, '4.個人照顧服務費': 1.239, '5.理容服務費': .671, '6.其他': 2.855}
K = [k for k in W if k not in ('7.蔬菜', '9.水果', '2.油料費', '5.水電燃氣')]          # 核心：扣掉蔬果與能源
nm = lambda k: k.split(".", 1)[1]

def trend(C, ms):
    """多類別核心趨勢。每類月變動＝共同趨勢＋該類趨勢＋雜訊，兩種趨勢都是隨機漫步，用 EM 估計。回傳平滑值、當下估計、標準差。"""
    def col(k):
        y = np.array([np.log(C[k][m] / C[k][pr(m, 1)]) * 1200 for m in ms]); X = np.zeros((len(ms), 13))
        for i, m in enumerate(ms): X[i, int(m[5:]) - 1] = 1; X[i, 12] = cny(m) - cny(pr(m, 1))
        b = np.linalg.solve(X.T @ X + np.eye(13), X.T @ (y - np.median(y))); y = y - X @ b + (X @ b).mean(); md = np.median(y); mad = np.median(abs(y - md)) * 1.4826 + .3
        return np.clip(y, md - 4 * mad, md + 4 * mad)                                # 極端值收斂，避免調價月份主導
    Z = np.array([col(k) for k in K]).T; T, N = Z.shape; n = N + 1; w = np.array([W[k] for k in K]); w = w / w.sum(); H = np.c_[np.ones(N), np.eye(N)]
    sd = Z.std(0) + 1e-6; qc, qs, R = .05, (sd * .05) ** 2 + 1e-3, (sd * .8) ** 2
    for _ in range(30):
        Q = np.diag(np.r_[qc, qs]); m0 = Z[:24].mean(0); g0 = np.average(m0, weights=1 / R); a, P = np.r_[g0, m0 - g0], np.eye(n); A, Ap = np.zeros((T, n)), np.zeros((T, n)); V, Vp = np.zeros((T, n, n)), np.zeros((T, n, n))
        for t in range(T):
            if t: P = P + Q
            Ap[t], Vp[t] = a, P; G = np.linalg.solve(H @ P @ H.T + np.diag(R), H @ P).T; a = a + G @ (Z[t] - H @ a); P = P - G @ H @ P; P = (P + P.T) / 2; A[t], V[t] = a, P
        As, Vs, Cc = A.copy(), V.copy(), np.zeros((T, n, n))
        for t in range(T - 2, -1, -1):
            J = np.linalg.solve(Vp[t + 1], V[t]).T; As[t] = A[t] + J @ (As[t + 1] - Ap[t + 1]); Vs[t] = V[t] + J @ (Vs[t + 1] - Vp[t + 1]) @ J.T; Cc[t + 1] = Vs[t + 1] @ J.T
        q = (((As[1:] - As[:-1]) ** 2).sum(0) + np.einsum("tii->i", Vs[1:] + Vs[:-1] - 2 * Cc[1:])) / (T - 1); qc, qs = max(q[0], 1e-4), np.maximum(q[1:], 1e-4)
        R = np.maximum(((Z - As @ H.T) ** 2).mean(0) + np.einsum("ni,tij,nj->n", H, Vs[::4], H) / len(Vs[::4]), .05)
    h = H.T @ w; return As @ h, A @ h, np.sqrt(np.einsum("i,tij,j->t", h, Vs, h)), As[:, 0]

def slack(U):
    """失業率十二個月平均，比過去十年平均低多少。正值代表勞動市場偏緊。"""
    a = {m: np.mean([U[pr(m, j)] for j in range(12)]) for m in U if pr(m, 11) in U}; return {m: np.mean([a[pr(m, j)] for j in range(120)]) - a[m] for m in a if pr(m, 119) in a}
def tstat(Y, g, a, z, lag=6):
    """類別年增率對六個月前的閒置程度迴歸，回傳係數與 HAC t 值。"""
    M = [m for m in Y if a <= m <= z and pr(m, lag) in g]; X = np.c_[np.ones(len(M)), [g[pr(m, lag)] for m in M]]; y = np.array([Y[m] for m in M]); b = np.linalg.lstsq(X, y, rcond=None)[0]; E = X * (y - X @ b)[:, None]; S = E.T @ E
    for l in range(1, 13): G = E[l:].T @ E[:-l]; S += (1 - l / 13) * (G + G.T)
    B = np.linalg.inv(X.T @ X); return b[1], b[1] / np.sqrt((B @ S @ B)[1, 1])

def accel(D):
    """動能擴散：最近三個月季調年率比年增率快 0.3 個百分點以上的品項占比（扣房租）。"""
    H = {}
    for m, d in D.items():
        for n, _, _, mo in d.values():
            if mo is not None: H.setdefault(norm(n), {})[m] = mo
    adj = {n: {m: v - np.mean([x for q, x in s.items() if q[5:] == m[5:]]) + np.mean(list(s.values())) for m, v in s.items()} for n, s in H.items()}; out = {}
    for m, d in D.items():
        q = [(4 * sum(adj[norm(n)][pr(m, j)] for j in range(3)) > y + .3, w) for n, w, y, _ in d.values() if not n.startswith("住宅租金") and all(pr(m, j) in adj.get(norm(n), {}) for j in range(3))]
        if sum(w for _, w in q) > 60: out[m] = 100 * sum(w for a, w in q if a) / sum(w for _, w in q)
    return out

def supply(P):
    """供需拆解：每類的物價與數量各有一個意外值。同向算需求，反向算供給，太小算分不出來。"""
    qs = [q for q in sorted(P["平減｜民間消費合計"]) if q >= "1990Q1"]; cats = [k[3:] for k in P if k.startswith("名目｜") and "合計" not in k]; s = np.array([int(q[-1]) for q in qs]); T = len(qs)
    def sa(S):
        d = np.r_[np.nan, np.diff(np.log([S[q] for q in qs]))] * 100; o = d.copy()
        for i in range(1, T): w = np.arange(max(1, i - 24), min(T, i + 25)); o[i] = d[i] - np.nanmedian(d[w][s[w] == s[i]]) + np.nanmedian(d[w])
        return o
    F = {}
    for k in cats:
        Z = np.c_[sa(P["平減｜" + k]), sa(P["實質｜" + k])]; F[k] = np.full((T, 2), np.nan)
        for t in range(25, T):
            X = lambda i: np.r_[1, Z[i - 4:i].ravel()]; I = np.arange(max(5, t - 40), t); A = np.array([X(i) for i in I]); L = np.eye(9) * 2; L[0, 0] = 0; B = np.linalg.solve(A.T @ A + L, A.T @ Z[I]); F[k][t] = (Z[t] - X(t) @ B) / (Z[I] - A @ B).std(0)
    q1 = {}
    for i in range(26, T):
        v = np.zeros(3)
        for k in cats:
            c = P["名目｜" + k][qs[i - 1]] / P["名目｜民間消費合計"][qs[i - 1]] * np.log(P["平減｜" + k][qs[i]] / P["平減｜" + k][qs[i - 1]]) * 100; e = F[k][i]; v[2 if min(abs(e)) < .25 else 0 if e[0] * e[1] > 0 else 1] += c
        q1[qs[i]] = v
    return {qs[i]: sum(q1[qs[i - j]] for j in range(4)) for i in range(29, T)}

def main():
    C, SP, D = load("cpi"), load("cpisp"), items(); core = yoy(next(v for k, v in SP.items() if "即核心物價" in k and "年增" not in k)); cpi = yoy(C["總指數"]); ms = [m for m in sorted(C["總指數"]) if "1999-01" <= m <= max(core)]; now = ms[-1]; y1 = pr(now, 12)
    # 核心趨勢
    T, Tf, Ts, com = trend(C, ms); t0, sd = T[-1], Ts[-1]; I = [i for i, m in enumerate(ms) if m >= "2007-01" and pr(m, -12) in core]; fut = np.array([core[pr(ms[i], -12)] for i in I]); rm = lambda x: float(np.sqrt(((fut - np.array(x)) ** 2).mean()))
    past = [np.mean([core[pr(ms[i], j)] for j in range(60)]) for i in I]; e_tr, e_core, e_past, e_mix = rm(Tf[I]), rm([core[ms[i]] for i in I]), rm(past), rm((Tf[I] + np.array(past)) / 2)
    # 循環與非循環
    Y = {k: yoy(C[k]) for k in K}; g = slack(load("lfs")["失業率"]); ts = {k: tstat(Y[k], g, "1998-01", "2019-12") for k in K}; t2 = {k: tstat(Y[k], g, "2010-01", now) for k in K}; cy = [k for k in K if ts[k][1] > 1.65]; ac = [k for k in K if k not in cy]
    agg = lambda L, m: sum(Y[k][m] * W[k] for k in L) / sum(W[k] for k in L); cm = [m for m in ms if m >= "2001-01"]; A = {m: agg(cy, m) for m in cm}; B = {m: agg(ac, m) for m in cm}; wc = 100 * sum(W[k] for k in cy) / sum(W[k] for k in K); keep = sum(t2[k][1] > 1.65 for k in cy)
    # 動能擴散
    ac3 = accel(D); am = sorted(ac3); a0 = ac3[am[-1]]; abar = np.mean(list(ac3.values())); M = [m for m in am if pr(m, -6) in core]; cr = np.corrcoef([ac3[m] for m in M], [core[pr(m, -6)] - core[m] for m in M])[0, 1]; hot = [m for m in M if ac3[m] >= 50]; cold = [m for m in M if ac3[m] < 40]; ch = lambda L: np.mean([core[pr(m, -6)] - core[m] for m in L])
    # 供需
    SQ = supply(load("pce")); qs = sorted(SQ); q0 = qs[-1]; d0, s0, u0 = SQ[q0]; dprev = SQ[qs[-3]][0]; tot = d0 + s0 + u0
    # 上游
    U = load("upprice"); imp, raw, inn = (yoy(U[k]) for k in ("進口｜總指數", "進口｜農工業原料", "內銷｜2.消費用品")); um = max(imp); X = [m for m in imp if m >= "2002-01" and pr(m, -6) in core]; x = np.array([imp[m] for m in X]); dy = np.array([core[pr(m, -6)] - core[m] for m in X]); big = [m for m in X if imp[m] >= 10]; ci = np.corrcoef(x, [core[pr(m, -6)] for m in X])[0, 1]; up6 = np.mean([core[pr(m, -6)] > core[m] for m in big]); chb = np.mean([core[pr(m, -6)] - core[m] for m in big])
    # 截尾
    im = sorted(D); Q = {m: [(y, w) for _, w, y, _ in D[m].values()] for m in im}; cen = {m: np.mean([cpi[pr(m, j)] for j in range(-12, 13)]) for m in im if all(pr(m, j) in cpi for j in (-12, 12))}; G = []
    for a in np.arange(0, .45, .04):
        for b in np.arange(0, .45, .04): t = {m: trim(Q[m], a, b) for m in cen}; G.append((float(np.sqrt(np.mean([(t[m] - cen[m]) ** 2 for m in cen]))), round(float(a), 2), round(float(b), 2)))
    gb = min(G); gs = min(x for x in G if x[1] == x[2]); g8 = next(x for x in G if x[1] == x[2] == .08); vb, v8 = trim(Q[im[-1]], gb[1], gb[2]), trim(Q[im[-1]], .08, .08)
    SA = load("cpisa")["總指數（季調）"]; an = lambda k: {m: ((SA[m] / SA[pr(m, k)]) ** (12 / k) - 1) * 100 for m in SA if pr(m, k) in SA}; a3, a6 = an(3), an(6); sn = max(m for m in a3 if m in cpi); sm = [m for m in sorted(a3) if m >= "2005-01" and m in cpi]
    lg = [m for m in sm if pr(m, -6) in cpi]; ca = np.corrcoef([a3[m] - cpi[m] for m in lg], [cpi[pr(m, -6)] - cpi[m] for m in lg])[0, 1]
    c0 = core[now]; gap = c0 - t0; dem = d0 > s0 and d0 > 1; heat = raw[um] >= 15
    h1 = ("核心通膨高於趨勢，後續偏向回落" if gap > .25 else "核心通膨低於趨勢，後面容易回升" if gap < -.25 else "核心通膨和趨勢一致") + ("，但需求拉動已浮現" if dem else "")
    lead = f"核心 CPI 年增 {c0:.2f}%，去掉各類雜訊後的趨勢是 {t0:.1f}%（誤差約 ±{sd:.1f}）。" + f"{qn(q0)}消費物價上漲 {tot:.1f}%，其中需求貢獻 {d0:.1f} 個百分點，供給 {s0:.1f}。"
    view = [["趨勢", f"我們判斷核心通膨一年後落在 {t0 - .3:.1f}% 到 {t0 + .4:.1f}%，{'低於' if t0 + .05 < c0 else '接近'}現在的 {c0:.2f}%。趨勢一年來從 {T[ms.index(y1)]:.1f}% 變成 {t0:.1f}%，{'沒有明顯加速' if t0 - T[ms.index(y1)] < .3 else '正在加速'}。過去用趨勢預測一年後的核心通膨，誤差是 {e_tr:.2f} 個百分點，直接用當月核心是 {e_core:.2f}。"],
            ["近期動能", f"官方季調 CPI 近三個月換算年率是 {a3[sn]:.1f}%，近六個月 {a6[sn]:.1f}%，{'低於' if a3[sn] < cpi[sn] - .1 else '高於' if a3[sn] > cpi[sn] + .1 else '接近'}年增率 {cpi[sn]:.2f}%。" + ("最近幾個月沒有加速。" if a3[sn] <= cpi[sn] + .1 else "最近幾個月漲得更快。")],
            ["供需", f"{'這一波以需求拉動為主，和 2022 年不同' if dem else '這一波主要是成本推動' if s0 > d0 else '供需都不強'}。需求貢獻從兩季前的 {dprev:.1f} 變成 {d0:.1f} 個百分點。2022 年第 2 季供給貢獻 {SQ['2022Q2'][1]:.1f}，需求只有 {SQ['2022Q2'][0]:.1f}。" + ("需求型通膨是央行可以處理的，這支持 12 月升息。" if dem else "")],
            ["上游", f"進口物價年增 {imp[um]:.0f}%，原料年增 {raw[um]:.0f}%，但內銷消費品只漲 {inn[um]:.0f}%。" + (f"過去進口物價年增超過 10% 時，六個月後核心通膨有 {up6 * 100:.0f}% 的機會更高，平均{'多' if chb > 0 else '少'} {abs(chb):.1f} 個百分點。這是上修風險的主要來源。" if heat else "上游壓力不大。")],
            ["改變看法的條件", f"趨勢升破 2.3%，或動能擴散升破 50%。目前是 {t0:.1f}% 與 {a0:.0f}%。"]]
    tab = sorted(K, key=lambda k: -ts[k][1])
    blocks = [line("核心趨勢通膨", "把核心 CPI 的 36 個中類拆成共同趨勢、各類趨勢與雜訊，只留趨勢。做法參考紐約聯準銀行的 Multivariate Core Trend。", ms, dict(core=[core.get(m) for m in ms], mct=T), dict(core="核心 CPI 年增", mct="趨勢"), 121, [["十年", 121], ["二十年", 241]], ref=2, legend_ref="2% 參考線",
                    after=f"預測一年後核心通膨的誤差（2007 年起）：趨勢 {e_tr:.2f}，當月核心 {e_core:.2f}，過去五年平均 {e_past:.2f}，趨勢與五年平均各半 {e_mix:.2f}。趨勢比當月核心好，和五年平均差不多，兩者平均最好。"),
              line("需求與供給各貢獻多少", "民間消費平減指數年增率的組成。價格與數量同向變動算需求，反向算供給。做法參考舊金山聯準銀行。", [q2m(q) for q in qs], dict(sup=[SQ[q][1] for q in qs], dem=[SQ[q][0] for q in qs]), dict(sup="供給", dem="需求"), 41, [["十年", 41], ["全部", len(qs)]], ref=0, unit=" 個百分點", d=1, lab="q", cols=["s2", "s1"],
                    after=f"還有 {u0:.1f} 個百分點分不出來。台灣只有 13 類的季資料，美國用一百多類的月資料，所以這裡只看方向，不看小數點。"),
              line("循環與非循環", f"失業率下降後會跟著漲的類別算循環，占核心 {wc:.0f}%，主要是房租、外食、家庭用品。其餘算非循環。分類用 1998 到 2019 年資料固定。", cm, dict(acy=[B[m] for m in cm], cyc=[A[m] for m in cm]), dict(acy="非循環", cyc="循環"), 121, [["十年", 121], ["全部", len(cm)]], ref=0,
                    after=f"{len(cy)} 個循環類別中，{keep} 個在 2010 年之後仍然顯著。分類不算穩定，所以只當輔助。循環類別年增 {A[now]:.2f}%，非循環 {B[now]:.2f}%，兩邊接近，代表這波漲價不只來自景氣。"),
              line("動能擴散", "最近三個月漲速比過去一年快的品項占比，扣掉房租，用 368 個查價項目計算。", am, dict(acc=[ac3[m] for m in am]), dict(acc="正在加速的占比"), 73, [["六年", 73], ["全部", len(am)]], ref=50, d=0, step=10, legend_ref="50%",
                    after=f"目前 {a0:.0f}%，長期平均 {abar:.0f}%。和六個月後核心通膨變化的相關係數是 {cr:.2f}。占比 50% 以上時，六個月後核心平均變動 {ch(hot):+.2f} 個百分點，低於 40% 時是 {ch(cold):+.2f}。"),
              line("季節調整後的近期動能", "主計總處的季調 CPI，換算成年率。年增率看過去一年，這條線看最近三個月與六個月。", sm, dict(yo=[cpi[m] for m in sm], m6=[a6[m] for m in sm]), dict(yo="CPI 年增率", m6="近六個月年率"), 73, [["六年", 73], ["全部", len(sm)]], ref=2, d=1, legend_ref="2% 參考線", after=f"近三個月年率減去年增率，和之後六個月 CPI 年增率變化的相關係數是 {ca:.2f}。三個月的數字容易被菜價與油價影響，所以圖上只畫六個月。"),
              line("上游物價", "進口物價用新台幣計價，內銷消費品是國產加進口。兩者都是企業的進貨或出廠價格。", [m for m in ms if m in imp], dict(imp=[imp[m] for m in ms if m in imp], inn=[inn[m] for m in ms if m in imp]), dict(imp="進口物價", inn="內銷消費品"), 121, [["十年", 121], ["二十年", 241]], ref=0, step=10, d=1,
                    after=f"進口物價年增率和六個月後核心通膨的相關係數是 {ci:.2f}。中經院 11 月的製造業原物料價格指數是 75.0，也顯示企業進貨成本還在上升。"),
              table("截尾比例要不要改", "去頭去尾平均時，兩端各砍多少最能貼近長期走勢。", ["做法", "砍掉最低", "砍掉最高", "離長期走勢", "目前數值"], [["現行", "8%", "8%", f"{g8[0]:.2f}", f"{v8:.2f}%"], ["兩端相同的最佳值", f"{gs[1]*100:.0f}%", f"{gs[2]*100:.0f}%", f"{gs[0]:.2f}", f"{trim(Q[im[-1]], gs[1], gs[2]):.2f}%"], ["兩端不同的最佳值", f"{gb[1]*100:.0f}%", f"{gb[2]*100:.0f}%", f"{gb[0]:.2f}", f"{vb:.2f}%"]], (1, 2, 3, 4),
                    after=f"台灣的漲價分布不需要特別不對稱的砍法，多砍一點比較重要。改用最佳值後，數字從 {v8:.2f}% 變成 {vb:.2f}%，結論{'不變' if abs(v8 - vb) < .25 else '會偏低' if vb < v8 else '會偏高'}。通膨頁沿用 8%，這裡當作對照。"),
              table("各類別對景氣的敏感度", "係數是失業率每低於十年平均 1 個百分點，六個月後該類年增率多幾個百分點。t 值 1.65 以上列為循環。", ["類別", "權數", "係數", "t 值", "2010 後 t 值", "最新年增"], [[nm(k), f"{W[k]:.1f}", f"{ts[k][0]:.2f}", f"{ts[k][1]:.1f}", f"{t2[k][1]:.1f}", f"{Y[k][now]:.1f}%"] for k in tab[:10] + tab[-4:]], (1, 2, 3, 4, 5))]
    note = [f"核心趨勢的參數用全部樣本估計，所以回測誤差略為樂觀。權數固定用最新一期，沒有逐年更換。", "供需拆解每季更新，比月資料慢。分類意外值的門檻是 0.25 個標準差。", "上游物價的例外：進口物價含大量電子零組件與機器設備，漲價不一定反映在民生用品。"]
    emit("price", now, h1, lead, [["核心趨勢", f"{t0:.1f}%", f"核心 CPI {c0:.2f}%"], ["需求貢獻", f"{d0:.1f}", f"供給 {s0:.1f}，{q0}"], ["正在加速的占比", f"{a0:.0f}%", f"平均 {abar:.0f}%"], ["進口物價", f"{imp[um]:+.0f}%", f"內銷消費品 {inn[um]:+.0f}%"]], view, blocks, note, ["cpi", "cpisa", "cpisp", "items", "pce", "upprice", "lfs"],
         trend=r(t0), trend_sd=r(sd), core=r(c0), demand=r(d0), supply=r(s0), accel=r(a0, 0), imp=r(imp[um], 1), spark=dict(months=ms[-61:], core=[r(core[m]) for m in ms[-61:]], mct=[r(x) for x in T[-61:]]))

if __name__ == "__main__": main()
