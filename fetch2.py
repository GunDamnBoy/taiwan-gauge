"""第二批資料來源。每個函式與 fetch.py 相同：產出 (序列, 期別, 數值)。只存數字，不存新聞或決議全文。"""
import csv, datetime as dt, html, io, json, os, re, subprocess, tempfile, time
from fetch import CBC, TODAY, TZ, blocks, catalog, dec, dg_urls, dg_xml, get, latest, num, period, rows_csv, wide

def post(url, data, m=90):
    p = subprocess.run(["curl", "-sL", "--fail", "--connect-timeout", "15", "-m", str(m), "-A", "Mozilla/5.0", "-d", data, url], capture_output=True)
    if p.returncode or len(p.stdout) < 50: raise RuntimeError(f"抓取失敗 curl={p.returncode}")
    return p.stdout

JC = "https://www.jcic.org.tw/jcweb/en/services/inquiry/public/files/"
def s_jcic():
    """聯徵中心：信用卡循環信用與房貸。"""
    ym = lambda r: f"{r[0]}-{int(r[1]):02d}"; ok = lambda r: len(r) > 2 and r[0].isdigit()
    for f, n in (("CREDITCARD_6_21.csv", "循環信用戶數占比"), ("CREDITCARD_6_20.csv", "循環信用金額占比"), ("CREDITCARD_6_18.csv", "每戶循環信用金額")):
        for r in rows_csv(get(JC + f)):
            if ok(r): yield n, ym(r), num(r[2])
    A = ["未滿20歲", "20–24 歲", "25–29 歲", "30–39 歲", "40–49 歲", "50–59 歲", "60 歲以上"]
    for f, n in (("CREDITCARD_6_32.csv", "循環信用戶數占比"), ("CREDITCARD_6_26.csv", "每戶循環信用金額")):
        for r in rows_csv(get(JC + f)):
            if ok(r):
                for a, v in zip(A, r[2:]): yield f"{n}｜{a}", ym(r), num(v)
    for r in rows_csv(get(JC + "Mortgage_Institution.CSV")):
        if ok(r) and r[2].startswith("A"): yield "房貸人數", ym(r), num(r[3]); yield "房貸餘額", ym(r), round(num(r[4]) / 1e5, 2); yield "房貸平均利率", ym(r), num(r[5])
    for r in rows_csv(get(JC + "NewMortgage_Age.CSV")):
        if ok(r): yield f"新增房貸人數｜{r[2]}", ym(r), num(r[3]); yield f"新增房貸金額｜{r[2]}", ym(r), round(num(r[4]) / 1e5, 2)

def ods(b):
    """讀 ODS 第一張工作表，回傳每列的文字。空白重複欄最多展開 30 欄。"""
    import zipfile, xml.etree.ElementTree as ET
    T, O = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}", "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
    t = ET.fromstring(zipfile.ZipFile(io.BytesIO(b)).read("content.xml")).find(f".//{T}table")
    for r in t.iter(f"{T}table-row"):
        o = []
        for c in r:
            if c.tag == f"{T}table-cell": o += [c.get(f"{O}value") or "".join(c.itertext()).strip()] * min(int(c.get(f"{T}number-columns-repeated", 1)), 30)
        yield o

def s_jcicq():
    """聯徵中心購置住宅貸款統計（季，流量）：整體與各年收入級距。比月檔早約一季公布。"""
    P = "https://www.jcic.org.tw/main_ch/"; t = get(P + "docDetail.aspx?dWlkPTIxNyZwaWQ9MjE3JmRvY2lkPTMzMw").decode("utf-8", "replace"); n = 0
    link = lambda k: P + html.unescape(re.search(rf"title='{k}[^']*' href='([^']+)'", t)[1])
    for r in ods(get(link("表一 "))):
        if len(r) > 8 and re.fullmatch(r"\d{4}Q\d", r[0]):
            n += 1
            for k, i in (("樣本數", 1), ("平均餘額（千元）", 2), ("核貸成數中位數", 6), ("核貸成數加權平均", 7), ("平均利率", 8)): yield k, r[0], num(r[i])
    for r in ods(get(link("表十九 "))):
        if len(r) > 3 and re.fullmatch(r"\d{4}Q\d", r[0]): yield f"人數｜{r[1]}", r[0], num(r[2]); yield f"平均餘額（千元）｜{r[1]}", r[0], num(r[3])
    if n < 60: raise RuntimeError(f"只有 {n} 季")

def s_debtx():
    """聯徵中心：同時有兩種貸款的人數（月）。"""
    for f, a, b in (("Mortgage_X_Credit_Amt.CSV", "房貸", "信貸"), ("Mortgage_X_Auto_Amt.CSV", "房貸", "車貸")):
        for r in rows_csv(get(JC + f)):
            if len(r) > 7 and r[0].isdigit() and "Y" in r[2] + r[3]:
                k = {"YY": f"{a}與{b}都有", "YN": f"有{a}沒{b}", "NY": f"有{b}沒{a}"}[r[2] + r[3]]; p = f"{r[0]}-{int(r[1]):02d}"
                yield f"{k}｜人數", p, num(r[4]) or num(r[5])
                if k.endswith("都有"): yield f"{k}｜{a}餘額", p, round(num(r[6]) / 1e5, 2); yield f"{k}｜{b}餘額", p, round(num(r[7]) / 1e5, 2)

