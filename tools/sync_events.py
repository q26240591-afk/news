#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""(주)명랑농원 캘린더 → data.json 일정 자동 갱신.

공개 페이지에 올라가는 화면이라, 일정은 '업무 키워드가 있는 것'만 넣고
개인·건강·금전 관련 단어가 있으면 무조건 뺀다(허용 목록 우선 방식).
같은 제목이 연속된 날짜에 흩어져 있으면 한 건으로 묶는다.

실행 예:
  python3 work/control-tower/tools/sync_events.py --dry-run
  python3 work/control-tower/tools/sync_events.py            # data.json + data.js 갱신
"""
import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
DATA_PATH = os.path.join(BASE, "data.json")
CAL = "vsjr242qc83nannes1d4s50hls@group.calendar.google.com"  # (주)명랑농원
KST = timezone(timedelta(hours=9))

# 이 단어가 들어 있어야 화면에 올린다(업무 성격).
ALLOW = [
    "판로", "출하", "납품", "계약", "지원사업", "공모", "발표", "심사", "교육", "컨설팅",
    "회의", "워크샵", "워크숍", "총회", "행사", "축제", "박람회", "체험", "가공", "농사",
    "수확", "파종", "정식", "비료", "토양", "검정", "마을", "공동체", "사회적경제",
    "6차산업", "친환경", "한살림", "생협", "마트", "로컬푸드", "직거래", "수출", "바우처",
    "인증", "포장", "출고", "주문", "견적", "거래처", "미팅", "방문", "업무", "마감",
    "출장", "세미나", "설명회", "간담회", "정기", "점검", "면접", "채용", "입찰", "정산",
    "떡", "시식", "절임배추", "박스", "비닐", "스토어", "라이브", "촬영",
]
# 하나라도 걸리면 절대 올리지 않는다(개인·건강·금전·신앙).
BLOCK = [
    "피부", "미용", "네일", "병원", "의원", "치과", "한의원", "약국", "검진", "수술",
    "재판", "소송", "법원", "변호", "은행", "이체", "카드", "보험", "연금", "대출",
    "주민", "여권", "면허", "결혼식", "장례", "제사", "생일", "성당", "교회", "예배",
    "기도", "기도회", "심방", "목사", "전도", "선교", "다이어트", "탈모", "치료",
]
# 카테고리 추정(표시용)
CATEGORY = [
    ("지원사업", ["지원사업", "공모", "발표회", "심사", "바우처", "인증"]),
    ("출하", ["출하", "출고", "마감", "포장", "주문", "절임배추", "박스", "정산"]),
    ("판로", ["한살림", "생협", "마트", "로컬푸드", "직거래", "납품", "거래처", "판로"]),
    ("출장", ["출장", "부산", "순천", "목포", "무안", "나주", "서울"]),
    ("마을공동체", ["마을", "공동체", "사회적경제", "워크샵", "워크숍"]),
    ("가공", ["가공", "시식", "떡", "청", "즙"]),
]


def gog_events(date_from, date_to):
    cmd = [
        "gog", "--readonly", "calendar", "events", CAL,
        "--from", date_from, "--to", date_to, "--all-pages",
        "--results-only", "--select", "summary,start,end,description",
    ]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    raw = out.stdout
    # CLI 결과는 봉투에 싸여 오기도 하고 아니기도 하다.
    m = re.search(r"<<<EXTERNAL_UNTRUSTED_CONTENT[^>]*>>>\s*(\{.*\})\s*<<<END_EXTERNAL", raw, re.S)
    if m:
        raw = m.group(1)
    elif raw.lstrip().startswith("{") is False:
        brace = raw.find("{")
        if brace >= 0:
            raw = raw[brace:]
    payload = json.loads(raw)
    data = payload.get("data", payload)
    return data.get("result", [])


def day_of(ev, key):
    v = ev.get(key) or {}
    s = v.get("date") or v.get("dateTime") or ""
    return s[:10], ("date" in v)


def allowed(summary):
    s = summary or ""
    if any(b in s for b in BLOCK):
        return False
    return any(a in s for a in ALLOW)


def categorize(summary):
    for cat, words in CATEGORY:
        if any(w in (summary or "") for w in words):
            return cat
    return "업무"


def merge_consecutive(items):
    """같은 제목 + 하루 이내로 이어지는 일정을 한 건으로 묶는다."""
    out = []
    for ev in sorted(items, key=lambda e: (e["summary"], e["date"])):
        hit = None
        for prev in out:
            if prev["summary"] != ev["summary"]:
                continue
            gap = (datetime.strptime(ev["date"], "%Y-%m-%d") -
                   datetime.strptime(prev["endDate"], "%Y-%m-%d")).days
            if 0 <= gap <= 1:
                hit = prev
                break
        if hit:
            hit["endDate"] = max(hit["endDate"], ev["endDate"])
            hit["allDay"] = hit["allDay"] and ev["allDay"]
            if not hit["start"] and ev["start"]:
                hit["start"] = ev["start"]
            if ev["end"]:
                hit["end"] = ev["end"]
            hit["sources"] += 1
        else:
            out.append(dict(ev))
    return sorted(out, key=lambda e: e["date"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="파일을 쓰지 않고 결과만 보여 준다")
    ap.add_argument("--days", type=int, default=120, help="앞으로 며칠까지 볼지")
    ap.add_argument("--past", type=int, default=3, help="지난 며칠까지 남길지")
    args = ap.parse_args()

    now = datetime.now(KST)
    date_from = (now - timedelta(days=args.past)).strftime("%Y-%m-%dT00:00:00+09:00")
    date_to = (now + timedelta(days=args.days)).strftime("%Y-%m-%dT00:00:00+09:00")

    try:
        raw = gog_events(date_from, date_to)
    except Exception as e:  # noqa: BLE001
        print("!! 캘린더를 읽지 못했습니다:", e)
        return 1

    kept, skipped = [], []
    for ev in raw:
        summary = (ev.get("summary") or "").strip()
        if not summary:
            continue
        d1, all1 = day_of(ev, "start")
        d2, _ = day_of(ev, "end")
        if not d1:
            continue
        if d2 and d2 > d1 and not ev.get("end", {}).get("dateTime"):
            end = (datetime.strptime(d2, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
        else:
            end = d1
        start_hm = (ev.get("start", {}).get("dateTime") or "")[11:16] or None
        end_hm = (ev.get("end", {}).get("dateTime") or "")[11:16] or None
        # 00:00·01:00 슬롯은 실제 시각이 아니라 달력의 자리표시라 시각 없음으로 본다.
        if start_hm in ("00:00", "01:00"):
            start_hm = None
        if end_hm in ("00:00", "01:00", "02:00"):
            end_hm = None
        item = {
            "summary": summary,
            "date": d1,
            "endDate": max(end, d1),
            "allDay": bool(all1 or ev.get("start", {}).get("date")),
            "start": start_hm,
            "end": end_hm,
            "sources": 1,
        }
        if allowed(summary):
            kept.append(item)
        else:
            skipped.append("%s %s" % (d1, summary))

    merged = merge_consecutive(kept)
    for m in merged:
        if m["endDate"] > m["date"]:   # 여러 날에 걸친 일정은 종일로 보고 끝 시각을 지운다
            m["end"] = None
            m["allDay"] = True
    merged.sort(key=lambda e: (e["date"], e["start"] or ""))

    data = json.load(open(DATA_PATH, encoding="utf-8"))
    old = {(e.get("date"), e.get("title")): e for e in data.get("events", [])}
    events = []
    for m in merged:
        prev = old.get((m["date"], m["summary"]))
        events.append({
            "date": m["date"],
            "endDate": m["endDate"],
            "allDay": m["allDay"],
            "start": None if m["allDay"] else m["start"],
            "end": None if m["allDay"] else m["end"],
            "title": m["summary"],
            "category": prev.get("category") if prev else categorize(m["summary"]),
            "note": prev.get("note", "") if prev else "",
            "merged": m["sources"],
        })

    label = now.strftime("%Y-%m-%d %H:%M KST")
    data["events"] = events
    data["meta"]["lastUpdated"] = now.isoformat(timespec="seconds")
    data["meta"]["lastUpdatedLabel"] = label
    data["automation"]["lastUpdatedLabel"] = label

    print("읽은 일정 %d건 → 화면에 올릴 %d건 (묶은 뒤 %d건)" % (len(raw), len(kept), len(events)))
    for e in events:
        print("  + %s~%s %s [%s]" % (e["date"], e["endDate"], e["title"], e["category"]))
    if skipped:
        print("  뺀 일정 %d건 (개인·건강·금전으로 보여 제외)" % len(skipped))
        for s in skipped:
            print("    - " + s)

    if args.dry_run:
        print("\n(dry-run) 파일은 그대로 두었습니다.")
        return 0

    with open(DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    with open(os.path.join(BASE, "data.js"), "w", encoding="utf-8") as f:
        f.write("/* 자동 생성 파일입니다. 고치지 말고 tools/sync_events.py 를 실행하세요. */\n")
        f.write("window.CT_DATA = ")
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write(";\n")
    print("\n갱신 완료:", DATA_PATH)
    return 0


if __name__ == "__main__":
    sys.exit(main())
