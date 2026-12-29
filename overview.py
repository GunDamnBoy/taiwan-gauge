"""總覽：把各主題的結論合成一頁。輸出 data/index.json（首頁與 daily-desk 卡片共用）。"""
import csv, datetime as dt, json, os, re
from fetch import TZ

# 政策背景由人工填寫。過了 until 就不再顯示，避免頁面留下過期的句子
POLICY = dict(date="2026-12-17", until="2027-03-18", text="央行在 2026 年 12 月 17 日升息半碼，重貼現率升到 2.125%。",
              url="https://news.cts.com.tw/cna/money/202612/202612173113046.html", src="中央社")

MORE = [("台灣自編", "native", "自編指數"), ("景氣", "daily", "高頻"), ("景氣", "early", "即時估計"), ("景氣", "world", "全球"), ("就業", "jobs", "緊俏與生產力"), ("物價", "price", "物價結構"), ("金融", "rates", "利率"), ("金融", "mix", "政策鬆緊"), ("金融", "credit", "信用"), ("金融", "housing", "房市"), ("產業", "revenue", "企業營收"), ("產業", "food", "餐飲"), ("預期", "mood", "預期與情緒")]
def more():
    """第二批主題：標題與代表數字。某一頁還沒產出就跳過。"""
    out = []
    for g, k, n in MORE:
        try: D = json.load(open(f"data/{k}.json", encoding="utf-8"))
        except (OSError, ValueError): continue
        out.append(dict(group=g, id=k, name=n, date=D["date"], h1=D["h1"], kpi=D["kpi"][0]))
    return out

