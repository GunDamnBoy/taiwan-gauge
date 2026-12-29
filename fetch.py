"""台灣景氣儀表：抓取官方公開資料，寫進只增不改的版本庫。

db/<來源>.csv 四欄：series, period, value, seen
  - 新的期別，或舊期別的數字被官方修正，都會多一列；舊列永遠保留。
  - 最新值 = 同一個 series＋period 的最後一列。seen 是第一次看到這個數字的日期。
每個來源各自獨立，一個失敗不影響其他來源。結果寫在 db/_status.json。
"""
import csv, email.utils, html, io, json, os, re, subprocess, sys, tempfile, time, urllib.parse, zipfile, datetime as dt

TZ = dt.timezone(dt.timedelta(hours=8))
TODAY = dt.datetime.now(TZ).strftime("%Y-%m-%d")
DB = "db"

# 需要放慢的網站：兩次請求至少隔幾秒。同一個檔案一次更新只抓一次；回 403 或 429 就停止，當次不再抓這個網站
PACE = {"service.moea.gov.tw": 12}
CATALOG = "https://data.gov.tw/datasets/export/csv"
SEEN, DONE, LAST, STOP = [], {}, {}, {}     # 目前來源的回應紀錄、已抓的檔案、上次請求時間、已停抓的網站

def head(text):
    """從 curl 存下的標頭取狀態碼、快取標記、檔案日期。有轉址時只看最後一段。"""
    b = [x for x in re.split(r"(?m)^(?=HTTP/)", text) if x.startswith("HTTP/") and "Connection Established" not in x.split("\n")[0]]
    if not b: return dict(http=None, cache=None, file=None)
    h = {k.strip().lower(): v.strip() for k, _, v in (l.partition(":") for l in b[-1].splitlines()[1:])}
    try: f = email.utils.parsedate_to_datetime(h["last-modified"]).astimezone(TZ).strftime("%Y-%m-%d %H:%M")
    except (KeyError, ValueError, TypeError): f = None
    return dict(http=int(b[-1].split()[1]), cache=h.get("cf-cache-status"), file=f)

def get(url, tries=3):
    host = urllib.parse.urlsplit(url).netloc; gap = PACE.get(host)
    if url in DONE:                               # 只有 PACE 的網站會存，成功與失敗都共用
        body, m, err = DONE[url]; SEEN.append(m)
        if err: raise RuntimeError(err)
        return body
    if host in STOP: raise RuntimeError(f"這次不再抓 {host}，先前回 HTTP {STOP[host]}")
    for i in range(tries):
        if gap: time.sleep(max(0, LAST.get(host, -gap) + gap - time.monotonic()))
        with tempfile.NamedTemporaryFile("r", encoding="latin-1") as t:
            p = subprocess.run(["curl", "-sL", "--fail", "--connect-timeout", "15", "-m", "90", "-A", "Mozilla/5.0", "-D", t.name, url], capture_output=True)
            m = head(open(t.name, encoding="latin-1").read())
        LAST[host] = time.monotonic()
        if p.returncode == 0 and len(p.stdout) > 50:
            if url != CATALOG: SEEN.append(m)
            if gap: DONE[url] = p.stdout, m, None
            return p.stdout
        if gap and m["http"] in (403, 429): STOP[host] = m["http"]; break
        time.sleep(3 * (i + 1))
    err = f"抓取失敗 curl={p.returncode} HTTP={m['http'] or '無回應'} bytes={len(p.stdout)}"; SEEN.append(m)
    if gap: DONE[url] = None, m, err
    raise RuntimeError(err)

def seen():
    """這個來源的回應摘要。cache 是 STALE 代表 Cloudflare 連不到源站，給的是過期的快取，可能不是最新檔。"""
    old = any(m["cache"] == "STALE" for m in SEEN); f = [m["file"] for m in SEEN if m["file"]]
    return dict(http=SEEN[-1]["http"] if SEEN else None, cache="STALE" if old else SEEN[-1]["cache"] if SEEN else None, file=min(f) if f else None, stale=old)

def dec(b):
    for e in ("utf-8-sig", "cp950"):
        try: return b.decode(e)
        except UnicodeDecodeError: pass
    return b.decode("utf-8", "replace")

def num(x):
    s = re.sub(r"[,\s%ⓅⓇ]", "", str(x))
    try: return float(s)
    except ValueError: return None

def period(s, roc=False):
    s = re.sub(r"[ⓅⓇ\s\"]", "", str(s))
    if roc:                                   # 民國 11511 → 2026-11
        m = re.fullmatch(r"(\d{2,3})(\d{2})", s); return f"{int(m[1])+1911}-{m[2]}" if m else None
    for pat, f in ((r"(\d{4})[M\-/]?(\d{2})", "{0}-{1}"), (r"(\d{4})(\d{2})(\d{2})", "{0}-{1}-{2}"), (r"(\d{4})Q(\d)", "{0}Q{1}")):
        m = re.fullmatch(pat, s)
        if m: return f.format(*m.groups())
    return None

