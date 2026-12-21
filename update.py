import datetime
import json
import os
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

LAWD_CD = "43113"  # 청주시 흥덕구
RAW_KEY = os.environ.get("MOLIT_API_KEY", "").strip()
NOW = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
UPDATED_AT = NOW.strftime("%Y-%m-%d %H:%M")


def build_service_key(key: str) -> str:
    # 이미 인코딩된 키(%가 포함된 경우)면 그대로 두고, 디코딩 키면 URL 인코딩
    if "%" in key:
        return key
    return urllib.parse.quote(key, safe="")


def fetch_url_with_retry(url: str, retries: int = 3, timeout: int = 60) -> bytes:
    last_err = None
    headers = {"User-Agent": "Mozilla/5.0"}
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except Exception as e:
            last_err = e
            print(f"재시도 {attempt}/{retries} 실패:", e)
            if attempt < retries:
                time.sleep(4 * attempt)
    raise last_err


def fetch_trades_for_ym(ym: str):
    service_key = build_service_key(RAW_KEY)
    query = urllib.parse.urlencode({
        "LAWD_CD": LAWD_CD,
        "DEAL_YMD": ym,
        "numOfRows": 100,
        "pageNo": 1,
    })
    url = (
        "https://apis.data.go.kr/1613000/RTMSDataSvcAptTrade/getRTMSDataSvcAptTrade"
        f"?serviceKey={service_key}&{query}"
    )

    xml_data = fetch_url_with_retry(url)
    root = ET.fromstring(xml_data)

    result_code = root.findtext(".//resultCode", "").strip()
    result_msg = root.findtext(".//resultMsg", "").strip()
    if result_code and result_code not in ("00", "000"):
        raise RuntimeError(f"API 응답 오류 [{result_code}]: {result_msg}")

    items = []
    for item in root.findall(".//item"):
        def text(tag):
            el = item.find(tag)
            return el.text.strip() if el is not None and el.text else ""

        y = text("dealYear") or ym[:4]
        m = (text("dealMonth") or ym[4:6]).zfill(2)
        d = text("dealDay").zfill(2)
        items.append({
            "apt": text("aptNm"),
            "dong": text("umdNm"),
            "area": text("excluUseAr"),
            "floor": text("floor"),
            "price": text("dealAmount"),
            "date": f"{y}.{m}.{d}",
        })
    return items


def fetch_trades():
    if not RAW_KEY:
        print("실거래가 수집 오류: MOLIT_API_KEY가 비어 있습니다.")
        return []

    this_ym = NOW.strftime("%Y%m")
    first_of_month = NOW.replace(day=1)
    prev_ym = (first_of_month - datetime.timedelta(days=1)).strftime("%Y%m")

    combined = []
    for ym in (this_ym, prev_ym):
        try:
            rows = fetch_trades_for_ym(ym)
            print(f"{ym} 수집 건수: {len(rows)}")
            combined.extend(rows)
        except Exception as e:
            print(f"실거래가 수집 오류 ({ym}):", e)

    combined.sort(key=lambda x: x["date"], reverse=True)
    return combined


def fetch_news():
    news_items = []
    query = urllib.parse.quote("청주 흥덕구 부동산 OR 테크노폴리스 아파트")
    url = f"https://news.google.com/rss/search?q={query}&hl=ko&gl=KR&ceid=KR:ko"
    try:
        xml_data = fetch_url_with_retry(url, retries=2, timeout=30)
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
