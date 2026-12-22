"""由版本庫計算通膨面板，輸出 data/inflation.json 與 data/index.json。"""
import csv, json, os, statistics as S, datetime as dt
from fetch import latest, DB, TZ
from cpi_items import norm

G = [  # 以 110 年基期的品項編號分組；基期改編時要重新核對
 ("房租", [195]), ("外食", range(153, 167)), ("能源（油、電、瓦斯）", [236, 237, 239, *range(246, 250)]),
 ("旅遊與機票", [256, 331, 333, 334]), ("電子產品", [244, 245, 311, 312, 313, 316, 317, 319, 322, 326]),
 ("食材與飲料", [*range(1, 153), *range(167, 172)]), ("醫療與照護", [233, *range(271, 292), 356, 357]), ("教育", [292, *range(297, 311)])]

def items():
    D = {}
    for r in csv.DictReader(open(f"{DB}/cpi_items.csv", encoding="utf-8")):
        D.setdefault(r["month"], {})[int(r["id"])] = (r["name"], float(r["weight"]), float(r["yoy"]), float(r["mom"]) if r["mom"] else None)
    return D

def trim(q, a, b):
    q = sorted(q); W = sum(w for _, w in q); c = n = d = 0
    for x, w in q:
        lo, hi = c / W, (c + w) / W; c += w
        k = max(0, min(hi, 1 - b) - max(lo, a)); n += k * x; d += k
    return n / d

def mean(q): return sum(x * w for x, w in q) / sum(w for _, w in q)
def share(q, f): return 100 * sum(w for x, w in q if f(x)) / sum(w for _, w in q)
def is_rent(n): return n.startswith("住宅租金")

