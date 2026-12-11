#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2027년 공급가·판매가표 docx → 정규화된 행 JSON.

대표님이 직접 고친 워드 원본(`2027 명랑농원_공급가_판매가*.docx`)에서
품목·규격·공급가·판매가·비고를 뽑아 `work/price-sheet/2027_docx_rows.json` 으로 저장한다.
`tools/build_data.py` 가 이 JSON을 읽어 data.json 의 products2027 을 만든다.

원본 표는 3열 × 5행이고, 한 칸에 품목 1개가 "N. 품목명 / 규격: 공급 …원 / 판매 …원" 형태로 들어 있다.

실행:
  python3 work/control-tower/tools/parse_2027_docx.py                 # 최신 docx 자동 찾기
  python3 work/control-tower/tools/parse_2027_docx.py --docx 경로.docx
"""
import argparse
import glob
import json
import os
import re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
OUT = os.path.join(ROOT, "work", "price-sheet", "2027_docx_rows.json")

# 품목 → 화면 분류
CAT = {
    "유기농 냉동오디": "원물",
    "유기농 삼오디즙 실속형": "즙·가공",
    "유기농 삼오디즙 선물세트": "즙·가공",
    "수제 오디잼": "청·잼",
    "수제 유기농청": "청·잼",  # 이름에서 '(오디청·참다래청)' 은 뺀다
    "유기농 뽕잎즙": "즙·가공",
    "뽕잎 즉석 된장국": "즙·가공",
    "유기농 양배추즙": "즙·가공",
    "유기농 레드비트즙": "즙·가공",
    "해남 유기농 레드비트": "원물",
    "유기농 그린참다래": "키위",
    "해남 유기농 햇고춧가루": "김치·배추",
    "해남 유기농 절임배추": "김치·배추",
    "전라도식 김치속양념": "김치·배추",
    "유기농 골드참다래": "키위",
}

SRC = "2027년도 공급가표 (2026-12-11 docx)"

RE_PAIR = re.compile(r"^(?P<spec>[^:]+?)\s*:\s*공급\s*(?P<supply>[\d,]+)\s*원\s*/\s*판매\s*(?P<sale>[\d,]+)\s*원")
RE_SUPPLY_ONLY = re.compile(r"^(?P<spec>가공용\s*[^:]+?)\s+공급가\s*(?P<supply>[\d,]+)\s*원")
RE_NUMBERED = re.compile(r"^(\d+)\.\s*(.+)$")

# 괄호 안 내용 처리: 이름에 남길 것 / 비고로 옮길 것 / 버릴 것
KEEP_PARENS = {"실속형", "선물세트"}
NOTE_PARENS = {"택배포함": "택배비 포함", "해주네": "해주네"}
DROP_PARENS = {"오디청·참다래청"}


def num(s):
    return int(str(s).replace(",", "").strip())


def clean_name(raw):
    """'1. 유기농 냉동오디 (택배포함)' → ('유기농 냉동오디', ['택배비 포함'])"""
    extra = []
    name = re.sub(r"\s+", " ", raw).strip()

    def take(m):
        inner = m.group(1).strip()
        if inner in KEEP_PARENS:
            return " " + inner
        if inner in NOTE_PARENS:
            extra.append(NOTE_PARENS[inner])
        elif inner not in DROP_PARENS:
            extra.append(inner)
        return ""

    name = re.sub(r"\s*\(([^)]*)\)", take, name)
    return re.sub(r"\s+", " ", name).strip(), extra


def norm_spec(spec):
    spec = re.sub(r"\s+", " ", spec).strip()
    spec = re.sub(r"\s*\(", " (", spec)          # 2kg(20개) → 2kg (20개)
    spec = spec.replace("(배추", "(배추")
    return spec


def basis_for(supply, sale):
    """표 머리말의 기준(골드참다래 20% · 그 밖 15%)과 정확히 맞을 때만 적는다."""
    if not sale:
        return ""
    ratio = supply / sale
    for pct in (20, 15):
        if abs(ratio - (100 - pct) / 100) < 0.0005:
            return "공급 %d%%" % (100 - pct)
    return ""


def parse(docx_path):
    import docx  # python-docx

    doc = docx.Document(docx_path)
    header = " ".join(p.text.strip() for p in doc.paragraphs if p.text.strip())
    rows = []
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                current = None
                notes = []
                for para in cell.paragraphs:
                    text = para.text.strip()
                    if not text:
                        continue
                    m = RE_NUMBERED.match(text)
                    if m:
                        name, extra = clean_name(m.group(2))
                        current = {"name": name, "notes": list(extra)}
                        notes = current["notes"]
                        continue
                    if current is None:
                        continue
                    mp = RE_PAIR.match(text)
                    if mp:
                        supply, sale = num(mp.group("supply")), num(mp.group("sale"))
                        rows.append({
                            "name": current["name"],
                            "spec": norm_spec(mp.group("spec")),
                            "supply": supply,
                            "sale": sale,
                            "basis": basis_for(supply, sale),
                            "category": CAT.get(current["name"], "기타"),
                            "note": " · ".join(notes),
                            "source": SRC,
                        })
                        continue
                    ms = RE_SUPPLY_ONLY.match(text)
                    if ms:
                        rows.append({
                            "name": current["name"],
                            "spec": norm_spec(ms.group("spec")),
                            "supply": num(ms.group("supply")),
                            "sale": None,
                            "basis": "",
                            "category": CAT.get(current["name"], "기타"),
                            "note": " · ".join(notes + ["판매가 미정"]),
                            "source": SRC,
                        })
                        continue
                    if text.startswith("※") or text == "사진 추가 필요":
                        notes.append(text.lstrip("※ ").strip() if text.startswith("※") else text)
                        continue
    return header, rows


def main():
    ap = argparse.ArgumentParser(description="2027 공급가표 docx 파서")
    ap.add_argument("--docx", help="원본 docx 경로 (없으면 attachments/에서 가장 최근 파일)")
    ap.add_argument("--out", default=OUT, help="출력 JSON 경로")
    args = ap.parse_args()

    path = args.docx
    if not path:
        cands = glob.glob(os.path.join(ROOT, "attachments", "*", "*공급가_판매가*.docx"))
        if not cands:
            raise SystemExit("docx를 찾지 못했습니다. --docx 로 지정해 주세요.")
        path = max(cands, key=os.path.getmtime)
    header, rows = parse(path)

    payload = {
        "sourceFile": os.path.relpath(path, ROOT),
        "header": header,
        "rows": rows,
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")

    names = []
    for r in rows:
        if r["name"] not in names:
            names.append(r["name"])
    print("read %s" % os.path.relpath(path, ROOT))
    print("  머리말:", header)
    print("  rows: %d · 품목: %d종" % (len(rows), len(names)))
    for n in names:
        cnt = sum(1 for r in rows if r["name"] == n)
        print("    - %s (%d행)" % (n, cnt))
    print("wrote", os.path.relpath(args.out, ROOT))


if __name__ == "__main__":
    main()
