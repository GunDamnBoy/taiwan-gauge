"""第二批頁面共用的輸出格式。頁面由 app.js 的 page() 依區塊清單畫出，程式只負責數字與文字。"""
import datetime as dt, json, math, re
from fetch import DB, TZ

r = lambda x, n=2: None if x is None or x != x or math.isinf(x) else round(float(x), n)
mn = lambda t: re.sub(r"(?<=[\u4e00-\u9fff])(?=\d)", " ", re.sub(r"(?<![\d\w%–-])-(?=\d)", "−", t))
ym = lambda m: m.replace("-", "/")
zm = lambda m: f"{m[:4]} 年 {int(m[5:7])} 月"
qn = lambda q: f"{q[:4]} 年第 {q[-1]} 季"
def qb(q, n=1): t = int(q[:4]) * 4 + int(q[-1]) - 1 - n; return f"{t//4}Q{t%4+1}"
def q2m(q): return f"{q[:4]}-{int(q[-1])*3-2:02d}"

def line(h, sub, ms, series, names, n=121, seg=None, cols=None, after=None, legend_ref=None, **opt):
    """折線圖。series：{代號: 數列}，names：{代號: 顯示名稱}，seg：[[按鈕文字, 期數]]。"""
    k = list(series); return dict(t="line", h=h, sub=sub, months=ms, series={a: [r(x, 3) for x in b] for a, b in series.items()}, names=names, n=n, seg=seg, cols=cols or (["s1"] if len(k) == 1 else ["s0", "s1"] if len(k) == 2 else ["s0", "s1", "s2"]), after=after, ref=legend_ref, opt=opt)
def bars(h, sub, rows, unit="%", d=1, after=None, div=False): return dict(t="zb" if div else "bars", h=h, sub=sub, rows=[[a, r(v, 3), *x] for a, v, *x in rows], unit=unit, d=d, after=after)
def table(h, sub, head, rows, num=(), after=None): return dict(t="table", h=h, sub=sub, head=head, rows=rows, num=list(num), after=after)
def text(h, ps): return dict(t="text", h=h, ps=ps)

def due(p, days):
    """人工讀取的資料：p 是最新一期，超過 days 天沒有新的一期就回傳提醒文字。"""
    y, m = int(p[:4]), int(p[-1]) * 3 if "Q" in p else int(p[5:7]); end = dt.date(y + m // 12, m % 12 + 1, 1) - dt.timedelta(1)
    return "新一期應已公布，這裡還沒更新。" if (dt.datetime.now(TZ).date() - end).days > days else ""

def clean(x):
    if isinstance(x, str): return mn(x)
    if isinstance(x, dict): return {k: clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)): return [clean(v) for v in x]
    if hasattr(x, "item"): x = x.item()
    return None if isinstance(x, float) and x != x else x

def emit(name, date, h1, lead, kpi, view, blocks, note, src, **extra):
    st = json.load(open(f"{DB}/_status.json", encoding="utf-8")); S = [st[k] for k in src if k in st]
    out = clean(dict(updated=dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M"), date=date, h1=h1, lead=lead, kpi=kpi, view=view, blocks=blocks, note=note, ok=sum(bool(s.get("ok")) and not s.get("stale") for s in S), n=len(S),
        src=[[s["name"], s["org"], s.get("last")] for s in S], **extra))
    json.dump(out, open(f"data/{name}.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    print(out["h1"], out["lead"], sep="\n"); [print("-", a, b) for a, b in out["view"]]; return out
