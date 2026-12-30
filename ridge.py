"""首頁的稜線：製造業 27 個中業別的生產年增率（三個月平均），2008 年起。輸出 data/ridge.json。只給畫面用，不影響任何預測。"""
import csv, json, datetime as dt
from fetch import DB, TZ

def main():
    g = json.load(open("data/growth.json", encoding="utf-8")); D = {}
    for r in csv.DictReader(open(f"{DB}/ip.csv", encoding="utf-8")):
        c, n = r["series"].split(" ", 1)
        if c.isdigit() and 8 <= int(c) <= 34 and r["value"]: D.setdefault((c, n), {})[r["period"]] = float(r["value"])
    ms, now = g["months"], g["month"]; ms = ms[:ms.index(now) + 1]
    def yoy(s, m):
        p = f"{int(m[:4]) - 1}{m[4:]}"; return (s[m] / s[p] - 1) * 100 if s.get(p) and m in s else None
    def back(m, n): t = int(m[:4]) * 12 + int(m[5:]) - 1 - n; return f"{t // 12}-{t % 12 + 1:02d}"
    R = []
    for (c, n), s in D.items():
        v = []
        for m in ms:
            q = [yoy(s, back(m, k)) for k in range(3)]; v.append(None if None in q else round(sum(q) / 3, 1))
        if v[-1] is None or sum(x is not None for x in v) < 24: continue
        R.append(dict(n="其他製造業" if n == "其他製造業" else n.removesuffix("製造業").removesuffix("業") if n.endswith("製造業") else n.removesuffix("業"), ai=c in ("26", "27"), v=v))
    if len(R) < 15: raise SystemExit(f"只算出 {len(R)} 個業別，不覆寫")
    R.sort(key=lambda r: r["v"][-1])
    json.dump(dict(updated=dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M"), month=now, months=ms, con=g["con"], rows=R), open("data/ridge.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"稜線：{len(R)} 個中業別，{ms[0]} 到 {now}，最高 {R[-1]['n']} {R[-1]['v'][-1]}，最低 {R[0]['n']} {R[0]['v'][-1]}")
if __name__ == "__main__": main()
