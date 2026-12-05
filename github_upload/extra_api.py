"""추가 API(물품목록 · 사전규격 · 혁신제품) 클라이언트.

기존 g2b_api(쇼핑몰 납품요구)와 분리해 두어, 여기서 오류가 나도 기존 기능에는 영향이 없다.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta

import requests

import g2b_api

THNG = "https://apis.data.go.kr/1230000/ao/ThngListInfoService02"
BFSPEC = "https://apis.data.go.kr/1230000/ao/HrcspSsstndrdInfoService"
INNO = "https://api.odcloud.kr/api/15154028/v1/uddi:343426a8-607a-404c-8dd1-b4bbc3ffeee6"


def _safe(text: str, key: str) -> str:
    """오류 문구에 인증키가 섞여 나오지 않게 가린다."""
    return str(text).replace(key, "***") if key else str(text)


def _call(url: str, params: dict, key: str, timeout: int = 20, key_name: str = "serviceKey"):
    """(성공여부, 메시지, items, totalCount, 원문 앞부분)"""
    p = dict(params, **{key_name: key})
    try:
        r = requests.get(url, params=p, timeout=timeout)
    except Exception as e:  # 시간 초과 · 연결 실패
        return False, _safe(f"연결 실패: {type(e).__name__}", key), [], 0, ""
    text = r.text
    if "SERVICE_KEY_IS_NOT_REGISTERED" in text and key_name == "serviceKey":
        return _call(url, params, key, timeout, "ServiceKey")
    if url.startswith("https://api.odcloud.kr"):
        try:
            data = r.json()
        except Exception:
            return False, _safe(f"HTTP {r.status_code}: {text[:200]}", key), [], 0, _safe(text[:300], key)
        items = data.get("data") or []
        ok = r.status_code == 200 and "data" in data
        return ok, _safe(data.get("msg") or f"HTTP {r.status_code}", key), items, int(data.get("totalCount") or 0), ""
    try:
        code, msg, items, total = g2b_api._parse(text)
    except Exception:
        return False, _safe(f"HTTP {r.status_code}: 해석할 수 없는 응답", key), [], 0, _safe(text[:300], key)
    return code in ("00", "0", "INFO-000"), _safe(f"{code} {msg}", key), items, total, ("" if items else _safe(f"HTTP {r.status_code} · " + text[:400], key))


# ---------------- 연결 확인 (개발용) ----------------
def probe(key: str, word: str = "책상") -> list[dict]:
    """새 API 세 가지가 실제로 응답하는지와 응답 칸 이름을 확인한다."""
    now = datetime.now()
    bgn, end = (now - timedelta(days=30)).strftime("%Y%m%d0000"), now.strftime("%Y%m%d2359")
    tests = [
        ("물품목록 · 품명(8단위)", f"{THNG}/getPrdctClsfcNoUnit8Info02",
         {"type": "json", "numOfRows": 3, "pageNo": 1, "prdctClsfcNoNm": word}),
        ("물품목록 · 세부품명(10단위)", f"{THNG}/getPrdctClsfcNoUnit10Info02",
         {"type": "json", "numOfRows": 3, "pageNo": 1, "dtilPrdctClsfcNoNm": word}),
        ("사전규격 · 검색조건 물품", f"{BFSPEC}/getPublicPrcureThngInfoThngPPSSrch",
         {"type": "json", "numOfRows": 3, "pageNo": 1, "inqryDiv": "1", "inqryBgnDt": bgn, "inqryEndDt": end,
          "prdctClsfcNoNm": word}),
        ("사전규격 · 물품 목록", f"{BFSPEC}/getPublicPrcureThngInfoThng",
         {"type": "json", "numOfRows": 3, "pageNo": 1, "inqryDiv": "1", "inqryBgnDt": bgn, "inqryEndDt": end}),
        ("혁신제품 지정 정보", INNO, {"page": 1, "perPage": 2}),
    ]
    out = []
    for name, url, params in tests:
        ok, msg, items, total, raw = _call(url, params, key)
        first = items[0] if items else {}
        out.append({"API": name, "결과": "성공" if ok else "실패", "메시지": msg, "전체건수": total,
                    "응답 칸": ", ".join(first.keys()) if isinstance(first, dict) else "",
                    "첫 행": json.dumps(first, ensure_ascii=False)[:600] if first else raw})
    return out


# ---------------- ② 조달청 정식 이름 추천 ----------------
def suggest_names(key: str, word: str, limit: int = 12) -> list[dict]:
    """검색어가 들어간 조달청 정식 품명(8단위) · 세부품명(10단위)을 찾는다. 실패하면 빈 목록."""
    word = (word or "").strip()
    if not key or len(word) < 1:
        return []
    out = []
    for kind, op, pname, fno, fnm, fds in (
        ("품명", "getPrdctClsfcNoUnit8Info02", "prdctClsfcNoNm", "prdctClsfcNo", "prdctClsfcNoNm",
         "prdctClsfcNoNmDscrpt"),
        ("세부품명", "getPrdctClsfcNoUnit10Info02", "dtilPrdctClsfcNoNm", "dtilPrdctClsfcNo",
         "dtilPrdctClsfcNoNm", "dtilPrdctClsfcNoNmDscrpt")):
        ok, _, items, _, _ = _call(f"{THNG}/{op}", {"type": "json", "numOfRows": 50, "pageNo": 1, pname: word},
                                   key, timeout=15)
        if not ok:
            continue
        for it in items:
            if str(it.get("useYn", "Y")) != "Y" or not it.get(fnm):
                continue
            out.append({"구분": kind, "이름": it[fnm], "번호": it.get(fno, ""), "설명": it.get(fds, "") or ""})
    seen, uniq = set(), []
    for o in out:
        k = (o["구분"], o["이름"])
        if k not in seen:
            seen.add(k)
            uniq.append(o)
    # '융복합기둥'처럼 앞의 '융복합'에 걸려 엉뚱하게 잡힌 이름은 뺀다 (예: 복합기 → 융복합기둥)
    if not word.startswith("융"):
        uniq = [o for o in uniq if word in o["이름"].removeprefix("융복합")]

    def rank(o):
        n = o["이름"]
        tier = (0 if n == word else 1 if n.endswith(word) else 2 if n.startswith(word) else 3)
        return (tier, n.startswith("융복합"), o["구분"] != "품명", len(n))
    return sorted(uniq, key=rank)[:limit]


# ---------------- ① 사전규격 (입찰 전 미리 공개된 구매 계획) ----------------
BF_COLS = {"bfSpecRgstNo": "등록번호", "prdctClsfcNoNm": "사업명", "rlDminsttNm": "수요기관", "orderInsttNm": "발주기관",
           "asignBdgtAmt": "배정예산", "rcptDt": "공개일시", "opninRgstClseDt": "의견마감", "ofclNm": "담당자",
           "ofclTelNo": "연락처", "dlvrDaynum": "납품일수", "specDocFileUrl1": "규격서", "bidNtceNoList": "입찰공고번호"}


def bf_specs(key: str, word: str, days: int = 90):
    """검색어가 들어간 물품 사전규격을 최근 days일 동안 찾는다. (DataFrame, 오류문구 또는 None)"""
    import pandas as pd
    from concurrent.futures import ThreadPoolExecutor

    word = (word or "").strip()
    now = datetime.now()
    windows, end = [], now
    while (now - end).days < days:
        bgn = max(end - timedelta(days=30), now - timedelta(days=days))
        windows.append((bgn, end))
        end = bgn - timedelta(minutes=1)

    def one(w):
        rows, page = [], 1
        while page <= 5:
            ok, msg, items, total, _ = _call(f"{BFSPEC}/getPublicPrcureThngInfoThngPPSSrch",
                                             {"type": "json", "numOfRows": 100, "pageNo": page, "inqryDiv": "1",
                                              "inqryBgnDt": w[0].strftime("%Y%m%d%H%M"),
                                              "inqryEndDt": w[1].strftime("%Y%m%d%H%M"), "prdctClsfcNoNm": word},
                                             key, timeout=30)
            if not ok:
                return rows, msg
            rows += items
            if len(rows) >= total or not items:
                break
            page += 1
        return rows, None

    with ThreadPoolExecutor(max_workers=3) as ex:
        results = list(ex.map(one, windows))
    rows = [r for rs, _ in results for r in rs]
    errs = [e for _, e in results if e]
    df = pd.DataFrame(rows)
    if df.empty:
        return pd.DataFrame(columns=["상태"] + list(BF_COLS.values())), (errs[0] if errs and not rows else None)
    df = df[[c for c in BF_COLS if c in df.columns]].rename(columns=BF_COLS).drop_duplicates("등록번호")
    df["배정예산"] = pd.to_numeric(df.get("배정예산"), errors="coerce")
    df.loc[df["배정예산"] <= 0, "배정예산"] = float("nan")       # 0원 = 예산 미기재
    if "납품일수" in df:
        df["납품일수"] = pd.to_numeric(df["납품일수"], errors="coerce")
        df.loc[df["납품일수"] <= 0, "납품일수"] = float("nan")
    df["공개일시"] = pd.to_datetime(df["공개일시"], errors="coerce")
    df["의견마감"] = pd.to_datetime(df["의견마감"], errors="coerce")
    df["상태"] = df["의견마감"].apply(lambda d: "의견 접수 중" if pd.notna(d) and d >= now else "의견 마감")
    df["입찰공고번호"] = df.get("입찰공고번호", "").fillna("").astype(str).str.strip()
    df.loc[df["입찰공고번호"] != "", "상태"] = "입찰공고 나옴"
    order = {"의견 접수 중": 0, "의견 마감": 1, "입찰공고 나옴": 2}
    df = df.sort_values(["상태", "공개일시"], key=lambda s: s.map(order) if s.name == "상태" else s,
                        ascending=[True, False], ignore_index=True)
    return df[["상태"] + [c for c in BF_COLS.values() if c in df.columns]], (errs[0] if errs else None)


# ---------------- ③ 혁신제품 지정 정보 ----------------
def _inno_rows_api(key: str) -> list[dict]:
    rows, page = [], 1
    while page <= 10:
        ok, msg, items, total, _ = _call(INNO, {"page": page, "perPage": 1000}, key, timeout=30)
        if not ok:
            raise RuntimeError(msg)
        rows += items
        if len(rows) >= total or not items:
            break
        page += 1
    return rows


def _inno_rows_csv(folder) -> list[dict]:
    import csv
    from pathlib import Path
    files = sorted(Path(folder).glob("*혁신장터*지정*.csv"))
    if not files:
        return []
    raw = files[-1].read_bytes()
    for enc in ("utf-8-sig", "cp949"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    return list(csv.DictReader(text.splitlines()))


def innovation_map(key: str | None, folder) -> tuple[dict, str]:
    """{물품식별번호: {'구분','유효종료'}} 와 출처('API'/'CSV 파일'/'없음'). 지금 유효한 지정만 담는다."""
    rows, src = [], "없음"
    if key:
        try:
            rows, src = _inno_rows_api(key), "API"
        except Exception:
            rows = []
    if not rows:
        rows = _inno_rows_csv(folder)
        src = "CSV 파일" if rows else "없음"
    today = datetime.now().strftime("%Y-%m-%d")
    out = {}
    for r in rows:
        if str(r.get("사용여부", "Y")).strip() != "Y":
            continue
        end = str(r.get("유효종료일자", "")).strip()
        if end and end < today:
            continue
        kind = "혁신시제품" if "시제품" in str(r.get("혁신상품구분명", "")) else "혁신제품"
        for pid in str(r.get("상품식별번호목록", "")).split("|"):
            pid = pid.strip()
            if pid:
                out[pid] = {"구분": kind, "유효종료": end}
    return out, src
