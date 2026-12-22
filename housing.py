"""房市：臺北市房價負擔拆解與泡沫檢定。輸出 data/housing.json。內政部全國指數無法自動取得，所以只有臺北市。"""
import json, os
import numpy as np
from credit import pay
from growth import load, pr, yoy
from page import bars, emit, line, r, table, zm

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

def main():
    H, C, NL, W, HL = load("tpehouse"), load("cpi"), load("newloan"), load("wages"), load("loans"); P = H["房價指數｜全市"]; tot = H["標準住宅總價｜全市"]; ms = sorted(P); now = ms[-1]; cp, rent = C["總指數"], C["1.房租"]; rate = NL["購屋貸款-利率"]; nw = W["經常性薪資｜工業及服務業"]
    inc = {m: 12 * np.mean([nw[pr(m, j)] for j in range(12)]) for m in ms if all(pr(m, j) in nw for j in range(12))}; ok = [m for m in ms if m in inc and m in rate]; e = ok[-1]
    pir = {m: tot[m] * 1e4 / inc[m] for m in ok}; bur = {m: pay(tot[m] * 1e4 * .75, rate[m]) * 12 / inc[m] * 100 for m in ok}      # 貸款七成五、三十年
    def split(a, b):
        """負擔變化拆成房價、利率、所得三塊（對數差，最後換算成百分點）。"""
        k = lambda m: pay(1, rate[m]); L = np.log([tot[b] / tot[a], k(b) / k(a), inc[a] / inc[b]]); return L / L.sum() * (bur[b] - bur[a])
    a0 = "2020-01"; s1, s2 = split(a0, e), split("2013-08", e); Yp, Yr = yoy(P), yoy(rent); real = {m: P[m] / cp[m] for m in ms if m in cp}; pr_ = {m: P[m] / rent[m] for m in ms if m in rent}; base = ms[0]
    Z = {}
    for k, S in (("房價÷租金", pr_), ("扣掉通膨的房價", real), ("房價÷薪資", pir)):
        q = sorted(S); y = np.log([S[m] for m in q]); T = len(y); w0 = int(T * (.01 + 1.8 / T ** .5)); b = gsadf(y[None], w0)[0]; cv = crit(T, w0); Z[k] = (q, b, cv, float(np.nanmax(b)))
    q, b, cv, g = Z["房價÷租金"]; cur = b[-1] > cv["b"][-1]; ep = [m for m, x, c in zip(q, b, cv["b"]) if x == x and c is not None and x > c and Yp.get(m, 0) > 0]; sp = []
    for m in ep:
        if sp and pr(m, 2) <= sp[-1][1]: sp[-1][1] = m
        else: sp.append([m, m])
    sp = [x for x in sp if pr(x[1], 3) >= x[0]]
    J = load("jcic"); new = {m: sum(J[k][m] for k in J if k.startswith("新增房貸金額｜")) for m in J["房貸餘額"]}; jm = max(new); n12 = lambda m: sum(new[pr(m, j)] for j in range(12)); ny = (n12(jm) / n12(pr(jm)) - 1) * 100; bl = HL["建築貸款-年增率"]; bm = max(bl); hl = HL["消費者貸款-購置住宅貸款-年增率"]
    m6 = (P[now] / P[pr(now, 6)] - 1) * 200; pk = max(pir, key=pir.get); up1 = pay(tot[e] * 1e4 * .75, rate[e] + .25) / pay(tot[e] * 1e4 * .75, rate[e]) - 1; need = 1 - bur[a0] / bur[e]
    heat = "回溫" if Yp[now] > 2 and m6 > Yp[now] else "上漲" if Yp[now] > 1 else "持平" if Yp[now] > -1 else "下跌"; name3 = ("房價", "利率", "所得"); top = name3[int(np.argmax(s1[:2]))]
    h1 = f"臺北市房價{heat}，" + ("泡沫檢定亮燈" if cur else "但沒有泡沫訊號" if heat in ("回溫", "上漲") else "沒有泡沫訊號")
    ld = f"{zm(now)}臺北市房價年增 {Yp[now]:.1f}%，標準住宅總價 {tot[now]:.0f} 萬元。用一份平均薪資買，房貸月付額是薪資的 {bur[e] / 100:.1f} 倍。"
    view = [["走勢", f"房價年增 {Yp[now]:.1f}%，最近六個月換算年率是 {m6:.1f}%。央行 12 月放寬第 2 戶與第 3 戶以上的成數限制，買氣有支撐。但新增房貸近一年{'減少' if ny < 0 else '增加'} {abs(ny):.0f}%，建築貸款年增 {bl[bm]:.1f}%。我們判斷 2027 年臺北市房價漲 2% 到 5%，不會重演 2021 到 2024 年的漲勢。"],
            ["負擔", f"2020 年 1 月以來，負擔增加 {bur[e] - bur[a0]:.0f} 個百分點：房價推高 {s1[0]:.0f}，利率推高 {s1[1]:.0f}，薪資成長拉低 {abs(s1[2]):.0f}。最大的原因是{top}。要回到 2020 年的負擔，房價要跌 {need * 100:.0f}%，或薪資漲 {(1 / (1 - need) - 1) * 100:.0f}%。"],
            ["泡沫", (f"檢定顯示房價相對租金正在爆炸性上漲。" if cur else f"檢定沒有發現爆炸性上漲。房價÷租金的統計量是 {b[-1]:.2f}，要超過 {cv['b'][-1]:.2f} 才算。") + (f"漲勢中亮燈的時段是{'、'.join(zm(x) + '到' + zm(y) for x, y in sp)}，之後房價都降溫。" if sp else "樣本期間漲勢中沒有亮過燈。") + "沒有泡沫不等於便宜，負擔仍在高檔。"],
            ["改變看法的條件", f"房價年增率超過 8%，或利率再升 0.25 個百分點以上。利率每升 0.25 個百分點，月付額多 {up1 * 100:.1f}%。"]]
    yy = [m for m in ms if m in Yp]; T = [("全市", "全市"), ("公寓", "全市公寓"), ("大樓", "全市大樓"), ("小宅", "全市小宅")]
    blocks = [line("臺北市房價年增率", "臺北市地政局的住宅價格指數。對照組是 CPI 房租。", yy, dict(rent=[Yr.get(m) for m in yy], hp=[Yp[m] for m in yy]), dict(rent="CPI 房租", hp="房價"), len(yy), ref=0, d=1, step=5),
              line("房貸月付額是薪資的幾成", "標準住宅、貸款七成五、30 年攤還，除以一份平均經常性薪資。", ok, dict(bur=[bur[m] for m in ok]), dict(bur="月付額占薪資"), len(ok), d=0, step=20, after=f"標準住宅約 {tot[e] / H['標準住宅單價｜全市'][e]:.0f} 坪。雙薪家庭要除以二，仍有 {bur[e] / 2:.0f}%。最高點是 {zm(max(bur, key=bur.get))}的 {max(bur.values()):.0f}%。"),
              bars("負擔為什麼變重", f"{zm(a0)}到{zm(e)}，月付額占薪資增加 {bur[e] - bur[a0]:.0f} 個百分點的組成。", [["房價上漲", s1[0]], ["利率上升", s1[1]], ["薪資成長", s1[2]]], unit="", d=0, div=True, after=f"拉長到 2013 年 8 月以來：房價 {s2[0]:+.0f}，利率 {s2[1]:+.0f}，薪資 {s2[2]:+.0f}，合計 {bur[e] - bur['2013-08']:+.0f}。"),
              line("泡沫檢定：房價÷租金", "GSADF 檢定，達拉斯聯準銀行用同一套方法監看各國房市。統計量高於臨界值代表爆炸性上漲。", [m for m, x in zip(q, b) if x == x], dict(cv=[c for x, c in zip(b, cv["b"]) if x == x], bs=[x for x in b if x == x]), dict(cv="95% 臨界值", bs="統計量"), sum(x == x for x in b), unit="", d=2, after=f"臨界值用 2,000 組隨機漫步模擬。整段樣本的最大統計量是 {g:.2f}，95% 門檻是 {cv['g'][1]:.2f}，{'拒絕' if g > cv['g'][1] else '不能拒絕'}沒有泡沫的假設。"),
              table("三種比法", "比較基準不同，結論可能不同。", ["比法", "統計量", "門檻", "判定"], [[k, f"{v[1][-1]:.2f}", f"{v[2]['b'][-1]:.2f}", "亮燈" if v[1][-1] > v[2]["b"][-1] else "沒有訊號"] for k, v in Z.items()], (1, 2)),
              table("各類住宅", f"{zm(now)}。", ["類型", "標準總價", "單價", "年增", "2020 年以來"], [[a, f"{H['標準住宅總價｜' + k][now]:,.0f} 萬", f"{H['標準住宅單價｜' + k][now]:.1f} 萬／坪", f"{yoy(H['房價指數｜' + k])[now]:+.1f}%", f"{(H['房價指數｜' + k][now] / H['房價指數｜' + k][a0] - 1) * 100:+.0f}%"] for a, k in T], (1, 2, 3, 4))]
    note = ["只涵蓋臺北市。內政部的全國與六都指數不開放程式存取，所以沒有納入。中南部的漲幅與負擔和臺北不同。", "指數從 2012 年 8 月開始，只有一個完整的房市循環。泡沫檢定需要長樣本，結果只能當參考。", "實價登錄要一到兩個月才齊，最新幾個月會被修正。"]
    emit("housing", now, h1, ld, [["房價年增", f"{Yp[now]:+.1f}%", f"六個月年率 {m6:+.1f}%"], ["標準總價", f"{tot[now]:,.0f}", "萬元"], ["月付額占薪資", f"{bur[e]:.0f}%", f"2020 年初 {bur[a0]:.0f}%"], ["泡沫檢定", "亮燈" if cur else "無訊號", f"{b[-1]:.2f}，門檻 {cv['b'][-1]:.2f}"]], view, blocks, note, ["tpehouse", "newloan", "wages", "cpi", "jcic", "loans"],
         hp=r(Yp[now], 1), burden=r(bur[e], 0), bubble=bool(cur), spark=dict(months=yy[-61:], hp=[r(Yp[m]) for m in yy[-61:]]))
    print("ep", ep, "pir", pir[e], pir[a0], pk, {k: (round(v[3], 2), v[2]["g"]) for k, v in Z.items()})

if __name__ == "__main__": main()
