"""總覽：把各主題的結論合成一頁。輸出 data/index.json（首頁與 daily-desk 卡片共用）。"""
import datetime as dt, json, re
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

def main():
    I, G, J, D, F, C, K, B, W = (json.load(open(f"data/{k}.json", encoding="utf-8")) for k in ("inflation", "growth", "labor", "gdp", "finance", "cycle", "outlook", "policy", "cpinow"))
    st = json.load(open("db/_status.json", encoding="utf-8")); now = dt.datetime.now(TZ); today = now.strftime("%Y-%m-%d")
    s = {k: v[-1] for k, v in I["series"].items()}; ago = lambda k, n: I["series"][k][-1 - n]
    non, ai, diff = (G["series"][k][-1] for k in ("non", "ai", "diff")); job = J["series"]["mom"][-1]; n_on = sum(x["on"] for x in J["lights"])
    hot = s["sticky"] >= 2.2 or s["wide"] >= 55
    a = ("AI 很熱，其他產業只是溫和回升" if non > .2 and diff < 60 else "景氣擴張已經不只靠 AI" if non > .2 else "景氣靠 AI 撐住，其他產業偏弱" if non < -.2 else "AI 很熱，其他產業接近平均") if ai > 1 else \
        ("AI 降溫，其他產業接手" if non > .2 else "AI 與其他產業都偏弱" if non < -.2 else "景氣接近長期平均")
    b = "通膨壓力已經擴散" if hot else "通膨還沒有傳到慢變的價格" if s["cpi"] > 2 else "通膨溫和"
    gd = f"{D['ql']} GDP 估計年增 {D['est']:.1f}%，上季是 {D['prev']:.1f}%。"
    gd += f"{K['year']}八成機率落在 {K['yq'][1]:.0f}% 到 {K['yq'][5]:.0f}%。"
    view = [gd + f"非 AI 活動指數 {non:+.2f}，AI 指數 {ai:+.2f}。非 AI 細業只有 {diff:.0f}% 在成長。" if diff < 60 else gd + f"非 AI 活動指數 {non:+.2f}，{diff:.0f}% 的非 AI 細業在成長。",
            f"失業率 {J['u']:.2f}%" + (f"，{J['since']} 年以來同月最低" if J["since"] and int(J["month"][:4]) - J["since"] >= 5 else "") + f"。失業給付今年累計年增 {J['ytd']:.0f}%，" + ("增加集中在服務業。" if J["cool"] else "行業之間沒有明顯集中。") + f"警訊燈亮 {n_on} 個。" + (f"但求供倍數降到 {J['job']['v']:.2f}，一年前是 {J['job']['p']:.2f}，徵才正在放慢。" if J["job"]["loose"] else ""),
            f"CPI 年增 {s['cpi']:.2f}%，黏性物價只有 {s['sticky']:.2f}%。漲價廣度是 {s['wide']:.0f}%，一年前是 {ago('wide', 12):.0f}%。" if not hot else f"CPI 年增 {s['cpi']:.2f}%，黏性物價 {s['sticky']:.2f}%，漲價廣度 {s['wide']:.0f}%。"]
    view[2] += f"{int(W['month'][5:])} 月的即時預測是 {W['est']:.1f}%，八成區間 {W['est'] - W['band']:.1f}% 到 {W['est'] + W['band']:.1f}%。"
    rate = "就業已經惡化，我們判斷央行不會再升息。" if n_on >= 2 else "所以我們判斷央行沒有急著連續升息的理由。" if not hot and (job < .3 or diff < 60) else "通膨與景氣都支持央行繼續收緊。" if hot and non > .2 else "通膨偏熱但景氣不強，央行的取捨會變難。" if hot else "景氣轉強而通膨溫和，央行有空間觀察。"
    why = f"漲價範圍{'比一年前大' if s['wide'] - ago('wide', 12) > 3 else '沒有擴大'}，但黏性物價低於 2.2%，經常性薪資只年增 {J['wage']:.1f}%{'，就業動能也不強' if job < .3 else ''}。" if not hot and J["wage"] < 3.5 else ""
    pol = POLICY if today < POLICY["until"] else None
    view.insert(2, f"金融壓力指數 {F['stress']:.0f}，屬於{F['level']}。股市離一年高點 {F['dd']:.0f}%。金融情勢指數兩個月內從 {F['fci2']:+.2f} 變成 {F['fci']:+.2f}（正值代表偏緊）。" + f"一年內景氣開始收縮的機率約 {C['year']:.0f}%，平均是 {C['base_year']:.0f}%。")
    fin = f"金融壓力偏高，也不利於連續升息。" if F["stress"] >= 70 and not hot else ""
    nxt_ = "" if B["stale"] else f"模型估計 {int(B['next'][5:7])} 月理監事會再升半碼的機率約 {B['p'][2]:.0f}%。"
    view.append((pol["text"] if pol else "") + why + fin + rate + f"市場利率比常態多出 {B['add']:.2f} 個百分點，但實質利率只有 {B['real']:.1f}%。" + nxt_)
    view = [re.sub(r"-(?=\d)", "−", t) for t in view]
    try: old = json.load(open("data/index.json", encoding="utf-8")).get("days", [])
    except (OSError, ValueError): old = []
    days = [dict(date=today)] + [d for d in old if d["date"] != today][:29]      # daily-desk 的更新紀錄，留 30 天
    out = dict(updated=now.strftime("%Y-%m-%d %H:%M"), days=days, month=I["month"], headline=f"{a}；{b}", h=[a, b], summary=" ".join(view[:4]), view=view, policy=pol,
        cpi=s["cpi"], trim=s["trim"], sticky=s["sticky"], wide=s["wide"], non=non, non_prev=G["series"]["non"][-7], ai=ai, diff=diff, gdp=D["est"], gdp_q=D["q"], gdp_prev=D["prev"], gdp_lo=D["lo"], gdp_hi=D["hi"], u=J["u"], wage=J["wage"], lights=n_on, stress=F["stress"], stress_level=F["level"], fci=F["fci"], fci_prev=F["fci2"], finance_date=F["date"], risk_lo=K["yq"][1], risk_hi=K["yq"][5], risk_mid=K["yq"][3], risk_year=K["year"], cpi_p2=K["cpi"]["p2"], cpi_now=W["est"], cpi_now_m=W["month"], cpi_now_band=W["band"], rate=B["rate"], rate_eff=B["eff_now"], hike_p=None if B["stale"] else B["p"][2], next_meeting=B["next"], rec_now=C["now"], rec_year=C["year"], growth_month=G["month"],
        topics=[dict(id="growth", name="景氣", month=G["month"], h1=G["h1"], lead=G["lead"], spark=dict(months=G["months"][-37:], ai=G["series"]["ai"][-37:], non=G["series"]["non"][-37:])),
                dict(id="gdp", name="GDP 預估", month=D["q"], h1=D["h1"], lead=D["lead"], spark=dict(months=D["spark"]["months"], gdp=D["spark"]["gdp"])),
                dict(id="outlook", name="展望風險", month=K["q"], h1=K["h1"], lead=K["lead"], spark=dict(past=K["past"], fan=K["fan"])),
                dict(id="labor", name="就業", month=J["month"], h1=J["h1"], lead=J["lead"], spark=dict(months=J["months"][-61:], level=J["series"]["level"][-61:], mom=J["series"]["mom"][-61:])),
                dict(id="finance", name="金融與預期", month=F["now"], h1=F["h1"], lead=F["lead"], spark=dict(months=F["s"]["months"][-61:], stress=F["s"]["series"]["stress"][-61:])),
                dict(id="policy", name="政策利率", month=B["em"], h1=B["h1"], lead=B["lead"], spark=dict(months=B["a"]["months"][-73:], pol=B["a"]["series"]["pol"][-73:], eff=B["a"]["series"]["eff"][-73:])),
                dict(id="inflation", name="通膨", month=I["month"], h1=I["h1"], lead=I["lead"], spark=dict(months=I["months"][-37:], cpi=I["series"]["cpi"][-37:], sticky=I["series"]["sticky"][-37:])),
                dict(id="cycle", name="景氣收縮機率", month=C["month"], h1=C["h1"], lead=C["lead"], spark=dict(months=C["a"]["months"][-73:], pnow=C["a"]["series"]["pnow"][-73:]))],
        more=more(), db=[dict(id=k, **{f: v.get(f) for f in ("name", "org", "freq", "first", "last", "series", "ok", "error", "checked")}) for k, v in st.items()],
        sources_ok=sum(bool(v.get("ok")) for v in st.values()), sources=len(st))
    json.dump(out, open("data/index.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    print(out["headline"]); print(*view, sep="\n")

if __name__ == "__main__": main()