def forecasts(D, K, C, B, W, today):
    """首頁的預測。每一項：問題、數字、圖、判斷、過去準不準。只放查得到成績的預測。文字依數據產生。"""
    from housing import OPINION as HO
    L = lambda k: json.load(open(f"data/{k}.json", encoding="utf-8")); N, H, R, M = (L(k) for k in ("native", "housing", "revenue", "mood")); out = []; s1 = lambda v: f"{v:.1f}%"; z = lambda m: f"{m[:4]} 年 {int(m[5:7])} 月"
    if not B["stale"]:
        dn, no, up = B["p"]; top = max(B["p"]); step = B["rate"] + .125; nx = f"{int(B['next'][5:7])} 月 {int(B['next'][8:10])} 日"
        out.append(dict(id="policy", hero=True, q=f"央行 {nx}會再升半碼嗎", v=f"{up:.0f}%", vs="升息機率", kind="tri", tri=[["降息", dn], ["不動", no], ["升半碼", up]],
            say=(f"我們判斷會升，重貼現率到 {step:g}% 後先停。" if up >= 50 else "我們判斷這次不會動。" if no >= 50 else "我們判斷會降息。") + f"加上再下一次會議，至少升一次的機率是 {B['any2']:.0f}%。" + (f"這輪升息次數不會多，因為 CPI 一年後的中位數只有 {K['cpi']['v'][3]:.1f}%。" if up >= 50 and K["cpi"]["v"][3] < 2 else ""),
            track=f"過去 {B['nbt']} 次會議猜對 {B['acc']:.0f}%。但只猜「和上次一樣」也有 {B['same']:.0f}%，所以它看不到突發轉向。", grade="中低" if B["acc"] <= B["same"] else "中", key=up, link="政策利率"))
    done = [x for x in C["warn"] if x["gap"] is not None]; w18 = sum(x["gap"] <= 18 for x in done); ov = N["over"]
    out.append(dict(id="cycle", q="一年內景氣會轉為收縮嗎", v=f"{C['year']:.0f}%", vs=f"平常是 {C['base_year']:.0f}%", kind="p", p=C["year"], base=C["base_year"],
        say=(f"景氣在循環後段。自編的過熱指數也亮燈，依過去的時間推算，高峰最晚在 {z(ov['by'])}前後。" if C["year"] >= 60 and ov.get("by") else "景氣在循環後段。" if C["year"] >= 60 else "還沒有明顯的轉弱訊號。") + f"收縮是指成長低於趨勢，不等於衰退。未來四季出現 GDP 負成長的機率只有 {K['neg']:.0f}%。",
        track=f"過去 {len(done)} 次示警，{w18} 次在 18 個月內見頂。" + (f"這次已經亮了 {months(C['warn'][-1]['a'], C['warn'][-1]['b'])} 個月，時點很難抓準。" if C["warn"][-1]["gap"] is None else ""), grade="中低", key=C["year"], link="景氣收縮機率"))
    lo, mid, hi, g25 = K["yq"][1], K["yq"][3], K["yq"][5], K["yq"][2]; at = lambda *v: [min(v), max(v)]
    out.append(dict(id="outlook", q=f"{K['year']}經濟成長多少", v=s1(mid), vs=f"八成機率 {lo:.1f}% 到 {hi:.1f}%", kind="r", r=[lo, hi, mid], ax=[0, 12], marks=[["機構中位數", K["med"]]],
        say=f"我們看偏低的一邊，{g25:.1f}% 到 {mid:.1f}%。" + ((f"年增率會逐季下降，第四季約 {K['fan'][-1]['v'][3]:.1f}%。" if K["fan"][-1]["v"][3] < K["fan"][0]["v"][3] - 1 else "") + "上半年有訂單支撐，風險集中在下半年。" if N["lead_"] > .3 else "訂單支撐已經轉弱，風險提前到上半年。"),
        track=f"模型過去偏樂觀，實際結果有 {K['cov'][3][3]:.0f}% 的時候低於中位數。", grade="中", key=mid, link="展望風險"))
    of = D["official"]; ofo = today < of["until"]; use = D["use"]
    out.append(dict(id="gdp", q=f"{D['ql']} GDP 年增多少", v=s1(D["est"]), vs=f"七成機率 {D['lo']:.1f}% 到 {D['hi']:.1f}%", kind="r", r=[D["lo"], D["hi"], D["est"]], ax=[0, 18], marks=([["官方預測", of["v"]]] if ofo else []) + [["上季", D["prev"]]],
        say=(f"我們看得比主計總處的 {of['v']:.1f}% {'高' if D['est'] > of['v'] else '低'}。" if ofo else "") + f"成長{'比上季放慢' if D['est'] < D['prev'] - .3 else '比上季加快' if D['est'] > D['prev'] + .3 else '和上季差不多'}。" + (f"另一個模型只有 {L('daily')['gdp_f']:.1f}%，所以意外比較可能在低的一邊。" if L("daily")["gdp_f"] < D["lo"] else ""),
        track=f"在現在這個時點，平均誤差 {use[0]['all']:.1f} 個百分點，直接沿用上季是 {use[2]['all']:.1f}。", grade="中", key=D["est"], link="GDP 預估"))
    e, bd = W["est"], W["band"]
    out.append(dict(id="inflation", q=f"{int(W['month'][5:])} 月 CPI 年增多少", v=s1(e), vs=f"八成機率 {e - bd:.1f}% 到 {e + bd:.1f}%", kind="r", r=[e - bd, e + bd, e], ax=[0, 4], marks=[["央行關注的 2%", 2], ["上月", W["prev"]]],
        say=f"比上月{'低' if e < W['prev'] - .05 else '高' if e > W['prev'] + .05 else '持平'}，還{'高於' if e > 2 else '低於'} 2%。一年後高於 2% 的機率是 {K['cpi']['p2']:.0f}%，所以我們看通膨{'慢慢回落，不會失控' if K['cpi']['p2'] < 55 else '會停在偏高的位置'}。",
        track=f"平均誤差 {W['err']['d20'][0]:.2f} 個百分點，直接沿用上月是 {W['err']['same'][0]:.2f}。八成區間過去命中 {W['hit']:.0f}%。", grade="高", key=e, link="通膨"))
    if today < HO["until"]:
        out.append(dict(id="housing", q=f"{HO['year']} 年全國房價漲多少", v=f"{HO['lo']}–{HO['hi']}%", vs=f"最新是年{'減' if H['hp'] < 0 else '增'} {abs(H['hp']):.1f}%", kind="r", r=[HO["lo"], HO["hi"], None], ax=[-6, 10], marks=[["最新", H["hp"]]],
            say="新增房貸回升、央行放寬成數，買氣有支撐。但負擔重又在升息，漲幅不會大。", track=f"這是綜合判斷，不是模型直接算出的數字。模型對季資料的八成區間約 ±{H['fc'][1]:.0f} 個百分點。", grade="中低", key=(HO["lo"] + HO["hi"]) / 2, link="房市"))
    F = R["fc"]
    out.append(dict(id="revenue", q=f"{z(F['to'])}製造業營收年增多少", v=f"{F['v']:.0f}%", vs=f"平均誤差 ±{F['err']:.0f}", kind="r", r=[F["v"] - F["err"], F["v"] + F["err"], F["v"]], ax=[0, 60], marks=[["現在", F["cur"]]],
        say=("成長還在高檔，沒有明顯放慢。" if abs(F["v"] - F["cur"]) <= F["err"] else "成長會放慢。" if F["v"] < F["cur"] else "成長會再加快。") + f"上市櫃公司有 {R['breadth']:.0f}% 營收比去年高。" , track=f"半年後的平均誤差 {F['err']:.1f} 個百分點，直接沿用現況是 {F['naive']:.1f}。訂單目前是少見的高點，誤差可能更大。" if F["far"] else f"半年後的平均誤差 {F['err']:.1f} 個百分點，直接沿用現況是 {F['naive']:.1f}。", grade="中", key=F["v"], link="企業營收"))
    out.append(dict(id="mood", q="台股 30 天內會跌一成嗎", v=f"{M['tail']:.0f}%", vs="選擇權價格隱含的機率", kind="p", p=M["tail"], base=None,
        say=("市場在買保險，波動會很大。" if M["tail"] > 10 else "市場沒有特別擔心大跌。") + f"漲一成以上的機率也有 {M['tail_up']:.0f}%，所以這不是單邊看跌。", track=M["tail_track"], grade="低", key=M["tail"], link="預期與情緒"))
    return out