def rows_csv(b): return [r for r in csv.reader(io.StringIO(dec(b))) if r]

def wide(b, cols=None, roc=False, since=None):
    """第一欄是日期、其餘每欄一個序列。cols={欄名片段: 序列名}，None 代表全收。"""
    R = rows_csv(b); h = [x.strip() for x in R[0]]
    idx = [(i, n) for i, n in enumerate(h) if i] if cols is None else \
          [(next(i for i, n in enumerate(h) if i and k in n), v) for k, v in cols.items()]
    for r in R[1:]:
        p = period(r[0], roc)
        if not p or (since and p < since): continue
        for i, n in idx:
            v = num(r[i]) if i < len(r) else None
            if v is not None: yield n, p, v

def dg_xml(b, keep=None, types=("原始值",)):
    """主計總處 XML：Item／TIME_PERIOD／TYPE／Item_VALUE。"""
    t = b.decode("utf-8-sig", "replace")
    for m in re.finditer(r"<Item>([^<]*)</Item><TIME_PERIOD>([^<]*)</TIME_PERIOD><FREQ>\w</FREQ><TYPE>([^<]*)</TYPE>\s*<Item_VALUE>([^<]*)</Item_VALUE>", t):
        n = re.sub(r"\(指數基期.*?\)", "", m[1])
        if m[3] not in types or (keep and not keep(n)): continue
        p, v = period(m[2]), num(m[4])
        if p and v is not None: yield n + ("｜年增率" if "年增" in m[3] else ""), p, v

def moea(b, keep):
    """經濟部長表：統計項目, 行業代碼, 行業別, 民國年月, 值"""
    for r in rows_csv(b)[1:]:
        if keep(r):
            p, v = period(r[3], True), num(r[4])
            if p and v is not None: yield f"{r[1].strip()} {r[2].strip()}", p, v

DGT = {}
def catalog():
    """從政府資料開放平臺查下載網址（官方換檔名時不用改程式）。"""
    if not DGT:
        csv.field_size_limit(10**9)
        for r in csv.DictReader(io.StringIO(dec(get(CATALOG)))):
            DGT[r["資料集識別碼"]] = [u for u in re.split(r";(?=http)", r["資料下載網址"]) if u]
    return DGT

CBC = "https://www.cbc.gov.tw/public/data/OpenData/%E7%B6%93%E7%A0%94%E8%99%95/"
MOEA = "https://service.moea.gov.tw/EE520/opendata/"

def dg_urls():
    return {r[3]: r[4] for r in rows_csv(get(catalog()["44211"][0]))[1:]}

def s_ndc():
    z = zipfile.ZipFile(io.BytesIO(get(catalog()["6099"][0]))); seen = set()
    for n in z.namelist():
        t = z.read(n)
        if len(t) < 5000: continue
        for s, p, v in wide(t):
            if (s, p) not in seen: seen.add((s, p)); yield s, p, v

def s_claims():
    """就業保險初次核付件數：每月一檔，2009-01 起。只補版本庫裡沒有的月份與最近三個月。"""
    have = {p for (s, p) in latest("claims") if "｜行業｜" in s}
    y, m = 2009, 1; now = dt.datetime.now(TZ)
    todo = []
    while (y, m) < (now.year, now.month):
        todo.append((y, m)); m += 1
        if m > 12: y, m = y + 1, 1
    todo = [t for t in todo if f"{t[0]}-{t[1]:02d}" not in have or t in todo[-4:]]
    got = 0; CN = r"[\u4e00-\u9fff]"
    fix = {"營造業": "營建工程業", "教育服務業": "教育業", "資訊及通訊傳播業": "出版影音及資通訊業", "出版、影音製作、傳播及": "出版影音及資通訊業", "桃園縣": "桃園市", "公共行政及國防；強制性": "公共行政及國防；強制性社會安全"}
    for y, m in todo:
        u = f"https://events.bli.gov.tw/report/attachment_file/report/month/{y-1911:03d}{m:02d}/a5130.csv"
        try: R = rows_csv(get(u, 1))
        except RuntimeError: continue
        for r in R:
            c = [re.sub(r"\s", "", x) for x in r]      # 舊檔的「總　　計」夾全形空白
            if "總計" in c[:3]:
                n = [num(x) for x in c if num(x) is not None]
                if len(n) >= 2: yield "初次核付｜合計", f"{y}-{m:02d}", n[0]; yield "初次核付｜失業給付", f"{y}-{m:02d}", n[1]; got += 1; break
        seen = set()
        for r in R:                                    # 每列並排三張表：名稱後面依序是合計、失業給付
            c = [re.sub(r"[\s/]", "", x) for x in r]
            for i, x in enumerate(c[:-2]):
                x = fix.get(x, x); a, b = num(c[i + 1]), num(c[i + 2])
                kind = "行業" if re.fullmatch(CN + r"[\u4e00-\u9fff、；]*(業|社會安全)", x) else "縣市" if re.fullmatch(CN + "{2}[縣市]", x) else None
                if kind and a is not None and b is not None and x not in seen: seen.add(x); yield f"失業給付｜{kind}｜{x}", f"{y}-{m:02d}", b
    if not got: raise RuntimeError("最近月份全部抓不到")

