"""利率：期限溢酬、兩種自然利率、公司債壓力、各機構利率預測、決議意外、殖利率曲線檢驗。輸出 data/rates.json。

期限溢酬：十年期殖利率減去未來十年短期利率的預期平均。短率從現在的公債附條件利率，慢慢走向「自然利率＋五年平均核心通膨＋附條件與重貼現率的五年平均差」。
自然利率一：HLW 三變數卡爾曼濾波。台灣資料估不出利率對產出的斜率，所以斜率固定為假設值。二：時變 VAR 的五年後實質利率預測，用遺忘因子，不用 MCMC。
"""
import datetime as dt
import numpy as np
from scipy.optimize import minimize
from fetch import TZ
from finance import RATE
from growth import load, ma, pr, yoy
from page import bars, emit, line, q2m, qb, qn, r, table, zm

# 以下人工填寫，過了 until 就不顯示。機構、2027 年底重貼現率、時點、日期、來源
VIEW = dict(until="2027-03-18", rows=[("摩根大通", 2.375, "2027 年上半年再升兩次", "2026-12-20", "https://udn.com/news/story/7239/9950373"), ("花旗", 2.375, "2027 年 6 月與 12 月", "2026-12-21", "https://news.tvbs.com.tw/money/4068004"),
    ("摩根士丹利", 2.25, "2027 年 6 月", "2026-12-16", "https://news.pchome.com.tw/finance/pinview/20261216/index-79740771610472317003.html"), ("美銀證券", 2.25, "2027 年 3 月", "2026-12-18", "https://www.ctee.com.tw/news/20261218700081-439901"), ("富邦金控", 2.25, "2027 年 3 月", "2026-12-17", "https://news.tvbs.com.tw/money/4067007"),
    ("凱投宏觀", 2.125, "2027 年不動", "2026-12-17", "https://www.investing.com/news/economy-news/taiwan-hikes-benchmark-interest-rate-to-curb-inflation-for-first-time-in-three-years-5092049")])
POLL = {"2026-12": (18, 28, 12.5)}      # 路透調查：預測升息的人數、總人數、升息幅度（基點）。有資料的會議才填
EV = [("2008 年金融海嘯", "2008-09", "2009-03"), ("2011 年歐債危機", "2011-08", "2011-12"), ("2020 年疫情", "2020-03", "2020-04"), ("2022 年快速升息", "2022-07", "2022-10")]

def prep(y, cy, at):
    """季資料：實質值取對數、核心通膨、政策利率。"""
    def qm(S, q): k = [f"{q[:4]}-{int(q[-1]) * 3 - 2 + j:02d}" for j in range(3)]; v = [S[m] for m in k if m in S]; return float(np.mean(v)) if v else None
    qs = [q for q in sorted(y) if q >= "1991Q1" and qm(cy, q) is not None]; pi = np.array([qm(cy, q) for q in qs]); i = np.array([np.mean([at(f"{q[:4]}-{int(q[-1]) * 3 - 2 + j:02d}-15") for j in range(3)]) for q in qs])
    ly = 100 * np.log([y[q] for q in qs]); pe = np.array([np.mean(pi[max(0, t - 3):t + 1]) for t in range(len(qs))]); return qs, ly, pi, i - pe