def months(a, b): return (int(b[:4]) - int(a[:4])) * 12 + int(b[5:7]) - int(a[5:7])

def log(fc, today):
    """每天把首頁的預測存檔，值有變才加一列。以後用來對答案，也用來顯示和上週的差別。"""
    p = "db/forecasts.csv"; rows = list(csv.reader(open(p, encoding="utf-8"))) if os.path.exists(p) else [["id", "question", "value", "seen"]]
    for f in fc:
        old = [r for r in rows[1:] if r[0] == f["id"] and r[1] == f["q"] and r[3] < today]; v = round(f.pop("key"), 2); rows = [r for r in rows if not (r[0] == f["id"] and r[1] == f["q"] and r[3] == today)]
        wk = [r for r in old if (dt.date.fromisoformat(today) - dt.date.fromisoformat(r[3])).days >= 7]
        if wk: f["prev"] = [float(wk[-1][2]), wk[-1][3], v]
        if not old or float(old[-1][2]) != v: rows.append([f["id"], f["q"], v, today])
    csv.writer(open(p, "w", encoding="utf-8", newline="")).writerows(rows)

def main():
    I, G, J, D, F, C, K, B, W = (json.load(open(f"data/{k}.json", encoding="utf-8")) for k in ("inflation", "growth", "labor", "gdp", "finance", "cycle", "outlook", "policy", "cpinow"))
    st = json.load(open("db/_status.json", encoding="utf-8")); from finance import RATE; st["policy"]["last"] = max([st["policy"]["last"], *RATE]); now = dt.datetime.now(TZ); today = now.strftime("%Y-%m-%d")
    s = {k: v[-1] for k, v in I["series"].items()}; ago = lambda k, n: I["series"][k][-1 - n]
    non, ai, diff = (G["series"][k][-1] for k in ("non", "ai", "diff")); job = J["series"]["mom"][-1]; n_on = sum(x["on"] for x in J["lights"])
    hot = s["sticky"] >= 2.2 or s["wide"] >= 55
    a = ("AI 很熱，其他產業只是溫和回升" if non > .2 and diff < 60 else "景氣擴張已經不只靠 AI" if non > .2 else "景氣靠 AI 撐住，其他產業偏弱" if non < -.2 else "AI 很熱，其他產業接近平均") if ai > 1 else \
        ("AI 降溫，其他產業接手" if non > .2 else "AI 與其他產業都偏弱" if non < -.2 else "景氣接近長期平均")
    b = "通膨壓力已經擴散" if hot else "通膨還沒有傳到慢變的價格" if s["cpi"] > 2 else "通膨溫和"
    gd = f"{D['ql']} GDP 估計年增 {D['est']:.1f}%，上季是 {D['prev']:.1f}%。"
    gd += f"{K['year']}八成機率落在 {K['yq'][1]:.1f}% 到 {K['yq'][5]:.1f}%。"
    view = [gd + f"非 AI 活動指數 {non:+.2f}，AI 指數 {ai:+.2f}。非 AI 細業只有 {diff:.0f}% 在成長。" if diff < 60 else gd + f"非 AI 活動指數 {non:+.2f}，{diff:.0f}% 的非 AI 細業在成長。",
            f"失業率 {J['u']:.2f}%" + (f"，{J['since']} 年以來同月最低" if J["since"] and int(J["month"][:4]) - J["since"] >= 5 else "") + f"。失業給付今年累計年增 {J['ytd']:.0f}%，" + ("增加集中在服務業。" if J["cool"] else "行業之間沒有明顯集中。") + f"警訊燈亮 {n_on} 個。" + (f"但求供倍數降到 {J['job']['v']:.2f}，一年前是 {J['job']['p']:.2f}，徵才正在放慢。" if J["job"]["loose"] else ""),
            f"CPI 年增 {s['cpi']:.2f}%，黏性物價只有 {s['sticky']:.2f}%。漲價廣度是 {s['wide']:.0f}%，一年前是 {ago('wide', 12):.0f}%。" if not hot else f"CPI 年增 {s['cpi']:.2f}%，黏性物價 {s['sticky']:.2f}%，漲價廣度 {s['wide']:.0f}%。"]
    view[2] += f"{int(W['month'][5:])} 月的即時預測是 {W['est']:.1f}%，八成區間 {W['est'] - W['band']:.1f}% 到 {W['est'] + W['band']:.1f}%。"
    nat, cr = (json.load(open(f"data/{k}.json", encoding="utf-8")) for k in ("native", "rates")); FC = forecasts(D, K, C, B, W, today); log(FC, today); FC = [f for f in FC if f["grade"] in ("中", "高")]; pol = POLICY if today < POLICY["until"] else None
    q4 = K["fan"][-1]["v"][3]; slow = q4 < D["est"] - 1
    h = ["景氣還在高檔" if D["est"] > 5 and non > 0 else "景氣仍在擴張" if non > 0 else "景氣偏弱"] + [f"{K['year'][:4]} 年成長會放慢" if slow else f"{K['year'][:4]} 年成長大致持平"]
    lead = f"GDP 年增率會從第四季的 {D['est']:.0f}% 左右" + (f"逐季放慢，到 {K['year'][:4]} 年底約 {q4:.0f}%。" if slow else "大致持平。") + f"{int(W['month'][5:])} 月 CPI 年增估計 {W['est']:.1f}%，{'比上月低' if W['est'] < W['prev'] - .05 else '比上月高' if W['est'] > W['prev'] + .05 else '和上月差不多'}。"
    view.insert(2, f"金融壓力指數 {F['stress']:.0f}，屬於{F['level']}。股市離一年高點 {F['dd']:.0f}%。")
    view.append((pol["text"] if pol else "") + f"實質利率只有 {B['real']:.1f}%，政策還不算緊。" * (B["real"] < B["real_n"] - .3))
    bn = next(p["raw"] for p in F["parts"] if p["n"] == "退票金額比率")
    med = next(k for k in cr["kpi"] if k[0] == "機構預測中位數")
    brief = [["現在", f"{a}。" + (f"非 AI 細業只有 {diff:.0f}% 在成長。" if diff < 60 else f"{diff:.0f}% 的非 AI 細業在成長。") + f"失業率 {J['u']:.2f}%，" + (f"但求供倍數降到 {J['job']['v']:.2f}，徵才在放慢。" if J["job"]["loose"] else "徵才沒有明顯放慢。")],
             ["利率", (f"央行在 {int(pol['date'][5:7])} 月 {int(pol['date'][8:10])} 日決議後，" if pol else "") + f"重貼現率是 {B['rate']:.3f}%。扣掉核心通膨後，實質利率是 {B['real']:.1f}%，" + (f"低於 2009 到 2019 年平均的 {B['real_n']:.1f}%，政策還不算緊。" if B["real"] < B["real_n"] - .3 else f"接近或高於 2009 到 2019 年平均的 {B['real_n']:.1f}%。") + f"機構對 {med[2][:4]} 年底重貼現率的預測，中位數是 {med[1]}。"],
             ["最大的風險", f"股市離一年高點 {F['dd']:.0f}%，金融壓力指數 {F['stress']:.0f}（{F['level']}）。" + (f"公司債壓力是 {cr['cmdi']:.0f}，還沒到 70，退票比率 {bn} 也沒有升高。所以目前是股市重估，不是信用危機。" if cr["cmdi"] < 70 and F["stress"] >= 70 and next(p["v"] for p in F["parts"] if p["n"] == "退票金額比率") < 60 else f"公司債壓力是 {cr['cmdi']:.0f}，還沒到 70，但退票比率已經偏高，要留意信用面。" if cr["cmdi"] < 70 and F["stress"] >= 70 else f"公司債壓力也到 {cr['cmdi']:.0f}，要小心信用問題。" if cr["cmdi"] >= 70 else "金融市場沒有明顯異常。")]]
    brief = [[t, re.sub(r"-(?=\d)", "−", x)] for t, x in brief]; sg = lambda v: f"{v:+.2f}".replace("-", "−")
    watch = [["CPI 年增率", f"{s['cpi']:.2f}%", "連續兩個月低於 2%", "通膨回落比預期快"], ["訂單存貨領先指數", sg(nat["lead_"]), "轉為負值", "成長與營收預測要下修"], ["公司債壓力指數", f"{cr['cmdi']:.0f}", "超過 70", "股市重估變成信用問題，成長預測要下修"]]
    view = [re.sub(r"-(?=\d)", "−", t) for t in view]
    try: old = json.load(open("data/index.json", encoding="utf-8")).get("days", [])
    except (OSError, ValueError): old = []
    days = [dict(date=today)] + [d for d in old if d["date"] != today][:29]      # daily-desk 的更新紀錄，留 30 天
    LOW = {"cycle": "這是機率模型，可信度中低，請連同頁內的限制一起看", "mood": "選擇權隱含機率、消費者預期與新聞情緒"}
    out = dict(updated=now.strftime("%Y-%m-%d %H:%M"), days=days, month=I["month"], headline="，".join(h), h=h, lead=re.sub(r"-(?=\d)", "−", lead), forecasts=FC, brief=brief, watch=watch, low=LOW, summary=" ".join(view[:4]), view=view, policy=pol,
        cpi=s["cpi"], trim=s["trim"], sticky=s["sticky"], wide=s["wide"], non=non, non_prev=G["series"]["non"][-7], ai=ai, diff=diff, gdp=D["est"], gdp_q=D["q"], gdp_prev=D["prev"], gdp_lo=D["lo"], gdp_hi=D["hi"], u=J["u"], wage=J["wage"], lights=n_on, stress=F["stress"], stress_level=F["level"], fci=F["fci"], fci_prev=F["fci2"], finance_date=F["date"], risk_lo=K["yq"][1], risk_hi=K["yq"][5], risk_mid=K["yq"][3], risk_year=K["year"], cpi_p2=K["cpi"]["p2"], cpi_now=W["est"], cpi_now_m=W["month"], cpi_now_band=W["band"], rate=B["rate"], rate_eff=B["eff_now"], hike_p=None if B["stale"] else B["p"][2], next_meeting=B["next"], rec_now=C["now"], rec_year=C["year"], growth_month=G["month"],
        topics=[dict(id="growth", kpi=[f"{non:+.2f}".replace("-", "−"), "非 AI 活動指數"], name="景氣", month=G["month"], h1=G["h1"], lead=G["lead"], spark=dict(months=G["months"][-37:], ai=G["series"]["ai"][-37:], non=G["series"]["non"][-37:])),
                dict(id="gdp", kpi=[f"{D['est']:.1f}%", "本季年增"], name="GDP 預估", month=D["q"], h1=D["h1"], lead=D["lead"], spark=dict(months=D["spark"]["months"], gdp=D["spark"]["gdp"])),
                dict(id="outlook", kpi=[f"{K['yq'][3]:.1f}%", f"{K['year']}中位數"], name="展望風險", month=K["q"], h1=K["h1"], lead=K["lead"], spark=dict(past=K["past"], fan=K["fan"])),
                dict(id="labor", kpi=[f"{J['u']:.2f}%", "失業率"], name="就業", month=J["month"], h1=J["h1"], lead=J["lead"], spark=dict(months=J["months"][-61:], level=J["series"]["level"][-61:], mom=J["series"]["mom"][-61:])),
                dict(id="finance", kpi=[f"{F['stress']:.0f}", "金融壓力"], name="金融與預期", month=F["now"], h1=F["h1"], lead=F["lead"], spark=dict(months=F["s"]["months"][-61:], stress=F["s"]["series"]["stress"][-61:])),
                dict(id="policy", kpi=[f"{B['rate']:.3f}%", "重貼現率"], name="政策利率", month=B["em"], h1=B["h1"], lead=B["lead"], spark=dict(months=B["a"]["months"][-73:], pol=B["a"]["series"]["pol"][-73:], eff=B["a"]["series"]["eff"][-73:])),
                dict(id="inflation", kpi=[f"{s['cpi']:.2f}%", "CPI 年增"], name="通膨", month=I["month"], h1=I["h1"], lead=I["lead"], spark=dict(months=I["months"][-37:], cpi=I["series"]["cpi"][-37:], sticky=I["series"]["sticky"][-37:])),
                dict(id="cycle", name="景氣收縮機率", month=C["month"], h1=C["h1"], lead=C["lead"], spark=dict(months=C["a"]["months"][-73:], pnow=C["a"]["series"]["pnow"][-73:]))],
        more=more(), db=[dict(id=k, **{f: v.get(f) for f in ("name", "org", "freq", "first", "last", "series", "ok", "late", "stale", "error", "checked")}) for k, v in st.items()],
        fail=open("fail.txt").read().split() if os.path.exists("fail.txt") else [],      # 今天計算失敗、沿用舊資料的頁面
        sources_ok=sum(bool(v.get("ok")) and not v.get("stale") for v in st.values()), sources=len(st))
    json.dump(out, open("data/index.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    print(out["headline"]); print(*view, sep="\n")

if __name__ == "__main__": main()