def s_wages():
    base = catalog()["9663"][0].rsplit("/", 1)[0]
    for f, tag in (("mp05002.xml", "經常性薪資"), ("mp05003.xml", "受僱員工")):
        t = get(f"{base}/{f}").decode("utf-8", "replace")
        for blk in re.split(r"<年月別_Year_and_month>", t)[1:]:
            p = period(blk.split("<")[0])
            if not p or len(p) != 7: continue
            for key, name in (("工業及服務業__", "工業及服務業"), ("製造業_", "製造業"), ("服務業_", "服務業")):
                m = re.search(rf"<{key}[^>]*>([\d,.]+)<", blk)
                if m: yield f"{tag}｜{name}", p, num(m[1])

def s_ordergoods():
    """外銷訂單分貨品：每種貨品一個檔，缺一不可（否則占比會錯）。"""
    for i in ("16361", "16362", "62442", "62443", "88815", "88816", "88817", "101461", "124177", "162492", "173802"):
        u = urllib.parse.quote(catalog()[i][0], safe=":/?&=;%")
        for r in rows_csv(get(u))[1:]:
            if "美元" in r[0] and num(r[3]) is not None: yield r[1].strip(), period(r[2], True), num(r[3])

def s_exports(i="8380", must=("電子零組件", "資通與視聽產品", "總計")):
    """財政部出口按主要貨品分（百萬美元）。欄名去掉幣別與編號，重複的名稱不收。"""
    R = rows_csv(get(catalog()[i][0])); h = [re.sub(r"^.*/\s*|^\W*\d+[.)）]\s*", "", re.sub(r"^.*/\s*", "", x)) for x in R[0]]
    if not set(must) <= set(h): raise RuntimeError(f"欄名改了：{h[-3:]}")
    for r in R[1:]:
        m = re.match(r"\s*(\d+)年\s*(\d+)月", r[0])
        for n, x in zip(h[1:], r[1:]) if m else ():
            if num(x) is not None: yield n, f"{int(m[1])+1911}-{int(m[2]):02d}", num(x)

def twse_open(path):
    """證交所授權給政府資料開放平臺的下載點（資料集 11755、11680）。網站其他頁面禁止程式下載，不要改用。太頻繁會被擋，所以間隔要長。"""
    for i in range(3):
        try: R = rows_csv(get("https://www.twse.com.tw/" + path, 1))
        except RuntimeError: R = []
        if R and len(R[0]) > 3: time.sleep(3); return R[1:]
        time.sleep(12 * (i + 1))
    return []

def s_twse():
    """加權指數每日收盤，2007 年起。每月一個請求，只補缺的月份與最近兩個月。"""
    have = {p[:7] for (_, p) in latest("twse")}; now = dt.datetime.now(TZ); y, m, todo = 2007, 1, []
    while (y, m) <= (now.year, now.month):
        todo.append(f"{y}-{m:02d}"); m += 1
        if m > 12: y, m = y + 1, 1
    todo = [t for t in todo if t not in have or t in todo[-2:]]; got = 0
    for t in todo:
        for r in twse_open(f"indicesReport/MI_5MINS_HIST?response=open_data&date={t.replace('-', '')}01"):
            m_ = re.fullmatch(r"(\d{3})(\d{2})(\d{2})", r[0].strip()); v = num(r[4]) if len(r) > 4 else None
            if m_ and v: yield "加權指數", f"{int(m_[1])+1911}-{m_[2]}-{m_[3]}", v; got += 1
    if not got: raise RuntimeError("證交所沒有回應")

def s_margind():
    """上市融資餘額（萬張），各檔加總。2025 年起補每月最後一個交易日，之後每天補最近五個交易日。"""
    T = sorted({p for (_, p) in latest("twse") if p >= "2025-01"}); have = {p for (_, p) in latest("margind")}
    ends = [d for d, n in zip(T, T[1:]) if d[:7] != n[:7]]; got = 0
    for d in sorted((set(ends + T[-5:]) - have) | {max(have, default=T[-1])}):          # 固定重抓最後一天，確認來源還活著
        v = sum(num(r[6]) or 0 for r in twse_open(f"exchangeReport/MI_MARGN?response=open_data&selectType=ALL&date={d.replace('-', '')}") if len(r) > 6)
        if v > 1e6: yield "上市融資餘額（萬張）", d, round(v / 1e4, 2); got += 1
    if not got: raise RuntimeError("證交所沒有回應")

