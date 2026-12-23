"""日期工具與「當時看得到的資料」。從 CPI 實驗包複製過來，給 shadow/ 裡的候選模型用。"""
import bisect, csv, datetime as dt, os

_CNY = "2005-02-09 2006-01-29 2007-02-18 2008-02-07 2009-01-26 2010-02-14 2011-02-03 2012-01-23 2013-02-10 2014-01-31 2015-02-19 2016-02-08 2017-01-28 2018-02-16 2019-02-05 2020-01-25 2021-02-12 2022-02-01 2023-01-22 2024-02-10 2025-01-29 2026-02-17 2027-02-06 2028-01-26 2029-02-13 2030-02-03".split()
CNY = {int(d[:4]): d for d in _CNY}                       # 每年春節的日期，事先就知道

def pr(m, k=1):
    """往前 k 個月；k 是負數就往後。pr('YYYY-MM', 1) 是上個月。"""
    t = int(m[:4]) * 12 + int(m[5:7]) - 1 - k; return f"{t // 12}-{t % 12 + 1:02d}"
def nd(m):
    """這個月有幾天。"""
    n = pr(m, -1); return (dt.date(int(n[:4]), int(n[5:]), 1) - dt.date(int(m[:4]), int(m[5:]), 1)).days
def back(m, n):
    """到 m 為止的 n 個月，由舊到新。"""
    return [pr(m, j) for j in range(n - 1, -1, -1)]
def cny(m, days=7):
    """春節前後各 days 天，有多少比例落在這個月。"""
    y = int(m[:4])
    if y not in CNY: return 0.
    c = dt.date.fromisoformat(CNY[y]); return sum((c + dt.timedelta(i)).isoformat()[:7] == m for i in range(-days, days + 1)) / (2 * days + 1)

class View:
    """站在 m 月 u 日，當時已經公布的資料。

    v.m      要預測的月份
    v.u      今天是幾日
    v.last   CPI 最新一期（m 的上個月）
    v.cpi    {分類名稱: {月份: 指數}}，到 v.last
    v.price  進口、內銷與出口物價 {名稱: {月份: 指數}}，到 v.last
    v.wage   薪資與受僱人數 {名稱: {月份: 值}}，15 日以前到 m-3，之後到 m-2
    v.oil    油價 {品名: {日期: 元}}，到 m 月 u 日
    v.farm   北農批發均價 {'蔬菜'／'水果': {日期: 元／公斤}}，到 m 月 u 日
    v.fx     匯率 {'NTD/USD': {日期: 值}}，到 m 月 u 日
    """
    def __init__(s, m, u, **g): s.m, s.u, s.last = m, u, pr(m); s.__dict__.update(g)

class Store:
    def __init__(s, path):
        s.G = {}
        for f in ("monthly.csv", "daily.csv"):
            for g, n, p, v in list(csv.reader(open(os.path.join(path, f), encoding="utf-8")))[1:]: s.G.setdefault(g, {}).setdefault(n, []).append((p, float(v)))
        s.K = {g: {n: [p for p, _ in x] for n, x in S.items()} for g, S in s.G.items()}
        s.truth = dict(s.G["cpi"]["總指數"])
    def cut(s, g, end): return {n: dict(x[:bisect.bisect_right(s.K[g][n], end)]) for n, x in s.G[g].items()}
    def view(s, m, u):
        d = f"{m}-{min(u, nd(m)):02d}"; return View(m, u, cpi=s.cut("cpi", pr(m)), price=s.cut("price", pr(m)), wage=s.cut("wage", pr(m, 2 if u >= 15 else 3)), oil=s.cut("oil", d), farm=s.cut("farm", d), fx=s.cut("fx", d))
    def yoy(s, m): return (s.truth[m] / s.truth[pr(m, 12)] - 1) * 100