def s_tpehouse():
    """臺北市住宅價格月指數與租金季指數（地政局）。"""
    roc = lambda s: f"{int(s.split('/')[0]) + 1911}-{s.split('/')[1]}"
    for r in rows_csv(get("https://data.taipei/api/dataset/ce4ea2c6-6334-44f8-945a-5705492b187d/resource/02c7bb70-2113-4daf-81d3-5c14b9ae26df/download"))[1:]:
        if len(r) > 9 and re.fullmatch(r"\d+/\d\d", r[1]): yield f"房價指數｜{r[0]}", roc(r[1]), num(r[2]); yield f"標準住宅總價｜{r[0]}", roc(r[1]), num(r[8]); yield f"標準住宅單價｜{r[0]}", roc(r[1]), num(r[9])
    for r in rows_csv(get(catalog()["171234"][0]))[1:]:
        m = re.fullmatch(r"(\d+)Q(\d)", r[1]) if len(r) > 2 else None
        if m: yield f"租金指數｜{r[0]}", f"{int(m[1]) + 1911}Q{m[2]}", num(r[2])

def s_gscpi():
    import xlrd
    s = xlrd.open_workbook(file_contents=get("https://www.newyorkfed.org/medialibrary/research/interactives/gscpi/downloads/gscpi_data.xlsx")).sheet_by_name("GSCPI Monthly Data")
    for i in range(s.nrows):
        a, b = s.cell_value(i, 0), s.cell_value(i, 1)
        if isinstance(b, float):
            try: d = dt.datetime.strptime(a, "%d-%b-%Y") if isinstance(a, str) else xlrd.xldate_as_datetime(a, 0)
            except ValueError: continue
            yield "全球供應鏈壓力", d.strftime("%Y-%m"), round(b, 4)

def s_igrea():
    import openpyxl
    for r in openpyxl.load_workbook(io.BytesIO(get("https://www.dallasfed.org/-/media/documents/research/igrea/igrea.xlsx")), read_only=True, data_only=True)["Kilian Index"].iter_rows(values_only=True):
        if len(r) > 1 and isinstance(r[1], (int, float)):
            d = r[0] if isinstance(r[0], dt.datetime) else None; m = re.match(r"(\d{4})[-/](\d{1,2})", str(r[0]))
            if d or m: yield "全球實質經濟活動", d.strftime("%Y-%m") if d else f"{m[1]}-{int(m[2]):02d}", round(float(r[1]), 4)

def s_ccat():
    R = rows_csv(get("https://www.frbsf.org/wp-content/uploads/ccat_chart_data.csv"))
    for r in R[1:]:
        for n, v in zip(("中國 GDP（標準化）", "中國景氣追蹤", "中國進口（標準化）"), r[1:4]):
            if num(v) is not None: yield n, r[0].replace(":", ""), num(v)

def s_mrt():
    """臺北捷運每日運量。每月一檔，第一次全抓，之後只抓最後三檔。"""
    U = catalog()["128641"]; have = len({p[:7] for (_, p) in latest("mrt")})
    for u in U if have < 100 else U[-3:]:
        try: R = rows_csv(get(u))
        except RuntimeError: continue
        for r in R[1:]:
            if len(r) >= 5 and r[0].isdigit() and num(r[4]): yield "臺北捷運日運量", f"{r[0]}-{int(r[1]):02d}-{int(r[2]):02d}", num(r[4])

def cci_rows(t, D):
    for m in re.finditer(r"^\s*(\d{2,3})\s*/\s*(\d{1,2})((?:\s+-?\d+\.?\d*){7,10})\s*$", t, re.M): D.setdefault(f"{int(m[1]) + 1911}-{int(m[2]):02d}", []).append([float(x) for x in m[3].split()][:7])
def cci_out(D):
    for p, V in sorted(D.items()):
        v = min(V, key=lambda v: (-V.count(v), V.index(v)))   # 先看多數報告的寫法，再看最早的報告，也就是當月那一份
        for n, x in zip(("總指數", "國內物價水準", "家庭經濟狀況", "國內經濟景氣", "就業機會", "投資股票時機", "購買耐久財時機"), v): yield n, p, x

def s_cci():
    """中央大學消費者信心指數。官方只給 PDF：讀本月、上月、去年同月三列，優先採用總分等於六項平均的那一列。"""
    import pdfplumber
    base = "https://rcted.ncu.edu.tw/"; have = {p for (_, p) in latest("cci")}; now = dt.datetime.now(TZ); L = []
    for y in ([""] if len(have) > 100 else [""] + [str(k) for k in range(105, now.year - 1911)]):
        t = post(base + "cci.asp", f"cci_year={y}").decode("utf-8", "replace"); L += re.findall(r'cci/cci_\d+\.pdf', t)
    L = sorted(set(L)); D = {}
    for f in L[-2:] if len(have) > 100 else L:
        with tempfile.NamedTemporaryFile(suffix=".pdf") as h:
            h.write(get(base + f)); h.flush()
            with pdfplumber.open(h.name) as pdf: t = "\n".join(p.extract_text() or "" for p in pdf.pages[:14])
        cci_rows(t, D)
    if len(have) > 100: D = {p: D[p] for p in sorted(D)[-2:]}   # 平常只收最近兩個月。去年同月那一列偶有誤植，不拿來改舊數字
    yield from cci_out(D)

