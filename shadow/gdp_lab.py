"""日期工具與「當時看得到的資料」。從 GDP 實驗包複製過來，給 shadow/gdp_v2.py 用。"""
import bisect, csv, datetime as dt, os

_CNY = "2000-02-05 2001-01-24 2002-02-12 2003-02-01 2004-01-22 2005-02-09 2006-01-29 2007-02-18 2008-02-07 2009-01-26 2010-02-14 2011-02-03 2012-01-23 2013-02-10 2014-01-31 2015-02-19 2016-02-08 2017-01-28 2018-02-16 2019-02-05 2020-01-25 2021-02-12 2022-02-01 2023-01-22 2024-02-10 2025-01-29 2026-02-17 2027-02-06 2028-01-26 2029-02-13 2030-02-03".split()
CNY = {int(d[:4]): d for d in _CNY}                       # 每年春節的日期，事先就知道

# 公布落後：每個月的資料，在下個月（或下下個月）的第幾天公布。以下個月 1 日為第 1 天
LAG = dict(exports=8, imports=8, price=8, cpi=8, tax=12, orders=20, labor=23, ip=23, retail=23, port=25, money=25, wage=45)
GLAG = 30                                                 # GDP 概估在季底後第 30 天公布

def pr(m, k=1):
    """往前 k 個月；k 是負數就往後。"""
    t = int(m[:4]) * 12 + int(m[5:7]) - 1 - k; return f"{t // 12}-{t % 12 + 1:02d}"
def qp(q, k=1):
    """往前 k 季；k 是負數就往後。"""
    t = int(q[:4]) * 4 + int(q[5]) - 1 - k; return f"{t // 4}Q{t % 4 + 1}"
def qm(q):
    """這一季的三個月。"""
    y, k = int(q[:4]), int(q[5]); return [f"{y}-{3 * k - 2 + i:02d}" for i in range(3)]
def mq(m):
    """這個月屬於哪一季。"""
    return f"{m[:4]}Q{(int(m[5:7]) + 2) // 3}"
def rel(m, lag):
    """m 月的資料在哪一天公布。"""
    n = pr(m, -1); return dt.date(int(n[:4]), int(n[5:]), 1) + dt.timedelta(lag - 1)
def cny(m, days=7):
    """春節前後各 days 天，有多少比例落在這個月。"""
    y = int(m[:4])
    if y not in CNY: return 0.
    c = dt.date.fromisoformat(CNY[y]); return sum((c + dt.timedelta(i)).isoformat()[:7] == m for i in range(-days, days + 1)) / (2 * days + 1)

class View:
    """站在某一天，當時已經公布的資料。

    v.q        要預測的季
    v.asof     今天的日期（字串）
    v.left     離季底還有幾天；負數代表季底已過
    v.last     GDP 最新一期（v.q 的上一季）
    v.gdp      實質 GDP 與支出面 {'GDP'／'民間消費'／'輸出'…: {季: 金額}}，到 v.last
    v.ip       工業生產指數 {行業: {月: 指數}}
    v.exports  出口金額（美元）{貨品: {月: 值}}      v.imports  進口金額
    v.orders   外銷訂單（美元）                      v.retail   批發、零售、餐飲營業額
    v.price    進出口與內銷物價                      v.cpi      CPI 總指數與七大類
    v.labor    就業與失業                            v.wage     薪資、受僱人數、工時
    v.port     貨櫃量                                v.money    M1B、M2
    v.tax      稅收                                  v.stock    加權指數（日）
    v.fx       匯率（日）
    月資料依 LAG 的公布日截斷，所以各組的最新月份不一樣。
    """
    def __init__(s, q, asof, left, **g): s.q, s.asof, s.left, s.last = q, asof, left, qp(q); s.__dict__.update(g)

class Store:
    def __init__(s, path):
        s.G = {}
        for f in ("monthly.csv", "quarterly.csv", "daily.csv"):
            for g, n, p, v in list(csv.reader(open(os.path.join(path, f), encoding="utf-8")))[1:]: s.G.setdefault(g, {}).setdefault(n, []).append((p, float(v)))
        s.K = {g: {n: [p for p, _ in x] for n, x in S.items()} for g, S in s.G.items()}; s.truth = dict(s.G["gdp"]["GDP"])
    def cut(s, g, end): return {n: dict(x[:bisect.bisect_right(s.K[g][n], end)]) for n, x in s.G[g].items()}
    def view(s, q, off):
        """off：季底隔天為 0，往後為正。"""
        d = rel(qm(q)[2], 1) + dt.timedelta(off); out = {}
        for g, lag in LAG.items():
            m = pr(d.isoformat()[:7], 0)
            while rel(m, lag) > d: m = pr(m)
            out[g] = s.cut(g, min(m, qm(q)[2]))
        return View(q, d.isoformat(), -off, gdp=s.cut("gdp", qp(q)), stock=s.cut("stock", d.isoformat()), fx=s.cut("fx", d.isoformat()), **out)
    def yoy(s, q): return (s.truth[q] / s.truth[qp(q, 4)] - 1) * 100