def main():
    D = items(); off = latest("cpi"); sp = latest("cpisp")
    head = {p: v for (s, p), v in off.items() if s == "總指數｜年增率"}
    core = {p: v for (s, p), v in sp.items() if s.startswith("總指數(不含蔬果及能源)") and s.endswith("年增率")}
    hist = {}
    for d in D.values():
        for n, _, _, m in d.values():
            if m is not None: hist.setdefault(norm(n), []).append(abs(m) >= .3)
    slow = {k for k, h in hist.items() if sum(h) / len(h) < .5}     # 過半月份幾乎沒變價＝黏性
    ms = sorted(m for m in D if m in head and m in core); X = {}
    for m in ms:
        a = [(y, w) for _, w, y, _ in D[m].values()]; nr = [(y, w) for n, w, y, _ in D[m].values() if not is_rent(n)]
        st = [(y, w) for n, w, y, _ in D[m].values() if norm(n) in slow]; fl = [(y, w) for n, w, y, _ in D[m].values() if norm(n) not in slow]
        X[m] = dict(cpi=head[m], core=core[m], trim=trim(a, .08, .08), med=trim(nr, .4999, .4999), sticky=mean(st), flex=mean(fl),
                    wide=share(nr, lambda y: y > 2)   # 扣房租：房租占 15%，在 2% 上下跳動會讓整條線失真
                   , recon=mean(a), sw=share([(n in slow, w) for n, w in ((norm(n), w) for n, w, _, _ in D[m].values())], bool))
    now, L = ms[-1], X[ms[-1]]; ago = lambda k: X[ms[-1 - k]]

    # 貢獻
    def contrib(m):
        d = D[m]; used, out = set(), []
        for g, ids in G:
            q = [(d[i][2], d[i][1]) for i in ids if i in d]; used |= set(ids)
            out.append(dict(g=g, w=sum(w for _, w in q), c=sum(y * w for y, w in q) / 100, y=mean(q)))
        q = [(v[2], v[1]) for i, v in d.items() if i not in used]; out.append(dict(g="其他商品與服務", w=sum(w for _, w in q), c=sum(y * w for y, w in q) / 100, y=mean(q)))
        return out
    C, P = contrib(now), {x["g"]: x for x in contrib(ms[-13])}
    for x in C: x["prev"] = P[x["g"]]["c"]
    C.sort(key=lambda x: (x["g"] == "其他商品與服務", -x["c"])); tot = sum(x["c"] for x in C)
    hot = sorted([x for x in C if x["w"] * (x["y"] - 2) / 100 > .05 and x["g"] != "其他商品與服務"], key=lambda x: -x["w"] * (x["y"] - 2))[:3]
    hw, hc = sum(x["w"] for x in hot), sum(x["c"] for x in hot) / tot * 100
    top = sorted(D[now].values(), key=lambda v: -v[1] * v[2])[:10]

    # 有沒有用：12 個月後的 CPI
    n = len(ms) - 12; fut = [X[ms[i + 12]]["cpi"] for i in range(n)]
    rm = {k: S.mean([(fut[i] - X[ms[i]][k]) ** 2 for i in range(n)]) ** .5 for k in ("cpi", "core", "trim", "med", "sticky")}
    jump = {k: S.pstdev([X[ms[i + 1]][k] - X[ms[i]][k] for i in range(len(ms) - 1)]) for k in rm}
    seen = [S.mean(X[m]["cpi"] for m in ms[:i + 1]) for i in range(n)]      # 對照組：只猜「回到至今的平均」
    def pull(k, sign=0, th=.3):
        q = [i for i in range(n) if abs(X[ms[i]][k] - X[ms[i]]["cpi"]) >= th and (not sign or (X[ms[i]][k] - X[ms[i]]["cpi"]) * sign > 0)]
        up = lambda i: fut[i] - X[ms[i]]["cpi"]
        return len(q), 100 * sum((X[ms[i]][k] - X[ms[i]]["cpi"]) * up(i) > 0 for i in q) / len(q), 100 * sum((seen[i] - X[ms[i]]["cpi"]) * up(i) > 0 for i in q) / len(q)
    use = [dict(k=k, rmse=rm[k], jump=jump[k], **(dict(zip(("n", "hit", "base"), pull(k))) if k != "cpi" else {})) for k in rm]
    gap = L["trim"] - L["cpi"]; nh = pull("trim", 1 if gap > 0 else -1)
    const = S.pstdev(fut)

    wb = S.mean(X[m]["wide"] for m in ms if m < "2020")

    ds = L["sticky"] - ago(6)["sticky"]; dc = L["cpi"] - ago(6)["cpi"]
    names = "、".join(x["g"].split("（")[0] for x in hot)
    if L["flex"] - L["sticky"] > 1 and hot: h1 = f"CPI 年增 {L['cpi']:.2f}%，推力集中在{names}"
    elif L["sticky"] > 2.2 and L["wide"] > 55: h1 = f"CPI 年增 {L['cpi']:.2f}%，漲價已經擴散到多數品項"
    else: h1 = f"CPI 年增 {L['cpi']:.2f}%，基礎通膨 {L['trim']:.2f}%"
    lead = (f"這幾類只占 {hw:.0f}% 權重，貢獻了 {hc:.0f}% 的漲幅。" if hot else "") + f"去掉極端品項的截尾平均是 {L['trim']:.2f}%，不常調價的黏性物價是 {L['sticky']:.2f}%。"
    trend = lambda d: "上升" if d > .15 else "下降" if d < -.15 else "持平"
    view = [f"黏性物價半年來{trend(ds)}（{ago(6)['sticky']:.2f}% → {L['sticky']:.2f}%），CPI 同期{trend(dc)}（{ago(6)['cpi']:.2f}% → {L['cpi']:.2f}%）。" + ("漲價壓力還沒有傳到服務與房租這類慢變的價格。" if ds <= .15 and dc > .15 else "慢變的價格也在加速，這比 CPI 本身更值得注意。" if ds > .15 else "")]
    hi = S.mean(X[m]["wide"] for m in ms if "2022" <= m < "2024"); dw = L["wide"] - ago(12)["wide"]
    view[0] += f"漲價範圍{'比一年前大' if dw > 3 else '比一年前小' if dw < -3 else '和一年前差不多'}：扣掉房租，漲幅超過 2% 的品項占 {L['wide']:.0f}% 權重，一年前是 {ago(12)['wide']:.0f}%，五個月前是 {ago(5)['wide']:.0f}%。2022 至 2023 年平均是 {hi:.0f}%。"
    dt12 = L["trim"] - ago(12)["trim"]
    rising = f"不過截尾平均一年來從 {ago(12)['trim']:.2f}% 升到 {L['trim']:.2f}%，底部也在墊高。2021 年就出現過同樣的組合，後來 CPI 沒有回落。" if dt12 > .5 else ""
    if gap <= -.3: view.append(f"截尾平均比 CPI 低 {-gap:.2f} 個百分點。過去這種情況，{nh[1]:.0f}% 的月份在一年後 CPI 走低。我們判斷 CPI 偏向回落，前提是油價與機票不再上漲。{rising}" + ("所以這個判斷的信心只有中等。" if rising else ""))
    elif gap >= .3: view.append(f"截尾平均比 CPI 高 {gap:.2f} 個百分點。過去這種情況，{nh[1]:.0f}% 的月份在一年後 CPI 走高。我們判斷 CPI 偏向上升。")
    else: view.append("截尾平均與 CPI 接近，CPI 沒有被少數品項扭曲。我們判斷維持目前水準。")
    view.append(f"會讓我們改變看法的訊號：黏性物價升破 2.2%，或漲價廣度升破 55%。目前分別是 {L['sticky']:.2f}% 與 {L['wide']:.0f}%。")
    st = json.load(open(f"{DB}/_status.json", encoding="utf-8")); r = lambda v: round(v, 4)
    out = dict(updated=dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M"), month=now, h1=h1, lead=lead, view=view,
        months=ms, series={k: [r(X[m][k]) for m in ms] for k in ("cpi", "core", "trim", "med", "sticky", "flex", "wide")},
        contrib=[{k: (r(v) if not isinstance(v, str) else v) for k, v in x.items()} for x in C], contrib_total=r(tot),
        top=[dict(n=v[0], w=v[1], y=v[2], c=r(v[1] * v[2] / 100)) for v in top],
        use=[{k: (r(v) if isinstance(v, float) else v) for k, v in u.items()} for u in use], use_n=n, const=r(const),
        wide_base=r(wb), sticky_weight=r(L["sw"]),
        recon=dict(mine=r(L["recon"]), official=L["cpi"], mean_abs=r(S.mean(abs(X[m]["recon"] - X[m]["cpi"]) for m in ms))),
        db=[dict(id=k, **{f: v.get(f) for f in ("name", "org", "freq", "first", "last", "series", "ok", "error", "checked")}) for k, v in st.items()])
    json.dump(out, open("data/inflation.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    today = out["updated"][:10]   # days 給 daily-desk 的更新紀錄用，每天一筆，留 30 天
    try: old = json.load(open("data/index.json", encoding="utf-8")).get("days", [])
    except (OSError, ValueError): old = []
    days = [dict(date=today)] + [d for d in old if d["date"] != today][:29]
    json.dump(dict(updated=out["updated"], days=days, month=now, headline=h1, summary=lead, cpi=L["cpi"], trim=r(L["trim"]), sticky=r(L["sticky"]), wide=r(L["wide"]),
        sources_ok=sum(bool(v.get("ok")) for v in st.values()), sources=len(st)), open("data/index.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(now, h1); print(lead); print(*view, sep="\n")
    print([(x["g"], round(x["w"], 1), round(x["c"], 2), round(x["y"], 2), round(x["prev"], 2)) for x in C], round(tot, 2)); print(out["use"], out["const"], out["recon"], round(wb), round(L["sw"]))

if __name__ == "__main__": main()