def s_pmiind():
    """中經院走勢頁：六大產業的 PMI。頁面只留最近三十多個月，自己累積。"""
    t = get("https://www.cier.edu.tw/pmi-trend/").decode("utf-8", "replace"); J = json.loads(html.unescape(re.search(r'data-data="([^"]*)"', t)[1]))
    for r in J[1:]:
        for n, v in zip(J[0][1:], r[1:]): yield n, r[0].replace("/", "-"), float(v)

def s_pce():
    """民間消費分十三類：名目值、實質值、平減指數。"""
    K = {"當期價格": "名目", "連鎖實質值": "實質", "平減指數": "平減"}
    for m in re.finditer(r"<Item>([^<(]*)\([^<]*?\)、([^<]*)</Item><TIME_PERIOD>(\d{4}Q\d)</TIME_PERIOD><FREQ>Q</FREQ><TYPE>原始值</TYPE>\s*<Item_VALUE>([^<]*)<", get(catalog()["6802"][0]).decode("utf-8-sig", "replace")):
        if m[1] in K and num(m[4]) is not None and "按國人" not in m[2]: yield f"{K[m[1]]}｜{re.sub(r'^[0-9]+[.]|[(].*', '', m[2])}", m[3], num(m[4])

def s_upprice():
    """上游物價（新台幣計價）：進口物價按用途、內銷品物價按加工階段。"""
    U = dg_urls()
    for f, t in (("進口物價用途別分類指數(新台幣計價)", "進口"), ("內銷品物價按加工階段別分類指數", "內銷")):
        for n, p, v in dg_xml(get(U[f])): yield f"{t}｜{n}", p, v

def s_txo():
    """臺指選擇權隱含的波動度與尾部機率。2010 年起補每月最後一個交易日，之後每天補最近五個交易日。"""
    from txo import calc
    T = sorted({p for (_, p) in latest("twse") if p >= "2010-01"}); have = {p for (_, p) in latest("txo")}; got = 0
    ends = [d for d, n in zip(T, T[1:]) if d[:7] != n[:7]]
    for d in sorted((set(ends + T[-5:]) - have) | {max(have, default=T[-1])}):
        q = d.replace("-", "/")
        try: R = rows_csv(post("https://www.taifex.com.tw/cht/3/optDataDown", f"down_type=1&commodity_id=TXO&commodity_id2=&queryStartDate={q}&queryEndDate={q}"))
        except RuntimeError: continue
        i = 17; r = calc([(x[2].strip(), num(x[3]), x[4], num(x[10])) for x in R[1:] if len(x) > 11 and x[1].strip() == "TXO" and (len(x) <= i or x[i] != "盤後")], d)
        if r:
            got += 1
            for n, v in r.items(): yield n, d, v
        time.sleep(1)
    if not got: raise RuntimeError("期交所沒有回應或解析失敗")

def s_cbctext():
    """央行理監事會決議全文：只存用詞次數，不存文字。"""
    from tone import cbc
    have = {p for (_, p) in latest("cbctext")}; S = {}
    for i in range(1, 15 if len(have) < 60 else 2):
        try: t = get(f"https://www.cbc.gov.tw/tw/lp-357-1-{i}-20.html").decode("utf-8", "replace")
        except RuntimeError: break
        for a, b in re.findall(r'<a[^>]*href="([^"]*cp-357[^"]*)"[^>]*title="([^"]*)"', t):
            if "決議" in b and "日期" not in b: S[a] = b
    for a in S:
        try: t = get("https://www.cbc.gov.tw" + a).decode("utf-8", "replace")
        except RuntimeError: continue
        r = cbc(t)
        if r:
            for n, v in r[1].items(): yield n, r[0], v