def hlw(d, ar=-.1, c=.25, lg=.05, sz=.15):
    """狀態：潛在產出三期、成長兩期、其他因素兩期。r*＝c×年化潛在成長＋其他因素。2020–2021 與 2025 年後的產出誤差放寬為三倍。"""
    qs, ly, pi, rr = d; n = len(qs); V = np.array([3. if "2020Q1" <= q <= "2021Q4" or q >= "2025Q1" else 1. for q in qs]); r0 = np.mean(rr[4:24])
    def run(p, out=False):
        a1, a2, bp, by = p[0], p[1], 1 / (1 + np.exp(-p[2])), np.exp(p[3]); s1, s2, s4 = np.exp(p[4:7])
        if a1 + a2 > .97 or a1 + a2 < 0 or abs(a2) > 1: return 1e6
        T = np.zeros((7, 7)); T[0, 0] = T[0, 3] = T[1, 0] = T[2, 1] = T[3, 3] = T[4, 3] = T[5, 5] = T[6, 5] = 1; Q = np.zeros((7, 7)); sg = lg * s4; Q[0, 0] = s4 ** 2 + sg ** 2; Q[0, 3] = Q[3, 0] = Q[3, 3] = sg ** 2; Q[5, 5] = sz ** 2
        g0 = (ly[11] - ly[3]) / 8; x = np.array([ly[3], ly[2], ly[1], g0, g0, r0 - 4 * c * g0, r0 - 4 * c * g0]); P = np.diag([4, 4, 4, .05, .05, .25, .25]); L = 0; R = []; H = np.zeros((2, 7)); H[0] = [1, -a1, -a2, -2 * c * ar, -2 * c * ar, -ar / 2, -ar / 2]; H[1] = [0, -by, 0, 0, 0, 0, 0]
        for t in range(4, n):
            x = T @ x; P = T @ P @ T.T + Q; e = np.array([ly[t] - a1 * ly[t - 1] - a2 * ly[t - 2] - ar / 2 * (rr[t - 1] + rr[t - 2]), pi[t] - bp * pi[t - 1] - (1 - bp) * np.mean(pi[t - 4:t - 1]) - by * ly[t - 1]]) - H @ x
            S = H @ P @ H.T + np.diag([(s1 * V[t]) ** 2, s2 ** 2]); D = S[0, 0] * S[1, 1] - S[0, 1] ** 2; Si = np.array([[S[1, 1], -S[0, 1]], [-S[0, 1], S[0, 0]]]) / D; L += .5 * (np.log(D) + e @ Si @ e); K = P @ H.T @ Si; x = x + K @ e; P = P - K @ H @ P
            if out: R.append((qs[t], 4 * c * x[3] + x[5], 4 * x[3], float(np.sqrt(max(0, 16 * c * c * P[3, 3] + P[5, 5] + 8 * c * P[3, 5])))))
        return R if out else (L if np.isfinite(L) else 1e6)
    o = minimize(run, [1.1, -.25, 0, -2.5, -.5, -1, -.5], method="Nelder-Mead", options=dict(maxiter=900, adaptive=True)); return run(o.x, True)

def tvp(d, lam=.99, kap=.97, h=20):
    """成長、核心通膨、實質利率的兩期 VAR，係數隨時間變。每季用當時的係數往前推五年，實質利率停在哪裡就是自然利率。"""
    qs, ly, pi, rr = d; Z = np.c_[np.r_[np.nan, np.diff(ly) * 4], pi, rr][1:]; qs = qs[1:]; Z[:, 0] = np.clip(Z[:, 0], -8, 14); n, k = Z.shape; X = np.array([np.r_[1, Z[t - 1], Z[t - 2]] for t in range(2, n)]); W, Q = Z[2:], qs[2:]
    B = np.zeros((7, 3)); B[1:4] = np.eye(3) * .8; P = np.diag([4.] + [.2] * 3 + [.05] * 3); o = {}
    for t in range(len(W)):
        P = P / lam; x = X[t]; K = P @ x / (1 + x @ P @ x); B = B + np.outer(K, W[t] - x @ B); P = P - np.outer(K, x) @ P; F = B.copy(); C = np.zeros((6, 6)); C[:3, :3], C[:3, 3:], C[3:, :3] = F[1:4].T, F[4:].T, np.eye(3); rho = max(abs(np.linalg.eigvals(C)))
        if rho > .985: s = .985 / rho; F[1:4] *= s; F[4:] *= s * s; mu = np.mean(W[max(0, t - 59):t + 1], 0); F[0] = mu - mu @ F[1:4] - mu @ F[4:]
        a, b = W[t], X[t][1:4]
        for _ in range(h): a, b = F[0] + a @ F[1:4] + b @ F[4:], a
        o[Q[t]] = float(a[2])
    return o

def surprise(po):
    """每次理監事會的模型意外：實際變動減去事前期望。事前機率只用當時已有的資料估計，和政策利率頁同一套模型。"""
    import json; D = json.load(open("data/policy.json", encoding="utf-8")); days = sorted(po); o = {}
    for q, dn, up in D["bt"]:
        rt = lambda k: po[max(x for x in days if x <= pr(k, -1) + "-01")]; act = (rt(q) - rt(pr(q, 3))) * 100; o[q] = (act, 12.5 * (up - dn))
    return o

