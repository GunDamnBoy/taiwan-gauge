"""預期與情緒：消費者信心、國泰調查、選擇權尾部風險、央行語氣、新聞語氣、台灣褐皮書。輸出 data/mood.json。"""
import datetime as dt
import numpy as np
from fetch import TZ
from growth import load, pr, yoy
from page import bars, emit, line, q2m, r, table, zm

# 以下人工填寫。過了 until 就不顯示
CATHAY = dict(until="2027-02-20", url="https://udn.com/news/story/7238/9952420", cols=["2026 年 10 月", "2026 年 12 月"], rows=[("景氣展望樂觀指數", 20.0, 4.8), ("台股樂觀指數", 55.0, 34.7), ("風險偏好指數", 35.0, 20.8), ("大額消費意願", 19.1, 12.0), ("耐久財消費意願", -3.3, -10.1)], gdp=5.86, cpi=2.29, above2=66)
BOOK = dict(ed="第 1 期，2026 年 12 月", until="2027-02-10", rows=[   # 領域、方向（2 加速、1 成長、0 持平、-1 偏弱）、內容、日期、來源
    ("半導體", 2, "台積電第 3 季美元營收年增 41%，第 4 季預估 523 到 543 億美元。公司說 AI 需求沒有放緩跡象。", "10/15", "天下", "https://www.cw.com.tw/index.php/article/5143295"),
    ("AI 伺服器", 2, "鴻海上修全年展望，預期 2027 年 AI 機櫃出貨仍有高雙位數成長。晶片與記憶體缺料可能延續到明年。", "11/12", "優分析", "https://uanalyze.com.tw/articles/8663459237"),
    ("機械", 1, "10 月機械出口年增 35%，全年可望創新高。工具機前 10 月仍年減 0.2%，受日圓與韓元貶值壓抑。", "11/10", "自由時報", "https://ec.ltn.com.tw/article/breakingnews/5635822"),
    ("石化", -1, "台塑化第 4 季輕油裂解廠利用率只有 40%。台化用降載與減產因應。南亞的 AI 材料則供不應求。", "12/8", "時報資訊", "https://wantrich.chinatimes.com/news/20261208900401-420101"),
    ("批發與內需商品", 1, "10 月批發年增 49.5%，主要是伺服器與記憶體。建材年增 14.5%，汽機車年減 2.0%。", "11/24", "經濟部", "https://www.moea.gov.tw/MNS/populace/news/wHandNews_File.ashx?file_id=128912"),
    ("人力", 1, "6 月底職缺 29.6 萬個，年增 2.9 萬個。12 月初減班休息 2,620 人，比去年同期少七成以上。", "12/1", "104", "https://blog.104.com.tw/?p=269867"),
    ("物價與成本", 1, "11 月製造業原物料價格指數 75.0。央行說漲價逐漸擴及更多商品與服務，業者會反映人事成本。", "12/17", "央行", "https://www.cbc.gov.tw/tw/cp-357-197347-b0c83-1.html"),
    ("房市", 0, "央行刪除第 2 戶購屋貸款的成數上限，第 3 戶以上調高到四成。不動產貸款占比降到 33.73%，是 2006 年以來最低。", "12/17", "央行", "https://www.cbc.gov.tw/tw/cp-357-197347-b0c83-1.html"),
    ("政策風險", -1, "美國收緊 AI 晶片出口與算力管制，12 月底陸續到位。這是明年 AI 接單最大的變數。", "12 月", "天下", "https://www.cw.com.tw/article/5145872?rec=bak")])
WORD = {2: "加速", 1: "成長", 0: "持平", -1: "偏弱"}

