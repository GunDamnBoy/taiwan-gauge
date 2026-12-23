"""房市：全國與六都房價、兩季預測、房貸負擔、泡沫檢定，加上臺北市的負擔拆解。輸出 data/housing.json。
全國與六都指數每季人工讀取，存在 manual/houseidx.csv 與 manual/burden.csv。"""
import datetime as dt, json, os
import numpy as np
from credit import pay
from fetch import TZ
from growth import load, pr, yoy
from page import bars, due, emit, line, qb, qn, r, table, zm

def adf0(cy, cy2, cyd, cd, cd2, n, a, b):
    """Δy 對常數與 y(-1) 迴歸的 t 值，用累加和一次算出。區間是 a 到 b（不含 a）。"""
    sy, sy2, syd, sd, sd2 = (c[..., [b]] - c[..., a] for c in (cy, cy2, cyd, cd, cd2)); vxx = sy2 - sy * sy / n; vxy = syd - sy * sd / n; vyy = sd2 - sd * sd / n
    be = vxy / vxx; s2 = np.maximum(vyy - be * vxy, 1e-12) / (n - 2); return be / np.sqrt(s2 / vxx)
def gsadf(Y, w0):
    """Y：(樣本數, 期數)。回傳每一期往回找到的最大統計量 BSADF。"""
    y, d = Y[:, :-1], np.diff(Y, axis=1); y = y - Y[:, :1]; c = lambda x: np.concatenate([np.zeros((len(Y), 1)), np.cumsum(x, 1)], 1); S = c(y), c(y * y), c(y * d), c(d), c(d * d); T = d.shape[1]; out = np.full((len(Y), T + 1), np.nan)
    for b in range(w0, T + 1):
        a = np.arange(0, b - w0 + 1); out[:, b] = np.max(adf0(*S, (b - a)[None, :], a, b), axis=1)
    return out