FEED = ("https://feeds.feedburner.com/rsscna/finance", "https://money.udn.com/rssfeed/news/1001/5591?ch=money", "https://news.ltn.com.tw/rss/business.xml")
def s_news():
    """三家媒體財經新聞的標題語氣。只存當天的則數與正負向則數，不存標題。"""
    from tone import title
    T, n = set(), 0
    for u in FEED:
        try: t = get(u).decode("utf-8", "replace")
        except RuntimeError: continue
        n += 1
        for i in re.findall(r"<item>(.*?)</item>", t, re.S): T.add(html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", re.search(r"<title>(.*?)</title>", i, re.S)[1])).strip())
    if not n: raise RuntimeError("三個來源都抓不到")
    s = [title(x) for x in T]; d = dt.datetime.now(TZ).strftime("%Y-%m-%d")
    yield "標題則數", d, len(s); yield "正向", d, sum(x > 0 for x in s); yield "負向", d, sum(x < 0 for x in s); yield "來源數", d, n

def s_vacancy():
    """各業職缺數與職缺率（1997 到 2024 年，主計總處）。2025 年起改由勞動部發布，沒有開放資料，另由 jobs.py 人工補。"""
    for i, t in (("9857", "職缺數"), ("9858", "職缺率")):
        for blk in re.split(r"<年月別>", get(catalog()[i][0]).decode("utf-8-sig", "replace"))[1:]:
            p = f"{blk[:4]}-{blk[4:6]}"
            for m in re.finditer(r"<([^/>_]+)_[^>]*>([\d.]+)<", blk): yield f"{t}｜{m[1]}", p, num(m[2])

def manual(f, key=None):
    """網站不開放程式存取的資料：由人讀取後存在 manual/，第一行是來源與讀取日。key 是列名欄。"""
    R = [r for r in csv.reader(open(f"manual/{f}.csv", encoding="utf-8")) if r and not r[0].startswith("#")]; h = R[0]
    for r in R[1:]:
        for i, n in enumerate(h):
            if i > (0 if key is None else 1): yield n if key is None else f"{n}｜{r[1]}", r[0], num(r[i])
def s_housetw():
    yield from manual("houseidx"); yield from manual("burden", "area")
def s_cbccard():
    """央行：信用卡業務統計，單位百萬元。"""
    yield from wide(get(CBC + "EG02M01.csv"), {"簽帳金額-合計-原始值": "簽帳金額", "循環信用餘額-原始值": "循環信用餘額", "預借現金金額-合計-原始值": "預借現金金額"})

def s_callx():
    """央行：隔夜拆款的高低區間、一週與兩週期利率、每日成交金額（百萬元）。"""
    yield from wide(get(CBC + "EG37D01.csv"), {"隔夜-最高": "隔夜最高", "隔夜-最低": "隔夜最低", "1週-加權平均": "一週", "2週-加權平均": "兩週"}, since="2005-01-01")
    yield from wide(get(CBC + "EG11D01.csv"), {"拆進合計=拆出合計-原始值": "成交金額"}, since="2005-01-01")
def s_capex():
    """經濟部：製造業投資及營運概況，換成億元。"""
    for r in rows_csv(get(catalog()["6844"][0]))[1:]: yield r[1], f"{int(r[2]) + 1911}{r[3]}", round(num(r[4]) / 1e5, 2)
def s_firms():
    """經濟部商業發展署：每月公司與商業（行號）的新設、解散家數，按行業。某個檔案抓不到時，總計改用同機關的統計總表。"""
    miss = []
    for i, n in (("29260", "公司新設"), ("29266", "公司解散"), ("29275", "公司現有"), ("29254", "商業新設"), ("29268", "商業歇業")):
        try: R = rows_csv(get(catalog()[i][0]))
        except RuntimeError: miss.append(n); continue
        h = [x.replace("家數", "").strip() for x in R[0]]
        for r in R[1:]:
            p = period(r[0], True)
            for c, v in list(zip(h, r))[1:]:
                if p and num(v) is not None: yield f"{n}｜{c}", p, num(v)
    B = {"公司新設": ("29237", "新設立家數"), "公司解散": ("29237", "解撤廢家數"), "公司現有": ("29237", "本月底現有家數"), "商業新設": ("29255", "新設立家數"), "商業歇業": ("29255", "歇業家數")}; T = {}
    for n in miss:
        i, c = B[n]; T[i] = T.get(i) or rows_csv(get(catalog()[i][0])); j = [x.strip() for x in T[i][0]].index(c)
        for r in T[i][1:]:
            if period(r[0], True) and num(r[j]) is not None: yield f"{n}｜總計", period(r[0], True), num(r[j])

def s_nhiunit():
    """健保署：每月新成立與停歇業的投保單位（不含移工雇主），只存家數，按行業中類。歷史檔已存，平常只讀當年與前一年的檔案。"""
    import zipfile
    from collections import Counter
    first = not os.path.exists("db/nhiunit.csv")
    for i, n in (("26769", "新成立"), ("26767", "停歇業")):
        us = catalog()[i]; C = Counter()
        for u in us if first else us[-1:] if TODAY[5:7] not in ("01", "02") else us[-2:]:
            t = zipfile.ZipFile(io.BytesIO(get(u))).read("content.xml").decode("utf-8", "replace")
            for x in re.finditer(r"<table:table-row[^>]*>(.*?)</table:table-row>", t, re.S):
                c = []
                for k, v in re.findall(r"<table:table-cell([^>]*?)(?:/>|>(.*?)</table:table-cell>)", x[1], re.S):
                    q = re.search(r'number-columns-repeated="(\d+)"', k); c += [re.sub("<[^>]+>", "", v)] * min(int(q[1]) if q else 1, 8)
                    if len(c) > 7: break
                if len(c) > 6 and re.fullmatch(r"20\d{4}", c[0]): p = f"{c[0][:4]}-{c[0][4:]}"; C[("總計", p)] += 1; C[(c[5].strip().zfill(4)[:2], p)] += 1
        for (k, p), v in C.items(): yield f"{n}｜{k}", p, v

MF = "https://web02.mof.gov.tw/njswww/webMain.aspx?"
def mof(funid, fld, cod, a, z):
    R = [r for r in csv.reader(io.StringIO(get(f"{MF}sys=220&funid={funid}&outmode=12&outkind=1&ymf={a}&ymt={z}&fldspc={fld}&codspc0={cod}&codspc1=&cycle=1&compmode=0&utf=1").decode("utf-8-sig"))) if r]
    for r in R[1:]:
        m = re.match(r"(\d+)年\s*(\d+)月", r[0])
        if not m: continue
        for h, v in zip(R[0][1:], r[1:]):
            if num(v) is not None: yield [x.strip() for x in h.split("/")], f"{int(m[1]) + 1911}-{int(m[2]):02d}", num(v)
def s_entsale():
    """財政部：全體營利事業的家數與銷售額（稅籍），總計、製造業、電子業、批發零售與餐飲業。單位千元。單數月只有少數業者申報，要兩個月合計。"""
    for f, a, z in (("i0507", 10200, 10612), ("i0509", 10700, 11112), ("i0520", 11200, 11612)):
        if os.path.exists("db/entsale.csv") and f != "i0520": continue
        c = json.loads(get(f"{MF}sys=212&x=2100&funid={f}").decode("utf-8-sig")); c = c[0] if isinstance(c, list) else c; N = [str(x).strip() for x in c["codName0"]]; z = min(z, int(c["maxym"]))
        want = [("總計", "總計"), ("C.", "製造業"), ("26", "電子零組件"), ("27", "電腦電子光學"), ("G.", "批發零售"), ("56餐飲", "餐飲業"), ("561", "餐館"), ("562飲料|563飲料", "飲料店")]
        for w, k in want:
            i = next(i for i, x in enumerate(N) if any(x.startswith(q) for q in w.split("|")))
            for h, p, v in mof(f, "0,1,23,1", f"{i},1", a, z): yield f"{'家數' if '家數' in h[1] else '銷售額'}｜{k}", p, v
def s_tax():
    """財政部：全國賦稅收入，總計與主要稅目，千元。"""
    for h, p, v in mof("i0421", "0,55", "", 8001, int(TODAY[:4]) * 100 - 191100 + 12):
        if h[0] in ("總計", "營利事業所得稅", "綜合所得稅", "營業稅", "證券交易稅", "土地增值稅"): yield h[0], p, v
def s_govbond():
    """央行：各級政府公債發行、償還與餘額，百萬元。"""
    R = rows_csv(get(catalog()["10835"][0])); h = R[0]
    for r in R[1:]:
        for k in ("發行額", "償還額", "餘額"):
            j = h.index(f"合計-{k}-原始值")
            if num(r[j]) is not None: yield k, r[0].replace("M", "-"), num(r[j])
def s_listrev():
    """證交所與櫃買中心（政府資料開放平臺授權檔）：上市櫃公司最新一個月的營業收入，千元。檔案只有最新一期，歷史從 2026 年 11 月起自己累積。"""
    for f, n in (("L", "上市"), ("O", "上櫃")):
        for k in range(5):
            b = get(f"https://mopsfin.twse.com.tw/opendata/t187ap05_{f}.csv")
            if b[:5] != b"<html": break
            time.sleep(25)
        R = [r for r in csv.reader(io.StringIO(b.decode("utf-8-sig"))) if len(r) > 12][1:]
        if len(R) < 500: raise RuntimeError(f"{n}月營收只有 {len(R)} 家")
        for r in R:
            p = f"{int(r[1][:-2]) + 1911}-{r[1][-2:]}"
            for j, t in ((5, "當月"), (7, "去年同月"), (10, "今年累計"), (11, "去年累計")):
                if num(r[j]) is not None: yield f"{t}｜{n}｜{r[4]}｜{r[2]}｜{r[3]}", p, num(r[j])

def s_gdpsa():
    """主計總處：官方季節調整後的實質 GDP 各支出項目（百萬元，連鎖值）。"""
    N = {"_1.國內生產毛額": "GDP", "_2.1民間消費": "民間消費", "_2.2政府消費": "政府消費", "_2.3資本形成": "資本形成", "_3.1商品與服務輸出": "輸出", "_3.2商品與服務輸入": "輸入"}
    for n, p, v in dg_xml(get(catalog()["6689"][0]), keep=lambda n: n.startswith("金額") and "連鎖實質值" in n):
        k = next((b for a, b in N.items() if a in n), None)
        if k: yield k, p, v
def s_ipsa():
    """經濟部：官方季節調整後的製造業生產指數。"""
    for r in rows_csv(get(catalog()["16367"][0]))[1:]: yield f"{r[1]} {r[2]}".strip(), period(r[3], True), num(r[4])
def s_npl():
    """金管會統計介面：本國銀行全體逾放比與備抵呆帳覆蓋率。聯徵中心：各類個人貸款的年底逾放比（餘額加權）。"""
    J = json.loads(get("https://stat.fsc.gov.tw/api/v1/public/datasets")); i = next(d["id"] for d in J if d["name"] == "金融競爭力_銀行局"); R = rows_csv(get(f"https://stat.fsc.gov.tw/api/v1/public/datasets/{i}/export")); h = R[0]
    for n, c in (("全體逾放比", "本國銀行逾放比率"), ("備抵呆帳覆蓋率", "本國銀行備抵呆帳覆蓋率")):
        for r in R[1:]: yield n, period(r[h.index("年月")], True), num(r[h.index(c)])
    for r in R[1:]: yield "中小企業放款", period(r[h.index("年月")], True), num(r[next(i for i, c in enumerate(h) if "中小企業放款餘額" in c)])
    S = {}
    for r in rows_csv(get(JC + "NPL_1_63.csv")):
        if len(r) > 10 and r[0].isdigit() and num(r[9]) is not None and num(r[10]) is not None: S.setdefault((r[4].split(".")[-1], f"{r[0]}-{int(r[1]):02d}"), []).append((num(r[9]), num(r[10])))
    for (k, p), v in S.items(): yield f"年底逾放比｜{k}", p, round(sum(a * b for a, b in v) / sum(a for a, _ in v) * 100, 4)

NS = "https://nstatdb.dgbas.gov.tw/dgbasall/webMain.aspx?"
BK = "https://survey.banking.gov.tw/statis/webMain.aspx?"
def nstat(funid, base=NS, cod=None):
    """主計總處總體統計資料庫，銀行局也用同一套系統。先讀表格設定，再下載整張表的 CSV。產出 (欄名, 期別, 數值)，欄名去掉空白。年資料列略過。cod 是複分類的「起點,個數」，不給就全部。"""
    c = json.loads(get(f"{base}sys=212&x=2100&funid={funid}").decode("utf-8-sig")); c = c[0] if isinstance(c, list) else c
    n, a, b = (len(c.get(k) or []) for k in ("fldName", "codName0", "codName1")); al = lambda k: f"0,{k}" if k else ""
    R = [r for r in csv.reader(io.StringIO(get(f"{base}sys=220&funid={funid}&outmode=12&outkind=1&ymf={c['minym']}&ymt={c['maxym']}&fldspc={al(n)}&codspc0={cod or al(a)}&codspc1={al(b)}&cycle={ {41: 1, 42: 2}.get(c['cycleDef'], c['cycleDef']) }&compmode=0").decode("utf-8-sig"))) if r]
    H = [re.sub(r"\s", "", h) for h in R[0]]; ok = 0
    for r in R[1:]:
        m, k = re.match(r"(\d+)年\s*(\d+)月", r[0]), re.match(r"(\d+)年\s*第?\s*(\d)\s*季", r[0])
        if not m and not k: continue
        for h, v in zip(H[1:], r[1:]):
            v = num(v.strip())
            if v is not None: ok += 1; yield h, f"{int(m[1]) + 1911}-{int(m[2]):02d}" if m else f"{int(k[1]) + 1911}Q{k[2]}", v
    if ok < 100: raise RuntimeError(f"{funid} 只有 {ok} 筆")

def s_laborins():
    """勞退提繳人數與勞保人數（勞動部）。行政登記資料，涵蓋幾乎全部受僱勞工。"""
    for h, p, v in nstat("A041204010"):
        if h.startswith("提繳人數(人)") and "_" not in h: yield "勞退提繳人數", p, v
    for h, p, v in nstat("A041402010"):
        if h.startswith("人數(人)/"): yield "勞保人數｜" + h.split("/")[1], p, v

def s_itrev():
    for h, p, v in nstat("A050107030"): yield h, p, v

def s_einv():
    """每日電子發票開立張數（財政部），加總成月。不滿整月的月份不收。"""
    import calendar; o = {}
    for r in rows_csv(get(catalog()["9592"][0]))[1:]:
        m = re.match(r"(\d{4})/(\d+)/(\d+)", r[0]) if len(r) > 1 else None
        if m and num(r[1]): o.setdefault(f"{m[1]}-{int(m[2]):02d}", {})[int(m[3])] = num(r[1])
    for p, d in o.items():
        if len(d) == calendar.monthrange(int(p[:4]), int(p[5:]))[1]: yield "電子發票張數", p, sum(d.values())

def s_corpbond():
    """新台幣固定利率普通公司債：每檔的票面利率（櫃買中心，政府資料開放平臺授權）。依信評與有無銀行擔保分組，取發行金額加權中位數。次順位債不算。"""
    B = {}
    for r in csv.DictReader(io.StringIO(get(catalog()["11405"][0]).decode("utf-8-sig", "replace"))):
        r = {k.strip(): (v or "").strip() for k, v in r.items() if k}
        c, a, y = num(r["票面利率"]), num(r["發行總額"]), num(r["發行期限年"]); p = f"{r['發行日期'][:4]}-{r['發行日期'][4:6]}"
        if not c or not a or c > 8 or r["有無擔保"] == "5" or "期貨" in r["機構名稱"] or p > dt.datetime.now(TZ).strftime("%Y-%m"): continue
        g = r["債券評等等級"] or r["發行公司評等等級"]; g = "擔保" if r["擔保機構評等等級"] and not g else "AAA" if "AAA" in g else "AA" if "AA" in g else "A以下" if re.search("A|B", g) else "無評等"
        B.setdefault((g, int(y)), {}).setdefault(p, []).append((c, a)); B.setdefault(("合計", 0), {}).setdefault(p, []).append((c, a))
    for (g, y), D in B.items():
        for p, L in D.items():
            w = sum(a for _, a in L); L.sort(); k = 0
            if y == 0: yield "發行金額（億元）", p, round(w / 1e8, 2)
            elif y in (3, 5, 7, 10):
                for c, a in L:
                    k += a
                    if k >= w / 2: yield f"{y}年｜{g}", p, c; break

def s_bondiss():
    R = rows_csv(get(next(u for u in catalog()["10836"] if "M01" in u))); h = R[0]
    for n in ("公司債-發行額-原始值", "公司債-償還額-原始值", "公司債-餘額-原始值", "金融債券-發行額-原始值", "金融債券-餘額-原始值"):
        i = h.index(n)
        for r in R[1:]:
            if len(r) > i: yield n[:-4], period(r[0]), num(r[i])

def s_cardbk():
    """信用卡業務（銀行局統計資料庫）：全體發卡機構合計。金額單位百萬元。"""
    for h, p, v in nstat("i08", BK, "0,1"): yield re.sub(r"\(.*?\)", "", h.split("/")[0]), p, v

def s_fscbank():
    """金管會金融市場統計指標。數字寫在網頁內嵌的資料裡：銀行局一組（年月是民國五碼），證期局一組。"""
    t = get("https://stat.fsc.gov.tw/competitivenessinfo").decode("utf-8", "replace"); n = 0
    for o in re.findall(r'\{"[^{}]*"年月":[^{}]*\}', t):
        d = json.loads(re.sub(r':(-?)\.(\d)', r':\g<1>0.\2', o)); ym = str(d.pop("年月")); p = f"{int(ym[:-2]) + 1911}-{ym[-2:]}"
        for k, v in d.items():
            v = num(v) if v is not None else None
            if v is not None and not k.startswith(("保險", "信用卡")): n += 1; yield re.sub(r"\s*[(（]單位.*?[)）]", "", k), p, v
    if n < 1000: raise RuntimeError(f"只有 {n} 筆")

QS = {"物價水準": "物價", "家庭經濟狀況": "家庭經濟", "經濟景氣": "景氣", "就業機會": "就業", "投資股票": "股票", "耐久性": "耐久財", "房地產": "房地產"}
def cci_dist(t, prev=False):
    """從調查報告全文讀出七題的作答比例。表頭有上月與本月兩欄，平常取本月；prev 取上月，用來補缺漏的月份。"""
    import unicodedata; t = unicodedata.normalize("NFKC", t); W = {}   # 部分報告混用相容字，要先統一
    for m in re.finditer(r"(\d{2,3})/(\d{1,2})\s+(\d{2,3})/(\d{1,2})\s+\+/-[^\n]*\n((?:[ \t]*\S*[ \t]+-?[\d.]+%[^\n]*\n|[ \t]*\n)+)", t):
        i = t.rfind("請問", 0, m.start()); q = re.sub(r"\s", "", t[i:m.start()]) if i >= 0 and m.start() - i < 260 else ""
        k = next((b for a, b in QS.items() if a in q), None)
        if k:
            for a, u, v in re.findall(r"^\s*(\S+)\s+(-?[\d.]+)%\s+([\d.]+)%", m[5], re.M): W.setdefault((f"{k}｜{'很好' if a == '很多' else a}", f"{int(m[1 if prev else 3]) + 1911}-{int(m[2 if prev else 4]):02d}"), float(u if prev else v))
    for (k, p), v in W.items(): yield k, p, v

def s_ccidist():
    """中央大學消費者信心調查的作答比例。歷史檔已存，平常只讀最新一份 PDF。"""
    import pdfplumber
    base = "https://rcted.ncu.edu.tw/"; f = sorted(set(re.findall(r'cci/cci_\d+\.pdf', post(base + "cci.asp", "cci_year=").decode("utf-8", "replace"))))[-1]
    with tempfile.NamedTemporaryFile(suffix=".pdf") as h:
        h.write(get(base + f)); h.flush()
        with pdfplumber.open(h.name) as pdf: t = "\n".join(p.extract_text() or "" for p in pdf.pages)
    yield from cci_dist(t)

def s_jobserv():
    """公立就業服務機構的求職與求才（勞動部）。"""
    for h, p, v in nstat("A041103010"):
        h = re.sub(r"\(.*?\)", "", h).replace("_", "｜")
        if h.startswith(("求職人數", "求才人數", "求供倍數")): yield h, p, v

def s_hours():
    for h, p, v in nstat("A046401010"):
        if h.endswith("/合計"): yield "每人每月工時｜" + h[:-3], p, v

def s_ulc():
    for h, p, v in nstat("A046601010"): yield h.replace("指數/", "｜"), p, v

def s_leave():
    """勞雇雙方協商減少工時（減班休息）。每月公布兩次。"""
    for h, p, v in nstat("A041205010"): yield re.sub(r"\(.*?\)", "", h).replace("_", "｜"), p, v

def s_cpisa():
    """官方季節調整後 CPI。檔名固定，網址從統計表頁面找。"""
    import xlrd
    t = get("https://www.stat.gov.tw/cp.aspx?n=2665").decode("utf-8", "replace"); m = re.search(r'href="([^"]*cpisplsa\.xls)"', t)
    s = xlrd.open_workbook(file_contents=get(html.unescape(m[1]) if m else "https://ws.dgbas.gov.tw/001/Upload/463/relfile/10315/2729/cpisplsa.xls")).sheet_by_index(0)
    for i in range(s.nrows):
        y = num(str(s.cell_value(i, 0)).strip())
        if y and 40 < y < 300:
            for j in range(1, 13):
                v = s.cell_value(i, j)
                if isinstance(v, float) and v > 0: yield "總指數（季調）", f"{int(y) + 1911}-{j:02d}", round(v, 2)

MORE = {
 "nhiunit": ("健保新成立與停歇業投保單位", "健保署", "M", s_nhiunit),
 "entsale": ("營利事業家數與銷售額", "財政部", "M", s_entsale),
 "tax":     ("全國賦稅收入", "財政部", "M", s_tax),
 "govbond": ("政府公債發行與餘額", "央行", "M", s_govbond),
 "listrev": ("上市櫃公司每月營業收入", "證交所、櫃買中心", "M", s_listrev),
 "laborins": ("勞退與勞保人數", "勞動部，經主計總處", "M", s_laborins),
 "itrev":   ("電腦及資訊服務業營業額", "數位發展部，經主計總處", "Q", s_itrev),
 "einv":    ("電子發票張數", "財政部", "M", s_einv),
 "corpbond": ("新發行公司債利率（依信評）", "櫃買中心", "M", s_corpbond),
 "bondiss": ("公司債與金融債發行", "央行", "M", s_bondiss),
 "jcicq":   ("新增房貸季統計與年收入", "聯徵中心", "Q", s_jcicq),
 "debtx":   ("同時有房貸與信貸、車貸的人數", "聯徵中心", "M", s_debtx),
 "cardbk":  ("信用卡業務（逾期、轉銷、循環餘額）", "金管會銀行局", "M", s_cardbk),
 "fscbank": ("銀行資本、獲利與股市規模", "金管會", "M", s_fscbank),
 "ccidist": ("消費者信心調查作答比例", "中央大學", "M", s_ccidist),
 "jobserv": ("求職、求才與求供倍數", "勞動部，經主計總處", "M", s_jobserv),
 "hours":   ("受僱員工每人每月工時", "主計總處", "M", s_hours),
 "ulc":     ("勞動生產力與單位產出勞動成本", "主計總處", "M", s_ulc),
 "leave":   ("減班休息", "勞動部，經主計總處", "M", s_leave),
 "cpisa":   ("季節調整後 CPI", "主計總處", "M", s_cpisa),
 "mortgage": ("房貸與建築貸款逾放（每月人工讀取）", "金管會", "M", lambda: manual("mortgage")),
 "gdpsa":   ("季節調整後實質 GDP", "主計總處", "Q", s_gdpsa),
 "ipsa":    ("季節調整後製造業生產指數", "經濟部", "M", s_ipsa),
 "callx":   ("拆款利率區間與成交金額（日）", "央行", "D", s_callx),
 "capex":   ("製造業營業額與固定資產增購", "經濟部", "Q", s_capex),
 "firms":   ("公司與商業的新設、解散家數", "經濟部商業發展署", "M", s_firms),
 "npl":     ("銀行逾放比、中小企業放款與各類貸款逾放比", "金管會、聯徵中心", "M", s_npl),
 "housetw": ("全國與六都住宅價格、房貸負擔率（每季人工讀取）", "內政部", "Q", s_housetw),
 "cbccard": ("信用卡簽帳與循環信用餘額", "央行", "M", s_cbccard),
 "vacancy": ("職缺數與職缺率", "主計總處", "S", s_vacancy),
 "jcic":    ("信用卡循環信用與房貸", "聯徵中心", "M", s_jcic),
 "tpehouse":("臺北市房價與租金指數", "臺北市地政局", "M", s_tpehouse),
 "pce":     ("民間消費（分類）", "主計總處", "Q", s_pce),
 "upprice": ("進口與內銷品物價", "主計總處", "M", s_upprice),
 "cci":     ("消費者信心指數", "中央大學", "M", s_cci),
 "pmiind":  ("六大產業 PMI", "中經院", "M", s_pmiind),
 "gscpi":   ("全球供應鏈壓力指數", "紐約聯準銀行", "M", s_gscpi),
 "igrea":   ("全球實質經濟活動指數", "達拉斯聯準銀行", "M", s_igrea),
 "ccat":    ("中國景氣追蹤", "舊金山聯準銀行", "Q", s_ccat),
 "mrt":     ("臺北捷運日運量", "臺北捷運", "D", s_mrt),
 "txo":     ("臺指選擇權隱含機率", "期交所", "D", s_txo),
 "cbctext": ("央行決議用詞次數", "央行", "Q", s_cbctext),
 "news":    ("財經新聞標題語氣", "三家媒體", "D", s_news),
}
