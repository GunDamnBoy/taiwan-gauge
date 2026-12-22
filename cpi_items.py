"""解析主計總處「CPI 查價項目漲跌分析」試算表，輸出每月每項的權數、指數、月變動、年變動。"""
import re, glob, os, warnings
import openpyxl
warnings.filterwarnings("ignore")

def _sheets(path):
    if path.endswith(".xls"):
        import xlrd
        for s in xlrd.open_workbook(path).sheets():
            yield s.name, [s.row_values(r) for r in range(s.nrows)]
    else:
        wb = openpyxl.load_workbook(path, data_only=True)
        for s in wb: yield s.title, [list(r) for r in s.iter_rows(values_only=True)]

def _num(x):
    if isinstance(x, bool): return None
    if isinstance(x, (int, float)): return float(x)
    try: return float(str(x).replace(",", "").strip())
    except ValueError: return None

def _id(x):
    if isinstance(x, (int, float)) and not isinstance(x, bool): return int(x) if 1 <= x <= 400 and x == int(x) else None
    m = re.fullmatch(r"\s*[△◎○●▲☆★*]*\s*(\d{1,3})\s*", str(x)) if x not in (None, "") else None
    return int(m[1]) if m else None

def _rows(rows):
    out = {}
    for r in rows:
        c = [v for v in r if v not in (None, "") and str(v).strip() not in ("△","◎","○","●")]
        c = [v for j, v in enumerate(c) if not (isinstance(v, str) and j and v == c[j-1])]  # 合併儲存格會重複品名
        i = 0
        while i + 4 < len(c):
            k = _id(c[i])
            if k and isinstance(c[i+1], str) and _num(c[i+1]) is None:
                w, x, d = _num(c[i+2]), _num(c[i+3]), _num(c[i+4])
                if None not in (w, x, d): out.setdefault(k, (c[i+1].strip(), w, x, d)); i += 5; continue
            i += 1
    return out

def norm(name):
    return re.sub(r"[\s（(].*$", "", name.strip().replace("　", ""))

def load(folder="raw/items"):
    """回傳 {月份: {編號: dict(name, w, idx, mom, yoy)}}"""
    D = {}
    for p in sorted(glob.glob(f"{folder}/*.xls*")):
        ym = os.path.basename(p)[:7]; mom = yoy = {}
        for name, rows in _sheets(p):
            if "上月" in name: mom = _rows(rows)
            elif "同月" in name: yoy = _rows(rows)
        D[ym] = {k: dict(name=n, w=w, idx=x, yoy=d, mom=mom.get(k, (0,0,0,None))[3]) for k, (n, w, x, d) in yoy.items()}
    return D
