Python
import datetime
import json
import os
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

LAWD_CD = "43113"  # 청주시 흥덕구 법정동 코드
API_KEY = os.environ.get("MOLIT_API_KEY", "").strip()
NOW = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
UPDATED_AT = NOW.strftime("%Y-%m-%d %H:%M")


def fetch_trades():
    items = []
    if not API_KEY:
        return items

    ym = NOW.strftime("%Y%m")
    params = urllib.parse.urlencode({
        "serviceKey": API_KEY,
        "LAWD_CD": LAWD_CD,
        "DEAL_YMD": ym,
        "numOfRows": 100,
        "pageNo": 1,
    })
    url = f"https://apis.data.go.kr/1613000/RTMSDataSvcAptTrade/getRTMSDataSvcAptTrade?{params}"

    try:
        with urllib.request.urlopen(url, timeout=20) as resp:
            xml_data = resp.read()
        root = ET.fromstring(xml_data)
        for item in root.findall(".//item"):
            def text(tag):
                el = item.find(tag)
                return el.text.strip() if el is not None and el.text else ""

            y, m, d = text("dealYear"), text("dealMonth").zfill(2), text("dealDay").zfill(2)
            items.append({
                "apt": text("aptNm"),
                "dong": text("umdNm"),
                "area": text("excluUseAr"),
                "floor": text("floor"),
                "price": text("dealAmount"),
                "date": f"{y}.{m}.{d}",
            })
        items.sort(key=lambda x: x["date"], reverse=True)
    except Exception as e:
        print("실거래가 수집 오류:", e)
    return items


def fetch_news():
    news_items = []
    query = urllib.parse.quote("청주 흥덕구 부동산 OR 테크노폴리스 아파트")
    url = f"https://news.google.com/rss/search?q={query}&hl=ko&gl=KR&ceid=KR:ko"
    try:
        with urllib.request.urlopen(url, timeout=20) as resp:
            xml_data = resp.read()
        root = ET.fromstring(xml_data)
        for item in root.findall(".//item")[:10]:
            title = item.findtext("title", "").strip()
            link = item.findtext("link", "").strip()
            pub_date = item.findtext("pubDate", "").strip()
            if title and link:
                news_items.append({
                    "title": title,
                    "link": link,
                    "pubDate": pub_date,
                })
    except Exception as e:
        print("뉴스 수집 오류:", e)
    return news_items


def main():
    trades = fetch_trades()
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(
            {"updated_at": UPDATED_AT, "count": len(trades), "items": trades[:50]},
            f,
            ensure_ascii=False,
            indent=2,
        )

    news = fetch_news()
    with open("news.json", "w", encoding="utf-8") as f:
        json.dump(
            {"updated_at": UPDATED_AT, "items": news},
            f,
            ensure_ascii=False,
            indent=2,
        )


if __name__ == "__main__":
    main()
