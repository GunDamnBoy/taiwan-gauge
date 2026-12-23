"""政策鬆緊：貨幣、信用、房市、財政四個面向合成一個指標。輸出 data/mix.json。正值代表偏緊。"""
import datetime as dt
import numpy as np
from fetch import TZ
from finance import RATE
from growth import load, ma, pr, yoy
from page import bars, emit, line, qb, r, table, zm

# 央行選擇性信用管制的貸款成數上限（成）。空值是沒有上限。欄位：生效日、第 2 戶、第 2 戶涵蓋比例、第 3 戶以上、高價住宅、公司法人、購地、餘屋、說明。
# 依央行年報、金融穩定報告與新聞稿人工整理。涵蓋比例：全國是 1，特定地區依範圍給 0.4 到 0.6，是我們的假設。同類有兩個上限時取平均。每次修正要新增一列
CAP = [("2010-06-25", 7, .4, None, None, None, None, None, "雙北特定地區第 2 戶限 7 成"), ("2010-12-31", 6, .5, None, None, None, 6.5, None, "第 2 戶降到 6 成，購地 6.5 成"), ("2012-06-22", 6, .5, None, 6, None, 6.5, None, "高價住宅限 6 成"), ("2014-06-27", 6, .6, 5, 5, 5, 6.5, None, "第 3 戶、豪宅、法人限 5 成"),
       ("2015-08-14", 6, .5, 6, 6, 6, 6.5, None, "首次放寬"), ("2016-03-25", None, 0, None, 6, None, None, None, "只留高價住宅"), ("2020-12-08", None, 0, 6, 6, 5.5, 6.5, 5, "重啟管制"), ("2021-03-19", None, 0, 5.25, 5.5, 4, 6.5, 5, "法人降到 4 成"), ("2021-09-24", None, 0, 5.25, 5.5, 4, 6, 5, "購地降到 6 成"),
       ("2021-12-17", None, 0, 4, 4, 4, 5, 4, "第 3 戶、豪宅降到 4 成"), ("2023-06-16", 7, .6, 4, 4, 4, 5, 4, "特定地區第 2 戶限 7 成"), ("2024-06-14", 6, .6, 4, 4, 4, 5, 4, "第 2 戶降到 6 成"), ("2024-09-20", 5, 1, 3, 3, 3, 5, 3, "全國第 2 戶 5 成，其他 3 成"),
       ("2026-03-20", 6, 1, 3, 3, 3, 5, 3, "第 2 戶升到 6 成"), ("2026-09-18", 7, 1, 3, 3, 3, 5, 3, "第 2 戶升到 7 成"), ("2026-12-18", None, 0, 4, 4, 4, 5, 4, "取消第 2 戶上限，第 3 戶、豪宅、法人與餘屋升到 4 成")]
B0, B1 = "2005-01", "2024-12"       # 標準化的比較期間

def cut(x): c = lambda v: 0. if v is None else 8. - v; return float(np.mean([c(x[1]) * x[2], *[c(v) for v in x[3:8]]]))

