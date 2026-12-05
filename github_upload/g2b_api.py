"""조달청_나라장터쇼핑몰 품목정보 서비스 - 특정품목조달내역 목록 조회 클라이언트.

참고: 조달청_OpenAPI참고자료_조달청_나라장터쇼핑몰품목정보서비스_1.3.docx
"""
from __future__ import annotations

import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import xml.etree.ElementTree as ET
from datetime import date, timedelta

import pandas as pd
import requests

BASE_URL = "https://apis.data.go.kr/1230000/at/ShoppingMallPrdctInfoService"
OPERATION = "getSpcifyPrdlstPrcureInfoList"

# 조회물품구분(inqryPrdctDiv)별 검색어 파라미터
QUERY_TYPES = {
    "품명": ("1", "prdctClsfcNoNm"),
    "세부품명": ("2", "dtilPrdctClsfcNoNm"),
    "물품규격명(모델)": ("3", "prdctIdntNoNm"),
    "물품식별번호": ("3", "prdctIdntNo"),
}

# 응답 필드 → 화면용 한글 이름
FIELD_NAMES = {
    "prcrmntDivNm": "조달구분",
    "cntrctDivNm": "계약구분",
    "cntrctDlvrDivNm": "계약납품구분",
    "cntrctDlvrReqDate": "납품요구일자",
    "cntrctDlvrReqNo": "납품요구번호",
    "cntrctDlvrReqChgOrd": "변경차수",
    "fnlCntrctDlvrReqChgOrdYn": "최종변경차수여부",
    "dminsttNm": "수요기관",
    "dmndInsttDivNm": "수요기관구분",
    "dminsttRgnNm": "수요기관지역",
    "dminsttCd": "수요기관코드",
    "prdctClsfcNoNm": "품명",
    "dtilPrdctClsfcNoNm": "세부품명",
    "prdctIdntNo": "물품식별번호",
    "prdctIdntNoNm": "물품규격명",
    "prdctUprc": "단가",
    "prdctQty": "수량",
    "prdctUnit": "단위",
    "prdctAmt": "금액",
    "corpNm": "업체명",
    "corpEntrprsDivNmNm": "업체구분",
    "cntrctDlvrReqNm": "계약명",
    "exclcProdctYn": "우수제품여부",
    "masYn": "다수공급자계약여부",
    "masCntrct2StepYn": "MAS2단계여부",
    "cntrctMthdNm": "계약방법",
    "incdecQty": "증감수량",
    "dlvrPlceNm": "납품장소",
    "dlvrTmlmtDaynum": "납품기한일수",
    "dlvryCndtnNm": "인도조건",
}


class ApiError(RuntimeError):
    pass


def month_windows(start: date, end: date, max_days: int = 31):
    """기간을 한 달 단위로 나눠 최근 구간부터 돌려준다 (최대 건수에 걸려도 최신 사례가 남도록)."""
    out = []
    cur = start
    while cur <= end:
        stop = min(cur + timedelta(days=max_days - 1), end)
        out.append((cur, stop))
        cur = stop + timedelta(days=1)
    return list(reversed(out))


def _parse(text: str):
    """JSON 또는 XML 응답에서 (resultCode, resultMsg, items, totalCount)를 꺼낸다."""
    text = text.strip()
    if text.startswith("{"):
        data = json.loads(text)
        resp = data.get("response", data)
        header = resp.get("header", {})
        body = resp.get("body", {}) or {}
        items = body.get("items", [])
        if isinstance(items, dict):
            items = items.get("item", [])
        if isinstance(items, dict):
            items = [items]
        return (str(header.get("resultCode", "")), header.get("resultMsg", ""),
                items or [], int(body.get("totalCount", 0) or 0))
    # 인증키 오류 등은 type=json이어도 XML로 오는 경우가 있다
    root = ET.fromstring(text)
    code = root.findtext(".//resultCode") or root.findtext(".//returnReasonCode") or ""
    msg = root.findtext(".//resultMsg") or root.findtext(".//returnAuthMsg") or ""
    items = [{c.tag: (c.text or "") for c in it} for it in root.iter("item")]
    total = int(root.findtext(".//totalCount") or 0)
    return code, msg, items, total


