#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""컨트롤 타워 data.json 빌더.

원본(사실)만 읽어서 data.json을 만든다.
 - work/price-sheet/2027_docx_rows.json         : 2027년도 공급가·판매가표 (대표님이 고친 docx 파서 결과)
                                                 없으면 work/price-sheet/hwp_tables.json (한글 표 추출본)로 대신한다
 - work/price-sheet/hwp_tables.json             : 고구마 별지 (docx에 없는 부분)
 - downloads/단가표_export.csv                  : 2026-04-24 고구마 단가표 (스마트스토어 export)
사람이 손으로 넣는 값(일정·문서·진행 상황)은 아래 CONTENT에 모아 둔다.
실행: python3 work/control-tower/tools/build_data.py
"""
import argparse
import csv
import json
import os
import re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
OUT = os.path.join(ROOT, "work", "control-tower", "data.json")
HWP_TABLES = os.path.join(ROOT, "work", "price-sheet", "hwp_tables.json")
DOCX_ROWS = os.path.join(ROOT, "work", "price-sheet", "2027_docx_rows.json")
CSV_2026 = os.path.join(ROOT, "downloads", "단가표_export.csv")

PIN_SALT = "myeongnang-kim-2026"
TEMP_PIN = "1234"


def fnv1a32(text: str) -> str:
    """JS 쪽 ctHash()와 같은 값이 나오는 FNV-1a 32bit."""
    h = 0x811C9DC5
    for ch in text:
        h ^= ord(ch)
        h = (h * 0x01000193) & 0xFFFFFFFF
    return format(h, "08x")


def pin_hash(pin: str) -> str:
    return fnv1a32("%s|%s|kim" % (PIN_SALT, pin))


def num(text):
    if text is None:
        return None
    t = str(text).replace(",", "").replace("원", "").strip()
    if not t or not re.fullmatch(r"-?\d+(\.\d+)?", t):
        return None
    v = float(t)
    return int(v) if v == int(v) else round(v, 2)


# ---------------------------------------------------------------- 2027 표
CAT_2027 = {
    "유기농 냉동오디": "원물",
    "유기농 삼오디즙": "즙·가공",
    "수제 오디잼": "청·잼",
    "수제 유기농청": "청·잼",
    "유기농 뽕잎즙": "즙·가공",
    "뽕잎 즉석 된장국": "즙·가공",
    "유기농 양배추즙": "즙·가공",
    "유기농 레드비트즙": "즙·가공",
    "해남 유기농 레드비트": "원물",
    "유기농 골드키위": "키위",
    "유기농 그린키위": "키위",
    "해남 유기농 햇고춧가루": "김치·배추",
    "해남 유기농 절임배추": "김치·배추",
    "전라도식 김치속양념": "김치·배추",
}
NOTE_2027 = {
    "유기농 냉동오디|600g": "택배비 포함",
    "유기농 양배추즙|100ml×30포": "해남미소 26,900원 기준 · 스마트스토어 19,800원",
    "해남 유기농 레드비트|2kg": "정상가 52,900원 · 지금은 할인가",
    "해남 유기농 레드비트|3kg": "정상가 52,900원 · 지금은 할인가",
    "해남 유기농 레드비트|5kg": "정상가 52,900원 · 지금은 할인가",
    "해남 유기농 레드비트|10kg": "정상가 52,900원 · 지금은 할인가",
    "전라도식 김치속양념|4kg (배추 10kg용)": "사진 준비 중",
    "전라도식 김치속양념|7kg (배추 20kg용)": "사진 준비 중",
}


def load_sweetpotato():
    """고구마 별지는 docx에 없어서 한글 원본 표에서 그대로 가져온다."""
    tables = json.load(open(HWP_TABLES, encoding="utf-8"))["tables"]
    items = []
    for t_idx, (title, cat) in enumerate([("해남 유기농 꿀밤고구마", "고구마"), ("해남 황토 호박고구마", "고구마")]):
        table = tables[2 + 2 * t_idx]
        rws = {}
        for c in table["cells"]:
            rws.setdefault(c["row"], {})[c["col"]] = c["text"]
        for r in sorted(rws):
            if r == 0:
                continue
            c = rws[r]
            spec = (c.get(0) or "").strip()
            supply = num(c.get(1))
            sale = num(c.get(2))
            memo = (c.get(3) or "").strip()
            if supply is None or not spec:
                continue
            items.append({
                "name": title,
                "spec": spec,
                "supply": supply,
                "sale": sale,
                "basis": "공급가표 별지",
                "category": cat,
                "note": memo,
                "source": "2027년도 공급가표 · 고구마 별지",
            })
    return items


def load_2027():
    """본표는 대표님이 직접 고친 docx 파서 결과(tools/parse_2027_docx.py)를 먼저 쓴다."""
    if os.path.exists(DOCX_ROWS):
        rows = json.load(open(DOCX_ROWS, encoding="utf-8"))["rows"]
        return [dict(r) for r in rows] + load_sweetpotato()
    return load_2027_hwp()


def load_2027_hwp():
    """docx 파서 결과가 없을 때의 예비 경로: 한글 표 추출본에서 읽는다."""
    tables = json.load(open(HWP_TABLES, encoding="utf-8"))["tables"]
    rows = {}
    for c in tables[0]["cells"]:
        rows.setdefault(c["row"], {})[c["col"]] = c["text"]
    items = []
    current = None  # (품목, 카테고리)
    for r in sorted(rows):
        if r == 0:
            continue
        cells = rows[r]
        name_raw = (cells.get(2) or "").strip()
        if name_raw:
            name_raw = name_raw.replace("\n", " ")
            name_raw = re.sub(r"\s*\(.*?\)\s*", " ", name_raw).strip()
            current = name_raw
        if current is None:
            continue
        spec = (cells.get(3) or "").strip().replace("\n", " ")
        supply = num(cells.get(4))
        sale = num(cells.get(5))
        basis = (cells.get(6) or "").strip()
        if supply is None:
            continue
        items.append({
            "name": current,
            "spec": spec,
            "supply": supply,
            "sale": sale,
            "basis": basis,
            "category": CAT_2027.get(current, "기타"),
            "note": NOTE_2027.get("%s|%s" % (current, spec), ""),
            "source": "2027년도 공급가표 (2026-12-10)",
        })
    return items + load_sweetpotato()


# ------------------------------------------------------- 2026 고구마 단가표
def load_2026():
    with open(CSV_2026, encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    out = []
    name = ""
    for row in rows[2:]:
        if len(row) < 11:
            continue
        if row[1].strip():
            name = row[1].strip()
        if not name:
            continue
        supply = num(row[3])
        sale = num(row[10])
        if supply is None:
            continue
        m = re.match(r"(.*?)(특상|중|대|한입)(\d+)kg$", name)
        if m:
            base, size, kg = m.group(1), m.group(2), m.group(3)
            spec = "%s %skg" % (size, kg)
        else:
            base, spec = name, ""
        out.append({
            "name": base,
            "spec": spec,
            "supply": supply,
            "sale": sale,
            "basis": "2026-04-24 단가표",
            "category": "고구마",
            "note": "" if sale else "판매가 미정",
            "source": "downloads/단가표_export.csv (2026-04-24)",
        })
    return out


# --------------------------------------------------------------- 손으로 쓰는 값
CONTENT = {
    "meta": {
        "siteTitle": "명랑농원 김대리 | 천미해 컨트롤 타워",
        "brandMain": "명랑농원 김대리",
        "brandSub": "천미해 컨트롤 타워",
        "ownerName": "천미해",
        "ownerRole": "㈜명랑농원 이사 · 명랑주식회사 각자대표",
        "assistantName": "김대리",
        "greeting": "천대표님, 오늘도 땅끝에서 안녕하세요.",
        "intro": "일정·문서·단가를 한 화면에 모았어요. 김대리가 매일 아침 새로 채워 드립니다.",
        "lastUpdated": "2026-12-11T20:55:00+09:00",
        "lastUpdatedLabel": "2026-12-11 20:55 KST",
        "pin": {
            "hash": pin_hash(TEMP_PIN),
            "salt": PIN_SALT,
            "temporary": True,
            "hint": "지금은 임시 4자리 번호로 열려 있어요. 설정에서 언제든 바꿀 수 있습니다.",
        },
        "visibilityNote": "화면은 PIN으로 잠그지만, 무료 GitHub Pages 저장소는 소스가 공개됩니다. 그래서 개인 일정·건강 기록·금전 자료·계정 정보는 처음부터 담지 않았습니다.",
    },
    "events": [
        {"date": "2026-12-11", "endDate": "2026-12-11", "allDay": False, "start": "15:00", "end": "16:00",
         "title": "6차산업 3시 순천", "category": "판로·사업", "note": ""},
        {"date": "2026-12-12", "endDate": "2026-12-12", "allDay": True, "start": None, "end": None,
         "title": "뽕잎떡 맡기기", "category": "가공·시식",
         "note": "삶은 뽕잎 240g · 찰현미 770g · 메밀가루 330g · 멥쌀 2,110g → 3.2kg 두 되"},
        {"date": "2026-12-13", "endDate": "2026-12-13", "allDay": False, "start": "16:00", "end": "17:00",
         "title": "사회적경제기업 4시 울돌소리 호텔", "category": "네트워킹", "note": ""},
        {"date": "2026-12-14", "endDate": "2026-12-16", "allDay": False, "start": "06:50", "end": None,
         "title": "친환경연합회 2박3일 부산", "category": "출장",
         "note": "06:10 고당리에서 픽업 → 06:50 해남광장 모임. 캘린더에는 3건으로 나뉘어 있어 한 건으로 묶어 보여 드려요."},
        {"date": "2026-12-15", "endDate": "2026-12-15", "allDay": False, "start": "08:00", "end": "09:00",
         "title": "포장사업 발표회", "category": "지원사업", "note": ""},
        {"date": "2026-12-18", "endDate": "2026-12-18", "allDay": False, "start": None, "end": None,
         "title": "한살림 월례회", "category": "판로",
         "note": "캘린더에 00:00으로 잡혀 있어 실제 시각은 확인이 필요해요."},
        {"date": "2026-12-18", "endDate": "2026-12-19", "allDay": True, "start": None, "end": None,
         "title": "마을공동체 1박2일 워크샵 (현산)", "category": "마을공동체", "note": ""},
        {"date": "2026-12-18", "endDate": "2026-12-18", "allDay": False, "start": "08:00", "end": "09:00",
         "title": "절임배추 마감", "category": "출하", "note": ""},
    ],
    "projects": [
        {"name": "여성기업확인서 (명랑주식회사)", "status": "서류 준비", "tone": "active", "progress": 40,
         "next": "법인등기부등본·주주명부 사진 확인 → smpp.go.kr 신청", "when": "이번 달"},
        {"name": "모두의 상생 프로젝트 (담채원 백김치 수출)", "status": "협의 대기", "tone": "wait", "progress": 55,
         "next": "담채원과 주관사업자·대표 시·도 확정", "when": "2027년 사업"},
        {"name": "설 명절 꾸러미 (오디청·키위청 250ml)", "status": "샘플 대기", "tone": "wait", "progress": 35,
         "next": "경진기업 유리병 3종 샘플 도착 후 최종 선택", "when": "설 전"},
        {"name": "2027년 공급가·판매가표", "status": "확인 대기", "tone": "review", "progress": 90,
         "next": "12/11 최신본 반영 완료 → 된장국 판매가 인상·김치속양념 사진·부가세 문구 확인", "when": "완료 임박"},
        {"name": "뽕잎메밀현미가래떡 시식 배치", "status": "진행 중", "tone": "active", "progress": 60,
         "next": "12/12 방앗간 맡기기 → 시식 평가", "when": "12/12"},
        {"name": "2027 K-디저트·떡 자격증", "status": "구상", "tone": "idea", "progress": 10,
         "next": "떡제조기능사 일정·학원 알아보기", "when": "2027년 초"},
    ],
    "driveDocs": [
        {"name": "명랑농원 상품단가표", "type": "Google 스프레드시트", "modified": "2026-10-24",
         "desc": "스마트스토어 판매가·마진 계산 기준표",
         "url": "https://docs.google.com/spreadsheets/d/10vr8e9pn_tsNv1vCe192wgAHdjZPefJS-rh3ECApoeQ/edit"},
        {"name": "지역형 예비사회적기업 지정신청서 — 명랑주식회사(농업회사법인)", "type": "PDF", "modified": "2021-07-31",
         "desc": "2021년 지정 신청 자료 · 여성기업·사회적기업 서류 참고용",
         "url": "https://drive.google.com/file/d/1shBS9pd_toZCahA6DyB1ECFoOZleZDg9/view"},
        {"name": "중기부 광주·전남청 수출바우처사업 신청서 — 명랑농원", "type": "PDF", "modified": "2021-07-31",
         "desc": "수출바우처 신청서 · 담채원 수출 사업계획서 참고용",
         "url": "https://drive.google.com/file/d/1Lt-EjXV4h7nTKvtGvN_BVzqrKffH3hjr/view"},
        {"name": "대산농촌재단 수료증", "type": "PDF", "modified": "2021-08-01",
         "desc": "농촌 경영 교육 수료 기록",
         "url": "https://drive.google.com/file/d/1J3Wmvkp0X-BQNdgZrCKLEv6igaiWW5wg/view"},
    ],
    "localDocs": [
        {"name": "2027년도 명랑농원 공급가 및 판매가", "status": "완성", "updated": "2026-12-10", "kind": "한글 HWP",
         "path": "documents/명랑농원-공급가표/2027년도_명랑농원_공급가_및_판매가.hwp",
         "preview": "documents/명랑농원-공급가표/2027년도_명랑농원_공급가_및_판매가_preview.pdf",
         "desc": "4쪽 · 가공·키위·채소 26행 + 고구마 별지 30행, PDF 미리보기 포함"},
        {"name": "모두의 상생 사업계획서 (명랑농원 주관)", "status": "초안", "updated": "2026-12-09", "kind": "한글 HWP",
         "path": "documents/모두의상생-사업계획서-초안/모두의상생-사업계획서-초안(명랑농원-담채원).hwp",
         "preview": "documents/모두의상생-사업계획서-초안/preview.pdf",
         "desc": "2027~2029 3년 계획 · [확인 필요] 항목 남음"},
        {"name": "모두의 상생 사업계획서 (담채원 주관)", "status": "초안", "updated": "2026-12-09", "kind": "한글 HWP",
         "path": "documents/모두의상생-사업계획서-담채원주관/명랑농원_모두의상생_사업계획서_담채원주관_초안_20261209.hwp",
         "preview": "documents/모두의상생-사업계획서-담채원주관/preview.pdf",
         "desc": "담채원이 주관하는 경우의 3년 계획 초안"},
        {"name": "명랑농원 회사소개서", "status": "완성", "updated": "2026-12-01", "kind": "한글 HWPX",
         "path": "documents/myeongnang-company-profile/명랑농원_회사소개서_20261201.hwpx",
         "preview": "documents/myeongnang-company-profile/명랑농원_회사소개서_20261201.pdf",
         "desc": "멘토링·거래처 제안용"},
        {"name": "명랑농원 연혁", "status": "완성", "updated": "2026-12-07", "kind": "한글 HWPX",
         "path": "documents/myeongnang-history/명랑농원_연혁_20261207.hwpx",
         "preview": "documents/myeongnang-history/명랑농원_연혁_20261207.pdf",
         "desc": "1987년부터 3대 이야기"},
        {"name": "명랑농원 A4 홍보물", "status": "완성", "updated": "2026-12-01", "kind": "PDF",
         "path": "downloads/myeongnang-flyer-a4.pdf", "preview": "downloads/myeongnang-flyer-a4.png",
         "desc": "거래처·관공서 제출용 한 장 홍보물"},
        {"name": "여성기업확인서 신청 서류", "status": "준비 중", "updated": "2026-12-10", "kind": "준비 중", "path": None, "preview": None,
         "desc": "법인등기부등본 · 주주명부 · 세무사 날인 서류 · 신청기업현황서"},
        {"name": "설 꾸러미 포장 구성", "status": "준비 중", "updated": "2026-12-10", "kind": "준비 중", "path": None, "preview": None,
         "desc": "250ml 유리병 3종 샘플 대기 · 단상자·수축필름 미정"},
    ],
    "pricePolicy": {
        "rules": [
            {"label": "공급가 기준", "value": "무료배송 기준 (냉동오디 등 택배 포함)"},
            {"label": "골드참다래", "value": "공급 80% (판매가에서 20%)"},
            {"label": "그 밖의 품목", "value": "공급 85% (판매가에서 15%)"},
            {"label": "양배추즙", "value": "해남미소 26,900원 · 우리 판매가 19,800원"},
            {"label": "뽕잎 된장국", "value": "판매가 23,300원 · 인상 검토 중"},
        ],
        "pending": [
            "부가세 별도·적용일 문구 확정",
            "뽕잎 즉석 된장국 판매가 인상 검토 (지금 23,300원 · 공급 18,200원)",
            "전라도식 김치속양념 사진 추가",
            "삼오디즙 공급가가 '미지정 15%' 기준보다 높게 잡힘 (실속형 42,610원 · 선물세트 45,840원) — 의도한 인상인지 확인",
            "스마트스토어에 없는 고구마 6개 옵션(특상 3·10kg, 중 3·10kg, 한입 2·3kg) 처리",
        ],
    },
    "automation": {
        "lastUpdatedLabel": "2026-12-11 20:55 KST",
        "nextRunLabel": "2026-12-12 05:10 KST · 아침 브리핑 직후",
        "cadence": "하루 1회(아침) 자동 + 필요할 때 수동",
        "sources": [
            {"name": "(주)명랑농원 구글 캘린더", "status": "connected", "detail": "오늘 기준 업무 일정 읽기·반영 확인"},
            {"name": "구글 드라이브", "status": "connected", "detail": "상품단가표·2021년 사업 자료 확인"},
            {"name": "GitHub 계정", "status": "pending", "detail": "저장소 만들기·Pages 켜기 권한이 없어 대표님 손이 필요해요"},
            {"name": "자동 갱신", "status": "planned", "detail": "data.json 갱신 → push → Pages 반영 (허락 받으면 켭니다)"},
        ],
        "steps": [
            "(주)명랑농원 캘린더에서 업무·판로·출하 일정만 골라 읽어요.",
            "드라이브 문서의 최근 수정일과 새로 올라온 파일을 확인해요.",
            "개인 일정·건강·금전·계정 정보는 빼고 data.json만 새로 씁니다.",
            "data.json을 저장소에 올리면 GitHub Pages가 1~2분 안에 새 화면으로 바꿔 줍니다.",
        ],
        "excluded": ["개인 일정과 가족사", "건강·의료 기록", "금전·법률 관련 기록", "계정·비밀번호 정보"],
    },
}


def main():
    ap = argparse.ArgumentParser(description="컨트롤 타워 data.json 빌더")
    ap.add_argument("--pin", help="새 4자리 PIN (바꿀 때만)")
    ap.add_argument("--updated", help="마지막 갱신 시각 ISO (예: 2026-12-12T05:10:00+09:00)")
    ap.add_argument("--label", help="마지막 갱신 표시 문구 (예: 2026-12-12 05:10 KST)")
    ap.add_argument("--reset-events", action="store_true", help="기존 data.json의 일정을 버리고 기본값으로 되돌린다")
    args = ap.parse_args()

    meta = dict(CONTENT["meta"])
    pin = dict(meta["pin"])
    if args.pin:
        if not re.fullmatch(r"\d{4}", args.pin):
            raise SystemExit("--pin 은 숫자 4자리여야 합니다.")
        pin = {
            "hash": pin_hash(args.pin),
            "salt": PIN_SALT,
            "temporary": False,
            "hint": "대표님이 정한 4자리 번호로 열립니다. 설정에서 또 바꿀 수 있어요.",
        }
    meta["pin"] = pin
    if args.updated:
        meta["lastUpdated"] = args.updated
    if args.label:
        meta["lastUpdatedLabel"] = args.label

    automation = dict(CONTENT["automation"])
    if meta["lastUpdatedLabel"]:
        automation["lastUpdatedLabel"] = meta["lastUpdatedLabel"]

    # 이미 갱신된 일정(sync_events.py 결과)을 덮어쓰지 않는다.
    existing = {}
    if os.path.exists(OUT):
        try:
            existing = json.load(open(OUT, encoding="utf-8"))
        except Exception:  # noqa: BLE001
            existing = {}
    events = CONTENT["events"]
    if not args.reset_events and existing.get("events"):
        events = existing["events"]

    products_2027 = load_2027()
    products_2026 = load_2026()
    data = {
        "schemaVersion": "1.0",
        "meta": meta,
        "events": events,
        "projects": CONTENT["projects"],
        "driveDocs": CONTENT["driveDocs"],
        "localDocs": CONTENT["localDocs"],
        "pricePolicy": CONTENT["pricePolicy"],
        "automation": automation,
        "products2027": products_2027,
        "products2026": products_2026,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")

    # file:// 로 바로 열어 볼 때 fetch가 막히므로 같은 내용을 data.js로도 둔다.
    js_out = os.path.join(os.path.dirname(OUT), "data.js")
    with open(js_out, "w", encoding="utf-8") as f:
        f.write("/* 자동 생성 파일입니다. 고치지 말고 tools/build_data.py 를 실행하세요. */\n")
        f.write("window.CT_DATA = ")
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write(";\n")

    print("wrote %s (+ data.js)" % OUT)
    print("  2027 rows: %d (distinct products: %d)" % (len(products_2027), len({p["name"] for p in products_2027})))
    print("  2026 rows: %d" % len(products_2026))
    print("  temp pin hash: %s" % pin_hash(TEMP_PIN))
    print("  categories:", sorted({p["category"] for p in products_2027}))


if __name__ == "__main__":
    main()
