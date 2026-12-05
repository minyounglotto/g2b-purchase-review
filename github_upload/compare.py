"""구매 사례 정리, 비교 대상 선별(제외 사유 기록), 요약."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass
class Quote:
    model_id: str            # 비교할 물품식별번호
    unit_price: float        # 견적 단가(원)
    qty: float               # 구매 예정 수량
    unit: str | None = None  # 견적 단위
    delivery: str | None = None  # 견적 인도조건 (None이면 비교하지 않음)
    since: pd.Timestamp | None = None  # 이 날짜 이전 사례는 제외


def models_overview(df: pd.DataFrame) -> pd.DataFrame:
    """검색 결과를 모델(물품식별번호)별로 묶어 보여준다."""
    if df.empty:
        return df
    g = df.groupby(["물품식별번호", "물품규격명"], dropna=False)
    out = g.agg(사례수=("납품요구번호", "nunique"), 기관수=("수요기관", "nunique"),
                최저단가=("단가", "min"), 최고단가=("단가", "max"),
                최근납품요구=("납품요구일자", "max")).reset_index()
    return out.sort_values(["사례수", "기관수"], ascending=False, ignore_index=True)


def latest_revision(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """납품요구번호+물품식별번호별로 마지막 변경차수만 남긴다. (남긴 것, 뺀 것)"""
    if df.empty:
        return df, df
    d = df.sort_values("변경차수")
    key = ["납품요구번호", "물품식별번호"]
    is_last = ~d.duplicated(key, keep="last")
    dropped = d[~is_last].copy()
    dropped["제외사유"] = "변경 전 이력 (같은 납품요구의 최종 변경차수만 사용)"
    return d[is_last].copy(), dropped


def classify(df: pd.DataFrame, q: Quote) -> tuple[pd.DataFrame, pd.DataFrame]:
    """비교에 쓸 사례(채택)와 뺀 사례(제외, 사유 포함)로 나눈다."""
    kept, dropped = latest_revision(df)
    reasons = []
    for _, r in kept.iterrows():
        reason = None
        if r["물품식별번호"] != str(q.model_id):
            reason = "다른 모델 (물품식별번호 다름)"
        elif pd.isna(r["수량"]) or r["수량"] <= 0:
            reason = "수량 0 이하 (취소·감액 추정)"
        elif pd.isna(r["단가"]) or r["단가"] <= 0:
            reason = "단가 정보 없음"
        elif q.unit and str(r["단위"]).strip() != q.unit.strip():
            reason = f"단위 다름 ({r['단위']} ↔ 견적 {q.unit})"
        elif q.delivery and str(r["인도조건"]).strip() != q.delivery.strip():
            reason = f"인도조건 다름 ({r['인도조건']} ↔ 견적 {q.delivery})"
        elif q.since is not None and pd.notna(r["납품요구일자"]) and r["납품요구일자"] < q.since:
            reason = "기준 기간 이전 사례"
        reasons.append(reason)
    kept["제외사유"] = reasons
    adopted = kept[kept["제외사유"].isna()].drop(columns="제외사유").copy()
    excluded = pd.concat([kept[kept["제외사유"].notna()], dropped], ignore_index=True)

    notes = []
    for _, r in adopted.iterrows():
        n = []
        if str(r.get("MAS2단계여부")) == "Y":
            n.append("MAS 2단계 경쟁 거쳐 단가가 낮아졌을 수 있음")
        if q.qty and r["수량"] and max(r["수량"], q.qty) / min(r["수량"], q.qty) >= 5:
            n.append("구매 수량 규모 차이 큼")
        notes.append(", ".join(n))
    adopted["참고"] = notes
    return adopted.sort_values("납품요구일자", ascending=False, ignore_index=True), excluded


def summarize(adopted: pd.DataFrame, q: Quote) -> dict:
    """견적과 채택 사례를 비교한 요약. 표본이 작거나 단가가 같으면 판정하지 않는다."""
    n = len(adopted)
    s = {"사례수": n, "기관수": adopted["수요기관"].nunique() if n else 0,
         "견적단가": q.unit_price, "판정": None}
    if n == 0:
        s["판정"] = "비교 가능한 사례 없음"
        return s
    prices = adopted["단가"]
    s.update(최저=prices.min(), 중앙값=prices.median(), 최고=prices.max(),
             단가종류=prices.nunique())
    if s["단가종류"] == 1:
        s["판정"] = f"관측된 단가 모두 동일 ({prices.iloc[0]:,.0f}원)"
    elif n < 3:
        s["판정"] = f"비교 가능 {n}건 - 분포 판단 생략"
    else:
        lower = (prices < q.unit_price).mean()
        s["견적보다낮은사례비율"] = lower
        s["판정"] = f"채택 사례 {n}건 중 {lower:.0%}가 견적보다 낮은 단가"
    s["중앙값대비"] = (q.unit_price / s["중앙값"] - 1) if s.get("중앙값") else None
    return s


def institutions_for_inquiry(adopted: pd.DataFrame, my_region: str | None = None) -> pd.DataFrame:
    """문의 대상 기관 목록 (같은 지역 우선, 최근 구매 우선)."""
    if adopted.empty:
        return adopted
    g = adopted.groupby(["수요기관", "수요기관지역"], dropna=False).agg(
        최근구매=("납품요구일자", "max"), 구매수량=("수량", "sum"),
        납품요구번호=("납품요구번호", "first")).reset_index()
    g["같은지역"] = g["수요기관지역"].fillna("").str.startswith(my_region) if my_region else False
    return g.sort_values(["같은지역", "최근구매"], ascending=[False, False], ignore_index=True)


# ---------------- 같은 규격 대안 모델 비교 ----------------
import re

_DIM = re.compile(r"(\d+(?:\.\d+)?)\s*[×xX*]\s*(\d+(?:\.\d+)?)(?:\s*[×xX*]\s*(\d+(?:\.\d+)?))?\s*(mm|cm|m)?")
_INCH = re.compile(r"(\d+(?:\.\d+)?)\s*(?:인치|\")")
_AREA = re.compile(r"(\d+(?:\.\d+)?)\s*(?:㎡|m²|m2)")   # 공기청정기 사용 면적 등


def spec_of(name: str) -> dict | None:
    """물품규격명에서 크기 규격을 뽑는다. 예: '1600×800×720mm' → 가로 1600, 세로 800 / '86인치' → 86인치."""
    s = str(name or "")
    m = _DIM.search(s)
    if m:
        k = {"cm": 10, "m": 1000}.get(m.group(4), 1)
        w, d = float(m.group(1)) * k, float(m.group(2)) * k
        return {"type": "mm", "a": w, "b": d, "label": f"{w:g}×{d:g}mm"}
    m = _INCH.search(s)
    if m:
        v = float(m.group(1))
        return {"type": "inch", "a": v, "b": None, "label": f"{v:g}인치"}
    m = _AREA.search(s)
    if m:
        v = float(m.group(1))
        return {"type": "area", "a": v, "b": None, "label": f"{v:g}㎡"}
    return None


def spec_keyword(name: str) -> str | None:
    """규격명 검색에 쓸 크기 검색어. 예: '1600×800', '86인치'."""
    sp = spec_of(name)
    if not sp:
        return None
    if sp["type"] == "mm":
        return f"{sp['a']:g}×{sp['b']:g}"
    return f"{sp['a']:g}인치" if sp["type"] == "inch" else f"{sp['a']:g}㎡"


def _same_spec(s1: dict | None, s2: dict | None, tol: float) -> bool:
    if not s1 or not s2 or s1["type"] != s2["type"]:
        return False
    close = lambda x, y: abs(x - y) <= tol * max(x, y)
    if s1["type"] in ("inch", "area"):
        return close(s1["a"], s2["a"])
    return close(s1["a"], s2["a"]) and close(s1["b"], s2["b"])


def plain_words(quote_price: float, median: float, n: int, spec_label: str, kind: str | None,
                min_insts: int, period: str | None = None) -> tuple[str, str]:
    """견적과 대안 모델 중앙값 비교를 쉬운 문장과 품의서 문구로 만든다."""
    diff = quote_price / median - 1
    pct = abs(diff) * 100
    thing = kind or "물품"
    near = "±" in spec_label            # 범위를 넓혀 비교했으면 '같은'이 아니라 '비슷한'
    same, same_k = ("비슷한 크기", "유사 규격") if near else ("같은 크기", "동일 규격")
    who = f"{min_insts}개 이상 기관이 구매한" if min_insts > 1 else "구매 실적이 있는"
    if abs(diff) < 0.01:
        easy = (f"견적 단가({quote_price:,.0f}원)는 {who} {same} {thing}들의 보통 가격"
                f"(중앙값 {median:,.0f}원)과 거의 같아요.")
        memo = f"{who} {same_k}({spec_label}) {thing} {n}개 모델의 단가 중앙값({median:,.0f}원)과 같은 수준임."
    else:
        word = "싸요" if diff < 0 else "비싸요"
        dir_ = "낮은" if diff < 0 else "높은"
        easy = (f"견적 단가({quote_price:,.0f}원)는 {who} {same} {thing}들의 보통 가격"
                f"(중앙값 {median:,.0f}원)보다 약 {pct:.0f}% {word}.")
        memo = (f"{who} {same_k}({spec_label}) {thing} {n}개 모델의 단가 중앙값({median:,.0f}원) "
                f"대비 약 {pct:.0f}% {dir_} 단가임.")
    if period:
        memo += f" (조달청 나라장터쇼핑몰 납품요구 기록, {period} 기준)"
    return easy, memo


def headline(quote_price: float, median: float, n: int, spec_label: str, kind: str | None,
             min_insts: int) -> tuple[str, str, str]:
    """히어로 카드용 짧은 두 줄과 기준 문구."""
    diff = quote_price / median - 1
    thing = kind or "물품"
    same = "비슷한 크기" if "±" in spec_label else "같은 크기"
    line1 = f"{same} {thing} 보통 가격보다"
    if abs(diff) < 0.01:
        line1, line2 = f"{same} {thing} 보통 가격과", "거의 같아요"
    else:
        line2 = f"약 {abs(diff) * 100:.0f}% {'싸요' if diff < 0 else '비싸요'}"
    who = f"{min_insts}개 이상 기관이 산" if min_insts > 1 else "구매 실적이 있는"
    return line1, line2, f"{who} {spec_label} {thing} {n}개 모델 기준"


def alternatives(df: pd.DataFrame, model_id: str, quote_price: float, tol: float = 0.0,
                 min_insts: int = 1, period: str | None = None) -> tuple[pd.DataFrame, dict]:
    """선택 모델과 같은 세부품명·같은 크기 규격인 모델들을 모아 모델별 단가를 비교한다."""
    base = df[df["물품식별번호"] == str(model_id)]
    info = {"규격": None, "모델수": 0, "판정": None}
    if base.empty:
        info["판정"] = "선택 모델 정보 없음"
        return pd.DataFrame(), info
    b = base.iloc[0]
    sp = spec_of(b["물품규격명"])
    if not sp:
        info["판정"] = "크기 정보가 없는 물품이라 같은 크기 다른 모델과는 비교할 수 없어요"
        return pd.DataFrame(), info
    info["규격"] = sp["label"]
    lab = sp["label"] + (f" ±{tol:.0%}" if tol else "")   # 범위를 넓혔으면 문구에도 그대로 적는다

    kept, _ = latest_revision(df)
    kept = kept[(kept["수량"] > 0) & (kept["단가"] > 0)]
    same_kind = kept[kept["세부품명"].fillna("") == (b["세부품명"] or "")] if b["세부품명"] else kept
    names = same_kind.drop_duplicates("물품식별번호")[["물품식별번호", "물품규격명"]]
    ids = [r.물품식별번호 for r in names.itertuples() if _same_spec(sp, spec_of(r.물품규격명), tol)]
    cand = same_kind[same_kind["물품식별번호"].isin(ids)]
    if cand.empty:
        info["판정"] = f"구매 기록에 같은 크기({sp['label']})의 다른 모델이 없어요."
        return pd.DataFrame(), info

    g = cand.groupby("물품식별번호").agg(
        물품규격명=("물품규격명", "first"), 업체명=("업체명", "first"),
        대표단가=("단가", "median"), 최저단가=("단가", "min"), 최고단가=("단가", "max"),
        사례수=("납품요구번호", "nunique"), 기관수=("수요기관", "nunique"),
        최근구매=("납품요구일자", "max"), 우수제품=("우수제품여부", lambda s: "Y" if (s == "Y").any() else ""),
        업체구분=("업체구분", lambda s: s.mode().iloc[0] if not s.mode().empty else None),
        주요인도조건=("인도조건", lambda s: s.mode().iloc[0] if not s.mode().empty else None),
    ).reset_index()
    g["선택모델"] = g["물품식별번호"].eq(str(model_id)).map({True: "◀ 선택", False: ""})
    g["우선구매"] = [priority_label(c, e) for c, e in zip(g["업체구분"], g["우수제품"])]
    info["전체모델수"] = len(g)
    # 구매 기관이 적은 모델은 근거가 약하므로 제외 (선택 모델은 항상 남김)
    g = g[(g["기관수"] >= min_insts) | (g["선택모델"] != "")]
    g["견적대비"] = g["대표단가"] / quote_price - 1 if quote_price else None
    g = g.sort_values("대표단가", ignore_index=True)

    others = g[g["선택모델"] == ""]
    info["모델수"] = len(g)
    info["대안수"] = len(others)
    hidden = info["전체모델수"] - 1 - len(others)
    if len(others) == 0 and hidden > 0:
        info["판정"] = (f"같은 크기({sp['label']}) 다른 모델이 {hidden}개 있지만 모두 {min_insts}곳보다 적은 기관이 산 "
                        f"제품이라 비교에서 뺐어요. '최소 구매기관 수'를 낮추면 볼 수 있어요.")
    elif len(others) == 0:
        info["판정"] = f"구매 기록에 같은 크기({sp['label']})의 다른 모델이 없어요."
    else:
        cheaper = (others["대표단가"] < quote_price).sum()
        info["대안중앙값"] = others["대표단가"].median()
        cond = f", {min_insts}개 이상 기관이 구매" if min_insts > 1 else ""
        info["판정"] = (f"같은 규격({lab}{cond}) 다른 모델 {len(others)}개 중 {cheaper}개가 견적보다 낮은 단가 "
                        f"(대안 모델 중앙값 {info['대안중앙값']:,.0f}원)")
        info["쉬운설명"], info["품의문구"] = plain_words(
            quote_price, info["대안중앙값"], len(others), lab, b["세부품명"], min_insts, period)
        info["헤드1"], info["헤드2"], info["기준"] = headline(
            quote_price, info["대안중앙값"], len(others), lab, b["세부품명"], min_insts)
        sel = g[g["선택모델"] != ""]
        if not sel.empty:
            k = int((others["대표단가"] < sel["대표단가"].iloc[0]).sum())
            info["선택모델위치"] = (f"선택 모델({sel['대표단가'].iloc[0]:,.0f}원)보다 싼 대안 모델은 "
                               f"{len(others)}개 중 {k}개({k / len(others):.0%})")
    return g, info


# ---------------- 기업용: 같은 규격 시장·영업 대상 분석 ----------------
def same_spec_rows(df: pd.DataFrame, model_id: str, tol: float = 0.0) -> tuple[pd.DataFrame, str | None]:
    """선택 모델과 같은 세부품명·같은 크기인 모든 모델의 유효 구매 기록."""
    base = df[df["물품식별번호"] == str(model_id)]
    if base.empty:
        return df.iloc[0:0], None
    b = base.iloc[0]
    sp = spec_of(b["물품규격명"])
    if not sp:
        return df.iloc[0:0], None
    kept, _ = latest_revision(df)
    kept = kept[(kept["수량"] > 0) & (kept["단가"] > 0)]
    if b["세부품명"]:
        kept = kept[kept["세부품명"].fillna("") == b["세부품명"]]
    names = kept.drop_duplicates("물품식별번호")[["물품식별번호", "물품규격명"]]
    ids = [r.물품식별번호 for r in names.itertuples() if _same_spec(sp, spec_of(r.물품규격명), tol)]
    return kept[kept["물품식별번호"].isin(ids)].copy(), sp["label"]


def market_targets(df: pd.DataFrame, model_id: str, tol: float = 0.0) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """같은 규격을 산 기관 순위(영업 대상)와 지역별 수요. 우리 회사 = 선택 모델의 업체."""
    rows, label = same_spec_rows(df, model_id, tol)
    info = {"규격": label}
    if rows.empty:
        return rows, rows, info
    rows["금액"] = rows["금액"].fillna(rows["단가"] * rows["수량"])
    our = rows.loc[rows["물품식별번호"] == str(model_id), "업체명"]
    our_corp = our.iloc[0] if not our.empty else None
    info["우리회사"] = our_corp
    rows["우리회사"] = rows["업체명"] == our_corp
    t = rows.groupby(["수요기관", "수요기관지역"], dropna=False).agg(
        구매건수=("납품요구번호", "nunique"), 구매수량=("수량", "sum"), 구매금액=("금액", "sum"),
        최근구매=("납품요구일자", "max"),
        주요구매업체=("업체명", lambda s: s.mode().iloc[0] if not s.mode().empty else None),
        우리회사구매=("우리회사", "any"),
    ).reset_index()
    t["구분"] = t["우리회사구매"].map({True: "기존 고객", False: "신규 영업 대상"})
    t = t.drop(columns="우리회사구매").sort_values(["구매금액", "구매건수"], ascending=False, ignore_index=True)
    rows["시도"] = rows["수요기관지역"].fillna("미상").astype(str).str.split().str[0]
    region = rows.groupby("시도").agg(구매금액=("금액", "sum"), 구매건수=("납품요구번호", "nunique"),
                                     기관수=("수요기관", "nunique")).sort_values("구매금액", ascending=False)
    total = rows["금액"].sum()
    ours = rows.loc[rows["우리회사"], "금액"].sum()
    info.update(기관수=len(t), 신규대상=int((t["구분"] == "신규 영업 대상").sum()),
                시장규모=total, 우리점유율=(ours / total) if total else 0.0,
                업체수=rows["업체명"].nunique(),
                업체점유=(rows.groupby("업체명")["금액"].sum() / total).sort_values(ascending=False) if total else None)
    return t, region, info


# ---------------- ① 우선구매 표시 ----------------
def priority_label(corp_div: str | None, excellent: str | None) -> str:
    tags = []
    if excellent == "Y":
        tags.append("우수제품")
    if corp_div and "중소" in str(corp_div):
        tags.append("중소기업")
    return " · ".join(tags)


def priority_summary(alts: pd.DataFrame) -> dict:
    if alts.empty:
        return {}
    others = alts[alts["선택모델"] == ""]
    sel = alts[alts["선택모델"] != ""]
    return {"대안수": len(others),
            "중소기업수": int(others["업체구분"].fillna("").str.contains("중소").sum()),
            "우수제품수": int((others["우수제품"] == "Y").sum()),
            "선택우선구매": sel["우선구매"].iloc[0] if not sel.empty else ""}


# ---------------- ③/⑧ 다수공급자계약 2단계 경쟁 할인율 ----------------
def two_step_discount(df: pd.DataFrame, model_id: str, tol: float = 0.0, our_corp: str | None = None) -> dict:
    """같은 규격 MAS 모델에서 2단계 경쟁 건 단가가 일반 납품요구 단가보다 얼마나 낮았는지."""
    rows, label = same_spec_rows(df, model_id, tol)
    out = {"규격": label, "모델수": 0}
    if rows.empty:
        return out
    rows = rows[rows["다수공급자계약여부"] == "Y"]
    out["2단계건수"] = int((rows["MAS2단계여부"] == "Y").sum())
    out["전체건수"] = len(rows)
    per = []
    for pid, g in rows.groupby("물품식별번호"):
        y, n = g[g["MAS2단계여부"] == "Y"]["단가"], g[g["MAS2단계여부"] != "Y"]["단가"]
        if len(y) and len(n):
            per.append({"물품식별번호": pid, "물품규격명": g["물품규격명"].iloc[0], "업체명": g["업체명"].iloc[0],
                        "일반단가": n.median(), "2단계단가": y.median(), "할인율": 1 - y.median() / n.median(),
                        "2단계건수": len(y)})
    t = pd.DataFrame(per)
    if t.empty:
        return out
    t = t.sort_values("2단계건수", ascending=False, ignore_index=True)
    out.update(모델수=len(t), 중앙할인율=t["할인율"].median(), 표=t)
    sel = t[t["물품식별번호"] == str(model_id)]
    if not sel.empty:
        out["선택할인율"] = float(sel["할인율"].iloc[0])
    if our_corp:
        ours = t[t["업체명"] == our_corp]
        comp = t[t["업체명"] != our_corp]
        if not ours.empty:
            out["우리할인율"] = ours["할인율"].median()
        if not comp.empty:
            out["경쟁사할인율"] = comp["할인율"].median()
    return out


# ---------------- ⑥ 가격대별 판매량 ----------------
def _nice_step(span: float, max_bins: int = 12) -> float:
    import math
    raw = span / max_bins if span > 0 else 1
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        if raw <= m * mag:
            return m * mag
    return 10 * mag


def price_bands(df: pd.DataFrame, model_id: str, tol: float = 0.0) -> tuple[pd.DataFrame, dict]:
    """같은 규격 제품의 단가 구간별 판매 수량. 극단값은 양 끝 구간에 합친다."""
    rows, label = same_spec_rows(df, model_id, tol)
    info = {"규격": label}
    if rows.empty:
        return pd.DataFrame(), info
    lo, hi = rows["단가"].quantile(0.05), rows["단가"].quantile(0.95)
    step = _nice_step(hi - lo)
    start = (lo // step) * step
    edges = [start + i * step for i in range(int((hi - start) // step) + 2)]
    clipped = rows["단가"].clip(edges[0], edges[-1] - 1)
    idx = ((clipped - edges[0]) // step).astype(int)
    rows = rows.assign(구간=idx)
    g = rows.groupby("구간").agg(판매수량=("수량", "sum"), 구매건수=("납품요구번호", "nunique")).reindex(
        range(len(edges) - 1), fill_value=0).reset_index()
    fmt = (lambda v: f"{v / 1e4:,.0f}만") if step >= 10000 else (lambda v: f"{v:,.0f}")
    g["가격대"] = [f"{fmt(edges[i])}~{fmt(edges[i] + step)}" for i in g["구간"]]
    sel_price = rows.loc[rows["물품식별번호"] == str(model_id), "단가"].median()
    sel_bin = int((min(max(sel_price, edges[0]), edges[-1] - 1) - edges[0]) // step) if pd.notna(sel_price) else None
    g["우리 제품 가격대"] = [q if i == sel_bin else 0 for i, q in zip(g["구간"], g["판매수량"])]
    g["다른 가격대"] = [0 if i == sel_bin else q for i, q in zip(g["구간"], g["판매수량"])]
    top = g.loc[g["판매수량"].idxmax()]
    total = g["판매수량"].sum()
    info.update(최다가격대=top["가격대"], 최다비중=(top["판매수량"] / total) if total else 0,
                우리가격대=g.loc[g["구간"] == sel_bin, "가격대"].iloc[0] if sel_bin is not None else None,
                우리가격=sel_price)
    return g, info


# ---------------- 상세 조건 필터 ----------------
def detail_filter(df: pd.DataFrame, text: str) -> tuple[pd.DataFrame, str]:
    """상세 조건으로 결과를 좁힌다. 크기 모양이면 같은 크기, 아니면 규격명에 그 말이 들어간 것."""
    t = (text or "").strip()
    if not t or df.empty:
        return df, ""
    sp = spec_of(t)
    if sp:
        names = df.drop_duplicates("물품식별번호")[["물품식별번호", "물품규격명"]]
        ids = [r.물품식별번호 for r in names.itertuples() if _same_spec(sp, spec_of(r.물품규격명), 0.0)]
        return df[df["물품식별번호"].isin(ids)], f"크기 {sp['label']}"
    norm = lambda s: s.astype(str).str.replace(" ", "", regex=False).str.lower()
    key = t.replace(" ", "").lower()
    return df[norm(df["물품규격명"]).str.contains(key, regex=False, na=False)], f"'{t}' 포함"


# ---------------- 검색 결과 정리 ----------------
def keep_relevant(df: pd.DataFrame, query_type: str, word: str) -> pd.DataFrame:
    """품명·세부품명 검색에서 검색어와 상관없는 결과를 뺀다.

    조달청 API는 이름 일부만 맞아도 돌려줘서, '복합기'를 찾으면 '융복합기둥'·'융복합동력계' 같은
    물품까지 섞여 온다. 품명이나 세부품명에 검색어가 실제로 들어간 기록만 남긴다
    (앞에 붙은 '융복합'은 떼고 본다)."""
    if df is None or df.empty:
        return df
    w = (word or "").replace(" ", "")
    if not w:
        return df
    strip = (lambda s: s) if w.startswith("융") else (lambda s: s.removeprefix("융복합"))
    names = lambda c: df[c].fillna("").astype(str).str.replace(" ", "", regex=False).map(strip) if c in df else pd.Series("", index=df.index)
    if query_type in ("품명", "세부품명"):
        ok = names("품명").str.contains(w, regex=False) | names("세부품명").str.contains(w, regex=False)
    elif query_type == "물품규격명(모델)" and not re.search(r"[0-9A-Za-z]", w):
        # 모델 이름 검색으로 넘어온 한글 낱말: 규격명 맨 앞의 물품 이름에 그 말이 있어야 한다
        first = df["물품규격명"].fillna("").astype(str).str.split(",").str[0].str.replace(" ", "", regex=False).map(strip)
        ok = first.str.contains(w, regex=False)
    else:
        return df
    out = df[ok]
    out.attrs.update(df.attrs)
    return out
