"""CPI 查價項目：每月從主計總處新聞稿附件取得 368 項的權數、指數與變動率，存成 db/cpi_items.csv。
平常只抓版本庫還沒有的月份；第一次可用 python items.py seed <資料夾> 匯入既有試算表。"""
import csv, io, json, os, re, sys, tempfile
from fetch import get, DB, TODAY
from cpi_items import load

F = f"{DB}/cpi_items.csv"; H = ["month", "id", "name", "weight", "index", "mom", "yoy"]
LIST = "https://www.stat.gov.tw/News.aspx?n=2668&sms=10980&page={}&PageSize=50"

def have():
    return {r[0] for r in csv.reader(open(F, encoding="utf-8"))} if os.path.exists(F) else set()

def write(D):
    new = not os.path.exists(F)
    with open(F, "a", encoding="utf-8", newline="") as h:
        w = csv.writer(h, lineterminator="\n")
        if new: w.writerow(H)
        for ym in sorted(D):
            for k, v in sorted(D[ym].items()):
                w.writerow([ym, k, v["name"], round(v["w"], 4), round(v["idx"], 2), "" if v["mom"] is None else round(v["mom"], 2), round(v["yoy"], 2)])

def check(ym, d):
    W = sum(v["w"] for v in d.values())
    if not (len(d) >= 355 and 99.5 <= W <= 100.5): raise RuntimeError(f"{ym} 解析不完整：{len(d)} 項，權數合計 {W:.2f}")

def update():
    done, D = have(), {}
    page = get(LIST.format(1)).decode("utf-8", "ignore")
    for s, y, m in re.findall(r'href="News_Content\.aspx\?n=2668&(?:amp;)?s=(\d+)"[^>]*title="(\d+)年(\d+)月消費者物價指數', page):
        ym = f"{int(y)+1911}-{int(m):02d}"
        if ym in done: continue
        h = get(f"https://www.stat.gov.tw/News_Content.aspx?n=2668&s={s}").decode("utf-8", "ignore")
        u = re.search(r'href="([^"]+\.xlsx)"[^>]*title="消費者物價指數查價項目漲跌分析', h)
        if not u: raise RuntimeError(f"{ym} 找不到查價項目附件")
        with tempfile.TemporaryDirectory() as t:
            open(f"{t}/{ym}.xlsx", "wb").write(get(u[1])); d = load(t)
        check(ym, d[ym]); D.update(d)
    write(D); return sorted(D)

if __name__ == "__main__":
    if sys.argv[1:2] == ["seed"]:
        D = load(sys.argv[2])
        for ym in sorted(D): check(ym, D[ym])
        write(D); print("匯入", len(D), "個月")
    else:
        sp = f"{DB}/_status.json"; st = json.load(open(sp, encoding="utf-8")); e = dict(name="CPI 查價項目（368 項）", org="主計總處", freq="M", checked=TODAY)
        try: new = update(); e.update(ok=True, error=None, added=len(new), revised=0); print("新增月份", new or "無")
        except Exception as x: e.update(ok=False, error=str(x)[:160], added=0, revised=0); print("ERR", x)
        ms = sorted(have() - {"month"}); e.update(first=ms[0], last=ms[-1], series=368)
        st["items"] = e; json.dump(st, open(sp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
