"""공개용 데모. 외부 통신 없이 가상 기사만 처리한다."""
import csv
import re
from datetime import datetime
from pathlib import Path

# 실제 API 응답 대신 사용하는 테스트 데이터
def item(time, title, keyword, summary, slug):
    return dict(pubDate="2026-07-01T"+time+":00+09:00", title=title,
                keyword=keyword, description=summary,
                originallink="https://example.org/"+slug, link="")

sample = [
    item("08:05","[가상] 빗물받이 관리 미흡 지적","빗물받이","주민들이 장마 전 점검을 요청했다.","drain"),
    item("08:05","[가상] 빗물받이 관리 미흡 지적","점검","주민들이 장마 전 점검을 요청했다.","drain"),
    item("08:20","[가상] 영업이익 배수 비교","배수","기업가치 평가 방법을 소개했다.","finance"),
    item("08:40","[가상] 배수펌프장 점검 결과 발표","배수","침수 취약 지역의 설비를 확인했다.","pump"),
    item("07:40","[가상] 하천 수위 관측","하천","새벽 수위에 큰 변화가 없었다.","river"),
    item("09:10","[가상] 빗물받이 민원 후속 조치","민원","점검 요청을 받은 구간의 정비 계획이 나왔다.","followup"),
]

def select(items, since):
    unique = {}
    for row in items:
        if datetime.fromisoformat(row["pubDate"]) <= since:
            continue
        text = row["title"] + " " + row["description"]
        if not re.search(r"빗물|하천|침수|하수관|배수로|배수관|배수펌프장", text):
            continue
        key = row.get("originallink") or row.get("link") or row["title"]
        if key not in unique:
            unique[key] = dict(row, keywords=[])
        if row["keyword"] not in unique[key]["keywords"]:
            unique[key]["keywords"].append(row["keyword"])
    return sorted(unique.values(), key=lambda r: datetime.fromisoformat(r["pubDate"]), reverse=True)

if __name__ == "__main__":
    result = select(sample, datetime.fromisoformat("2026-07-01T08:00:00+09:00"))
    assert [r["originallink"].split("/")[-1] for r in result] == ["followup","pump","drain"]
    assert result[-1]["keywords"] == ["빗물받이","점검"]
    with Path(__file__).with_name("sample.csv").open("w", newline="", encoding="utf-8-sig") as out:
        writer = csv.writer(out)
        writer.writerow(["보도 시각(KST)","기사 제목","검색어","요약","예시 주소"])
        for r in result:
            writer.writerow([r["pubDate"][11:16], r["title"], " · ".join(r["keywords"]),
                             r["description"], r["originallink"] or r["link"]])
    print(len(result))