def _get(params: dict, timeout: int):
    """조달청 서버가 느리거나 잠깐 끊길 때가 있어 최대 3번까지 시도한다."""
    last = None
    for attempt in range(3):
        try:
            r = requests.get(f"{BASE_URL}/{OPERATION}", params=params, timeout=timeout)
            if r.status_code >= 500 and attempt < 2:
                time.sleep(1 + attempt)
                continue
            return r
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            last = e
            time.sleep(1 + attempt)
    raise ApiError("조달청 서버 응답이 늦습니다(시간 초과). 잠시 후 다시 시도하거나 기간을 줄여 보세요."
                   if isinstance(last, requests.exceptions.Timeout) else f"조달청 서버에 연결하지 못했어요: {last}")


def _fetch_window(service_key, div, kw_param, keyword, bgn, stop, region, final_only, rows_per_page, cap, timeout):
    """한 기간 구간의 모든 페이지를 받는다. (행 목록, 전체 건수, 잘림 여부)"""
    rows, page, total = [], 1, 0
    while True:
        params = {"serviceKey": service_key, "type": "json", "inqryDiv": "1",
                  "inqryBgnDate": bgn.strftime("%Y%m%d"), "inqryEndDate": stop.strftime("%Y%m%d"),
                  "inqryPrdctDiv": div, kw_param: keyword, "numOfRows": rows_per_page, "pageNo": page}
        if final_only:
            params["fnlCntrctDlvrReqChgOrdYn"] = "Y"
        if region:
            params["dminsttRgnNm"] = region
        r = _get(params, timeout)
        if "SERVICE_KEY_IS_NOT_REGISTERED" in r.text and "serviceKey" in params:
            # 일부 서비스는 대문자 ServiceKey만 인식한다 (참고문서 표기)
            params["ServiceKey"] = params.pop("serviceKey")
            r = _get(params, timeout)
        if "SERVICE_KEY_IS_NOT_REGISTERED" in r.text:
            raise ApiError("등록되지 않은 인증키입니다. secrets.toml의 키가 포털의 '일반 인증키'와 같은지, "
                           "앞뒤 공백이나 줄바꿈이 없는지 확인하세요. (승인 직후라면 반영까지 1~2시간 걸릴 수 있음)")
        if r.status_code != 200:
            raise ApiError(f"HTTP {r.status_code}: {r.text[:200]}")
        code, msg, items, t = _parse(r.text)
        if code not in ("00", "0", ""):
            raise ApiError(f"API 오류 {code}: {msg}")
        if page == 1:
            total = t
            # 서버가 한 페이지 건수를 줄여서 주면 그 크기에 맞춰 다음 페이지를 요청한다
            if items and len(items) < min(rows_per_page, t):
                rows_per_page = len(items)
        rows.extend(items)
        if len(rows) >= cap:
            return rows, total, True
        if page * rows_per_page >= total or not items:
            return rows, total, False
        page += 1


CACHE_DIR = Path(__file__).parent / "data" / "cache"


def _cache_path(*parts) -> Path:
    h = hashlib.sha1(json.dumps([str(p) for p in parts], ensure_ascii=False).encode()).hexdigest()[:20]
    return CACHE_DIR / f"{h}.pkl"


