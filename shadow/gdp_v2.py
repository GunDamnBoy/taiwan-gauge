"""GDP 即時預測的候選模型（2026-12-23 自動實驗第 15 次的版本）。只在後台記錄，網站不使用。

2012–2023 年的誤差比線上版少 14.2%，沒有達到事前訂的 15%；2018 年以後只少 7.1%，還不能排除是運氣。
和線上版不同的地方：加入實質進口與外銷訂單、批發營業額扣掉物價、季增率模型和年增率模型各半平均。
predict(v) 回傳 v.q 這一季的實質 GDP 年增率（%）。
"""
import numpy as np
from gdp_lab import pr, qp, qm, mq

NORM = 5          # 常態：過去幾年的同一季
WIN = 40          # 迴歸樣本：最近幾季
RIDGE = 5.        # 收縮強度
FILL = 2          # 補缺月時，看最近幾個月的年增率
SKIP = 3          # 算得出常態之後，再跳過幾季才開始當訓練樣本

def pick(S, head): return next(x for n, x in S.items() if n.split()[0] == head)
def div(A, B): return {m: A[m] / B[m] for m in A if B.get(m)}
def add(A, B): return {m: A[m] + B[m] for m in A if m in B}

def indicators(v):
    """四個月指標的水準值。"""
    cpi = v.cpi["總指數"]
    return dict(ip=pick(v.ip, "C"), rx=div(v.exports["總計"], v.price["出口物價｜美元｜總指數"]), ret=div(add(pick(v.retail, "47_48"), pick(v.retail, "56")), cpi), who=div(pick(v.retail, "45_46"), v.price["內銷｜總指數"]),rm=div(v.imports["總計"], v.price["進口物價｜美元｜總指數"]))

def quarterly(S, q):
    """把月資料加總成季（取對數）。缺的月份用去年同月乘上最近的年增率補。"""
    av = sorted(S)[-FILL:]; g = np.mean([S[m] / S[pr(m, 12)] for m in av]); o = {}
    for p in sorted({mq(m) for m in S} | {q}):
        x = [S[m] if m in S else S[pr(m, 12)] * g if p == q else None for m in qm(p)]
        if None not in x: o[p] = np.log(sum(x))
    return o

def norm(H, q): return np.mean([H[qp(q, 4 * j)] - H[qp(q, 4 * j + 1)] for j in range(1, NORM + 1)])
def gap(H, q): return H[q] - H[qp(q)] - norm(H, q)

def yoy(H, q): return H[q] - H[qp(q, 4)]
def ix(m): return int(m[:4]) * 12 + int(m[5:7]) - 1

def ridge(X, y, x):
    """標準化後的 ridge 迴歸，截距不收縮。回傳 x 的預測值。"""
    mu, sd = X.mean(0), X.std(0); A = np.c_[np.ones(len(X)), (X - mu) / sd]; P = RIDGE * np.eye(A.shape[1]); P[0, 0] = 0
    b = np.linalg.solve(A.T @ A + P, A.T @ y); return b[0] + b[1:] @ ((x - mu) / sd)

def predict(v):
    G = {q: np.log(x) for q, x in v.gdp["GDP"].items()}; H = [quarterly(S, v.q) for S in indicators(v).values()]; q0 = max(min(h) for h in H); first = qp(q0, -(4 * NORM + 1 + SKIP))
    tr = [p for p in sorted(G) if p >= first][-WIN:]
    # 模型一：季增率減常態，接在上一季 GDP 後面
    a = G[v.last] + norm(G, v.q) + ridge(np.array([[gap(h, p) for h in H] for p in tr]), np.array([gap(G, p) for p in tr]), np.array([gap(h, v.q) for h in H])) - G[qp(v.q, 4)]
    # 模型二：GDP 年增率直接對指標年增率
    # 外銷訂單領先出口：取當時最新三個月的實質訂單年增率，訓練時每季取同樣相對位置的三個月
    O = div(v.orders["外銷訂單金額"], v.price["出口物價｜美元｜總指數"]); d = ix(qm(v.q)[2]) - ix(max(O))
    def oy(p): L = pr(qm(p)[2], d); return np.log(sum(O[pr(L, i)] for i in range(3)) / sum(O[pr(L, i + 12)] for i in range(3)))
    b = ridge(np.array([[yoy(h, p) for h in H] + [oy(p)] for p in tr]), np.array([yoy(G, p) for p in tr]), np.array([yoy(h, v.q) for h in H] + [oy(v.q)]))
    return float((np.exp((a + b) / 2) - 1) * 100)
