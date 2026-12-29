"""把經濟部「新聞稿全部附表」Excel 的表 2 讀進 manual/orders.csv。用法：python manual/read_orders.py <檔案.xlsx>
只補資料庫沒有的月份。寫入前先拿 Excel 裡的舊月份和資料庫比對，差太多就停下。表 2 把紡織品和運輸工具併進「其餘貨品」，這兩欄留空。"""
import csv, os, re, sys
import openpyxl
ARG = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else sys.exit(__doc__)
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); F = "manual/orders.csv"
NAME = {"總計": "外銷訂單金額", "資訊通信": "資訊與通信產品", "電子產品": "電子產品", "光學器材": "光學器材", "基本金屬": "基本金屬及其製品", "機械": "機械",
        "塑橡膠製品": "塑膠、橡膠及其製品", "化學品": "化學品", "礦產品": "礦產品", "電機產品": "電機產品"}

def read(path):
    out = {}
    for s in openpyxl.load_workbook(path, data_only=True):
        R = [[re.sub(r"\s", "", x) if isinstance(x, str) else x for x in r] for r in s.iter_rows(values_only=True)]
        if not R or not str(R[0][0]).startswith("表2歷年外銷訂單金額"): continue
        if not any("億美元" in str(x) for x in R[1]): sys.exit(f"{s.title} 的單位不是億美元")
        y = None
        for r in R[3:]:
            a, m = re.fullmatch(r"(\d+)年", str(r[0] or "")), re.fullmatch(r"(\d+)月", str(r[1] or ""))
            if a: y = int(a[1]) + 1911
            if y and m:
                for h, v in zip(R[2], r):
                    if h in NAME and isinstance(v, (int, float)): out.setdefault(f"{y}-{int(m[1]):02d}", {})[NAME[h]] = v
    return out

def main(path):
    X, db = read(path), {}
    for k in ("orders", "ordergoods"):
        for r in csv.reader(open(f"db/{k}.csv", encoding="utf-8")):
            if r[0] != "series": db[(r[0], r[1])] = float(r[2]) / 100
    if not X or any(set(v) != set(NAME.values()) for v in X.values()): sys.exit("表 2 的欄位和預期不同，沒有寫入")
    same = [(p, n, v, db[(n, p)]) for p, d in X.items() for n, v in d.items() if (n, p) in db]
    far = [x for x in same if abs(x[2] / x[3] - 1) > .03]; print(f"和資料庫比對 {len(same)} 個數字，{sum(abs(a - b) > .0051 for *_, a, b in same)} 個不同")
    if len(same) < 100 or len(far) > len(same) * .05: sys.exit(f"和資料庫差太多，沒有寫入：{far[:5]}")
    new = sorted(p for p in X if ("外銷訂單金額", p) not in db)
    if not new: print("沒有新的月份，不用補"); return
    L = open(F, encoding="utf-8").read().splitlines(); H = L[1].split(","); L = [l for l in L if l.split(",")[0] not in new]
    for p in new: L.append(",".join([p] + [f"{X[p][n]:.2f}" if n in X[p] else "" for n in H[1:]])); print("寫入", L[-1])
    open(F, "w", encoding="utf-8").write("\n".join(L) + "\n")

if __name__ == "__main__": main(ARG)