def crit(T, w0, n=2000, seed=7):
    """隨機漫步的臨界值。同樣長度算過就存起來。"""
    f = "db/gsadf.json"; J = json.load(open(f)) if os.path.exists(f) else {}; k = f"{T}-{w0}"
    if k not in J:
        g = np.random.default_rng(seed); Q = np.concatenate([gsadf(np.cumsum(g.standard_normal((250, T)) + 1 / T, 1), w0) for _ in range(n // 250)]); mx = np.nanmax(Q, 1)
        J[k] = dict(g=[float(np.quantile(mx, q)) for q in (.9, .95, .99)], b=[None if np.isnan(x).all() else float(np.nanquantile(x, .95)) for x in Q.T]); json.dump(dict(list(J.items())[-9:]), open(f, "w"))
    return J[k]

def toq(S):
    """月資料換成季平均。三個月不齊的季不算。"""
    o = {}
    for m, v in S.items(): o.setdefault(f"{m[:4]}Q{(int(m[5:7]) - 1) // 3 + 1}", []).append(v)
    return {q: float(np.mean(v)) for q, v in o.items() if len(v) == 3}
def qy(S, k=4): return {q: (S[q] / S[qb(q, k)] - 1) * 100 for q in S if S.get(qb(q, k))}

def ahead(Y, D, V, h, start="2018Q1"):
    """往前 h 季的房價年增率：兩個小模型取平均。模型一用年增率與新增房貸年增率，模型二用年增率與最近一季漲速。
    回傳預測、模型的樣本外誤差、「維持現狀」的誤差。每次只用當時已經有的資料估計。"""
    t = [q for q in sorted(Y) if q in V and q in D]; y = {q: Y[qb(q, -h)] for q in t if qb(q, -h) in Y}
    X = [{q: np.array([1, Y[q], Z[q]]) for q in t} for Z in (V, D)]
    def fit(ks, q): return float(np.mean([x[q] @ np.linalg.lstsq(np.array([x[k] for k in ks]), np.array([y[k] for k in ks]), rcond=None)[0] for x in X]))
    e = [(y[q] - fit([k for k in y if qb(k, -h) <= q], q), y[q] - Y[q]) for q in y if q >= start]; rm = lambda a: float(np.sqrt(np.mean(np.square(a))))
    return fit(list(y), t[-1]), rm([a for a, _ in e]), rm([b for _, b in e]), len(e), t[-1]

AREA = ["全國", "新北市", "臺北市", "桃園市", "臺中市", "臺南市", "高雄市"]
# 對 2027 年的看法由人填寫，過了 until 就不再顯示
OPINION = dict(until="2027-07-01", year="2027", lo=1, hi=4, text="我們判斷 2027 年全國房價漲 1% 到 4%，臺北市漲 2% 到 5%，臺中與高雄大致持平。新增房貸已經回升，央行 12 月也放寬第 2 戶與第 3 戶以上的成數限制，買氣有支撐。但負擔太重、升息、股市又下跌，撐不起 2021 到 2024 年那樣的漲勢。")

def income(k):
    """年收入級距（萬元）的代表值：取中點。最低一級用 15，四百萬以上用 500。"""
    a = k.replace(">", "").split("-"); return 500 if ">" in k else 15 if a[0] == "0" else (float(a[0]) + float(a[1])) / 2

def main():
    # 全國與六都（季）
    HT = load("housetw"); N = {a: HT[a] for a in AREA}; nq = max(N["全國"]); q1, q4, b0 = qb(nq), qb(nq, 4), "2020Q1"; YQ = {a: qy(N[a]) for a in AREA}; QQ = {a: qy(N[a], 1) for a in AREA}; pkq = {a: max(N[a], key=N[a].get) for a in AREA}; dd = {a: (N[a][nq] / N[a][pkq[a]] - 1) * 100 for a in AREA}
    BU, PI = ({a: HT[f"{k}｜{a}"] for a in AREA} for k in ("房貸負擔率", "房價所得比")); bq = max(BU["全國"])
    # 臺北市（月）
    H, C, NL, W, HL = load("tpehouse"), load("cpi"), load("newloan"), load("wages"), load("loans"); P = H["房價指數｜全市"]; tot = H["標準住宅總價｜全市"]; ms = sorted(P); now = ms[-1]; rent = C["1.房租"]; rate = NL["購屋貸款-利率"]; nw = W["經常性薪資｜工業及服務業"]
    inc = {m: 12 * np.mean([nw[pr(m, j)] for j in range(12)]) for m in ms if all(pr(m, j) in nw for j in range(12))}; ok = [m for m in ms if m in inc and m in rate]; e = ok[-1]
    bur = {m: pay(tot[m] * 1e4 * .75, rate[m]) * 12 / inc[m] * 100 for m in ok}      # 貸款七成五、三十年
    def split(a, b):
        """負擔變化拆成房價、利率、所得三塊（對數差，最後換算成百分點）。"""
        k = lambda m: pay(1, rate[m]); L = np.log([tot[b] / tot[a], k(b) / k(a), inc[a] / inc[b]]); return L / L.sum() * (bur[b] - bur[a])
    a0 = "2020-01"; s1, s2 = split(a0, e), split("2013-08", e); Yp = yoy(P)
    MG = load("mortgage"); cr = {m: MG["建築貸款逾放"][m] / MG["建築貸款餘額"][m] * 100 for m in MG["建築貸款餘額"]}; mm = max(cr)
    # 新增房貸與兩季預測
    # 民眾認為適合買房的比率：季平均，和之後的全國房價比
    AD = load("ccidist"); gd_ = {m: AD["房地產｜很好"][m] + AD["房地產｜稍好"][m] for m in AD["房地產｜稍好"]}; gm = max(gd_); g3 = {m: np.mean([gd_[pr(m, j)] for j in range(3)]) for m in gd_ if all(pr(m, j) in gd_ for j in range(3))}; gq = {f"{m[:4]}Q{int(m[5:]) // 3}": v for m, v in g3.items() if int(m[5:]) % 3 == 0}
    gz = {h: [(gq[qb(q, h)], YQ["全國"][q]) for q in YQ["全國"] if qb(q, h) in gq] for h in range(5)}; gc = {h: float(np.corrcoef(*zip(*z))[0, 1]) for h, z in gz.items()}; gh = max(gc, key=gc.get)
    JQ = load("jcicq"); V = qy({q: JQ["樣本數"][q] * JQ["平均餘額（千元）"][q] for q in JQ["樣本數"]}); vq = max(V); bl = HL["建築貸款-年增率"]; bm = max(bl); Yn = YQ["全國"]; D1 = {q: v * 4 for q, v in QQ["全國"].items()}
    early = qb(nq, -1) in V; VL = {qb(q): v for q, v in V.items()} if early else V      # 房貸通常比房價早一季公布，所以用下一季的房貸配這一季的房價；還沒領先時退回同季
    HS = (1, 2, 3); F = {h: ahead(Yn, D1, VL, h) for h in HS}; f2 = F[3]; oq = f2[4]; fq = qb(oq, -3); w8 = 1.28 * f2[1]
    # 貸款對所得：各級距人數乘平均貸款，除以人數乘所得中點
    IB = [k[3:] for k in JQ if k.startswith("人數｜")]; cell = lambda k, b, q: JQ[f"{k}｜{b}"].get(q, 0) or 0; tq_ = sorted(JQ["樣本數"])
    LI = {q: sum(cell("人數", b, q) * cell("平均餘額（千元）", b, q) / 10 for b in IB) / sum(cell("人數", b, q) * income(b) for b in IB) for q in tq_}; lowp = {q: 100 * sum(cell("人數", b, q) for b in IB if income(b) < 100) / sum(cell("人數", b, q) for b in IB) for q in tq_}; iq_ = tq_[-1]; i5 = "2019" + iq_[4:]; lim = max(LI, key=LI.get); LV = JQ["核貸成數中位數"]
    co = {h: float(np.corrcoef([V[q] for q in V if qb(q, -h) in Yn], [Yn[qb(q, -h)] for q in V if qb(q, -h) in Yn])[0, 1]) for h in range(0, 5)}; hb = max(co, key=co.get)
    # 泡沫檢定：房價÷租金，全國與六都用同一把尺
    rq = toq(rent); T = len(N["全國"]); w0 = int(T * (.01 + 1.8 / T ** .5)); cv = crit(T, w0); BS = {a: gsadf(np.log([N[a][q] / rq[q] for q in sorted(N[a])])[None], w0)[0] for a in AREA}; qs = sorted(N["全國"]); on = {a: bool(BS[a][-1] > cv["b"][-1] and YQ[a][nq] > 0) for a in AREA}; nb = [a for a in AREA if on[a]]; fall = [a for a in AREA if BS[a][-1] > cv["b"][-1] and not on[a]]; b = BS["全國"]
    sp = []
    for q, x, c in zip(qs, b, cv["b"]):
        if x == x and c is not None and x > c and Yn.get(q, 0) > 0:
            if sp and qb(q, 2) <= sp[-1][1]: sp[-1][1] = q
            else: sp.append([q, q])
    sp = [x for x in sp if x[0] != x[1]]
    up = [a for a in AREA[1:] if YQ[a][nq] > 0]; worst = min(AREA[1:], key=lambda a: YQ[a][nq]); deep = min(AREA[1:], key=lambda a: dd[a]); hi50 = [a for a in AREA[1:] if BU[a][bq] >= 50]; up1 = pay(1, rate[e] + .25) / pay(1, rate[e]) - 1
    a_ = "全國房價跌幅收斂" if Yn[q1] < Yn[nq] < 0 else "全國房價跌幅擴大" if Yn[nq] < 0 else "全國房價重回上漲" if Yn[q4] < 0 else "全國房價上漲加快" if Yn[nq] > Yn[q1] else "全國房價漲勢放慢"
    h1 = a_ + ("，只有" + up[0].replace("市", "") + "比去年高" if len(up) == 1 else f"，六都全部下跌" if not up else f"，六都有 {len(up)} 個上漲")
    ld = f"{qn(nq)}全國住宅價格年減 {abs(Yn[nq]):.1f}%" if Yn[nq] < 0 else f"{qn(nq)}全國住宅價格年增 {Yn[nq]:.1f}%"
    ld += f"，比上一季{'漲' if QQ['全國'][nq] > 0 else '跌'} {abs(QQ['全國'][nq]):.1f}%，離高點 {dd['全國']:.1f}%。{worst}{'跌' if YQ[worst][nq] < 0 else '漲幅'}{'最多，年減' if YQ[worst][nq] < 0 else '最小，年增'} {abs(YQ[worst][nq]):.1f}%。全國房貸負擔率是 {BU['全國'][bq]:.0f}%。"
    op = OPINION["text"] if dt.datetime.now(TZ).strftime("%Y-%m-%d") < OPINION["until"] else ""
    view = [["走勢", f"全國指數的高點在{qn(pkq['全國'])}，到{qn(nq)}累計變動 {dd['全國']:.1f}%。{deep}修正最深，離高點 {dd[deep]:.1f}%；臺北市只差 {abs(dd['臺北市']):.1f}%。臺北市地政局的月指數更新，{zm(now)}年增已到 {Yp[now]:.1f}%，半年前是 {Yp[pr(now, 6)]:.1f}%。"],
            ["展望", f"官方房價只公布到{qn(nq)}。模型估計全國房價年增率在{qn(qb(oq, -2))}是 {F[2][0]:+.1f}%，{qn(fq)}是 {f2[0]:+.1f}%，八成區間 {f2[0] - w8:+.1f}% 到 {f2[0] + w8:+.1f}%。{qn(vq)}新增房貸年增 {V[vq]:+.1f}%，一年前是 {V[qb(vq, 4)]:+.1f}%，{'資金正在回流' if V[vq] > 10 else '資金已經不再抽離' if V[vq] > -5 and V[qb(vq, 4)] < -15 else '資金還在收縮' if V[vq] < -5 else '資金面支持房價'}。認為適合買房的人占 {gd_[gm]:.0f}%，一年前是 {gd_[pr(gm)]:.0f}%。這個比率過去約領先房價 {gh} 季，{('和資金回流的方向相反，所以我們認為房價會漲，但漲幅不大' if V[vq] > 10 else '所以我們認為反彈力道有限') if gd_[gm] < gd_[pr(gm)] - 3 else '買氣正在回來' if gd_[gm] > gd_[pr(gm)] + 3 else '目前沒有給出方向'}。" + op],
            ["負擔", f"{'、'.join(hi50)}的房貸負擔率超過五成，臺北市是 {BU['臺北市'][bq]:.0f}%。全國比去年同季{'低' if BU['全國'][bq] < BU['全國'][qb(bq, 4)] else '高'} {abs(BU['全國'][bq] - BU['全國'][qb(bq, 4)]):.2f} 個百分點，但比上一季{'高' if BU['全國'][bq] > BU['全國'][qb(bq)] else '低'} {abs(BU['全國'][bq] - BU['全國'][qb(bq)]):.2f}。" + ("房價一止跌，負擔就停止改善。" if BU['全國'][bq] > BU['全國'][qb(bq)] and QQ['全國'][nq] > 0 else "") + f"新房貸戶的貸款約是年收入的 {LI[iq_]:.1f} 倍，2019 年同季是 {LI[i5]:.1f} 倍。年收入不到百萬的人占 {lowp[iq_]:.0f}%，2019 年是 {lowp[i5]:.0f}%。新房貸集中到所得較高的人，這會限制漲幅。"],
            ["泡沫", (f"{'、'.join(nb)}亮燈，房價相對租金正在爆炸性上漲。" if nb else "全國與六都都沒有亮燈。") + (f"{'、'.join(fall)}的統計量高於門檻，但房價在下跌，所以不算。" if fall else "") + (f"全國上一次亮燈是{qn(sp[-1][0])}到{qn(sp[-1][1])}，房價隨後從高點回落 {abs(min(N['全國'][q] for q in qs if q >= pkq['全國']) / N['全國'][pkq['全國']] - 1) * 100:.1f}%。" if sp else "") + "沒有泡沫訊號不等於便宜。"],
            ["改變看法的條件", f"新增房貸連續兩季年減超過 10%，全國房價會再跌。全國單季漲幅連續兩季超過 2%，央行可能重新收緊。建築貸款逾放比升到 0.2% 以上，代表建商資金鏈出問題，可能降價求售。目前是 {V[vq]:+.1f}%、{QQ['全國'][nq]:+.1f}% 與 {cr[mm]:.3f}%。"]]
    yq = [q for q in qs if q in Yn]; Ty = [("全市", "全市"), ("公寓", "全市公寓"), ("大樓", "全市大樓"), ("小宅", "全市小宅")]; vk = [q for q in sorted(V) if q >= min(Yn)]
    pc = lambda x, d=1: f"{x:+.{d}f}%"
    blocks = [line("房價年增率", "內政部住宅價格指數，每季公布。", yq, dict(tpe=[YQ["臺北市"][q] for q in yq], tch=[YQ["臺中市"][q] for q in yq], tw=[Yn[q] for q in yq]), dict(tpe="臺北市", tch="臺中市", tw="全國"), len(yq), cols=["s0", "s2", "s1"], ref=0, d=1, step=5),
              table("全國與六都", f"{qn(nq)}。離高點用各地自己的最高一季計算。", ["地區", "季增", "年增", "離高點", "2020 起"], [[a, pc(QQ[a][nq]), pc(YQ[a][nq]), pc(dd[a]), pc((N[a][nq] / N[a][b0] - 1) * 100, 0)] for a in AREA], (1, 2, 3, 4), after=f"泡沫檢定用房價÷租金，統計量超過 {cv['b'][-1]:.2f} 而且房價在上漲才亮燈。目前" + "、".join(f"{a} {BS[a][-1]:.2f}" for a in AREA) + "。"),
              table("房價年增率預測", "官方資料落後約半年，所以這是補上還沒公布的季度。兩個小模型取平均：一個用新增房貸，一個用最近一季漲速。" + ("新增房貸比房價早一季公布，所以多用一季的資料。" if early else "") + "", ["季度", "預測", "八成區間", "誤差", "不預測"], [[qb(oq, -h), pc(F[h][0]), f"{F[h][0] - 1.28 * F[h][1]:+.1f}～{F[h][0] + 1.28 * F[h][1]:+.1f}", f"{F[h][1]:.1f}", f"{F[h][2]:.1f}"] for h in F], (1, 2, 3, 4), after=f"誤差是 2018 年起逐季重估的樣本外均方根誤差，單位是百分點，各有 {F[1][3]}、{F[2][3]} 與 {F[3][3]} 次預測。「不預測」是假設年增率維持現狀。新增房貸年增率領先全國房價約 {hb} 季，相關係數 {co[hb]:.2f}。樣本只有一個完整循環，區間可能偏窄。"),
              line("新房貸是年收入的幾倍", "聯徵中心，新增房貸總額除以借款人年收入總額。", tq_, dict(li=[LI[q] for q in tq_]), dict(li="貸款對所得倍數"), len(tq_), unit=" 倍", d=1, step=1, after=f"年收入只公布級距，我們取中點估算，所以看趨勢，不看絕對水準。高點是{qn(lim)}的 {LI[lim]:.1f} 倍。核貸成數中位數{qn(iq_)}是 {LV[iq_]:.0f}%，一年前是 {LV[qb(iq_, 4)]:.0f}%。"),
              line("新增房貸年增率", "聯徵中心，樣本數乘平均貸款金額。樣本約占全體新增房貸的七成半，年增率和全體數字的相關是 0.96。它領先全國房價約兩季。", vk, dict(v=[V[q] for q in vk]), dict(v="新增房貸"), len(vk), ref=0, d=1, step=20, after=f"建築貸款{zm(bm)}年增 {bl[bm]:.1f}%，建商還沒有擴大推案。" if bl[bm] < 3 else f"建築貸款{zm(bm)}年增 {bl[bm]:.1f}%。"),
              line("認為現在適合買房的人", "中央大學調查，未來半年是不是買房地產的好時機，回答很好與稍好的比率。三個月平均。", sorted(g3), dict(gb=[g3[m] for m in sorted(g3)]), dict(gb="適合買房"), len(g3), d=0, step=10, zero=True, after=f"和 {gh} 季後的全國房價年增率相關 {gc[gh]:.2f}，但只有 {len(gz[gh])} 季、一個循環，先當輔助。最新單月是 {gd_[gm]:.1f}%。"),
              line("建築貸款逾放比", "本國銀行，金管會每月公布。建商周轉困難時，這裡會先反應。", sorted(cr), dict(cr=[cr[m] for m in sorted(cr)]), dict(cr="建築貸款逾放比"), len(cr), d=3, step=.05, r=54, zero=True, after=f"{zm(mm)}是 {cr[mm]:.3f}%，一年前是 {cr[pr(mm)]:.3f}%。2025 年 1 月的高點來自個案，之後回落。"),
              table("房貸負擔率", f"內政部，{qn(bq)}。中位數住宅、貸款七成、20 年攤還，月付額占家戶可支配所得的比率。", ["地區", "負擔率", "比上季", "比去年", "房價所得比"], [[a, f"{BU[a][bq]:.1f}%", f"{BU[a][bq] - BU[a][qb(bq)]:+.1f}", f"{BU[a][bq] - BU[a][qb(bq, 4)]:+.1f}", f"{PI[a][bq]:.1f} 倍"] for a in AREA], (1, 2, 3, 4)),
              line("泡沫檢定：全國房價÷租金", "GSADF 檢定，達拉斯聯準銀行用同一套方法監看各國房市。統計量高於臨界值代表爆炸性上漲。", [q for q, x in zip(qs, b) if x == x], dict(cv=[c for x, c in zip(b, cv["b"]) if x == x], bs=[x for x in b if x == x]), dict(cv="95% 臨界值", bs="統計量"), sum(x == x for x in b), unit="", d=2, after=f"臨界值用 2,000 組隨機漫步模擬。整段樣本的最大統計量是 {np.nanmax(b):.2f}，95% 門檻是 {cv['g'][1]:.2f}，{'拒絕' if np.nanmax(b) > cv['g'][1] else '不能拒絕'}沒有泡沫的假設。" + (f"亮燈的時段是{'、'.join(qn(x) + '到' + qn(y) for x, y in sp)}。" if sp else "")),
              line("臺北市：房貸月付額是薪資的幾成", "標準住宅、貸款七成五、30 年攤還，除以一份平均經常性薪資。", ok, dict(bur=[bur[m] for m in ok]), dict(bur="月付額占薪資"), len(ok), d=0, step=20, after=f"算法和內政部不同：這裡除以一份薪資，內政部除以全家所得。雙薪家庭要除以二，仍有 {bur[e] / 2:.0f}%。最高點是 {zm(max(bur, key=bur.get))}的 {max(bur.values()):.0f}%。"),
              bars("臺北市負擔為什麼變重", f"{zm(a0)}到{zm(e)}，月付額占薪資增加 {bur[e] - bur[a0]:.0f} 個百分點的組成。", [["房價上漲", s1[0]], ["利率上升", s1[1]], ["薪資成長", s1[2]]], unit="", d=0, div=True, after=f"拉長到 2013 年 8 月以來：房價 {s2[0]:+.0f}，利率 {s2[1]:+.0f}，薪資 {s2[2]:+.0f}，合計 {bur[e] - bur['2013-08']:+.0f}。利率每升 0.25 個百分點，月付額多 {up1 * 100:.1f}%。"),
              table("臺北市各類住宅", f"臺北市地政局，{zm(now)}。", ["類型", "標準總價", "每坪", "年增", "2020 起"], [[a, f"{H['標準住宅總價｜' + k][now]:,.0f} 萬", f"{H['標準住宅單價｜' + k][now]:.1f} 萬", f"{yoy(H['房價指數｜' + k])[now]:+.1f}%", f"{(H['房價指數｜' + k][now] / H['房價指數｜' + k][a0] - 1) * 100:+.0f}%"] for a, k in Ty], (1, 2, 3, 4))]
    late = due(nq, 215)
    note = [f"全國與六都的資料來自內政部。該網站不開放程式存取，由人每季讀一次，目前到{qn(nq)}。" + late, "內政部資料比臺北市地政局慢一到兩季。兩者的算法不同，臺北市的年增率會有差距。", "全國與六都的租金都用 CPI 房租，沒有各縣市的租金。", "指數從 2012 年開始，只有一個完整的房市循環，預測與泡沫檢定都只能當參考。", "實價登錄要一到兩個月才齊，最新數字會被修正。"]
    emit("housing", nq, h1, ld, [["全國房價年增", pc(Yn[nq]), f"上一季 {Yn[q1]:+.1f}%"], ["離高點", pc(dd["全國"]), f"高點 {pkq['全國']}"], ["房貸負擔率", f"{BU['全國'][bq]:.1f}%", f"臺北市 {BU['臺北市'][bq]:.1f}%"], [f"{fq[:4]} 第 {fq[-1]} 季估計", f"{f2[0]:.1f}%", f"八成區間 ±{w8:.1f}"]], view, blocks, note, ["housetw", "tpehouse", "jcic", "jcicq", "ccidist", "newloan", "wages", "cpi", "loans", "mortgage"],
         hp=r(Yn[nq], 1), tpe=r(Yp[now], 1), burden=r(BU["全國"][bq], 1), bubble=bool(nb), fc=[r(f2[0], 1), r(w8, 1)], spark=dict(months=yq, hp=[r(Yn[q]) for q in yq]))
    print("BSADF", {a: round(float(BS[a][-1]), 2) for a in AREA}, "cv", cv["b"][-1], "亮燈", sp, "F", F, "領先", co)

if __name__ == "__main__": main()