def main():
    X, T, C, B, P, N = load("txo"), load("twse")["加權指數"], load("cci"), load("cbctext"), dict(load("policy")["重貼現率"]), load("news"); now = dt.datetime.now(TZ).strftime("%Y-%m-%d"); from finance import RATE; P.update(RATE)
    # 選擇權：機率準不準
    ds = sorted(T); ix = {d: i for i, d in enumerate(ds)}; pd_, pu, iv, sk = (X[k] for k in ("跌一成機率", "漲一成機率", "隱含波動度", "偏斜")); od = [d for d in sorted(pd_) if d in ix]; me = [a for a, b in zip(od, od[1:]) if a[:7] != b[:7]]; t0 = od[-1]
    f = lambda d, n=21: (T[ds[ix[d] + n]] / T[d] - 1) * 100 if ix[d] + n < len(ds) else None; rv = lambda d, n=21: float(np.std(np.diff(np.log([T[x] for x in ds[ix[d]:ix[d] + n + 1]])))) * 252 ** .5 * 100
    S = [(pd_[d], pu[d], f(d), iv[d], rv(d)) for d in me if f(d) is not None]; a = np.array(S); bins = []
    for lo, hi, n in ((0, 2, "0–2%"), (2, 5, "2–5%"), (5, 10, "5–10%"), (10, 101, "10% 以上")): k = (a[:, 0] >= lo) & (a[:, 0] < hi); bins.append([n, str(int(k.sum())), f"{a[k, 0].mean():.1f}%", f"{100 * (a[k, 2] <= -10).mean():.1f}%", f"{a[k, 2].mean():+.1f}%"])
    pc = 100 * np.mean([pd_[d] <= pd_[t0] for d in me]); big = [s for s in S if s[0] >= 10]; prem = float((a[:, 3] - a[:, 4]).mean()); L2 = f(t0, 0)
    ms_o = {d[:7]: d for d in od}; om = sorted(ms_o)
    # 消費者信心
    cm = max(C["總指數"]); y1 = pr(cm); con = {q2m(q): v for q, v in load("gdpexp")["實質年增｜民間消費"].items()}; qa = lambda A, q: np.mean([A[pr(q, -j)] for j in range(3)]) if all(pr(q, -j) in A for j in range(3)) else None
    def cc(A, h): z = [(qa(A, q), con[pr(q, -3 * h)]) for q in con if qa(A, q) is not None and pr(q, -3 * h) in con]; return float(np.corrcoef(*zip(*z))[0, 1])
    parts = sorted(((k, v[cm] - v[y1], v[cm]) for k, v in C.items() if k != "總指數"), key=lambda x: x[1]); pcd = 100 * np.mean([v <= C["購買耐久財時機"][cm] for v in C["購買耐久財時機"].values()])
    # 作答比例：做法參考紐約聯準銀行的消費者預期調查，看分布，不只看指數
    AD = load("ccidist"); am = max(AD["物價｜大幅上漲"]); ay = pr(am); add = lambda q, a_, b_: {m: AD[f"{q}｜{a_}"][m] + AD[f"{q}｜{b_}"][m] for m in AD[f"{q}｜{a_}"]}
    BAD = {q: add(q, "稍壞", w) for q, w in (("就業", "壞很多"), ("家庭經濟", "壞很多"), ("景氣", "壞很多"), ("耐久財", "很壞"), ("房地產", "很壞"))}; GOOD = {q: add(q, "稍好", w) for q, w in (("就業", "好很多"), ("家庭經濟", "好很多"), ("景氣", "好很多"), ("耐久財", "很好"), ("房地產", "很好"))}
    big_ = AD["物價｜大幅上漲"]; cpi = yoy(load("cpi")["總指數"]); k6 = [m for m in big_ if pr(m, -6) in cpi and m in cpi]; cb = np.corrcoef([big_[m] for m in k6], [cpi[pr(m, -6)] for m in k6])[0, 1]; cd = np.corrcoef([big_[m] for m in k6], [cpi[pr(m, -6)] - cpi[m] for m in k6])[0, 1]
    LAB = {"就業": "就業機會", "家庭經濟": "家庭經濟狀況", "景氣": "國內經濟景氣", "耐久財": "買耐久財的時機", "房地產": "買房地產的時機"}
    # 央行語氣
    h, d_ = B["緊縮用詞"], B["寬鬆用詞"]; tone = {d: 100 * (h[d] - d_[d]) / max(h[d] + d_[d], 1) for d in h}; td = sorted(tone); pk = sorted(P); rate = lambda d, k=0: P[max(x for x in pk if x <= (dt.date.fromisoformat(d) + dt.timedelta(k)).isoformat())]
    nx = [(tone[x], rate(y, 3) - rate(x, 3), rate(x, 3) - rate(x, -20)) for x, y in zip(td, td[1:])]; hawk = [n for n in nx if n[0] >= 40]; dove = [n for n in nx if n[0] <= -40]; up = lambda Q: 100 * np.mean([q[1] > 0 for q in Q]); dn = lambda Q: 100 * np.mean([q[1] < 0 for q in Q]); hiked = [n for n in nx if n[2] > 0]; soft = [n for n in hiked if n[0] < 40]
    tl = td[-1]; allup = up(nx)
    # 新聞
    nd = sorted(N["標題則數"]); net = {d: 100 * (N["正向"][d] - N["負向"][d]) / N["標題則數"][d] for d in nd}; ready = len(nd) >= 60
    ct, bk = now < CATHAY["until"], now < BOOK["until"]; sc = [x[1] for x in BOOK["rows"] if x[0] not in ("物價與成本", "政策風險")]
    fear = pd_[t0] >= 10; h1 = ("股市在買保險" if fear else "股市情緒平穩") + "，" + ("消費者不敢買大東西" if pcd <= 15 else "消費者信心持平"); 
    ld = f"選擇權價格隱含未來 30 天大盤跌一成以上的機率是 {pd_[t0]:.0f}%，在 2010 年以來排第 {pc:.0f} 百分位。消費者信心指數 {C['總指數'][cm]:.1f}，一年前 {C['總指數'][y1]:.1f}。"
    view = [["股市", f"避險需求很強，但不等於會跌。這個機率超過 10% 的 {len(big)} 個月裡，之後一個月真的跌一成的只有 {sum(s[2] <= -10 for s in big)} 次，平均報酬 {np.mean([s[2] for s in big]):+.1f}%。漲一成以上的隱含機率也有 {pu[t0]:.0f}%，所以我們判斷市場預期的是大波動，不是單邊下跌。" if fear else f"選擇權沒有顯示明顯的避險需求。漲一成以上的隱含機率是 {pu[t0]:.0f}%。"],
            ["消費者", f"六個分項中，購買耐久財時機一年掉了 {abs(C['購買耐久財時機'][cm] - C['購買耐久財時機'][y1]):.0f} 點，在 2016 年以來排第 {pcd:.0f} 百分位。" + (f"國泰的調查也顯示，大額消費意願從 10 月的 19.1 降到 12.0。" if ct else "") + f"認為未來半年就業會變差的人占 {BAD['就業'][am]:.0f}%，一年前是 {BAD['就業'][ay]:.0f}%；認為物價會大漲的占 {big_[am]:.0f}%，一年前是 {big_[ay]:.0f}%。但信心指數對消費沒有預測力：和下一季實質消費的相關是 {cc(C['總指數'], 1):.2f}，方向還相反。我們不會因為信心低就下修消費。"],
            ["央行", f"{int(tl[5:7])} 月決議的用詞是 2000 年以來{'最偏緊縮的一批' if np.mean([tone[tl] >= v for v in tone.values()]) > .95 else '偏緊縮' if tone[tl] > 0 else '偏寬鬆'}，淨語氣 {tone[tl]:+.0f}。過去淨語氣高於 +40 的 {len(hawk)} 次會議，下一次會議有 {up(hawk):.0f}% 再升息。但只要剛升過息，下次再升的比率本來就有 {up(hiked):.0f}%，所以語氣只是佐證。" if tone[tl] >= 40 else f"最近一次決議的淨語氣是 {tone[tl]:+.0f}，過去這個水準下一次升息的比率不高。"]]
    FM = load("firms"); s12 = lambda k: {m: sum(FM[k][pr(m, j)] for j in range(12)) for m in FM[k] if pr(m, 11) in FM[k]}; nb, db = s12("公司新設｜總計"), s12("公司解散｜總計"); fm = max(nb); fy = pr(fm); net_ = {m: nb[m] - db[m] for m in nb if m in db}; IN = []
    for k in FM:
        if k.startswith("公司新設｜") and k[5:] not in ("總計", "未分類"):
            a_, b_ = s12(k), s12("公司解散｜" + k[5:])
            if a_.get(fm, 0) >= 900: IN.append((k[5:].replace("專業科學及技術服務", "專業科技服務").replace("資訊及通訊傳播業", "資通訊業"), a_[fm], (a_[fm] / a_[fy] - 1) * 100, b_[fm], a_[fm] - b_[fm], a_[fy] - b_[fy]))
    IN.sort(key=lambda x: x[4]); low = [m for m in nb if m < fm and nb[m] <= nb[fm]]; dn_ = (nb[fm] / nb[fy] - 1) * 100
    view.append(["創業", f"近 12 個月新設公司 {nb[fm]:,.0f} 家，年{'減' if dn_ < 0 else '增'} {abs(dn_):.0f}%" + (f"，是 {max(low)[:4]} 年以來最少" if low and int(fm[:4]) - int(max(low)[:4]) >= 5 else "") + f"。扣掉解散，淨增 {net_[fm]:,.0f} 家，一年前是 {net_[fy]:,.0f} 家。" + (f"{IN[0][0]}淨減少 {abs(IN[0][4]):,.0f} 家。" if IN[0][4] < 0 else "") + ("我們的解讀是景氣沒有擴散，GDP 的高成長集中在少數大廠。" if dn_ < -5 else "")])
    if bk: view.append(["企業", f"{len(sc)} 個領域中 {sum(s > 0 for s in sc)} 個在成長，{sum(s < 0 for s in sc)} 個偏弱。AI 供應鏈的公司都說需求沒有放緩，煩惱的是缺料。石化仍在減產，美國出口管制是新的風險。"])
    view.append(["改變看法的條件", f"跌一成機率超過 10% 而漲一成機率低於 5%，代表單邊避險。或消費者信心的就業分項跌破 65。目前是 {pd_[t0]:.0f}%、{pu[t0]:.0f}% 與 {C['就業機會'][cm]:.0f}。"])
    cms = sorted(C["總指數"])
    blocks = []
    if bk: blocks.append(dict(table(f"台灣褐皮書（{BOOK['ed']}）", "依公開新聞稿、法說會報導與官方統計整理，不是自動更新，過期會隱藏。", ["領域", "方向", "內容", "來源"], [[a_, {"物價與成本": "上升", "政策風險": "不利"}.get(a_, WORD[s]), c, [f"{src} {d}", u]] for a_, s, c, d, src, u in BOOK["rows"]], after="做法參考聯準會褐皮書。方向由我們判讀，和其他自動更新的指標不同。"), wide=True))
    fs = sorted(net_); blocks += [line("新設與解散的公司", "經濟部商業發展署，近 12 個月合計，單位是千家。", fs, dict(born=[nb[m] / 1e3 for m in fs], dead=[db[m] / 1e3 for m in fs]), dict(born="新設", dead="解散、撤銷與廢止"), len(fs), d=1, zero=True, step=10, unit=" 千家", cols=["s1", "s2"], after="解散的數字包含主管機關撤銷與廢止的公司，所以 2019 年的高峰不一定反映景氣。"),
               table("哪些行業在縮", f"近 12 個月，到 {zm(fm)}。只列新設超過 900 家的行業。", ["行業", "新設", "年增", "淨增", "一年前"], [[n, f"{a_:,.0f}", f"{g:+.0f}%", f"{x:+,.0f}", f"{y:+,.0f}"] for n, a_, g, b_, x, y in IN], (1, 2, 3, 4), after="公司登記不含行號與攤販。")]
    blocks += [line("選擇權隱含的大漲與大跌機率", "未來 30 天大盤漲或跌一成以上的機率，由臺指選擇權結算價推算。取每月最後一個交易日。做法參考明尼亞波利斯聯準銀行。", om, dict(up=[pu[ms_o[m]] for m in om], dn=[pd_[ms_o[m]] for m in om]), dict(up="漲一成以上", dn="跌一成以上"), 61, [["五年", 61], ["全部", len(om)]], zero=True, d=0, step=5, cols=["s0", "s1"]),
               table("機率準不準", "2010 年以來每月底的隱含跌一成機率，對照之後 21 個交易日。", ["當時的機率", "月數", "平均機率", "實際發生", "平均報酬"], bins, (1, 2, 3, 4), after=f"隱含機率平均高於實際，因為含有保險費。隱含波動度平均比之後的實際波動高 {prem:.1f} 個百分點，目前是 {iv[t0]:.0f}%。機率高的時候報酬反而較好，但只有 {len(big)} 個月，不能當成買進訊號。"),
               line("消費者信心指數", "中央大學，0 到 200，100 以下偏悲觀。", cms, dict(c=[C["總指數"][m] for m in cms]), dict(c="總指數"), len(cms), d=1, step=10, unit=""),
               bars("六個分項和一年前比", f"{zm(cm)}，單位是點。", [[k, v, f"目前 {n:.1f}"] for k, v, n in parts], unit="", d=1, div=True, after=f"信心指數和同一季實質消費的相關是 {cc(C['總指數'], 0):.2f}，和下一季是 {cc(C['總指數'], 1):.2f}。"),
               table("消費者怎麼看未來半年", f"{zm(am)}調查，回答變好與變壞的人各占多少。其餘是不變或不知道。做法參考紐約聯準銀行的消費者預期調查。", ["問題", "變好", "變壞", "一年前變壞", "變壞百分位"], [[LAB[q], f"{GOOD[q][am]:.0f}%", f"{BAD[q][am]:.0f}%", f"{BAD[q][ay]:.0f}%", f"{100 * np.mean([v <= BAD[q][am] for v in BAD[q].values()]):.0f}"] for q in LAB], (1, 2, 3, 4), after="百分位和 2017 年以來比，房地產從 2020 年 5 月開始有資料。數字越高，代表現在悲觀的人比過去多。"),
               line("認為物價會大漲的人", "未來半年物價會大幅上漲的比率。", sorted(big_), dict(bigp=[big_[m] for m in sorted(big_)]), dict(bigp="大幅上漲"), len(big_), d=0, step=10, zero=True, after=f"和六個月後的 CPI 年增率相關 {cb:.2f}，但和之後半年的變化只有 {cd:.2f}。民眾反映的是當下的物價，不能用來預測通膨會加速或減速。"),
               line("認為就業與家庭經濟會變差的人", "稍壞與壞很多的合計。", sorted(BAD["就業"]), dict(jb=[BAD["就業"][m] for m in sorted(BAD["就業"])], hb=[BAD["家庭經濟"].get(m) for m in sorted(BAD["就業"])]), dict(jb="就業變差", hb="家庭經濟變差"), len(BAD["就業"]), d=0, step=10, zero=True, cols=["s1", "s2"])]
    if ct: blocks.append(table("國泰國民經濟信心調查", f"民眾預期 2027 年 GDP 成長 {CATHAY['gdp']:.2f}%，通膨 {CATHAY['cpi']:.2f}%。{CATHAY['above2']}% 的人認為通膨會高於 2%。", ["項目", *CATHAY["cols"]], [[n, f"{x:+.1f}", f"{y:+.1f}"] for n, x, y in CATHAY["rows"]], (1, 2), after="人工填寫，來源是國泰金控新聞稿與經濟日報。"))
    blocks += [line("央行決議的語氣", "國內段落的緊縮用詞減寬鬆用詞，除以兩者合計。+100 全是緊縮用詞，−100 全是寬鬆用詞。", td, dict(t=[tone[d] for d in td]), dict(t="淨語氣"), 41, [["十年", 41], ["全部", len(td)]], ref=0, d=0, step=50, unit="", lab="d"),
               table("語氣能不能預測下次會議", f"2000 年以來 {len(nx)} 次會議。", ["這次的淨語氣", "次數", "下次升息", "下次降息"], [["+40 以上", str(len(hawk)), f"{up(hawk):.0f}%", f"{dn(hawk):.0f}%"], ["−40 到 +40", str(len(nx) - len(hawk) - len(dove)), f"{up([n for n in nx if -40 < n[0] < 40]):.0f}%", f"{dn([n for n in nx if -40 < n[0] < 40]):.0f}%"], ["−40 以下", str(len(dove)), f"{up(dove):.0f}%", f"{dn(dove):.0f}%"], ["對照：這次剛升息", str(len(hiked)), f"{up(hiked):.0f}%", f"{dn(hiked):.0f}%"]], (1, 2, 3), after=f"升息當次的決議本來就會用緊縮用詞，所以要和「剛升息」比。只知道剛升息時，下次再升的比率是 {up(hiked):.0f}%；語氣高於 +40 時是 {up(hawk):.0f}%。{'語氣有額外的資訊，但樣本很少。' if up(hawk) > up(hiked) + 5 else '語氣沒有比「剛升息」多出太多資訊。'}"),
               table("決議談了什麼", "各主題用詞出現次數。", ["會議", "房市", "人工智慧", "貿易政策", "不確定"], [[d.replace("-", "/")[:7], *[f"{B['主題｜' + k][d]:.0f}" for k in ("房市", "人工智慧", "貿易政策", "不確定")]] for d in td[:-7:-1]], (1, 2, 3, 4)),
               (line("財經新聞標題語氣", "三家媒體當天財經標題，正向減負向，占全部則數。", nd, dict(n=[net[d] for d in nd]), dict(n="淨語氣"), 90, ref=0, d=0, step=20, lab="d") if ready else table("財經新聞標題語氣", "三家媒體的財經標題，用固定詞表判斷正向或負向。2026 年 12 月 23 日開始累積，滿 60 天才畫圖與檢驗。", ["日期", "則數", "正向", "負向", "淨語氣"], [[d.replace("-", "/"), f"{N['標題則數'][d]:.0f}", f"{N['正向'][d]:.0f}", f"{N['負向'][d]:.0f}", f"{net[d]:+.0f}%"] for d in nd[:-8:-1]], (1, 2, 3, 4)))]
    note = ["選擇權機率是風險中立機率，含有保險費，不是真正的發生機率。", "央行語氣只數詞，看不懂否定句與語境。詞表寫死在程式裡，任何人重跑都會得到同樣的數字。", "褐皮書與國泰調查由人工整理，過期會自動隱藏。我們沒有保存新聞全文，只存則數。"]
    emit("mood", t0, h1, ld, [["跌一成機率", f"{pd_[t0]:.0f}%", f"漲一成 {pu[t0]:.0f}%"], ["隱含波動度", f"{iv[t0]:.0f}%", f"2010 年以來平均 {a[:, 3].mean():.0f}%"], ["消費者信心", f"{C['總指數'][cm]:.1f}", f"一年前 {C['總指數'][y1]:.1f}"], ["央行語氣", f"{tone[tl]:+.0f}", f"上次 {tone[td[-2]]:+.0f}"]], view, blocks, note, ["txo", "twse", "cci", "ccidist", "cbctext", "policy", "news", "gdpexp", "firms"],
         tail_track=f"過去這個機率超過 10% 的 {len(big)} 個月裡，之後一個月真的跌一成的只有 {sum(x[2] <= -10 for x in big)} 次。", tail=r(pd_[t0], 1), tail_up=r(pu[t0], 1), cci=r(C["總指數"][cm], 1), tone=r(tone[tl], 0), spark=dict(months=om[-61:], dn=[r(pd_[ms_o[m]]) for m in om[-61:]], up=[r(pu[ms_o[m]]) for m in om[-61:]]))
    print("hiked", len(hiked), up(hiked), "soft", len(soft), up(soft) if soft else None, "hawk", len(hawk), up(hawk), "base", allup, bins)

if __name__ == "__main__": main()
