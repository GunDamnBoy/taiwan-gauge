"""CPI 即時預測的候選模型（2026-12-23 自動實驗第 45 次的版本）。只在後台記錄，網站不使用。

2014–2023 年的誤差比線上版少 7.6%，沒有達到事前訂的 10%，所以不換上線，先和線上版一起記錄、對答案。
predict(v) 回傳 v.m 這個月的 CPI 月變動（對數差 × 100）。
"""
import numpy as np
from lab import pr, nd, back, cny, dt

CORE_N, CORE_CNY, CORE_ADJ = 96, .05, .5      # 核心：樣本月數、春節項的懲罰、最近一年偏差要補回多少
EN_N = 60                                     # 能源：樣本月數
AG_N, AG_RIDGE = 72, 3.                       # 蔬果：樣本月數、季節項的懲罰
AG_LAG = 5                                    # 零售菜價大約落後批發一週
W_N = 36                                      # 權數：樣本月數

def dum(m): x = np.zeros(12); x[int(m[5:]) - 1] = 1; return x
def ridge(X, y, l): return np.linalg.solve(X.T @ X + np.diag(l), X.T @ y)
def chg(S, m): return np.log(S[m] / S[pr(m)]) * 100
def pick(v, head): return next(S for n, S in v.cpi.items() if n.startswith(head))

def oil_chg(v):
    """這個月油價的對數變動，取 92、95、98 與柴油的平均：CPI 油料費包含各種油品。"""
    return float(np.mean([np.log(oil_avg(v, v.m, k) / oil_avg(v, v.last, k)) * 100 for k in v.oil]))

def oil_avg(v, m, k="95 無鉛汽油"):
    """某油品的月平均。還沒到的日子沿用最新牌價。"""
    S = v.oil[k]; days = [f"{m}-{i:02d}" for i in range(1, nd(m) + 1)]; old = [d for d in S if d <= days[0]]; cur = S[max(old)]; out = []
    for d in days: cur = S.get(d, cur); out.append(cur)
    return float(np.mean(out))

def farm_avg(v, k, s=0):
    """批發均價。s > 0 時每天先往後挪 s 天再歸月，代表零售價落後批發幾天。"""
    g = {}
    for d, p in v.farm[k].items(): g.setdefault((dt.date.fromisoformat(d) + dt.timedelta(s)).isoformat()[:7], []).append(p)
    return {m: float(np.mean(x)) for m, x in g.items()}

def core(v, S):
    """季節項用 8 年樣本；春節效果允許隨時間線性變化（年假加價逐年變小，舊年份的大幅漲跌會讓節後月份估得太低）。"""
    H = back(v.last, CORE_N); h = lambda x: cny(x) - cny(pr(x))
    # 外食費占 CPI 約一成，人工與食材成本是逐月轉嫁的：放上月外食費變動當動能
    A = v.cpi["17.外食費"]
    cx = lambda x, t: np.r_[dum(x), h(x), h(x) * t, chg(A, pr(x))]   # t：距離最新一期幾年（最新為 0）
    X = np.array([cx(x, (i - len(H) + 1) / 12) for i, x in enumerate(H)]); y = np.array([chg(S, x) for x in H]); mu = y.mean()
    b = ridge(X, y - mu, np.r_[np.ones(12), CORE_CNY, CORE_CNY, 1.]); e = y - mu - X @ b
    return mu + cx(v.m, 1 / 12) @ b + CORE_ADJ * e[-12:].mean()

def energy(v, S, oil, el, gs):
    H = back(v.last, EN_N); b = np.linalg.lstsq(np.array([[chg(k, x) for k in (oil, el, gs)] for x in H]), np.array([chg(S, x) for x in H]), rcond=None)[0]
    # 夏月電價 6 月起、10 月止。6 月用去年 6 月漲幅與去年 10 月跌幅反向的平均；10 月用去年 10 月跌幅與今年 6 月漲幅反向的平均。
    # 兩個估計各自會混到不同的費率調整，平均後較不受單一年度調價影響
    s = (chg(el, pr(v.m, 12)) - chg(el, pr(v.m, 8))) / 2 if v.m[5:] == "06" else (chg(el, pr(v.m, 12)) - chg(el, pr(v.m, 4))) / 2 if v.m[5:] == "10" else 0
    # 燃氣：中油依進口成本按月調價，用上月進口能源物價的變動來估（2016 年前資料 R² 約 0.44）
    I = v.price["進口｜農工業原料_能源"]; G = [x for x in H if pr(x, 2) in I]
    g = np.linalg.lstsq(np.array([[1, chg(I, pr(x))] for x in G]), np.array([chg(gs, x) for x in G]), rcond=None)[0] if len(G) > 24 else np.zeros(2)
    return b[0] * oil_chg(v) + b[1] * s + b[2] * (g @ [1, chg(I, v.last)] if pr(v.last) in I else 0)

def farm(v, S, k):
    """零售落後批發的天數不固定（各年、各品項不同）：不挪與挪 AG_LAG 天各估一次再平均，等於分散的落後結構。"""
    return (farm1(v, S, k, 0) + farm1(v, S, k, AG_LAG)) / 2

def farm1(v, S, k, s):
    P = farm_avg(v, k, s); first = min(P); H = [x for x in back(v.last, AG_N) if x >= pr(first, -2)]; y = np.array([chg(S, x) for x in H])
    if v.m not in P: return dum(v.m) @ ridge(np.array([dum(x) for x in H]), y, np.ones(12) * 2)
    # 春節：批發市場休市好幾天，零售價（送禮水果、年菜）的漲跌不會反映在批發均價裡
    f = lambda x: np.r_[dum(x), chg(P, x), chg(P, pr(x)), cny(x) - cny(pr(x))]
    return f(v.m) @ ridge(np.array([f(x) for x in H]), y, np.r_[np.ones(12) * AG_RIDGE, 0, 0, CORE_CNY])

def predict(v):
    T, C, E = v.cpi["總指數"], pick(v, "總指數(不含蔬果及能源)"), pick(v, "能源"); V, F = v.cpi["7.蔬菜"], v.cpi["9.水果"]
    p = np.array([core(v, C), energy(v, E, v.cpi["2.油料費"], v.cpi["(3)電費"], v.cpi["(1)燃氣"]), farm(v, V, "蔬菜"), farm(v, F, "水果")])
    # 固定權數指數：總指數的百分比變動 = Σ 基期權數 × 上月相對價格 × 分項百分比變動
    K = (C, E, V, F); rel = lambda x: np.array([k[pr(x)] / T[pr(x)] for k in K]); pct = lambda S, x: S[x] / S[pr(x)] - 1
    # 每隔幾年換基期、權數會跳：近期月份權重較大（半衰期 12 個月），較快反映目前的籃子
    H = back(v.last, W_N); q = np.sqrt(.5 ** (np.arange(len(H))[::-1] / 12))[:, None]
    w = np.linalg.lstsq(q * np.array([rel(x) * [pct(k, x) for k in K] for x in H]), q[:, 0] * np.array([pct(T, x) for x in H]), rcond=None)[0]
    return float(np.log1p(w @ (rel(v.m) * np.expm1(p / 100))) * 100)