def main():
    po = {**load("policy")["重貼現率"], **RATE}; days = sorted(po); at = lambda d: po[max(x for x in days if x <= d)]; now = dt.datetime.now(TZ).strftime("%Y-%m-%d"); rate = at(now); cy = yoy(next(v for k, v in load("cpisp").items() if "即核心物價" in k and "年增" not in k))
    M, B, G = load("money"), load("bond"), load("gdpsa"); y10, rp, cp, on = B["十年期政府公債次級市場利率(%)"], M["公債附條件交易利率-次級市場-1-30天(%)"], M["商業本票-次級市場-31-90天(%)"], M["金融業拆款(%)"]
    # 自然利率
    d1 = prep(G["GDP"], cy, at); d2 = prep({q: G["民間消費"][q] + G["政府消費"][q] + G["資本形成"][q] for q in G["GDP"]}, cy, at); H1 = hlw(d1); alt = [hlw(d1, -.2)[-1][1], hlw(d2)[-1][1], hlw(d1, -.1, 1.)[-1][1]]; T1 = tvp(d1); tv = [tvp(d, l)[max(T1)] for d in (d1, d2) for l in (.98, .99, 1.)]
    h_ = {q: v for q, v, _, _ in H1}; qe = H1[-1][0]; se = H1[-1][3]; rs = (h_[qe] + T1[qe]) / 2; lo, hi = min(alt + tv + [h_[qe]]), max(alt + tv + [h_[qe]]); real = rate - cy[max(cy)]; nom = rs + 2
    # 期限溢酬
    pol = {m: at(m + "-15") for m in rp}; gap = {m: rp[m] - pol[m] for m in rp}; av = lambda S, m, k: float(np.mean([S[pr(m, j)] for j in range(k) if pr(m, j) in S])); star = lambda m: (lambda q: T1[q] if q in T1 else T1[max(T1)])(qb(f"{m[:4]}Q{(int(m[5:]) - 1) // 3 + 1}"))
    def tp(m, half=30, k=60):
        e = star(m) + av(cy, m, k) + av(gap, m, k); a = .5 ** (1 / half); w = a ** np.arange(120); return y10[m] - float(np.mean(e + (rp[m] - e) * w))
    tm = [m for m in sorted(y10) if m in rp and m >= "2003-01"]; TP = {m: tp(m) for m in tm}; tn = tm[-1]; ty = pr(tn); grid = [(tp(tn, h, k), tp(ty, h, k)) for h in (12, 30, 60) for k in (36, 60, 120)]; dtp, dex = TP[tn] - TP[ty], (y10[tn] - TP[tn]) - (y10[ty] - TP[ty])
    xr = {m: y10[m] - (y10[pr(m, -12)] - y10[m]) * 8.6 - float(np.mean([rp[pr(m, -j)] for j in range(12)])) for m in tm if pr(m, -12) in y10 and all(pr(m, -j) in rp for j in range(12))}; co = lambda S: float(np.corrcoef([S[m] for m in xr], [xr[m] for m in xr])[0, 1]); c_tp, c_sl = co(TP), co({m: y10[m] - rp[m] for m in tm})
    # 公司債壓力：五年期公司債減十年公債、商業本票減附條件、淨發行（反向）、退票
    c5 = B["公司債-5年期(%)"]; ks = sorted(c5); med = {m: float(np.median([c5[x] for x in ks[max(0, j - 2):j + 1]])) for j, m in enumerate(ks)}; IS = load("bondiss"); nt = {m: sum(IS["公司債-發行額"].get(pr(m, j), 0) - IS["公司債-償還額"][pr(m, j)] for j in range(12)) / IS["公司債-餘額"][m] * 100 for m in IS["公司債-餘額"] if all(pr(m, j) in IS["公司債-償還額"] for j in range(12))}     # 農曆年當月可能沒有發行，央行留空白
    U = {"公司債利差": {m: med[m] - y10[m] for m in med if m in y10}, "短期票券利差": {m: cp[m] - rp[m] for m in cp if m in rp}, "淨發行減少": {m: -v for m, v in nt.items()}, "退票金額比率": ma(load("bounce")["退票金額比率"])}
    um = [m for m in sorted(U["短期票券利差"]) if m >= "2005-01"]; get = lambda S, m: next((S[pr(m, j)] for j in range(7) if pr(m, j) in S), None); base = {k: np.sort([get(S, m) for m in um if get(S, m) is not None]) for k, S in U.items()}; pct = {k: {m: 100 * np.searchsorted(base[k], get(S, m), "right") / len(base[k]) for m in um if get(S, m) is not None} for k, S in U.items()}; CM = {m: float(np.mean([p[m] for p in pct.values()])) for m in um if all(m in p for p in pct.values())}; cn = max(CM); inev = lambda m: any(a <= m <= b for _, a, b in EV); auc = float(np.mean([[(x > y) + .5 * (x == y) for y in (CM[m] for m in CM if not inev(m))] for x in (CM[m] for m in CM if inev(m))]))
    CB = load("corpbond"); gl = [("AAA", "5年｜AAA"), ("AA", "5年｜AA"), ("A 以下", "5年｜A以下"), ("銀行擔保", "5年｜擔保")]; q3 = lambda S, a: [S[m] for m in S if a >= m > pr(a, 3)]; cbm = max(max(CB[k]) for _, k in gl); md = lambda v: float(np.median(v)) if v else None; rat = [(n, md(q3(CB[k], cbm)), md(q3(CB[k], pr(cbm, 12)))) for n, k in gl]; ra = {n: a for n, a, _ in rat}
    # 決議意外
    SU = surprise(po); sq = sorted(SU); s0 = sq[-1]; act, ex = SU[s0]; TW = load("twse")["加權指數"]; td = sorted(TW); mt = sorted(next(iter(load("cbctext").values()))); zz = []
    for q in sq:
        d = next((x for x in mt if x[:7] == q), None)
        if d and td[0] <= d < td[-1]: i = max(j for j, k in enumerate(td) if k <= d); zz.append((SU[q][0] - SU[q][1], (TW[td[min(i + 1, len(td) - 1)]] / TW[td[i]] - 1) * 100))
    cs = float(np.corrcoef(*zip(*zz))[0, 1]); poll = POLL.get(s0); ps = act - poll[0] / poll[1] * poll[2] if poll else None
    # 殖利率曲線能不能預測景氣
    from cycle import Model, Z; sl = {m: y10[m] - cp[m] for m in y10 if m in cp}; FE = dict(c=Z({m: -v for m, v in sl.items()})); yc = Model(FE, ["c"], 12).score()["auc"]; gy = load("gdpexp")["實質年增｜GDP"]; qa = lambda q: [sl[m] for m in (f"{q[:4]}-{int(q[-1]) * 3 - 2 + j:02d}" for j in range(3)) if m in sl]; z4 = [(np.mean(qa(q)), gy[qb(q, -4)]) for q in gy if qa(q) and qb(q, -4) in gy]; c4 = float(np.corrcoef(*zip(*z4))[0, 1]); er = []
    Qs = [q for q in sorted(gy) if qa(q) and qb(q, -4) in gy]
    for q in Qs:
        tr = [w for w in Qs if qb(w, -4) <= q]
        if len(tr) >= 32: X = np.array([[1, gy[w], np.mean(qa(w))] for w in tr]); yy = np.array([gy[qb(w, -4)] for w in tr]); f = np.array([1, gy[q], np.mean(qa(q))]); er.append((gy[qb(q, -4)] - f @ np.linalg.lstsq(X, yy, rcond=None)[0], gy[qb(q, -4)] - f[:2] @ np.linalg.lstsq(X[:, :2], yy, rcond=None)[0]))
    e_c, e_0 = np.sqrt(np.mean(np.square(er), 0))
    # 文字
    vw = VIEW["rows"] if now < VIEW["until"] else []; vm = float(np.median([x[1] for x in vw])) if vw else None; loose = real < rs - .15
    h1 = ("長天期利率上升，主要是風險補償變貴" if dtp > .3 and dtp > 2 * abs(dex) else "長天期利率上升，主要是升息預期" if dex > .3 else "長天期利率變化不大") + ("，政策仍略為寬鬆" if loose else "，政策接近中性")
    ld = f"十年期公債利率一年從 {y10[ty]:.2f}% 升到 {y10[tn]:.2f}%，其中期限溢酬{'增加' if dtp > 0 else '減少'} {abs(dtp):.1f} 個百分點。自然利率估計約 {rs:.1f}%，換算成名目中性利率約 {nom:.1f}%，重貼現率是 {rate:g}%。"
    view = [["期限溢酬", f"投資人持有十年期公債要求的額外補償是 {TP[tn]:.1f} 個百分點，一年前是 {TP[ty]:.1f}。九種設定都顯示{'增加' if all(a > b for a, b in grid) else '方向不一致'}，幅度在 {min(a - b for a, b in grid):.1f} 到 {max(a - b for a, b in grid):.1f} 之間。預期的短期利率變動 {dex:+.1f}。" + ("所以我們判斷長債下跌主要反映供給與通膨風險，不是市場預期央行大幅升息。" if dtp > .3 and dtp > 2 * abs(dex) else "所以長債下跌主要反映升息預期。" if dex > .3 else "長天期利率沒有明顯的單一推力。")],
            ["自然利率", f"兩種方法分別是 {h_[qe]:.1f}% 與 {T1[qe]:.1f}%，不同設定的範圍是 {lo:.1f}% 到 {hi:.1f}%。實質政策利率是 {real:.1f}%。" + (f"所以政策還有一點寬鬆。照估計值算，離中性約差 {max(1, round((nom - rate) / .125))} 次半碼。" if loose else "所以政策已經接近中性。") + f"但估計誤差超過 {int(se)} 個百分點，我們只用它判斷方向，不拿來推算升息終點。"],
            ["公司債", f"公司債壓力指數 {CM[cn]:.0f}，{'偏高' if CM[cn] >= 70 else '中等' if CM[cn] >= 45 else '偏低'}。" + (f"五年期 AA 級公司債的發行利率近三個月是 {ra['AA']:.2f}%，AAA 級是 {ra['AAA']:.2f}%。一年前兩者是 {rat[1][2]:.2f}% 與 {rat[0][2]:.2f}%。" if ra["AA"] and ra["AAA"] and rat[1][2] and rat[0][2] else "") + ((lambda u: "企業借錢變貴，但各信評一起上升，沒有投資人專門躲開弱公司的現象。" if len(u) > 1 and min(u) > .2 and max(u) - min(u) < .3 else "各信評的變動不一致，要留意較弱的公司。" if len(u) > 1 and max(u) - min(u) >= .3 else "")([a - b for _, a, b in rat if a and b]))]]
    if vw: view.append(["市場怎麼看", f"{len(vw)} 家機構對 2027 年底重貼現率的預測中位數是 {vm:g}%，範圍 {min(x[1] for x in vw):g}% 到 {max(x[1] for x in vw):g}%。這和我們「再升一次半碼後停下」的看法{'一致' if abs(vm - 2.25) < .01 else '不同'}。"])
    view += [["決議意外", f"{zm(s0)}的決議比模型的事前期望{'緊' if act > ex else '鬆'} {abs(act - ex):.0f} 個基點。" + (f"路透調查有 {poll[0]}／{poll[1]} 位經濟學家預測升息，換算的市場意外只有 {ps:+.1f} 個基點。" if poll else "") + f"過去意外和台股隔日漲跌的相關只有 {cs:.2f}，所以理監事會通常不是台股的交易題材。"],
             ["改變看法的條件", f"期限溢酬再升 0.3 個百分點以上，或公司債壓力指數超過 70。目前是 {TP[tn]:.1f} 與 {CM[cn]:.0f}。"]]
    hq = [q for q, *_ in H1 if q >= "2000Q1"]; dr = dict(zip(d1[0], d1[3])); cq = sorted(CM); sm = [q for q in sq if q >= "2007"]
    blocks = [line("十年期公債利率拆成兩塊", "期限溢酬是持有長債的額外補償，其餘是未來十年短期利率的預期平均。做法參考紐約與舊金山聯準銀行。", tm, dict(ex=[y10[m] - TP[m] for m in tm], tp=[TP[m] for m in tm]), dict(ex="預期短期利率", tp="期限溢酬"), 121, [["十年", 121], ["全部", len(tm)]], ref=0, d=1, step=1, after=f"檢驗：期限溢酬和之後一年公債超額報酬的相關是 {c_tp:.2f}，直接看長短天期利差是 {c_sl:.2f}。" + ("兩者差不多，期限溢酬稍好，但數值受模型假設影響。" if c_tp > c_sl + .02 else "所以判斷長債值不值得買，看利差就夠。") + "期限溢酬的用處是分辨利率為什麼動。"),
              line("實質利率與自然利率", "實質利率是重貼現率減核心通膨。低於自然利率代表寬鬆。圖是每季的數字，所以和上方用最新月份算的略有不同。", [q2m(q) for q in hq], dict(rr=[dr[q] for q in hq], hlw=[h_[q] for q in hq], tvp=[T1.get(q) for q in hq]), dict(rr="實質政策利率", hlw="HLW 法", tvp="時變 VAR 法"), 41, [["十年", 41], ["全部", len(hq)]], ref=0, d=1, step=1, lab="q", cols=["s0", "s1", "s2"], after=f"HLW 法的標準誤約 ±{se:.1f} 個百分點。它要先估「利率影響產出」的強度，台灣資料估出來接近零，自然利率會發散。所以我們把強度固定在 0.1，並假設潛在成長每變 1 個百分點，自然利率變 0.25。這是假設，不是估計結果。"),
              line("公司債壓力指數", "公司債利差、短期票券利差、淨發行、退票四項，各換成 2005 年以來的百分位再平均。做法參考紐約聯準銀行。", cq, dict(cmdi=[CM[m] for m in cq]), dict(cmdi="壓力指數"), 121, [["十年", 121], ["全部", len(cq)]], d=0, step=20, zero=True, ref=70, legend_ref="偏高", after=f"目前各項百分位：{'、'.join(f'{k} {p[cn]:.0f}' for k, p in pct.items())}。它分辨四次危機的準確度是 {auc:.2f}（0.5 等於亂猜，1 是完美）。"),
              table("各信評的發行利率", f"五年期公司債，近三個月中位數，到 {zm(cbm)}。櫃買中心發行資料，不含次順位債。", ["信評", "最新", "一年前", "變動"], [[n, f"{a:.2f}%" if a else "沒有發行", f"{b:.2f}%" if b else "沒有發行", f"{a - b:+.2f}" if a and b else "—"] for n, a, b in rat], (1, 2, 3), after="用票面利率計算，每月檔數不多，看方向就好。")]
    if vw: blocks.append(table("各機構對央行利率的預測", "2027 年底的重貼現率。人工整理，下次理監事會後會重填。", ["機構", "2027 年底", "升息時點", "報導日"], [[[n, u], f"{v:g}%", w, d[5:].replace("-", "/")] for n, v, w, d, u in vw], (1,), after="摩根士丹利、美銀與富邦的預測在 12 月 17 日決議前就已提出。彭博彙整的八位外資經濟學家中，有六位認為 2027 年會再升息。"))
    blocks += [bars("最近八次決議的意外", "實際變動減去模型事前期望，單位是基點。正值代表比預期緊。做法參考舊金山聯準銀行。", [[q.replace("-", "/"), SU[q][0] - SU[q][1], f"實際 {SU[q][0]:+.1f}，期望 {SU[q][1]:+.1f}"] for q in sq[:-9:-1]], unit="", d=1, div=True, after="台灣沒有利率期貨，不能像美國用市場價格算意外。我們用自己的模型當作事前期望，所以它量的是「模型沒料到」，不是「市場沒料到」。"),
               line("長短天期利差", "十年期公債減三個月商業本票。", [m for m in sorted(sl) if m >= "2000-01"], dict(sl=[sl[m] for m in sorted(sl) if m >= "2000-01"]), dict(sl="利差"), 121, [["十年", 121], ["全部", len([m for m in sl if m >= "2000-01"])]], ref=0, d=1, step=1, after=f"美國用利差預測衰退，台灣不適用。利差縮小預測一年內景氣收縮的準確度只有 {yc:.2f}，比亂猜的 0.5 還差。它和四季後 GDP 年增率的相關是 {c4:.2f}，加進預測後誤差從 {e_0:.2f} 變成 {e_c:.2f}。所以我們沒有把它放進收縮機率模型。")]
    note = ["櫃買中心每天公布完整的公債與公司債曲線，但使用條款禁止程式下載與轉載，所以這裡用央行與政府資料開放平臺的資料，曲線上的點比較少。", "期限溢酬與自然利率都看不到，只能用模型推估。換一個假設，數字就會變。", "十年期公債利率是月平均，央行約落後一到兩個月公布。"]
    emit("rates", now, h1, ld, [["期限溢酬", f"{TP[tn]:.1f}", f"一年前 {TP[ty]:.1f}，百分點"], ["自然利率", f"{rs:.1f}%", f"實質利率 {real:.1f}%"], ["公司債壓力", f"{CM[cn]:.0f}", f"一年前 {CM[pr(cn)]:.0f}"], ["機構預測中位數", f"{vm:g}%" if vw else "—", "2027 年底重貼現率"]], view, blocks, note, ["bond", "money", "gdpsa", "cpisp", "policy", "corpbond", "bondiss", "bounce", "twse"],
         tp=r(TP[tn]), rstar=r(rs), rstar_lo=r(lo), rstar_hi=r(hi), cmdi=r(CM[cn], 0), spark=dict(months=tm[-61:], tp=[r(TP[m]) for m in tm[-61:]]))
    print("HLW", h_[qe], se, "alt", alt, "TVP", tv, "auc", auc, yc)

if __name__ == "__main__": main()
