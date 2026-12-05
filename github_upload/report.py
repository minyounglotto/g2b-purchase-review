"""구매 검토 참고자료(엑셀) 생성."""
from __future__ import annotations

import io
from datetime import date

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ADOPT_COLS = ["납품요구일자", "수요기관", "수요기관지역", "수량", "단위", "단가", "인도조건",
              "업체명", "납품요구번호", "변경차수", "참고"]
EXCL_COLS = ["제외사유", "납품요구일자", "수요기관", "수량", "단위", "단가", "인도조건",
             "납품요구번호", "변경차수"]


MONEY_COLS = {"대표단가", "최저단가", "최고단가", "단가", "금액", "수량", "구매수량", "구매금액", "배정예산"}
PCT_COLS = {"견적대비", "할인율", "점유율"}


def tidy_book(book) -> None:
    """엑셀 보기 좋게: 머리줄 굵게·색, 칸 너비, 금액은 천 단위 쉼표, 비율은 퍼센트."""
    for ws in book.worksheets:
        for cell in ws[1]:
            cell.font = Font(bold=True)
            cell.fill = PatternFill("solid", fgColor="DDEBF7")
        for i, col in enumerate(ws.columns, 1):
            width = max(len(str(c.value or "")) for c in col)
            ws.column_dimensions[get_column_letter(i)].width = min(max(10, width * 1.6), 70)
        for head in ws[1]:
            f = "0.0%" if head.value in PCT_COLS else "#,##0" if head.value in MONEY_COLS else None
            if f:
                for (c,) in ws.iter_rows(min_row=2, min_col=head.column, max_col=head.column):
                    if isinstance(c.value, (int, float)):
                        c.number_format = f


def build_report(model: dict, quote, summary: dict, adopted: pd.DataFrame, excluded: pd.DataFrame,
                 inquiries: pd.DataFrame, opinion: str, period: str,
                 alts: pd.DataFrame | None = None, alt_info: dict | None = None) -> bytes:
    fmt = lambda v: f"{v:,.0f}" if isinstance(v, (int, float)) and pd.notna(v) else (v if v is not None else "-")
    rows = [
        ("작성일", date.today().isoformat()),
        ("검토 물품", f"{model.get('물품규격명')} (물품식별번호 {model.get('물품식별번호')})"),
        ("조회 기간", period),
        ("견적", f"단가 {fmt(quote.unit_price)}원 × {fmt(quote.qty)}{quote.unit or ''} / 인도조건: {quote.delivery or '미지정'}"),
        ("비교 가능 사례", f"{summary['사례수']}건 (기관 {summary['기관수']}곳)"),
        ("과거 단가 범위", f"{fmt(summary.get('최저'))} ~ {fmt(summary.get('최고'))}원 (중앙값 {fmt(summary.get('중앙값'))}원)"
            if summary["사례수"] else "-"),
        ("같은 모델 비교 결과", summary["판정"]),
        ("한눈에 보기", (alt_info or {}).get("쉬운설명") or "-"),
        ("품의서 문구", (alt_info or {}).get("품의문구") or "-"),
        ("같은 규격 대안 모델", (alt_info or {}).get("판정") or "-"),
        ("선택 모델 위치", (alt_info or {}).get("선택모델위치") or "-"),
        ("우선구매", (alt_info or {}).get("우선구매요약") or "-"),
        ("2단계 경쟁 할인", (alt_info or {}).get("2단계요약") or "-"),
        ("제외한 사례", f"{len(excluded)}건 (사유는 '제외사례' 시트 참고)"),
        ("기관 문의", f"{len(inquiries)}건 / 회신 {int((inquiries['상태'] != '미회신').sum()) if len(inquiries) else 0}건"),
        ("담당자 검토 의견", opinion or "(작성 필요)"),
        ("유의사항", "조달청 나라장터쇼핑몰 납품요구 기록 기준의 참고자료입니다. 실제 납품일·최종 지급가격과 다를 수 있으며, "
                  "가격 적정성 판단과 최종 선택은 담당자가 합니다."),
    ]
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        pd.DataFrame(rows, columns=["항목", "내용"]).to_excel(xw, sheet_name="검토요약", index=False)
        alt_cols = ["선택모델", "물품규격명", "업체명", "우선구매", "대표단가", "견적대비", "최저단가", "최고단가",
                    "사례수", "기관수", "최근구매", "우수제품", "주요인도조건", "물품식별번호"]
        (alts if alts is not None else pd.DataFrame()).reindex(columns=alt_cols).to_excel(xw, sheet_name="대안모델비교", index=False)
        adopted.reindex(columns=ADOPT_COLS).to_excel(xw, sheet_name="채택사례", index=False)
        excluded.reindex(columns=EXCL_COLS).to_excel(xw, sheet_name="제외사례", index=False)
        inquiries.to_excel(xw, sheet_name="기관문의", index=False)
        tidy_book(xw.book)
        ws = xw.book["검토요약"]
        for row in ws.iter_rows(min_row=2):
            row[1].alignment = Alignment(wrap_text=True, vertical="top")
    return buf.getvalue()
