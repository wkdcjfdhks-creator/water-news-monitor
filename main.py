"""서울시 물관리 뉴스 모니터링 공개 재현판. 기본 실행은 오프라인."""
import argparse
import html
import json
import os
import re
import smtplib
import ssl
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from monitor import sample, select

KST = timezone(timedelta(hours=9))
QUERIES = ("빗물받이", "하천", "침수", "하수관", "배수펌프장")
MIME = "vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def clean(value):
    return html.unescape(re.sub("<[^>]+>", "", value)).strip()


def search(since, until):
    for keyword in QUERIES:
        for start in range(1, 1001, 100):
            params = urlencode(dict(query=keyword, sort="date", start=start, display=100))
            request = Request("https://openapi.naver.com/v1/search/news.json?" + params,
                              headers={"X-Naver-Client-Id": os.environ["NAVER_CLIENT_ID"],
                                       "X-Naver-Client-Secret": os.environ["NAVER_CLIENT_SECRET"]})
            with urlopen(request, timeout=20) as response:
                items = json.load(response)["items"]
            for item in items:
                published = parsedate_to_datetime(item["pubDate"]).astimezone(KST)
                if since < published <= until:
                    yield dict(pubDate=published.isoformat(), keyword=keyword,
                               title=clean(item["title"]), description=clean(item["description"]),
                               originallink=item.get("originallink"), link=item["link"])
            if len(items) < 100 or parsedate_to_datetime(items[-1]["pubDate"]) <= since:
                break
        else:
            raise RuntimeError("검색 한도 도달. 검색 범위를 좁혀 다시 실행하세요.")


def excel(rows, path):
    book = Workbook()
    ws = book.active
    ws.title = "물관리 뉴스"
    ws.append(["보도 시각(KST)", "기사 제목", "검색어", "요약", "원문"])
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="164BDB")
    for row in rows:
        url = row["originallink"] or row["link"]
        ws.append([row["pubDate"][:16].replace("T", " "), row["title"],
                   " · ".join(row["keywords"]), row["description"], url])
        for cell in ws[ws.max_row]:
            cell.data_type = "s"  # 기사 제목을 수식으로 실행하지 않음
        if url.startswith(("https://", "http://")):
            cell.hyperlink = url
            cell.style = "Hyperlink"
    for key, width in zip("ABCDE", [23, 48, 24, 65, 42]):
        ws.column_dimensions[key].width = width
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    book.save(path)


def message(path, count, since, until, address, demo=False):
    msg = EmailMessage()
    msg["From"] = msg["To"] = address
    msg["Subject"] = ("[가상 예시] " if demo else "") + f"물관리 뉴스 {count}건 | {until:%m월 %d일 %H시}"
    msg.set_content(f"조회 기간(KST) {since:%Y-%m-%d %H:%M} ~ {until:%Y-%m-%d %H:%M}\n"
                    f"중복 제거 후 {count}건입니다. 첨부한 엑셀에서 원문을 확인하세요.")
    msg.add_attachment(path.read_bytes(), maintype="application", subtype=MIME, filename=path.name)
    return msg


def run(live=False, send=False):
    if send and not live:
        raise ValueError("발송하려면 --live --send를 함께 지정하세요.")
    out = Path("output")
    out.mkdir(exist_ok=True)
    state = out / "last_run.txt"
    if live:
        until = datetime.now(KST)
        since = (datetime.fromisoformat(state.read_text()) if state.exists()
                 else until - timedelta(hours=24))
        rows = select(search(since, until), since)
    else:
        since = datetime(2026, 7, 1, 7, tzinfo=KST)
        until = since.replace(hour=15)
        rows = select(sample, since)
    path = out / ("news.xlsx" if live else "demo.xlsx")
    excel(rows, path)
    address = os.environ["MAIL_ADDRESS"] if send else "demo@example.org"
    msg = message(path, len(rows), since, until, address, not live)
    if send:
        with smtplib.SMTP_SSL(os.environ["SMTP_HOST"], 465, timeout=30,
                              context=ssl.create_default_context()) as server:
            server.login(address, os.environ["MAIL_PASSWORD"])
            server.send_message(msg)
        temp = state.with_suffix(".tmp")
        temp.write_text(until.isoformat())
        temp.replace(state)
    else:
        path.with_suffix(".eml").write_bytes(msg.as_bytes())
    print(path, len(rows), "발송 완료" if send else "미발송 · 메일 파일 저장")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="실제 네이버 검색")
    parser.add_argument("--send", action="store_true", help="본인 메일로 발송")
    args = parser.parse_args()
    run(args.live, args.send)