def fetch_cases(service_key: str, query_type: str, keyword: str, start: date, end: date,
                region: str | None = None, final_only: bool = True,
                rows_per_page: int = 999, max_rows: int = 3000, timeout: int = 60,
                workers: int = 4, progress=None, use_cache: bool = True) -> pd.DataFrame:
    """조건에 맞는 조달 구매실적을 모두 가져와 DataFrame으로 돌려준다.

    - 기간 구간을 최근 것부터 4개씩 동시에 요청한다.
    - 같은 조건의 결과는 그날 하루 동안 파일로 보관해 다시 요청하지 않는다 (데이터가 하루 단위로 갱신됨).
    - progress(완료 구간 수, 전체 구간 수)를 호출해 진행률을 알린다.
    """
    cpath = _cache_path(query_type, keyword, start, end, region, final_only, max_rows, date.today())
    if use_cache and cpath.exists():
        try:
            df = pd.read_pickle(cpath)
            df.attrs["cached"] = True
            if progress:
                progress(1, 1)
            return df
        except Exception:
            pass

    div, kw_param = QUERY_TYPES[query_type]
    # 넓은 검색(품명·세부품명)은 결과가 많아 한 달씩 나누고, 좁은 검색은 12개월 단위로 받는다
    broad = query_type in ("품명", "세부품명")
    windows = month_windows(start, end) if broad else month_windows(start, end, max_days=365)
    rows: list[dict] = []
    total_all, truncated, done = 0, False, 0
    if progress:
        progress(0, len(windows))
    # 최근 구간부터 workers개씩 묶어 동시에 받는다. 최대 건수에 닿으면 남은 구간은 요청하지 않는다.
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for i in range(0, len(windows), workers):
            batch = windows[i:i + workers]
            cap = max(max_rows - len(rows), 1)
            futs = [ex.submit(_fetch_window, service_key, div, kw_param, keyword, b, e, region, final_only,
                              rows_per_page, cap, timeout) for b, e in batch]
            for f in futs:   # 순서를 지켜 최근 구간이 앞에 오도록
                r_, t_, cut = f.result()
                total_all += t_
                if len(rows) < max_rows:
                    rows.extend(r_[: max_rows - len(rows)])
                truncated = truncated or cut
                done += 1
                if progress:
                    progress(done, len(windows))
            if len(rows) >= max_rows:
                truncated = True
                break
    df = to_frame(rows)
    df.attrs["total"] = total_all
    df.attrs["truncated"] = truncated
    df.attrs["fetched"] = len(df)
    if use_cache:
        try:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            for old in CACHE_DIR.glob("*.pkl"):   # 지난 날짜 파일 정리
                if date.fromtimestamp(old.stat().st_mtime) < date.today():
                    old.unlink(missing_ok=True)
            df.to_pickle(cpath)
        except Exception:
            pass
    return df


def to_frame(items: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(items)
    for k in FIELD_NAMES:
        if k not in df.columns:
            df[k] = None
    df = df[list(FIELD_NAMES)].rename(columns=FIELD_NAMES)
    for c in ["단가", "수량", "금액", "증감수량", "변경차수", "납품기한일수"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["납품요구일자"] = pd.to_datetime(df["납품요구일자"].astype(str).str[:8], format="%Y%m%d", errors="coerce")
    df["물품식별번호"] = df["물품식별번호"].astype(str)
    return df


def load_sample(path: str) -> pd.DataFrame:
    with open(path, encoding="utf-8") as f:
        return to_frame(json.load(f))


# ---------------- 제품 사진·규격서 (나라장터쇼핑몰 품목정보) ----------------
PRODUCT_OPS = ["getMASCntrctPrdctInfoList", "getUcntrctPrdctInfoList", "getThptyUcntrctPrdctInfoList"]


def fetch_product_info(service_key: str, prdct_id: str, timeout: int = 30) -> dict | None:
    """물품식별번호로 쇼핑몰 등록 정보(사진 URL, 규격서 링크, 계약가격)를 찾는다. 없으면 None."""
    for op in PRODUCT_OPS:
        params = {"serviceKey": service_key, "type": "json", "numOfRows": 10, "pageNo": 1,
                  "prdctIdntNo": str(prdct_id)}
        try:
            r = requests.get(f"{BASE_URL}/{op}", params=params, timeout=timeout)
            code, msg, items, total = _parse(r.text)
        except Exception:
            continue
        items = [i for i in items if str(i.get("prdctIdntNo", "")) == str(prdct_id)]
        if not items:
            continue
        it = items[0]
        img = it.get("prdctImgUrl") or ""
        docs = []
        for n in range(1, 6):
            name, url = it.get(f"specDocAtchFileNm{n}"), it.get(f"specDocAtchFileNmUrl{n}")
            if name and url and (name, url) not in docs:
                docs.append((name, url))
        return {"img": None if (not img or "image_non" in img) else img, "docs": docs,
                "계약가격": it.get("cntrctPrceAmt"), "업체": it.get("cntrctCorpNm"),
                "규격명": it.get("prdctSpecNm"), "계약구분": op}
    return None