def s_produce():
    """北農兩個市場的蔬菜、水果每日平均批發價（元／公斤）。第一次從 2005 年抓，之後只重抓最近三個月。"""
    url = "https://www.tapmc.com.tw/Pages/Trans/Price3"; pre = "ctl00$ContentPlaceHolder1$"; ck = os.path.join(tempfile.mkdtemp(), "c"); now = dt.datetime.now(TZ); have = bool(latest("produce")); y, m = now.year, now.month
    def curl(*a):
        for i in range(3):                     # 北農網站偶爾逾時，隔一下再試
            r = subprocess.run(["curl", "-sL", "--fail", "--connect-timeout", "15", "-m", "90", "-A", "Mozilla/5.0", "-b", ck, "-c", ck, *a, url], capture_output=True)
            if not r.returncode: break
            time.sleep(10)
        else: raise RuntimeError(f"curl={r.returncode}")
        return r.stdout.decode("utf-8", "replace")
    def ask(a, b):
        t = curl(); f = {html.unescape(n): html.unescape(v) for n, v in re.findall(r'<input type="hidden" name="([^"]*)"[^>]*value="([^"]*)"', t)}
        f.update({"__EVENTTARGET": pre + "btnQuery", "__EVENTARGUMENT": "", pre + "txtDateS": a, pre + "txtDateE": b, pre + "DDL_Category": "2"})
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as h: h.write(urllib.parse.urlencode(f))
        try: t = curl("--data", "@" + h.name, "-e", url)
        finally: os.unlink(h.name)
        for r in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
            c = [re.sub(r"\s+", "", re.sub(r"<[^>]+>", "", x)) for x in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)]
            if len(c) == 7 and re.fullmatch(r"\d{2,3}/\d\d/\d\d", c[0]):
                p = f"{int(c[0].split('/')[0]) + 1911}-{c[0][-5:-3]}-{c[0][-2:]}"
                for n, v in (("蔬菜", num(c[3])), ("水果", num(c[6]))):
                    if v: yield n, p, v
    roc = lambda y, m: f"{y - 1911}/{m:02d}"; s = (y, m - 2) if m > 2 else (y - 1, m + 10)
    for a, b in ([(roc(*s), roc(y, m))] if have else [(roc(x, 1), roc(min(x + 5, y), 12)) for x in range(2005, y + 1, 6)]): yield from ask(a, b)

def s_fed():
    """國際清算銀行。先問查詢服務，停擺時改抓同機構的整批下載檔（欄名是「代碼:說明」，含所有國家）。"""
    def pick(R):
        h = [c.split(":")[0] for c in next(R)]; f, a, t, v = map(h.index, ("FREQ", "REF_AREA", "TIME_PERIOD", "OBS_VALUE")); out = []
        for r in R:
            if len(r) <= v or r[f].split(":")[0] != "M" or r[a].split(":")[0] != "US" or r[t] < "1985": continue
            x = num(r[v])
            if x is not None and x == x: out.append(("聯準會政策利率中點", r[t], x))
        if not out: raise RuntimeError("解析不到美國政策利率")
        return out
    try: out = pick(iter(rows_csv(get("https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/M.US?format=csv"))))
    except Exception as e:
        print(f"    fed 查詢服務失敗（{e}），改抓整批下載檔", flush=True)
        z = zipfile.ZipFile(io.BytesIO(get("https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip")))
        with z.open(z.namelist()[0]) as h: out = pick(csv.reader(io.TextIOWrapper(h, "utf-8-sig", newline="")))
    yield from out

def s_oil():
    """中油零售牌價，日期是生效日。現值每天抓；歷史端點不穩定，抓得到就補齊。"""
    P = {"113F 1209200": ("92 無鉛汽油", 1), "113F 1209500": ("95 無鉛汽油", 2), "113F 1209800": ("98 無鉛汽油", 3), "113F 5100100": ("超級柴油", 4)}; roc = lambda t: f"{int(t[:-4])+1911}-{t[-4:-2]}-{t[-2:]}"
    for r in json.loads(get("https://vipmbr.cpc.com.tw/openData/MainProdListPrice").decode("utf-8-sig")):
        if r["產品編號"] in P: yield P[r["產品編號"]][0], roc(r["牌價生效日期"].strip()), float(r["參考牌價_金額"])
    have = {}
    for (n, p) in latest("oil"): have[n] = have.get(n, 0) + 1
    for n, i in P.values():
        if have.get(n, 0) >= 100: continue
        try: t = get(f"https://vipmbr.cpc.com.tw/CPCSTN/ListPriceWebService.asmx/getCPCMainProdListPrice_Historical?prodid={i}", 1).decode("utf-8", "replace")
        except RuntimeError: continue
        for x in re.findall(r"<tbTable.*?</tbTable>", t, re.S):
            d = re.search(r">\s*(\d{4})[-/](\d{1,2})[-/](\d{1,2})|>\s*(1?\d{2})(\d{2})(\d{2})\s*<", x); v = re.search(r"<參考牌價>\s*([\d.]+)", x)
            if d and v: yield n, (f"{d[1]}-{int(d[2]):02d}-{int(d[3]):02d}" if d[1] else f"{int(d[4])+1911}-{d[5]}-{d[6]}"), float(v[1])
        time.sleep(2)