def main():
    now = dt.datetime.now(TZ).strftime("%Y-%m-%d"); cur = now[:7]; ms = [f"{y}-{i:02d}" for y in range(2000, int(cur[:4]) + 1) for i in range(1, 13) if f"{y}-{i:02d}" <= cur]
    last = lambda S, m, k=7: next((S[pr(m, j)] for j in range(k) if pr(m, j) in S), None); qm = lambda S: {f"{q[:4]}-{int(q[-1]) * 3 - j:02d}": v for q, v in S.items() for j in range(3)}
    po = {**load("policy")["重貼現率"], **RATE}; D = sorted(po); pol = {m: po[max(d for d in D if d <= min(m + "-31", now))] for m in ms}; core = ma(yoy(next(v for k, v in load("cpisp").items() if "即核心物價" in k and "年增" not in k)), 12)
    rs = load("reserve"); a, b = rs["應提準備-原始值"], rs["應提準備之存款合計-原始值"]; rr = {m: a[m] / b[m] * 100 for m in a if m in b}; real = {m: pol[m] - last(core, m) for m in ms if last(core, m) is not None}
    ln = yoy(load("lend")["放款合計"]); hs = {m: next((cut(x) for x in reversed(CAP) if x[0] <= min(m + "-31", now)), 0.) for m in ms}
    ng = load("gdp")["國內生產毛額GDP(名目值，百萬元)"]; g4 = qm({q: sum(ng[qb(q, j)] for j in range(4)) for q in ng if qb(q, 3) in ng}); tx = load("tax")["總計"]; s12 = lambda S, m: sum(S.get(pr(m, j), 0) for j in range(12)); tr = {m: s12(tx, m) / 1000 / last(g4, m) * 100 for m in tx if m >= "2000" and last(g4, m)}
    G = load("gdpexp"); gv = {q: sum(G["貢獻｜" + k][q] for k in ("政府消費", "固定資本形成-政府", "固定資本形成-公營")) for q in G["貢獻｜政府消費"]}; gc = qm({q: np.mean([gv[qb(q, j)] for j in range(4)]) for q in gv if qb(q, 3) in gv})
    def z(S, s=1): v = np.array([S[m] for m in S if B0 <= m <= B1]); return {m: float(np.clip(s * (x - v.mean()) / v.std(), -3, 3)) for m, x in S.items()}
    Z = {"實質政策利率": z(real), "存款準備率": z(rr), "銀行放款成長（反向）": z(ln, -1), "房貸成數管制": z(hs), "政府支出貢獻（反向）": z(gc, -1), "賦稅占 GDP": z(tr)}; SIDE = {"貨幣": ["實質政策利率", "存款準備率"], "信用": ["銀行放款成長（反向）"], "房市": ["房貸成數管制"], "財政": ["政府支出貢獻（反向）", "賦稅占 GDP"]}
    W = {"實質政策利率": 3}; S = {k: {m: float(np.average([last(Z[i], m) for i in v], weights=[W.get(i, 1) for i in v])) for m in ms if m >= "2002" and all(last(Z[i], m) is not None for i in v)} for k, v in SIDE.items()}; M = {m: float(np.mean([S[k][m] for k in S])) for m in ms if all(m in S[k] for k in S)}; n, y = max(M), pr(max(M))
    # 檢驗：房市管制和之後的貸款；綜合指標和之後的內需
    L = load("loans"); hl, bl = L["消費者貸款-購置住宅貸款-年增率"], L["建築貸款-年增率"]; cor = lambda X, Y, h, a: (lambda q: float(np.corrcoef(*zip(*q))[0, 1]))([(X[m], Y[pr(m, -h)] - Y[m]) for m in X if m >= a and m in Y and pr(m, -h) in Y]); c1, c2 = cor(hs, hl, 12, "2009"), cor(hs, bl, 24, "2009"); dd = {q: G["實質年增｜國內需求"][q] for q in G["實質年增｜國內需求"]}
    q3 = lambda q: f"{q[:4]}-{int(q[-1]) * 3:02d}"; c3 = [float(np.corrcoef(*zip(*[(M[q3(q)], dd[qb(q, -h)] - dd[q]) for q in dd if q3(q) in M and qb(q, -h) in dd]))[0, 1]) for h in (2, 4)]
    w = lambda v: "偏緊" if v > .5 else "偏鬆" if v < -.5 else "中性"; sg = lambda v: f"{v:+.1f}".replace("-", "−"); ch = {k: S[k][n] - S[k][y] for k in S}; tight = max(S, key=lambda k: S[k][n]); easy = min(S, key=lambda k: S[k][n]); mv = max(ch, key=lambda k: abs(ch[k])); hp = [x for x in CAP if x[0] <= now][-1]; hy = hs[y]
    h1 = f"整體政策{w(M[n])}：{tight}最緊，{easy}最鬆"; ld = f"{zm(n)}政策鬆緊指標是 {sg(M[n])}，一年前是 {sg(M[y])}。0 代表 2005 到 2024 年的平均，正值代表偏緊。"
    mono, hse = S["貨幣"][n], S["房市"][n]
    view = [["四個面向", "，".join(f"{k} {sg(S[k][n])}（{w(S[k][n])}）" for k in S) + f"。一年來變動最大的是{mv}，{'變緊' if ch[mv] > 0 else '變鬆'} {abs(ch[mv]):.1f}。"],
            ["貨幣與信用", f"實質政策利率是 {round(real[max(real)], 1) + 0.0:.1f}%（用過去一年平均核心通膨），長期平均是 {np.mean([real[m] for m in real if B0 <= m <= B1]):.1f}%，這一項{w(Z['實質政策利率'][max(real)])}。存款準備率 {rr[max(rr)]:.2f}%，{'是 2005 年以來最高' if rr[max(rr)] >= max(rr[m] for m in rr if m >= '2005') - .001 else f"長期平均是 {np.mean([rr[m] for m in rr if B0 <= m <= B1]):.2f}%"}，這一項{w(Z['存款準備率'][max(rr)])}。兩項合計，貨幣面{w(mono)}。銀行放款年增 {ln[max(ln)]:.1f}%，所以企業借得到錢，信用面{w(S['信用'][n])}。".replace("-", "−")],
            ["房市", f"受管制的房貸平均比 8 成少貸 {hs[n]:.1f} 成，最嚴的時候是 {max(hs.values()):.1f} 成。" + (f"央行在 {hp[0].replace('-', '/')} 放寬：{hp[8]}。" if cut(hp) < hy else "") + (f"但管制仍比過去 {100 * np.mean([hs[n] > v for m, v in hs.items() if m >= '2010-06']):.0f}% 的月份嚴。所以這是減壓，不是全面放手。" if hse > .5 else "")],
            ["我們的判斷", ("央行一手升息、一手放寬房貸，兩者不矛盾。升息處理物價，放寬處理換屋需求。" if pol[n] > pol[y] and hs[n] < hy else "") + ("整體政策還沒有緊到會壓垮內需。" if M[n] < 1 else "整體政策已經明顯偏緊，內需會有壓力。") + ("升息空間還在，但央行會優先用利率，不會再加碼房貸管制。" if mono < .8 and hs[n] < hy else "")],
            ["改變看法的條件", f"央行重新降低貸款成數上限，或綜合指標升破 +1。目前是 {sg(M[n])}。"]]
    mk = sorted(M)
    blocks = [line("政策鬆緊指標", "貨幣、信用、房市、財政四個面向的平均。正值代表偏緊。做法參考高盛的中國政策指標。", mk, dict(mixall=[M[m] for m in mk]), dict(mixall="綜合指標"), 121, [["十年", 121], ["全部", len(mk)]], ref=0, d=1, step=.5, after=f"檢驗：綜合指標和兩季後、四季後內需成長變化的相關是 {c3[0]:.2f} 與 {c3[1]:.2f}。".replace("-", "−") + ("數值小，代表它適合描述現在的政策組合，不適合拿來預測內需。" if max(abs(x) for x in c3) < .35 else "政策偏緊之後，內需成長傾向放慢。" if min(c3) < -.35 else "方向和直覺相反，因為政府常在景氣好時收緊政策。")),
              bars("四個面向現在的鬆緊", f"{zm(n)}，標準分數。", [[k, S[k][n], f"一年前 {sg(S[k][y])}"] for k in S], unit="", d=1, div=True), bars("各項組成", "標準分數。正值代表偏緊。", [[k, v[max(v)], zm(max(v))] for k, v in Z.items()], unit="", d=1, div=True),
              line("房貸管制有多嚴", "六類受管制貸款，平均比 8 成少貸幾成。數字越大越嚴。", [m for m in ms if m >= "2009-06"], dict(mixcut=[hs[m] for m in ms if m >= "2009-06"]), dict(mixcut="少貸成數"), 121, [["十年", 121], ["全部", len([m for m in ms if m >= "2009-06"])]], d=1, step=1, zero=True, after=f"檢驗：管制越嚴，一年後房貸年增率越會下滑（相關 {c1:.2f}），兩年後建築貸款也是（{c2:.2f}）。這是中等強度的關係，管制期間也常碰上升息。".replace("-", "−")),
              table("歷次管制調整", "央行選擇性信用管制的主要內容。", ["生效日", "內容", "少貸成數"], [[x[0].replace("-", "/"), x[8], f"{cut(x):.1f}"] for x in reversed(CAP)], (2,), after="六類是自然人第 2 戶、第 3 戶以上、高價住宅、公司法人、購地與餘屋。沒有上限的類別算 0。")]
    note = ["四個面向權數相同。貨幣面裡，利率的權數是準備率的三倍，因為利率是主要工具。這些都是我們的設定。", "信用面用放款成長衡量，它也受企業需求影響，不完全是政策。財政面用政府支出對 GDP 的貢獻與賦稅占 GDP，股市熱絡時稅收會自動增加。", "房貸管制的內容由人工整理，央行每次修正後要更新。只參考高盛的編製方法，沒有使用高盛的數字。"]
    emit("mix", now, h1, ld, [["綜合指標", sg(M[n]), f"一年前 {sg(M[y])}"], ["貨幣", sg(S["貨幣"][n]), w(S["貨幣"][n])], ["房市", sg(hse), f"一年前 {sg(S['房市'][y])}"], ["財政", sg(S["財政"][n]), w(S["財政"][n])]], view, blocks, note, ["policy", "cpisp", "reserve", "lend", "tax", "gdp", "gdpexp", "loans"], mix=r(M[n]), cut=r(hs[n]), spark=dict(months=mk[-61:], mix=[r(M[m]) for m in mk[-61:]]))

if __name__ == "__main__": main()
