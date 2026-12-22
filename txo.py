"""臺指選擇權：從每日結算價算出市場隱含的 30 天波動度與尾部機率。

做法：取包住 30 天的兩個月契約，用買賣權平價求遠期價，再用價外選擇權反推隱含波動度，
在兩個到期日之間對總變異數內插。機率是風險中立機率，含有避險溢酬，通常高於實際發生率。
"""
import datetime as dt, math
import numpy as np
from scipy.optimize import brentq
from scipy.stats import norm

def expiry(ym):
    """月契約到期日：當月第三個星期三。"""
    d = dt.date(int(ym[:4]), int(ym[4:6]), 1); return d + dt.timedelta((2 - d.weekday()) % 7 + 14)

def b76(F, K, s, cp):
    if s <= 0: return max(cp * (F - K), 0)
    d = (math.log(F / K) + s * s / 2) / s; return cp * (F * norm.cdf(cp * d) - K * norm.cdf(cp * (d - s)))

def smile(C, P):
    """C、P：{履約價: 結算價}。回傳遠期價與 (對數價外程度, 總變異數) 曲線。"""
    ks = sorted(k for k in C if k in P and C[k] > 0 and P[k] > 0)
    if len(ks) < 5: return None
    near = sorted(ks, key=lambda k: abs(C[k] - P[k]))[:3]; F = float(np.median([k + C[k] - P[k] for k in near])); X = []
    for k in sorted(set(C) | set(P)):
        cp = 1 if k >= F else -1; p = (C if cp > 0 else P).get(k, 0)
        if p < 1 or not .6 * F < k < 1.5 * F: continue
        try: X.append((math.log(k / F), brentq(lambda s: b76(F, k, s, cp) - p, 1e-4, 3) ** 2))
        except ValueError: pass
    return (F, np.array(X)) if len(X) >= 8 else None

def calc(rows, day):
    """rows：(到期月份, 履約價, 買權或賣權, 結算價)。"""
    d = dt.date.fromisoformat(day); E = {}
    for ym, k, cp, p in rows:
        if len(ym) == 6 and p: E.setdefault(ym, ({}, {}))[0 if cp == "買權" else 1][k] = p
    Q = []
    for ym in sorted(E):
        n = (expiry(ym) - d).days
        if n >= 5:
            s = smile(*E[ym])
            if s: Q.append((n, *s))
    lo = [q for q in Q if q[0] <= 30][-1:]; hi = [q for q in Q if q[0] > 30][:1]
    if not hi: return None
    use = lo + hi; T = 30
    def w(x):
        v = [float(np.interp(x, q[2][:, 0], q[2][:, 1])) for q in use]
        return v[0] * T / use[0][0] if len(v) == 1 else v[0] + (v[1] - v[0]) * (T - use[0][0]) / (use[1][0] - use[0][0])
    cdf = lambda m, h=.01: (b76(1, m + h, math.sqrt(w(math.log(m + h))), -1) - b76(1, m - h, math.sqrt(w(math.log(m - h))), -1)) / (2 * h)
    iv = lambda x: math.sqrt(w(x) * 365 / T) * 100
    a = iv(0); sd = a / 100 * math.sqrt(T / 365)
    return {"隱含波動度": round(a, 2), "跌一成機率": round(100 * min(max(cdf(.9), 0), 1), 2), "漲一成機率": round(100 * min(max(1 - cdf(1.1), 0), 1), 2), "偏斜": round(iv(-sd) - iv(sd), 2)}