def s_power():
    """台電每日尖峰負載（萬瓩）＝備轉容量 ÷ 備轉容量率。官方檔只有近三年與本年度。"""
    for f in ("d006004", "d006002"):
        for r in rows_csv(get(f"https://service.taipower.com.tw/data/opendata/apply/file/{f}/001.csv"))[1:]:
            if len(r) >= 3 and r[0].isdigit() and num(r[1]) and num(r[2]):
                p = f"{r[0][:4]}-{r[0][4:6]}-{r[0][6:]}"; yield "尖峰負載", p, round(num(r[1]) / num(r[2]) * 100, 1); yield "備轉容量率", p, num(r[2])

def s_gdpexp():
    """支出面：各項的實質值、實質年增率、對成長率的貢獻。用項目編號對照，因為子項名稱會重複。"""
    C = {"1": "民間消費", "2": "政府消費", "3.1": "固定資本形成", "3.2": "存貨變動", "4": "輸出", "4.1": "商品輸出", "5": "輸入", "5.1": "商品輸入", "6": "國內需求", "8": "GDP"}
    for m in re.finditer(r"<Item>連鎖實質值[^<]*?、(\d+(?:\.\d)?)\.?\D[^<]*</Item><TIME_PERIOD>(\d{4}Q\d)</TIME_PERIOD><FREQ>Q</FREQ><TYPE>([^<]*)</TYPE>\s*<Item_VALUE>([^<]*)<", get(catalog()["6801"][0]).decode("utf-8-sig", "replace")):
        if m[1] in C and num(m[4]) is not None: yield ("實質年增｜" if "年增" in m[3] else "實質值｜") + C[m[1]], m[2], num(m[4])
    for m in re.finditer(r"<Item>([^<]*)\(百分點\)</Item><TIME_PERIOD>(\d{4}Q\d)</TIME_PERIOD><FREQ>Q</FREQ><TYPE>原始值</TYPE>\s*<Item_VALUE>([^<]*)<", get(catalog()["6803"][0]).decode("utf-8-sig", "replace")):
        if num(m[3]) is not None: yield "貢獻｜" + (m[1].replace("-小計", "") if "小計" in m[1] else re.sub(r"^國[內外]淨?需求-", "", m[1])), m[2], num(m[3])

def s_tprice():
    for i, t in (("14340", "出口物價｜美元"), ("8243", "進口物價｜美元")):
        yield from ((f"{t}｜{n}", p, v) for n, p, v in dg_xml(get(catalog()[i][0])) if "總指數" in n or "資本" in n)

def s_gdpind():
    for m in re.finditer(r"<Item>[^<]*、([A-S]\.[^<]*|合計|進口稅|加值型營業稅|GDP)\(百分點\)</Item><TIME_PERIOD>(\d{4}Q\d)</TIME_PERIOD><FREQ>Q</FREQ>\s*<Item_VALUE>([^<]*)<", get(catalog()["6692"][0]).decode("utf-8-sig", "replace")):
        if num(m[3]) is not None: yield m[1], m[2], num(m[3])

def blocks(b, keys):
    """主計總處「年月別」格式：每個月一塊，keys={欄名開頭: 序列名}。序列名是 None 代表用欄名中文部分。"""
    for blk in re.split(r"<年月別_Year_and_month>", b.decode("utf-8", "replace"))[1:]:
        p = period(blk.split("<")[0])
        if not p or len(p) != 7: continue
        for m in re.finditer(r"<([^/>][^>]*)>\s*([\d.,\-]+)\s*<", blk):
            n = next((v or k for k, v in keys.items() if m[1].startswith(k)), None)
            if n and num(m[2]) is not None: yield n, p, num(m[2])

def s_lfs():
    for i, keys in (("6797", {"總計": "就業人數"}), ("6798", {"總計": "失業人數"}), ("6636", {"總計": "勞動力參與率"}), ("6637", {"總計": "失業率", "age_20-24": "失業率｜20–24 歲", "age_25-29": "失業率｜25–29 歲"}),
                    ("6638", {"工作場所業務緊縮或歇業_B": "失業原因｜業務緊縮或歇業", "對原有工作不滿意_N": "失業原因｜對原工作不滿意", "初次尋職者_N": "失業原因｜初次尋職"})):
        yield from blocks(get(catalog()[i][0]), keys)

IND = "製造業 營建工程業 批發及零售業 運輸及倉儲業 住宿及餐飲業 出版影音及資通訊業 金融及保險業 不動產業 專業科學及技術服務業 支援服務業 教育業 醫療保健及社會工作服務業 藝術_娛樂及休閒服務業 其他服務業 電力及燃氣供應業 用水供應及污染整治業 礦業及土石採取業".split()
def s_empind():
    base = catalog()["9663"][0].rsplit("/", 1)[0]; keys = {k + "_": k.replace("_", "") for k in IND}
    for f, tag in (("mp05003.xml", "受僱員工"), ("mp05002.xml", "經常性薪資"), ("mp05001.xml", "總薪資")):
        for n, p, v in blocks(get(f"{base}/{f}"), {"工業及服務業_": "工業及服務業", **keys}):
            if p >= "2000-01": yield f"{tag}｜{n}", p, v

