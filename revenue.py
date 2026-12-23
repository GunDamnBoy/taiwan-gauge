"""營收領先：上市櫃公司最新月營收的廣度與集中度，以及用外銷訂單和股價預測全體企業的銷售額。輸出 data/revenue.json。

開放平臺的月營收只有最新一期，不能回測。所以領先模型用財政部的全體企業銷售額（稅籍，兩個月合計，2013 年起）檢驗。
"""
import datetime as dt
import numpy as np
from fetch import TZ
from finance import month
from growth import cny, load, pr, yoy
from page import bars, emit, line, r, table, zm

TECH = {"半導體業", "電子零組件業", "電腦及週邊設備業", "光電業", "通信網路業", "其他電子業", "電子通路業", "資訊服務業", "數位雲端"}
SKIP = {"金融保險業", "金融業", "存託憑證"}      # 金融業的營收含投資損益，波動太大
two = lambda S: {m: S[m] + S[pr(m, 1)] for m in S if int(m[5:]) % 2 == 0 and pr(m, 1) in S}
nxt = lambda S: {pr(m, 1): v for m, v in S.items()}          # 銷售額公布時，後一個月的訂單與股價已經知道

def cross():
    """最新一期的公司別資料：{期別: [(產業, 代號, 名稱, 當月, 去年同月)]}"""
    L = load("listrev"); o = {}
    for k, S in L.items():
        t, mk, ind, code, nm = k.split("｜")
        if t != "當月" or ind in SKIP: continue
        P = L.get(f"去年同月｜{mk}｜{ind}｜{code}｜{nm}", {})
        for m, v in S.items():
            if m in P: o.setdefault(m, []).append((ind, code, nm, v, P[m]))
    return o

def fit(y, F, h, start="2018-06", n0=24):
    """用 m 月已知的數字預測 h 個月後的年增率，逐期外推。回傳誤差（模型、沿用現況、2023 年起的兩者）與最新預測。"""
    f = lambda m: [1, y[m]] + [S[m] for S in F]; ok = [m for m in sorted(y) if all(m in S for S in F)]
    def go(m, tr):
        A = np.array([f(q) for q in tr]); sd = A.std(0) + 1e-9; sd[0] = 1; Z = A / sd; R = np.eye(Z.shape[1]); R[0, 0] = 0; return float(np.array(f(m)) / sd @ np.linalg.solve(Z.T @ Z + R, Z.T @ np.array([y[pr(q, -h)] for q in tr])))
    e = []; path = {}
    for m in ok:
        if m < start or pr(m, -h) not in y: continue
        tr = [q for q in ok if pr(q, -h) <= m and pr(q, -h) in y]
        if len(tr) >= n0: p = go(m, tr); path[pr(m, -h)] = p; e.append((m, y[pr(m, -h)] - p, y[pr(m, -h)] - y[m]))
    rm = lambda i, a="0": float(np.sqrt(np.mean([x[i] ** 2 for x in e if x[0] >= a]))); m = ok[-1]; return dict(err=rm(1), naive=rm(2), err2=rm(1, "2023"), naive2=rm(2, "2023"), n=len(e), m=m, now=go(m, [q for q in ok if pr(q, -h) in y]), path=path)