SOURCES = {
 # 代號: (名稱, 機關, 頻率, 取數函式)
 "ndc":    ("景氣指標及構成項目", "國發會", "M", s_ndc),
 "pmi":    ("採購經理人指數", "國發會", "M", lambda: wide(get(catalog()["6100"][0]))),
 "cpi":    ("CPI 分類指數", "主計總處", "M", lambda: dg_xml(get(dg_urls()["消費者物價基本分類指數"]), types=("原始值", "年增率(%)"))),
 "cpisp":  ("CPI 特殊分類（含核心）", "主計總處", "M", lambda: dg_xml(get(dg_urls()["消費者物價特殊分類指數"]), types=("原始值", "年增率(%)"))),
 "gdp":    ("國民所得常用資料", "主計總處", "Q", lambda: dg_xml(get(catalog()["6799"][0]), lambda n: "GDP" in n or "成長率" in n)),
 "wages":  ("薪資與受僱員工", "主計總處", "M", s_wages),
 "orders": ("外銷訂單", "經濟部", "M", lambda: ((r[0], period(r[1], True), num(r[2])) for r in rows_csv(get(MOEA + "b.csv"))[1:] if num(r[2]) is not None)),
 "ip":     ("工業生產指數（分業）", "經濟部", "M", lambda: moea(get(MOEA + "d.csv"), lambda r: r[0] == "生產指數" and len(r[1].strip()) <= 2 and num(r[3]) >= 8901)),
 "ip4":    ("工業生產指數（細業）", "經濟部", "M", lambda: moea(get(MOEA + "d.csv"), lambda r: r[0] == "生產指數" and len(r[1].strip()) == 4 and 8 <= int(r[1].strip()[:2]) <= 34 and num(r[3]) >= 8901)),
 "ordergoods": ("外銷訂單（分貨品）", "經濟部", "M", s_ordergoods),
 "exports": ("出口（主要貨品）", "財政部", "M", s_exports),
 "imports": ("進口（主要貨品）", "財政部", "M", lambda: s_exports("8381", ("總計", "機械及電機設備"))),
 "tprice": ("進出口物價", "主計總處", "M", s_tprice),
 "gdpexp": ("GDP 支出面", "主計總處", "Q", s_gdpexp),
 "twse":   ("加權指數（日）", "證交所", "D", s_twse),
 "margind":("上市融資張數（日）", "證交所", "D", s_margind),
 "policy": ("央行政策利率", "央行", "D", lambda: wide(get(CBC + "EG28D01.csv"), {"重貼現": "重貼現率", "短期融通": "短期融通利率"})),
 "bounce": ("退票", "央行", "M", lambda: wide(get(CBC + "EF70M01.csv"), {"退票比率-金額": "退票金額比率"})),
 "lend":   ("銀行放款（部門別）", "央行", "M", lambda: wide(get(CBC + "EI86M01.csv"), {"合計-原始值": "放款合計", "公營事業-原始值": "公營事業", "民營企業-原始值": "民營企業", "個人等-原始值": "個人"})),
 "m2":     ("貨幣總計數", "央行", "M", lambda: wide(get(CBC + "EF15M01.csv"), {"Ｍ１Ｂ-原始值": "M1B", "Ｍ２-原始值": "M2"})),
 "produce": ("北農批發均價（日）", "台北農產", "D", s_produce),
 "fed":    ("美國政策利率（月底）", "國際清算銀行", "M", s_fed),
 "oil":    ("油品零售牌價", "中油", "W", s_oil),
 "power":  ("每日尖峰負載", "台電", "D", s_power),
 "gdpind": ("GDP 貢獻度（分行業）", "主計總處", "Q", s_gdpind),
 "retail": ("批發零售餐飲營業額", "經濟部", "M", lambda: moea(get(MOEA + "ea.csv"), lambda r: r[0] == "營業額" and "％" not in r[5])),
 "lfs":    ("人力資源調查", "主計總處", "M", s_lfs),
 "empind": ("分行業受僱員工與薪資", "主計總處", "M", s_empind),
 "claims": ("就業保險初次核付", "勞保局", "M", s_claims),
 "money":  ("貨幣市場利率", "央行", "M", lambda: wide(get(CBC + "EG41M01.csv"))),
 "bond":   ("資本市場利率", "央行", "M", lambda: wide(get(CBC + "EG43M01.csv"))),
 "call":   ("隔夜拆款利率（日）", "央行", "D", lambda: wide(get(CBC + "EG37D01.csv"), {"隔夜-加權平均": "隔夜拆款加權平均"}, since="2005-01-01")),
 "fx":     ("新台幣兌美元收盤", "央行", "D", lambda: wide(get(catalog()["7232"][0]))),
 "loans":  ("消費者與建築貸款", "央行", "M", lambda: wide(get(CBC + "EF99M01.csv"))),
 "newloan":("五大銀行新承做放款", "央行", "M", lambda: wide(get(CBC + "EH45M01.csv"))),
 "reserve":("金融機構準備金", "央行", "M", lambda: wide(get(CBC + "EF72M01.csv"))),
 "card":   ("信用卡簽帳", "聯卡中心", "M", lambda: ((n, period(r[0]), num(r[i])) for r in rows_csv(get(catalog()["25364"][0]))[1:] for n, i in (("簽帳筆數", 2), ("簽帳金額", 3)))),
 "port":   ("國際商港貨櫃量", "港務公司", "M", lambda: ((f"貨櫃量｜{r[1].strip()}", period(r[0]), num(r[2])) for r in rows_csv(get(catalog()["8368"][0]))[1:])),
}

def latest(src):
    f, out = f"{DB}/{src}.csv", {}
    if os.path.exists(f):
        for r in csv.reader(open(f, encoding="utf-8")):
            if r[0] != "series": out[(r[0], r[1])] = float(r[2])
    return out

# 台電與健保署的下載主機不回應 GitHub。由 Mac mini 每天執行 mac/feed.sh 補抓並推送
LOCAL = {"power", "nhiunit"}

# 多久沒有新的一期就提醒（從那一期結束算起的天數）。預設依頻率，公布較慢的來源個別放寬；政策利率有調整才會變，不檢查
LAG = {"D": 12, "M": 75, "Q": 150, "S": 400}
SLOW = dict(call=75, callx=75, mrt=60, claims=80, card=95, cbccard=95, jcic=185, debtx=185, housetw=220, tpehouse=220, ccat=400, vacancy=900, cbctext=110, nhiunit=60, policy=None, port=80)
def late(k, fq, last):
    n = SLOW.get(k, LAG.get(fq)); m = re.fullmatch(r"(\d{4})(?:Q(\d)|-(\d\d))?(?:-(\d\d))?", last or "")
    if not n or not m: return False
    if m[4]: end = dt.date.fromisoformat(last)
    else: mo = int(m[2]) * 3 if m[2] else int(m[3] or 12); end = dt.date(int(m[1]) + mo // 12, mo % 12 + 1, 1) - dt.timedelta(1)
    return (dt.date.fromisoformat(TODAY) - end).days > n

def orders_manual(k):
    """外銷訂單新聞稿的人工補值（manual/orders.csv，億美元），換成資料庫的百萬美元。有一處不合理就整批不採用。"""
    R = [r for r in csv.reader(open("manual/orders.csv", encoding="utf-8")) if r and not r[0].startswith("#")]; T, G = "外銷訂單金額", R[0][2:]
    if R[0][:2] != ["period", T] or set(G) != {s for s, _ in latest("ordergoods")}: raise RuntimeError("人工補值的欄名和資料庫不同")
    base = {**latest("orders"), **latest("ordergoods")}; out = []
    for r in sorted(R[1:]):
        p, v = r[0], [num(x) for x in r[1:]]
        if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", p) or p >= TODAY[:7]: raise RuntimeError(f"人工補值的月份不對：{p}")
        if len(r) != len(R[0]) or v[0] is None: raise RuntimeError(f"人工補值 {p} 欄數不對或缺總額")
        miss = [n for n, a in zip(G, v[1:]) if a is None and n not in ("紡織品", "運輸工具及其設備")]      # 附表把這兩種併進其餘貨品，網站也沒用到
        if miss and any(x.strip() for x in r[2:]): raise RuntimeError(f"人工補值 {p} 的貨品沒有填齊：{'、'.join(miss)}")
        x = {n: round(a * 100, 4) for n, a in zip(R[0][1:], v) if a is not None}; q = f"{int(p[:4]) - (p[5:] == '01')}-{(int(p[5:]) - 2) % 12 + 1:02d}"
        for n, a in x.items():
            b = base.get((n, q)); lo, hi = (.6, 1.6) if n == T else (.35, 2.3)      # 2016 年以來的月變動都在這個範圍內
            if not b or not lo < a / b < hi: raise RuntimeError(f"人工補值 {p} {n} {a / 100:g} 億和前一個月 {(b or 0) / 100:g} 億差太多，請檢查單位")
            base[(n, p)] = a
        if len(x) > 1 and not .82 < sum(x[n] for n in G if n in x and n not in ("紡織品", "運輸工具及其設備")) / x[T] < .945: raise RuntimeError(f"人工補值 {p} 的貨品合計和總額不合")
        out += [(n, p, a) for n, a in x.items() if (n == T) == (k == "orders")]
    return out

def fill(k, e):
    """先寫入人工補值。只補官方檔沒有的月份；補過而官方還沒公布的，可以改正。"""
    old, man = latest(k), set(e.get("manual", [])); has = {p for _, p in old}
    new = [(s, p, v) for s, p, v in orders_manual(k) if (p not in has or p in man) and old.get((s, p)) != v]
    if not new: return
    with open(f"{DB}/{k}.csv", "a", encoding="utf-8", newline="") as h: csv.writer(h, lineterminator="\n").writerows([s, p, f"{v:.15g}", TODAY] for s, p, v in new)
    e.update(manual=sorted(man | {p for _, p, _ in new}), changed=TODAY, last=max(has | {p for _, p, _ in new})); print(f"補  {k:8} 人工補值 {'、'.join(sorted({p for _, p, _ in new}))}")

def run(only=None):
    from fetch2 import MORE
    os.makedirs(DB, exist_ok=True); SOURCES.update(MORE)
    sp = f"{DB}/_status.json"; st = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {}
    for k, (name, org, fq, fn) in SOURCES.items():
        if only and k not in only: continue
        if k in LOCAL and os.environ.get("GITHUB_ACTIONS"):   # 不抓，但依 Mac mini 推送的檔案更新狀態，並檢查是否過期
            e = st.get(k, {}); o = latest(k); e.update(name=name, org=org, freq=fq)
            if o: e.update(ok=True, error=None, added=0, revised=0, series=len({s for s, _ in o}), last=max(p for _, p in o), first=min(p for _, p in o))
            e["late"] = late(k, fq, e.get("last")); [e.pop(x, None) for x in ("http", "cache", "file", "stale")]
            st[k] = e; print(f"--  {k:8} 不在 GitHub 上抓，沿用 {e.get('last')}" + ("，久未更新，請檢查 Mac mini" if e["late"] else "")); continue
        e = st.get(k, {}); e.update(name=name, org=org, freq=fq, checked=TODAY); SEEN.clear(); bad_fill = None
        if k in ("orders", "ordergoods"):
            try: fill(k, e)
            except Exception as x: bad_fill = str(x)
        try:
            old, new, cnt, got = latest(k), [], 0, set()
            for s, p, v in fn():
                if p is None or v is None: continue
                cnt += 1; got.add(p); v = float(f"{v:.15g}")   # 存檔與比對用同一精度，否則會誤判成官方修正
                if old.get((s, p)) != v: new.append((s, p, v, (s, p) in old)); old[(s, p)] = v
            if not cnt: raise RuntimeError("解析不到任何資料")
            m = seen()
            if m["stale"] and (m["file"] or "9") < (e.get("file") or ""): raise RuntimeError(f"舊快取的檔案日期 {m['file']} 比上次的 {e['file']} 更舊，不採用")
            f = f"{DB}/{k}.csv"; first = not os.path.exists(f)
            if new:
                with open(f, "a", encoding="utf-8", newline="") as h:
                    w = csv.writer(h, lineterminator="\n")
                    if first: w.writerow(["series", "period", "value", "seen"])
                    for s, p, v, _ in new: w.writerow([s, p, f"{v:.15g}", TODAY])
                e["changed"] = TODAY
            e.update(ok=True, error=None, series=len({s for s, _ in old}), last=max(p for _, p in old), first=min(p for _, p in old),
                     added=sum(not x[3] for x in new), revised=sum(x[3] for x in new))
            if e.get("manual"): e["manual"] = [p for p in e["manual"] if p not in got]      # 官方檔有了，就不再是人工補值
            if bad_fill: raise RuntimeError(bad_fill)
        except Exception as x:
            e.update(ok=False, error=f"{type(x).__name__}: {x}"[:160], added=0, revised=0)
        e["late"] = late(k, fq, e.get("last")); m = seen()
        e.update(http=m["http"], cache=m["cache"], stale=e["ok"] and m["stale"], file=m["file"] if e["ok"] else e.get("file"))   # 失敗時保留上次的檔案日期，下次才比得出新舊
        if not e.get("manual"): e.pop("manual", None)
        st[k] = e; print(f"{'OK ' if e['ok'] else 'ERR'} {k:8} {e.get('first')}→{e.get('last')} 序列{e.get('series')} 新增{e['added']} 修正{e['revised']} {e['error'] or ''}" + (f" 舊快取（檔案日期 {e['file']}）" if e["stale"] else ""), flush=True)
    json.dump(st, open(sp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    bad = [k for k, e in st.items() if not e.get("ok")]
    old_ = [f"{k}（{e['last']}）" for k, e in st.items() if e.get("late")]
    if old_: print("久未更新：" + "、".join(old_))
    if any(e.get("stale") for e in st.values()): print("舊快取，可能不是最新檔：" + "、".join(k for k, e in st.items() if e.get("stale")))
    print(f"{sum(bool(e.get('ok')) and not e.get('stale') for e in st.values())}/{len(st)} 個來源正常" + (f"，失敗：{bad}" if bad else ""))

if __name__ == "__main__":
    import fetch          # fetch2 也是從 fetch 匯入。用同一份模組，抓過的檔案與間隔才會共用
    fetch.run(set(sys.argv[1:]))