def main():
    now = dt.datetime.now(TZ).strftime("%Y-%m-%d"); X = cross(); cm = max(X); R = X[cm]; g = lambda L: (sum(x[3] for x in L) / sum(x[4] for x in L) - 1) * 100; up = lambda L: 100 * np.mean([x[3] > x[4] for x in L if x[4] > 0]); gr = lambda L: float(np.median([(x[3] / x[4] - 1) * 100 for x in L if x[4] > 0]))
    te, no = [x for x in R if x[0] in TECH], [x for x in R if x[0] not in TECH]; base = sum(x[4] for x in R); top = sorted(R, key=lambda x: x[4] - x[3])[:10]; tc = 100 * sum(x[3] - x[4] for x in top) / sum(x[3] - x[4] for x in R); ex = [x for x in R if x not in top]
    IND = sorted(((i, [x for x in R if x[0] == i]) for i in {x[0] for x in R}), key=lambda a: -sum(x[3] - x[4] for x in a[1])); IND = [a for a in IND if len(a[1]) >= 5 and a[0] != "其他"]
    # 全體企業銷售額與領先模型
    E = load("entsale"); Y = {k: yoy(two(E["銷售額｜" + k])) for k in ("總計", "製造業", "批發零售", "電子零組件")}; n = load("ndc"); stk = dict(next(v for k, v in n.items() if "股價指數" in k)); T = load("twse")["加權指數"]; d = sorted(T); [stk.setdefault(m, v) for m, v in month(d, [T[x] for x in d]).items()]
    F = [nxt(cny(yoy(load("orders")["外銷訂單金額"]))), nxt(yoy(stk))]; K = ("總計", "製造業", "批發零售"); M = {(k, h): fit(Y[k], F, h) for k in K for h in (2, 4, 6)}; m0 = M["製造業", 4]["m"]; A = M["製造業", 4]; cut = 100 * (1 - A["err"] / A["naive"]); cur = {k: Y[k][m0] for k in K}
    d6 = M["製造業", 6]["now"] - cur["製造業"]; se6 = M["製造業", 6]["err"]; slow = d6 < -se6; fast = d6 > se6; narrow = g(R) - gr(R) > 8; wide = up(R) > 65; nat = g(no); far = max(abs(S[A["m"]]) for S in F[:1]) > np.quantile([abs(v) for m, v in F[0].items() if m >= "2014"], .95)
    h1 = f"企業營收{'成長會放慢' if slow else '仍在加速' if fast else '成長維持高檔' if cur['製造業'] > 15 else '成長平穩'}" + ("，多數公司受惠，但金額集中在大公司" if wide and narrow else "，而且只有少數公司成長" if narrow else "")
    ld = f"{zm(cm)}上市櫃公司營收年增 {g(R):.1f}%，排在正中間的公司年增 {gr(R):.1f}%。我們估計製造業營收年增率到 {zm(pr(m0, -6))}約 {M['製造業', 6]['now']:.0f}%，{zm(m0)}是 {cur['製造業']:.0f}%。"
    view = [["現在", f"科技業營收年增 {g(te):.1f}%，非科技業年{'增' if nat >= 0 else '減'} {abs(nat):.1f}%。有 {up(R):.0f}% 的公司營收比去年高，非科技業是 {up(no):.0f}%。增加最多的十家公司，占全部增加金額的 {tc:.0f}%。扣掉這十家，其餘公司年增 {g(ex):.1f}%。"],
            ["未來半年", f"模型用外銷訂單與股價推估。製造業營收年增率在 {zm(pr(m0, -2))}約 {M['製造業', 2]['now']:.0f}%，{zm(pr(m0, -4))}約 {A['now']:.0f}%，{zm(pr(m0, -6))}約 {M['製造業', 6]['now']:.0f}%。" + ("方向是放慢。" if slow else "方向是加速。" if fast else f"和現在的差距小於平均誤差（±{se6:.0f}），所以看成持平在高檔。") + ("目前訂單成長是 2014 年以來少見的高點，模型沒有這種經驗，誤差會比平常大。" if far else "")],
            ["對投資的意義", ("大公司拉高了加總數字，大盤的營收會比多數公司好看。所以看個別公司的營收，比看大盤的加總更有用。" if narrow else "營收成長分散在多數公司，大盤的獲利動能比較穩。") + ("年增率從高點放慢的階段，分析師上修獲利的幅度通常也會縮小。" if slow else "")],
            ["改變看法的條件", f"有成長的公司比率跌破 60%，代表擴散結束。非科技業營收轉為年減，代表內需轉弱。目前是 {up(R):.0f}% 與 {nat:+.1f}%。".replace("-", "−")]]
    ms = [m for m in sorted(Y["製造業"])]; fut = [pr(m0, -h) for h in (2, 4, 6)]; xs = ms + fut; P = A["path"]
    blocks = [line("製造業營收年增率與模型估計", "財政部稅籍銷售額，兩個月合計。估計線是四個月前就能算出的數字，最後三點是往前估計。", xs, dict(rvm=[P.get(m) for m in ms] + [M["製造業", h]["now"] for h in (2, 4, 6)], rva=[Y["製造業"][m] for m in ms] + [None] * 3), dict(rva="實際", rvm="四個月前的估計"), 39, [["六年", 39], ["全部", len(xs)]], ref=0, d=0, step=10, cols=["s1", "s0"], after=f"檢驗：2018 年起逐期外推 {A['n']} 次，四個月後的平均誤差是 {A['err']:.1f} 個百分點，直接沿用現況是 {A['naive']:.1f}，少了 {cut:.0f}%。2023 年以後是 {A['err2']:.1f} 與 {A['naive2']:.1f}。"),
              table("各種企業的營收估計", "年增率。括號是過去的平均誤差，單位是百分點。", ["期別", *K], [[zm(m0) + "（實際）", *[f"{cur[k]:.0f}%" for k in K]]] + [[zm(pr(m0, -h)), *[f"{M[k, h]['now']:.0f}%（±{M[k, h]['err']:.0f}）" for k in K]] for h in (2, 4, 6)], (1, 2, 3), after="總計含金融業以外的多數營業人。大企業的海外營收不在稅籍銷售額裡，所以會和上市櫃合併營收不同。"),
              bars("有多少公司的營收比去年高", f"{zm(cm)}，占該類公司的比率。", [["全部", up(R), f"{len(R)} 家"], ["科技業", up(te), f"{len(te)} 家，營收年增 {g(te):+.1f}%"], ["非科技業", up(no), f"{len(no)} 家，營收年增 {g(no):+.1f}%"]], d=0),
              table("各產業的營收", f"{zm(cm)}上市加上櫃，依增加金額排序。", ["產業", "營收年增", "成長公司占比", "中位數"], [[i, f"{g(L):+.1f}%".replace("-", "−"), f"{up(L):.0f}%", f"{gr(L):+.1f}%".replace("-", "−")] for i, L in IND], (1, 2, 3), after="中位數是排在正中間那家公司的年增率。它比加總低很多時，代表成長靠大公司。不含金融業與存託憑證。"),
              table("試過但不採用的", "目標是四個月後的製造業營收年增率，2026 年 12 月 23 日檢驗。", ["變數", "結果"], [["製造業 PMI、非製造業 NMI", "誤差比沿用現況還大"], ["外銷訂單動向指數", "沒有幫助"], ["出口物價", "單獨使用沒有幫助"], ["新台幣匯率", "2023 年以後變差"], ["官方領先指標", "只比沿用現況好一點"]], (), after="我們試了 13 種組合，選出外銷訂單加股價。所以歷史誤差會偏樂觀。")]
    note = ["高盛的亞太獲利上修指標預測的是分析師上修獲利。台灣沒有免費的分析師預估資料，所以改為預測營收。這裡只參考做法，沒有使用高盛的數字。", "政府資料開放平臺的月營收只有最新一期。歷史從 2026 年 11 月開始累積，滿三年後才能直接檢驗上市櫃營收。", "本頁的公司資料只做產業統計，不是個股建議。"]
    emit("revenue", now, h1, ld, [["上市櫃營收年增", f"{g(R):.1f}%", zm(cm)], ["成長公司占比", f"{up(R):.0f}%", f"非科技業 {up(no):.0f}%"], ["前十大的貢獻", f"{tc:.0f}%", "占增加金額"], ["半年後製造業", f"{M['製造業', 6]['now']:.0f}%", f"現在 {cur['製造業']:.0f}%"]], view, blocks, note, ["listrev", "entsale", "orders", "ndc", "twse"],
         fc=dict(to=pr(m0, -6), v=r(M["製造業", 6]["now"], 0), err=r(se6, 1), naive=r(M["製造業", 6]["naive"], 1), cur=r(cur["製造業"], 0), far=bool(far)), breadth=r(up(R), 0), rev=r(g(R), 1), mfg6=r(M["製造業", 6]["now"], 0), spark=dict(months=ms[-31:], rev=[r(Y["製造業"][m], 1) for m in ms[-31:]]))
    print("前十", [(x[2], round((x[3] - x[4]) / 1e6)) for x in top], "三期", {k: round(v["now"], 1) for k, v in M.items()}, "其餘", g(ex))

if __name__ == "__main__": main()
