"""납품요구 이력 기반 물품 구매검토 지원 서비스 (Streamlit)."""
from __future__ import annotations

import io
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

import compare
import extra_api
import g2b_api
import report
import store
import ui

def _refresh_modules():
    """앱을 끄지 않고 파일만 바꿨을 때, 바뀐 모듈(ui·compare·extra_api·g2b_api)을 다시 읽는다."""
    import importlib
    for mod in (g2b_api, compare, extra_api, ui):
        try:
            mt = Path(mod.__file__).stat().st_mtime
        except OSError:
            continue
        if getattr(mod, "_loaded_mtime", None) != mt:
            importlib.reload(mod)
            mod._loaded_mtime = mt


_refresh_modules()

st.set_page_config(page_title="물품 구매검토", page_icon="🧾", layout="wide")
ui.setup()
SAMPLE_PATH = Path(__file__).parent / "sample_data" / "sample_cases.json"
REGIONS = ["전체", "서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종", "경기", "강원", "충북",
           "충남", "전북", "전남", "경북", "경남", "제주"]


PLACEHOLDER = "여기에_인증키"


def get_key() -> str | None:
    try:
        k = str(st.secrets.get("DATA_GO_KR_KEY") or "").strip().strip('"').strip("'").strip()
    except Exception:
        return None
    return k or None


ss = st.session_state
for k, v in {"cases": None, "model": None, "period": "", "alts": None, "alt_info": None,
             "role": None, "page": "물품 찾기", "qv": {}, "search_no": 0, "picked": None}.items():
    ss.setdefault(k, v)

# ---------------- 인증키 · 시연 모드 ----------------
key = get_key()
if key == PLACEHOLDER:
    key = None
# 주소 끝에 ?demo=1 을 붙이면 시험용 가상 데이터로 본다 (발표 중 API가 멈췄을 때 비상용)
DEMO = str(st.query_params.get("demo", "")).lower() in ("1", "true", "yes")
use_sample = key is None or DEMO
if key is None:
    st.warning("공공데이터포털 인증키가 연결되지 않아 시험용 가상 데이터로 보여드려요.")
elif DEMO:
    st.info("시연용 **가상 데이터**로 보는 중이에요. 주소 끝의 `?demo=1`을 지우면 실제 조달 데이터로 돌아가요.")


def progress_bar(title: str):
    """조회 진행률 표시. fetch_cases(progress=...)에 넘긴다."""
    bar = st.progress(0.0, text=title)
    def cb(done, total):
        if total <= 1:
            bar.progress(1.0 if done else 0.0, text=title)
        else:
            bar.progress(done / total, text=f"{title} · {total}개월 중 {done}개월 완료")
    return bar, cb


def kind_loaded_text(kind: str) -> str:
    """'1년 치 불러오기' 뒤에 보여 줄 안내 (너무 많아 일부만 받았으면 그렇다고 알린다)."""
    rows = ss.get("kind_rows", 0)
    if ss.get("kind_months"):
        return (f"'{kind}' 구매 기록이 아주 많아 최근 약 {ss.kind_months}개월 치 {rows:,}건까지 반영했어요. "
                f"(한 번에 받을 수 있는 최대 건수) 그 이전 기록은 비교에 들어가지 않았어요.")
    return f"'{kind}' 1년 치 구매 기록 {rows:,}건을 반영했어요."


def load_kind(m: dict, kind: str):
    """세부품명 1년 치 구매 기록을 불러와 검색 결과에 합친다 (견적 비교·시장 분석 공용)."""
    try:
        if use_sample:
            extra = ss.cases.iloc[0:0]
        else:
            start, end = [pd.Timestamp(x).date() for x in ss.period.split(" ~ ")]
            bar, cb = progress_bar(f"'{kind}' 1년 치 구매 기록을 불러오는 중")
            extra = g2b_api.fetch_cases(key, "세부품명", kind, start, end, final_only=False, max_rows=30000,
                                        progress=cb)
            bar.empty()
        ss.cases = pd.concat([ss.cases, extra], ignore_index=True).drop_duplicates(
            ["납품요구번호", "물품식별번호", "변경차수"], ignore_index=True)
        ss.kind_loaded = (m["물품식별번호"], kind)
        ss.kind_rows = len(extra)
        ss.kind_months = None
        if extra.attrs.get("truncated") and not extra.empty:   # 너무 많아 최근 기록부터 잘라 받은 경우
            first = pd.to_datetime(extra["납품요구일자"], errors="coerce").min()
            if pd.notna(first):
                ss.kind_months = max(1, round((pd.Timestamp(end) - first).days / 30))
        st.rerun()
    except g2b_api.ApiError as e:
        st.error(f"불러오기 실패: {e}")


IMG_CACHE_PATH = Path(__file__).parent / "data" / "img_cache.json"
PAGE_SIZE = 20


def img_cache() -> dict:
    """모델별 사진 주소 저장소 (파일에 보관해 앱을 다시 켜도 유지)."""
    if "img_cache" not in ss:
        try:
            ss.img_cache = json.loads(IMG_CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            ss.img_cache = {}
    return ss.img_cache


def fill_images(ids: list[str]):
    """아직 모르는 모델의 사진 주소를 동시에 4개씩 조회해 저장한다."""
    cache = img_cache()
    todo = [i for i in ids if i not in cache]
    if not todo or use_sample or not key:
        return
    def one(pid):
        try:
            info = g2b_api.fetch_product_info(key, pid)
            return pid, (info or {}).get("img") or ""
        except Exception:
            return pid, None  # 실패는 저장하지 않고 다음에 다시 시도
    with st.spinner(f"이 페이지 사진 {len(todo)}개를 불러오는 중..."):
        with ThreadPoolExecutor(max_workers=4) as ex:
            for pid, url in ex.map(one, todo):
                if url is not None:
                    cache[pid] = url
    try:
        IMG_CACHE_PATH.parent.mkdir(exist_ok=True)
        IMG_CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


@st.dialog("제품 사진 크게 보기", width="large")
def show_photo(row: dict):
    url = row.get("사진")
    if url:
        st.image(url, width="stretch")
    else:
        st.info("나라장터 쇼핑몰에 등록된 사진이 없습니다.")
    st.markdown(f"**{row.get('물품규격명')}**")
    meta = [f"업체: {row.get('업체명')}"]
    if row.get("대표단가"):
        meta.append(f"대표단가 {row['대표단가']:,.0f}원")
    if row.get("기관수"):
        meta.append(f"{row['기관수']}개 기관 · {row.get('사례수')}건 구매")
    st.caption(" · ".join(meta) + f" · 물품식별번호 {row.get('물품식별번호')}")
    if not use_sample and key:
        info = product_info(key, str(row.get("물품식별번호")))
        if info and info.get("docs"):
            st.markdown("규격서·계약 첨부: " + " · ".join(f"[{n}]({u})" for n, u in info["docs"][:3]))


@st.cache_data(ttl=86400, show_spinner=False)
def product_info(service_key: str, prdct_id: str):
    return g2b_api.fetch_product_info(service_key, prdct_id)


def kind_of(m: dict) -> str | None:
    rows = ss.cases[ss.cases["물품식별번호"] == str(m["물품식별번호"])]["세부품명"].dropna()
    return str(rows.iloc[0]) if not rows.empty else None


# ---------------- 역할 · 페이지 이동 ----------------
PAGES = {"gov": ["물품 찾기", "견적 비교", "기관 문의", "검토자료", "사전규격"],
         "biz": ["물품 찾기", "시장 분석", "사전규격"]}
NEXT = {"gov": "견적 비교", "biz": "시장 분석"}
MENU_LABEL = {"사전규격": "입찰 예고"}      # 화면 이름은 그대로 두고 메뉴 글자만 쉽게


def _set_role(role):
    if ss.get("last_role") and ss.last_role != role:
        # 공무원이 고른 제품이 기업의 '우리 제품'이 되지 않도록, 역할이 바뀌면 고른 모델은 비운다 (검색 결과는 유지)
        ss.model = ss.picked = None
        ss.alts = ss.alt_info = None
    ss.last_role = role
    ss.role, ss.page = role, "물품 찾기"
    ss.nav = "물품 찾기"


def _clear_role():
    ss.role = None


def _nav_changed():
    if ss.nav is None:          # 이미 선택된 메뉴를 다시 누른 경우
        ss.nav = ss.page
    ss.page = ss.nav


def go_page(page: str):
    """다른 화면으로 바로 넘어간다."""
    ss.page = ss.pending_nav = page
    st.rerun()


if ss.role is None:
    with ui.card("land"):
        ui.landing_hero()
        g, b = st.columns(2, gap="medium")
        for col, role, label in ((g, "gov", "수요기관(구매)으로 시작"), (b, "biz", "조달업체(판매)로 시작")):
            with col, st.container(key=f"rp_{role}"):
                ui.role_panel(role)
                st.button(label, type="primary", width="stretch", on_click=_set_role, args=(role,), key=f"start_{role}")
    ui.landing_foot()
    st.stop()

ROLE = ss.role
for _k in ("kw", "detail", "qtype", "q_region", "my_region", "asker", "tol_w", "tol5_w"):      # 다른 화면에 다녀와도 검색어가 남도록
    if _k in ss:
        ss[_k] = ss[_k]
if ss.page not in PAGES[ROLE]:
    ss.page = "물품 찾기"
if "pending_nav" in ss:
    ss.nav = ss.pop("pending_nav")
ss.nav = ss.page if ss.get("nav") not in PAGES[ROLE] else ss.nav
with st.container(key="topbar"):
    t1, t2, t3, t4 = st.columns([1.55, 4.3, 0.75, 1.05], vertical_alignment="center", gap="small")
    with t1:
        ui.topbar_logo()
    with t2:
        st.segmented_control("메뉴", PAGES[ROLE], key="nav", on_change=_nav_changed, label_visibility="collapsed",
                             format_func=lambda p: MENU_LABEL.get(p, p))
    with t3:
        ui.role_tag(ROLE)
    with t4:
        st.button("역할 바꾸기", width="stretch", on_click=_clear_role, key="rolechg",
                  help="수요기관 ↔ 조달업체 화면을 바꿔요. 검색 결과와 선택한 모델은 그대로예요.")
PAGE = ss.page


@st.cache_data(ttl=86400, show_spinner=False)
def innovation_cached(_key, use_api: bool):
    return extra_api.innovation_map(_key if use_api else None, Path(__file__).parent)


INNO, INNO_SRC = innovation_cached(key, bool(key) and not use_sample)
if ss.get("shown_page") != (ROLE, PAGE):     # 화면이 바뀌면 맨 위부터 보여준다
    ss.shown_page = (ROLE, PAGE)
    with st.container(key="scrolltop"):
        st.iframe("<script>const d=window.parent.document;"
                  "(d.querySelector('[data-testid=\"stMain\"]')||d.documentElement).scrollTo(0,0);"
                  "window.parent.scrollTo(0,0);</script>", height=1)


def review_inputs(m: dict) -> dict:
    """견적 입력값 (견적 비교 화면에서 저장한 값, 없으면 기본값)."""
    rows = ss.cases[ss.cases["물품식별번호"] == str(m["물품식별번호"])]
    units = sorted(rows["단위"].dropna().astype(str).unique())
    base = {"price": None, "qty": 1,     # 견적 단가는 사용자가 넣기 전까지 비워 둔다
            "unit": units[0] if units else "-", "delivery": "비교 안 함",
            "ref": int(rows["단가"].median() or 0) if not rows.empty else 0}
    base.update(ss.qv.get(str(m["물품식별번호"]), {}))
    return base


def make_review(m: dict, v: dict):
    price = v["price"] if v.get("price") is not None else v.get("ref", 0)   # 견적 전에는 이 모델 보통 가격으로 계산만
    quote = compare.Quote(model_id=str(m["물품식별번호"]), unit_price=price, qty=v["qty"],
                          unit=None if v["unit"] == "-" else v["unit"],
                          delivery=None if v["delivery"] == "비교 안 함" else v["delivery"])
    adopted, excluded = compare.classify(ss.cases, quote)
    # 다른 모델 사례는 제외 목록에서 숨긴다 (검색 결과 전체가 들어 있으므로)
    excluded = excluded[excluded["물품식별번호"] == quote.model_id]
    return quote, adopted, excluded, compare.summarize(adopted, quote)


def need_model():
    with ui.card("need"):
        st.info("먼저 물품 찾기에서 모델을 골라 주세요.")
        if st.button("물품 찾기로 가기", type="primary"):
            go_page("물품 찾기")

NUM = st.column_config.NumberColumn
DAY = st.column_config.DateColumn
# 자주 찾는 물품: 실제 조달 데이터에서 결과가 잘 나오는 것만 (공개 주소에서 확인함)
CHIPS_LIVE = ["책상", "의자", "공기청정기", "모니터", "옥외용벤치", "칠판"]
CHIP_QTYPE = {"칠판": "세부품명"}   # 품명이 아니라 세부품명으로 찾아야 하는 것
CHIPS_DEMO = ["전자칠판", "공기청정기"]   # 시연용 가상 데이터에 들어 있는 물품
# 흔히 부르는 이름 → 조달청 정식 품명 (예: 복합기는 조달청에서 '다기능복사기')
ALIASES = {"복합기": "다기능복사기", "에어컨": "냉난방기", "노트북": "노트북컴퓨터", "태블릿": "태블릿컴퓨터",
           "태블릿PC": "태블릿컴퓨터", "프로젝터": "비디오프로젝터", "빔프로젝터": "비디오프로젝터"}


def _chip_pick():
    """자주 찾는 물품을 누르면 검색어를 채우고 바로 검색한다."""
    if ss.get("chip"):
        ss.kw = ss.chip
        ss.qtype = CHIP_QTYPE.get(ss.chip, "품명")
        ss.do_search = True
        ss.chip = None


# 검색어를 치는 동안(0.4초 멈출 때마다) 입력값을 파이썬으로 보내는 작은 컴포넌트
_KW_WATCH_JS = """
export default function(component) {
  const { setStateValue } = component;
  const hook = () => {
    const inp = document.querySelector('input[aria-label="검색어"]');
    if (!inp) { setTimeout(hook, 300); return; }
    if (inp._kwHandler) {
      inp.removeEventListener('input', inp._kwHandler);
      inp.removeEventListener('compositionend', inp._kwHandler);
    }
    let timer = null;
    inp._kwHandler = () => {
      clearTimeout(timer);
      timer = setTimeout(() => {
        const v = inp.value.trim();
        if (v !== inp._kwLast) { inp._kwLast = v; setStateValue('typed', v); }
      }, 400);
    };
    inp.addEventListener('input', inp._kwHandler);
    inp.addEventListener('compositionend', inp._kwHandler);
  };
  hook();
}
"""
try:
    _kw_watch = st.components.v2.component("kw_watch", js=_KW_WATCH_JS, isolate_styles=False)
except Exception:          # 오래된 Streamlit이면 Enter/Tab 방식으로 동작
    _kw_watch = None


def typed_word() -> str:
    """지금 검색칸에 쳐 둔 글자 (Enter를 안 눌러도). 못 읽으면 확정된 검색어."""
    typed = None
    if _kw_watch is not None:
        try:
            res = _kw_watch(key="kw_watch", on_typed_change=lambda: None)
            typed = getattr(res, "typed", None) if res is not None else None
        except Exception:
            typed = None
    if typed is not None and typed != ss.get("typed_seen"):
        ss.typed_seen, ss.sugg_word = typed, typed
    if ss.get("kw", "") != ss.get("kw_seen"):
        ss.kw_seen = ss.sugg_word = ss.get("kw", "")
    return (ss.get("sugg_word") or "").strip()


@st.cache_data(ttl=86400, show_spinner=False)
def name_suggestions(_key: str, word: str):
    # (2026-12-05) '융복합기둥' 같은 엉뚱한 이름을 거르는 새 규칙으로 다시 받는다
    return extra_api.suggest_names(_key, word)


def _sugg_pick():
    """추천된 정식 이름을 누르면 그 이름 · 기준으로 바로 검색한다."""
    v = ss.get(f"sugg_{ss.get('sugg_for', '')}")
    if v:
        kind, name = v.split("|", 1)
        ss.kw, ss.qtype, ss.do_search = name, kind, True


@st.fragment
def cheap_cards(cheap: pd.DataFrame, imgs: dict, model_id: str, min_insts: int):
    """같은 크기 · 더 싼 제품 카드. 이 부분만 다시 그려서 '크게 보기'가 바로 뜬다."""
    st.markdown("**같은 크기 · 더 싼 제품**")
    st.caption(f"견적보다 싸고 {min_insts}개 이상 기관이 산 제품 중 많이 산 순이에요. 카드를 누르면 크게 봐요.")
    ccols = st.columns(3, gap="medium")
    for j, (_, r) in enumerate(cheap.iterrows()):
        rid = str(r["물품식별번호"])
        with ccols[j].container(key=f"pc_alt_{j}"):
            tags = [t for t in str(r.get("우선구매") or "").split(" · ") if t]
            d = r.get("견적대비")
            ui.product_card(imgs.get(rid), tags, str(r["물품규격명"]), ui.won_short(r["대표단가"]),
                            f"{int(r['기관수'])}곳 · {int(r['사례수'])}건 구매",
                            delta=(f"−{abs(d):.0%}" if pd.notna(d) else None), small=True)
            if st.button("크게 보기", key=f"pcb_alt_{model_id}_{rid}"):
                show_photo({"사진": imgs.get(rid), "물품규격명": r["물품규격명"],
                            "업체명": r.get("업체명"), "물품식별번호": rid})


# ---------------- 구매 조건 (혁신제품 · 우수제품 · 중소기업 · 다수공급자) ----------------
COND = ["혁신제품", "우수제품", "중소기업", "다수공급자(MAS)"]
COND_SHORT = {"혁신제품": "혁신", "우수제품": "우수", "중소기업": "중소", "다수공급자(MAS)": "MAS"}


def model_flags(cases: pd.DataFrame) -> pd.DataFrame:
    """모델(물품식별번호)별 구매 조건 해당 여부."""
    if cases is None or cases.empty:
        return pd.DataFrame(columns=["물품식별번호"] + COND)
    d = cases.assign(물품식별번호=cases["물품식별번호"].astype(str))
    col = lambda c: d[c].astype(str) if c in d else pd.Series("", index=d.index)
    d = d.assign(우수제품=col("우수제품여부").eq("Y"), 중소기업=col("업체구분").str.contains("중소"),
                 **{"다수공급자(MAS)": col("다수공급자계약여부").eq("Y")})
    f = d.groupby("물품식별번호")[["우수제품", "중소기업", "다수공급자(MAS)"]].any().reset_index()
    f["혁신제품"] = f["물품식별번호"].map(lambda i: i in INNO)
    return f[["물품식별번호"] + COND]


# ---------------- ① 물품 찾기 ----------------
if PAGE == "물품 찾기":
    ss.setdefault("kw", "")
    # 견적 비교·시장 분석에서 1년 치를 더 불러와도, 이 화면은 검색한 결과 그대로 보여준다
    SV = ss.get("search_view") if ss.get("search_view") is not None else ss.cases
    with ui.card("home"):
        ui.home_intro(ROLE)
        with st.container(key="searchrow"):
            c1, c2, c3, c4 = st.columns([1.15, 2, 2, 0.85], vertical_alignment="bottom", gap="medium")
        qtype = c1.selectbox("검색 기준", list(g2b_api.QUERY_TYPES), key="qtype")
        keyword = c2.text_input("검색어", key="kw", placeholder="예: 책상, 공기청정기, 모델명")
        detail = c3.text_input("상세 조건 (선택)", key="detail", placeholder="예: 1600×800, 0.7mm, A4",
                               help="크기·굵기·색상처럼 규격에 들어간 말로 결과를 좁혀요. "
                                    "1600x800, 160×80cm처럼 적어도 같은 크기로 알아들어요.")
        go = c4.button("검색", type="primary", width="stretch")
        word = typed_word()
        if word and key and not use_sample and ss.get("qtype", "품명") in ("품명", "세부품명"):
            sugg = name_suggestions(key, word)
            if ALIASES.get(word.replace(" ", "")):   # 흔히 부르는 이름이면 조달청 정식 이름을 맨 앞에
                al = ALIASES[word.replace(" ", "")]
                sugg = [{"구분": "품명", "이름": al, "번호": "", "설명": ""}] + [o for o in sugg if o["이름"] != al]
            exact = any(o["이름"] == word for o in sugg)
            if sugg and not (exact and len(sugg) == 1):
                ui.gap(8)
                ss.sugg_for = word
                labels = {f'{o["구분"]}|{o["이름"]}': o for o in sugg}
                st.pills("조달청 정식 이름으로 찾기", list(labels), key=f"sugg_{word}", on_change=_sugg_pick,
                         format_func=lambda k: f'{labels[k]["이름"]}' + (" · 세부품명" if labels[k]["구분"] == "세부품명" else ""))
                st.caption("조달청 물품목록에 등록된 이름이에요. 이름이 정확해야 구매 기록이 나와요. 누르면 바로 검색해요.")
        flags = model_flags(SV)
        n_cond = {c: int(flags[c].sum()) for c in COND} if SV is not None else {}
        st.pills("구매 조건 (여러 개 선택 가능)", COND, selection_mode="multi", key="cond",
                 format_func=lambda c: f"{c} {n_cond[c]:,}" if c in n_cond else c,
                 help="검색 결과에서 고른 조건에 모두 해당하는 모델만 보여줘요. 숫자는 지금 검색 결과에서 해당하는 모델 수예요. "
                      "혁신제품은 조달청 혁신장터 지정 정보(지금 유효한 지정) 기준이에요.")
        st.pills("자주 찾는 물품", CHIPS_DEMO if use_sample else CHIPS_LIVE, key="chip", on_change=_chip_pick)
        if use_sample:
            st.caption("시연용 가상 데이터에는 전자칠판 · 공기청정기 기록만 들어 있어요.")
        today = date.today()
        ss.setdefault("q_period", (today - timedelta(days=365), today - timedelta(days=1)))

        def _set_period():
            ss.q_period = tuple(ss.q_period_w)
        ss.setdefault("q_region", "전체")
        with st.container(key="periodrow"):
            r1, r2 = st.columns([5, 1], vertical_alignment="center")
            with r2.popover("바꾸기", width="stretch"):
                st.date_input("조회 기간 (납품요구일자)", value=ss.q_period, key="q_period_w",
                              max_value=today - timedelta(days=1), on_change=_set_period)
                st.selectbox("수요기관 지역", REGIONS, key="q_region")
            period = ss.q_period
            _p = (f"{period[0]:%Y.%m.%d} ~ {period[-1]:%Y.%m.%d}" if len(period) == 2
                  else f"{period[0]:%Y.%m.%d} 하루 (끝 날짜도 고를 수 있어요)")
            with r1:
                ui.period_line(_p, "전체 지역" if ss.q_region == "전체" else ss.q_region)
            region_filter = None if ss.q_region == "전체" else ss.q_region

        if go or ss.pop("do_search", False):
            if not ss.kw.strip():
                st.error("검색어를 입력하세요.")
            else:
                _pp = tuple(period) if isinstance(period, (tuple, list)) else (period,)
                start, end = _pp[0], _pp[-1]
                broad = qtype in ("품명", "세부품명")
                wide = bool(detail.strip()) and broad
                try:
                    msg = ("상세 조건으로 거르기 위해 1년 치를 불러오는 중" if wide
                           else "조달청 데이터를 가져오는 중")
                    w = ss.kw.strip()
                    used_q = qtype
                    alias = ALIASES.get(w.replace(" ", "")) if qtype in ("품명", "세부품명") and not use_sample else None
                    if alias:
                        w = alias
                    if use_sample:
                        df = g2b_api.load_sample(str(SAMPLE_PATH))
                        col = {"품명": "품명", "세부품명": "세부품명", "물품규격명(모델)": "물품규격명",
                               "물품식별번호": "물품식별번호"}[qtype]
                        df = df[df[col].astype(str).str.contains(w, na=False, regex=False)]
                        if region_filter:
                            df = df[df["수요기관지역"].fillna("").str.startswith(region_filter)]
                    else:
                        # 품명에 없는 이름(예: 전자칠판은 세부품명)이면 세부품명 → 모델 이름 순으로 다시 찾는다
                        plan = {"품명": ["품명", "세부품명", "물품규격명(모델)"],
                                "세부품명": ["세부품명", "물품규격명(모델)"]}.get(qtype, [qtype])
                        df = None
                        for qi, qt in enumerate(plan):
                            bar, cb = progress_bar(msg if qi == 0 else f"'{w}'을(를) 다른 기준으로 다시 찾는 중")
                            # 변경 이력까지 받아 와서 앱에서 최종 차수만 남긴다 (제외 사유를 보여주기 위해)
                            got = g2b_api.fetch_cases(key, qt, w, start, end, region=region_filter, final_only=False,
                                                      max_rows=30000 if wide and qt in ("품명", "세부품명") else 3000,
                                                      progress=cb)
                            bar.empty()
                            if qt != "물품규격명(모델)" or qi > 0:   # '복합기' → '융복합기둥' 같은 결과 빼기
                                got = compare.keep_relevant(got, qt, w)
                            if df is None or not got.empty:
                                df, used_q = got, qt
                            if not got.empty:
                                break
                    if alias and not df.empty:
                        ss.search_note = (f"'{ss.kw.strip()}'은(는) 조달청에서 '{alias}'라는 이름으로 분류돼 있어, "
                                          f"그 이름으로 찾았어요.")
                    elif used_q == qtype or df.empty:
                        ss.search_note = None
                    elif used_q == "세부품명":
                        ss.search_note = (f"'{w}'은(는) 조달청 분류에서 품명이 아니라 세부품명이라, "
                                          f"세부품명으로 찾았어요.")
                    else:
                        ss.search_note = (f"'{w}'이라는 품명·세부품명은 조달청 분류에 없어서, "
                                          f"모델 이름(물품규격명)에 '{w}'이 들어간 물품으로 찾았어요.")
                    attrs = dict(df.attrs)
                    df, ss.detail_label = compare.detail_filter(df, detail)
                    df.attrs.update(attrs)
                    ss.cases, ss.model, ss.picked = df, None, None
                    ss.search_view = df          # 물품 찾기 화면은 검색한 결과 그대로 보여준다
                    ss.search_no += 1
                    ss.period = f"{start:%Y-%m-%d} ~ {end:%Y-%m-%d}"
                    ss.just_searched = True
                except g2b_api.ApiError as e:
                    st.error(f"조회 실패: {e}")
                except Exception as e:  # 네트워크 오류 등
                    st.error(f"조회 중 오류: {e}")

    if ss.pop("just_searched", False):
        st.rerun()   # 구매 조건 버튼의 개수를 새 결과로 다시 그린다

    if SV is not None:
        flags = model_flags(SV)
        overview = compare.models_overview(SV)
        conds = ss.get("cond") or []
        total_models = len(overview)
        if not overview.empty:
            fl = flags.set_index("물품식별번호")
            ids = overview["물품식별번호"].astype(str)
            overview.insert(2, "구분", [" · ".join(COND_SHORT[c] for c in COND if fl.at[i, c]) if i in fl.index else ""
                                      for i in ids])
            for c in conds:
                overview = overview[ids.map(lambda i: bool(fl.at[i, c]) if i in fl.index else False)]
                ids = overview["물품식별번호"].astype(str)
            overview = overview.reset_index(drop=True)
        with ui.card("results"):
            ui.section("검색 결과", f"{len(overview):,}")
            cap = []
            if conds:
                cap.append("구매 조건: " + " + ".join(conds))
            if ss.get("search_note"):
                cap.append(ss.search_note)
            if ss.get("detail_label"):
                cap.append(f"상세 조건: {ss.detail_label}")
            if SV.attrs.get("cached"):
                cap.append("오늘 이미 조회한 결과라 바로 불러왔어요")
            if SV.attrs.get("truncated"):
                tip = ("조회 기간을 줄이거나 모델명으로 좁혀 보세요." if ss.get("detail_label")
                       else "모델명이나 상세 조건으로 좁혀 보세요.")
                cap.append(f"결과가 많아 최근 사례부터 {SV.attrs.get('fetched', len(SV)):,}건까지만 가져왔어요. {tip}")
            if cap:
                st.caption(" · ".join(cap))
            flt = st.text_input("결과 안에서 찾기", placeholder="업체명·모델명·규격 (예: 코아스, 1600×800)")
            if flt.strip() and not overview.empty:
                overview = overview[overview["물품규격명"].astype(str).str.contains(flt.strip(), case=False, na=False, regex=False)
                                    | overview["물품식별번호"].astype(str).str.contains(flt.strip(), na=False, regex=False)
                                    ].reset_index(drop=True)
            if overview.empty:
                st.info("고른 구매 조건에 맞는 모델이 없어요. 구매 조건을 줄이거나 검색어를 바꿔 보세요." if conds else
                        "시연용 가상 데이터에는 전자칠판 · 공기청정기 기록만 있어요. 둘 중 하나로 찾아보세요." if use_sample else
                        "조건에 맞는 구매 사례가 없어요. 검색어나 상세 조건, 기간을 바꿔 보세요.")
            else:
                sel_ids = overview["물품식별번호"].astype(str)
                cs = SV[SV["물품식별번호"].astype(str).isin(set(sel_ids))]
                prices = pd.to_numeric(cs["단가"], errors="coerce").dropna()
                lo, hi = (prices.quantile(0.1), prices.quantile(0.9)) if not prices.empty else (0, 0)
                fls = flags[flags["물품식별번호"].isin(set(sel_ids))]
                tiles = [("모델", f"{len(overview):,}", f" / {total_models:,}개" if len(overview) != total_models else "개"),
                         ("가격대 (대부분)", ui.won_range(lo, hi), ""),
                         ("산 기관", f"{cs['수요기관'].nunique():,}", "곳")]
                if "혁신제품" in conds:
                    note = ("혁신제품이면", "3년간 수의계약 가능<br>구매면책 보호", "inno")
                else:
                    note = ("우선구매 대상 모델", f"혁신 {int(fls['혁신제품'].sum())} · 우수 {int(fls['우수제품'].sum())} · "
                                             f"중소 {int(fls['중소기업'].sum()):,}", "plain")
                ui.summary_strip(tiles, note)

        if not overview.empty:
            def _pick(row: dict):
                ss.picked = str(row["물품식별번호"])
                ss.model = row
                ss.page = ss.pending_nav = NEXT[ROLE]

            top = overview.head(6)
            fill_images(top["물품식별번호"].astype(str).tolist())
            imgs = img_cache()
            med = cs.assign(_id=cs["물품식별번호"].astype(str)).groupby("_id")["단가"].median()
            with ui.card("pcards"):
                ui.section("많이 산 모델")
                st.caption(f"카드를 누르면 바로 {NEXT[ROLE]}로 넘어가요.")
                cols = st.columns(3, gap="medium")
                fl = flags.set_index("물품식별번호")
                for i, row in top.iterrows():
                    pid = str(row["물품식별번호"])
                    tags = []
                    if pid in INNO:
                        tags.append(INNO[pid]["구분"])
                    if pid in fl.index:
                        tags += [lab for c, lab in (("우수제품", "우수"), ("중소기업", "중소"), ("다수공급자(MAS)", "MAS"))
                                 if fl.at[pid, c]]
                    with cols[i % 3].container(key=f"pc_{i}"):
                        ui.product_card(imgs.get(pid), tags, str(row["물품규격명"]),
                                        ui.won_short(med.get(pid, row["최저단가"])),
                                        f"{int(row['사례수'])}건 · {int(row['기관수'])}곳")
                        st.button("선택", key=f"pcb_{ss.search_no}_{pid}", on_click=_pick, args=(row.to_dict(),))
                if len(overview) > len(top):
                    st.caption(f"나머지 {len(overview) - len(top):,}개 모델은 아래 전체 목록에서 볼 수 있어요.")

            with ui.card("table"):
                ui.section("전체 목록", f"{len(overview):,}")
                st.caption(f"👆 표에서 모델을 누르면 바로 **{NEXT[ROLE]}**로 넘어가요. · 사례수 = 서로 다른 납품요구 건수 · "
                           "구분: 혁신=혁신제품, 우수=우수제품, 중소=중소기업, MAS=다수공급자")
                ev = st.dataframe(overview, hide_index=True, width="stretch", height=380,
                                  on_select="rerun", selection_mode="single-cell",
                                  key=f"ov_{ss.search_no}_{flt.strip()}_{'-'.join(conds)}",
                                  column_config={"최저단가": NUM(format="%,d"), "최고단가": NUM(format="%,d"),
                                                 "최근납품요구": DAY(format="YYYY-MM-DD")})
                cells = getattr(getattr(ev, "selection", None), "cells", None) or []
                r_idx = None
                if cells:
                    c0 = cells[0]
                    r_idx = c0[0] if isinstance(c0, (list, tuple)) else c0.get("row")
                if r_idx is not None and r_idx < len(overview):
                    row = overview.iloc[int(r_idx)].to_dict()
                    if ss.picked != str(row["물품식별번호"]):
                        ss.picked = str(row["물품식별번호"])
                        ss.model = row
                        go_page(NEXT[ROLE])
                if ss.model:
                    c1, c2 = st.columns([4, 1.2], vertical_alignment="center")
                    c1.markdown(f"**선택한 모델** · {ss.model['물품규격명']}")
                    if c2.button(f"{NEXT[ROLE]} 보기 →", type="primary", width="stretch"):
                        go_page(NEXT[ROLE])
    ui.footnote("데이터: 조달청 나라장터쇼핑몰 납품요구 기록 (공공데이터포털 API) · 전날까지 반영. "
                "가격 비교는 참고자료이며, 적정성 판단은 담당자가 해요.")

# ---------------- ② 견적 비교 ----------------
adopted = excluded = None
summary = None
quote = None
if PAGE == "견적 비교":
    if not ss.model:
        need_model()
    else:
        m = ss.model
        info_p = None if use_sample or not key else product_info(key, str(m["물품식별번호"]))
        model_rows = ss.cases[ss.cases["물품식별번호"] == str(m["물품식별번호"])]
        first = model_rows.iloc[0] if not model_rows.empty else {}
        sel_tags = []
        if str(first.get("우수제품여부", "")) == "Y":
            sel_tags.append(("우수제품", True))
        if "중소" in str(first.get("업체구분", "")):
            sel_tags.append(("중소기업", False))
        if str(m["물품식별번호"]) in INNO:
            sel_tags.insert(0, (INNO[str(m["물품식별번호"])]["구분"], True))

        # 제품 카드
        with ui.card("product"):
            has_img = bool(info_p and info_p.get("img"))
            h1, h2 = st.columns([1, 4], vertical_alignment="top") if has_img else (None, st.container())
            if has_img:
                h1.image(info_p["img"], width="stretch")
                if h1.button("크게 보기", key="big_main", width="stretch"):
                    show_photo({"사진": info_p["img"], "물품규격명": m["물품규격명"], "업체명": info_p.get("업체"),
                                "물품식별번호": m["물품식별번호"]})
            with h2:
                ui.badges(sel_tags)
                ui.product_name(m["물품규격명"])
                st.caption(f"물품식별번호 {m['물품식별번호']} · 조회 기간 {ss.period}")
                if info_p and info_p.get("docs"):
                    st.markdown("규격서 · " + " · ".join(f"[{n}]({u})" for n, u in info_p["docs"][:2]))
                elif not use_sample and key and info_p is None:
                    st.caption("나라장터 쇼핑몰에서 사진·규격서를 찾지 못했어요 (판매 종료 등).")

        units = sorted(model_rows["단위"].dropna().astype(str).unique())
        deliveries = sorted(model_rows["인도조건"].dropna().astype(str).unique())
        v0 = review_inputs(m)
        mid = str(m["물품식별번호"])
        with st.form("quote_form", border=True):
            ui.section("업체 견적")
            c1, c2, c3, c4, c5 = st.columns([1.3, 1, 1, 1.3, 1], vertical_alignment="bottom", gap="medium")
            price = c1.number_input("견적 단가(원)", min_value=0, value=(int(v0["price"]) if v0["price"] is not None else None),
                                    step=10000, placeholder="견적서의 단가")
            qty = c2.number_input("수량", min_value=1, value=int(v0["qty"]))
            ulist = units or ["-"]
            unit = c3.selectbox("단위", ulist, index=ulist.index(v0["unit"]) if v0["unit"] in ulist else 0)
            dlist = ["비교 안 함"] + deliveries
            delivery = c4.selectbox("인도조건", dlist,
                                    index=dlist.index(v0["delivery"]) if v0["delivery"] in dlist else 0,
                                    help="견적서의 설치·배송 조건과 같은 사례만 비교하려면 선택하세요.")
            if c5.form_submit_button("견적 반영", type="primary", width="stretch"):
                ss.qv[mid] = {"price": price, "qty": qty, "unit": unit, "delivery": delivery}
        quote, adopted, excluded, summary = make_review(m, review_inputs(m))
        has_quote = review_inputs(m)["price"] is not None

        hero_box = st.container()   # 한눈에 보기 카드 (대안 모델 계산 뒤 채움)

        # ---- 같은 크기 다른 모델 ----
        with ui.card("alts"):
            kind = kind_of(m)
            ctl = st.container()
            f1, f2, f3, f4 = st.columns([1.2, 1, 1.3, 1.6], gap="medium")
            # 의자처럼 모델마다 크기가 조금씩 다른 물품은 '같은 크기'로는 대안이 안 나온다 → 자동으로 넓힌다
            tkey = (str(m["물품식별번호"]), len(ss.cases))
            if ss.get("tol_auto_key") != tkey:
                best = 0.0
                for tv in (0.0, 0.05, 0.10):
                    if compare.alternatives(ss.cases, str(m["물품식별번호"]), 1.0, tv, 3)[1].get("대안수", 0) > 0:
                        best = tv
                        break
                ss.tol_w, ss.tol_auto, ss.tol_auto_key = best, best, tkey
            tol = f1.select_slider("규격 허용 오차", options=[0.0, 0.05, 0.10], key="tol_w",
                                   format_func=lambda v: "같은 크기" if v == 0 else f"±{v:.0%}")
            min_insts = f2.number_input("최소 구매기관 수", min_value=1, value=3,
                                        help="이 수보다 적은 기관이 산 모델은 근거가 약해 숨겨요.")
            order = f3.radio("정렬", ["단가 낮은 순", "많이 산 순"], horizontal=True)
            pf = f4.radio("보기", ["전체", "중소기업", "우수제품", "혁신제품"], horizontal=True)
            cheap_box = st.container()   # 같은 크기 · 더 싼 제품 (필터 바로 아래)
            alts, alt_info = compare.alternatives(ss.cases, quote.model_id, quote.unit_price, tol, int(min_insts),
                                                 ss.period)
            if not alts.empty:   # 혁신제품 표시 (물품식별번호가 정확히 같은 경우만)
                alts["우선구매"] = [" · ".join(x for x in (INNO.get(str(i), {}).get("구분"), lab) if x)
                                for i, lab in zip(alts["물품식별번호"], alts["우선구매"])]
            if not alts.empty and order == "많이 산 순":
                alts = alts.sort_values(["기관수", "사례수"], ascending=False, ignore_index=True)
            ss.alts, ss.alt_info = alts, alt_info
            alts_full = alts.copy()
            ts = compare.two_step_discount(ss.cases, quote.model_id, tol)

            with ctl:
                ui.section("같은 크기 다른 모델", f"{max(len(alts) - 1, 0):,}" if not alts.empty else None)
                if ss.get("tol_auto") and tol == ss.tol_auto:
                    st.caption(f"크기가 완전히 같은 제품이 없어 ±{tol:.0%} 범위까지 넓혀 비교했어요. "
                               "아래 '규격 허용 오차'에서 바꿀 수 있어요.")
                if kind and ss.get("kind_loaded") != (m["물품식별번호"], kind):
                    c1, c2 = st.columns([3, 1.2])
                    c1.caption(f"물품 찾기의 검색 결과는 일부만 담고 있어 대안이 빠져 있을 수 있어요. "
                               f"'{kind}' 1년 치 기록을 불러오면 빠짐없이 비교해요. (30초 안팎, 오늘 한 번 불러오면 바로 떠요)")
                    if c2.button(f"'{kind}' 1년 치 불러오기", width="stretch"):
                        load_kind(m, kind)
                elif kind:
                    st.caption(kind_loaded_text(kind))

            with cheap_box:
                if has_quote and not alts_full.empty:
                    cheap = alts_full[(alts_full["선택모델"] == "") & (alts_full["대표단가"] < quote.unit_price)]
                    cheap = cheap.sort_values(["기관수", "사례수"], ascending=False).head(3)
                    if not cheap.empty:
                        fill_images(cheap["물품식별번호"].astype(str).tolist())
                        cheap_cards(cheap, img_cache(), quote.model_id, int(min_insts))
            if alts.empty:
                st.info(alt_info["판정"])
            else:
                ps = compare.priority_summary(alts)
                pr_text = (f"우선구매: 선택 제품은 {ps.get('선택우선구매') or '해당 표시 없음'} · 같은 크기 대안 "
                           f"{ps['대안수']}개 중 중소기업 제품 {ps['중소기업수']}개, 우수제품 {ps['우수제품수']}개, "
                           f"혁신제품 {int(alts[alts['선택모델'] == '']['우선구매'].str.contains('혁신').sum())}개")
                alt_info["우선구매요약"] = pr_text
                if ts.get("모델수"):
                    line = (f"같은 크기 다수공급자계약 제품을 2단계 경쟁으로 산 경우, 일반 납품요구보다 단가가 평균 "
                            f"{ts['중앙할인율']:.1%} 낮았어요 ({ts['모델수']}개 모델, 2단계 {ts['2단계건수']}건).")
                    if ts.get("선택할인율") is not None:
                        line += f" 선택 제품은 {ts['선택할인율']:.1%} 낮았어요."
                else:
                    line = "같은 크기에서 2단계 경쟁과 일반 납품요구 기록이 함께 있는 모델이 없어 할인율을 계산할 수 없어요."
                alt_info["2단계요약"] = line

                if pf != "전체":
                    pat = "혁신" if pf == "혁신제품" else pf
                    alts = alts[(alts["우선구매"].str.contains(pat)) | (alts["선택모델"] != "")].reset_index(drop=True)
                n_pages = max(1, -(-len(alts) // PAGE_SIZE))
                view_key = (quote.model_id, tol, int(min_insts), order, pf, len(alts))
                if ss.get("alt_view_key") != view_key:
                    ss.alt_view_key, ss.alt_page = view_key, 1
                page = alts.iloc[(ss.alt_page - 1) * PAGE_SIZE: ss.alt_page * PAGE_SIZE].copy()
                fill_images(page["물품식별번호"].astype(str).tolist())
                imgs = img_cache()
                page["사진"] = page["물품식별번호"].astype(str).map(lambda x: imgs.get(x) or None)
                page = page.reset_index(drop=True)
                alt_cols = ["사진", "선택모델", "물품규격명", "업체명", "우선구매", "대표단가", "견적대비",
                            "기관수", "사례수", "최저단가", "최고단가", "최근구매", "주요인도조건", "물품식별번호"]
                if not has_quote:
                    alt_cols.remove("견적대비")
                ev = st.dataframe(page[alt_cols], hide_index=True, width="stretch", row_height=60,
                                  on_select="rerun", selection_mode="single-cell",
                                  key=f"alt_table_{ss.alt_page}_{hash(view_key)}",
                                  column_config={"사진": st.column_config.ImageColumn("사진", width="small"),
                                                 "대표단가": NUM("대표단가", format="%,d"),
                                                 "최저단가": NUM(format="%,d"), "최고단가": NUM(format="%,d"),
                                                 "견적대비": NUM(format="percent"), "최근구매": DAY(format="YYYY-MM-DD"),
                                                 "선택모델": st.column_config.TextColumn("선택", width="small")})
                sel = getattr(getattr(ev, "selection", None), "cells", None) or []
                if sel:
                    r_idx = sel[0][0] if isinstance(sel[0], (list, tuple)) else sel[0].get("row")
                    sel_id = (ss.alt_page, r_idx)
                    if ss.get("last_photo_sel") != sel_id and r_idx is not None and r_idx < len(page):
                        ss.last_photo_sel = sel_id
                        show_photo(page.iloc[int(r_idx)].to_dict())
                else:
                    ss.last_photo_sel = None
                p1, p2, p3 = st.columns([1, 2, 1])
                if p1.button("이전", disabled=ss.alt_page <= 1, width="stretch"):
                    ss.alt_page -= 1
                    st.rerun()
                p2.markdown(f"<div style='text-align:center;padding-top:10px;font-size:14px;color:#6B7684'>"
                            f"<b style='color:#191F28'>{ss.alt_page}</b> / {n_pages} · 모델 {len(alts)}개</div>",
                            unsafe_allow_html=True)
                if p3.button("다음", disabled=ss.alt_page >= n_pages, width="stretch"):
                    ss.alt_page += 1
                    st.rerun()
                st.caption("사진이나 아무 칸을 누르면 크게 볼 수 있어요. 같은 세부품명이면서 규격명의 크기가 같은 모델이에요. "
                           "재질·기능 차이는 반영하지 않으니 사양은 직접 확인하세요. "
                           "여성기업·장애인기업·사회적기업 여부는 이 데이터에 없어요.")
                if INNO:
                    st.caption(f"혁신제품 표시는 조달청 혁신장터 지정 정보({INNO_SRC})에서 물품식별번호가 같은 제품만, 지금 유효한 지정만 붙여요. "
                               "혁신제품은 지정 후 3년간 수의계약이 가능하고, 구매한 공무원은 구매면책으로 보호받아요.")

        # 한눈에 보기 (위쪽 자리에 채움)
        with hero_box:
            with ui.card("hero"):
                if not has_quote:
                    ui.hero("한눈에 보기", "견적 단가를 넣으면", "같은 크기 보통 가격과 비교해요",
                            "위 [업체 견적]에 견적서의 단가를 넣고 [견적 반영]을 누르세요.")
                    if alt_info.get("대안중앙값"):
                        two = f"−{ts['중앙할인율']:.1%}" if ts.get("모델수") else "기록 없음"
                        ui.kpis([("같은 크기 보통 가격", f"{alt_info['대안중앙값']:,.0f}원", alt_info.get("기준")),
                                 ("이 모델 보통 가격", f"{quote.unit_price:,.0f}원"),
                                 ("2단계 경쟁 시 평균", two)])
                elif alt_info.get("헤드1"):
                    oth = (pd.to_numeric(alts_full.loc[alts_full["선택모델"] == "", "대표단가"], errors="coerce").dropna()
                           if not alts_full.empty else pd.Series(dtype=float))
                    if len(oth) >= 3:
                        hc, pc_ = st.columns([1.25, 1], gap="large")
                        with hc:
                            ui.hero("한눈에 보기", alt_info["헤드1"], alt_info["헤드2"], alt_info["기준"],
                                    tone=ui.verdict_tone(alt_info["헤드2"]))
                        with pc_:
                            ui.price_position(oth.quantile(0.1), alt_info["대안중앙값"], oth.quantile(0.9), quote.unit_price,
                                              tone=ui.verdict_tone(alt_info["헤드2"]))
                    else:
                        ui.hero("한눈에 보기", alt_info["헤드1"], alt_info["헤드2"], alt_info["기준"],
                                tone=ui.verdict_tone(alt_info["헤드2"]))
                    two = f"−{ts['중앙할인율']:.1%}" if ts.get("모델수") else "기록 없음"
                    ui.kpis([("견적 단가", f"{quote.unit_price:,.0f}원"),
                             ("같은 크기 보통 가격", f"{alt_info['대안중앙값']:,.0f}원"),
                             ("2단계 경쟁 시 평균", two)])
                    st.code(alt_info["품의문구"], language=None, wrap_lines=True)
                    st.caption("품의서 문구 — 오른쪽 위 아이콘으로 복사해요. · " + alt_info.get("우선구매요약", ""))
                else:
                    ui.hero("한눈에 보기", alt_info.get("판정") or "같은 크기 비교 결과가 없어요")

        # ---- 선택 모델의 구매 사례 ----
        with ui.card("same"):
            ui.section("선택 모델 구매 사례", f"{summary['사례수']}")
            items = [("비교 가능 사례", f"{summary['사례수']}건", f"기관 {summary['기관수']}곳")]
            if summary["사례수"]:
                rng = (f"{summary['최저']:,.0f}원" if summary["최저"] == summary["최고"]
                       else f"{summary['최저'] / 1e4:,.1f}~{summary['최고'] / 1e4:,.1f}만원")
                diff = summary.get("중앙값대비")
                items += [("과거 단가 중앙값", f"{summary['중앙값']:,.0f}원"),
                          ("과거 단가 범위", rng, "모든 사례 동일" if summary["최저"] == summary["최고"] else None)]
                if has_quote:
                    items.append(("견적 vs 중앙값", f"{diff:+.1%}" if diff is not None else "-"))
            ui.kpis(items)
            if has_quote:
                st.caption(f"비교 결과: {summary['판정']}")
            show = ["납품요구일자", "수요기관", "수요기관지역", "수량", "단위", "단가", "인도조건", "업체명",
                    "납품요구번호", "변경차수", "참고"]
            st.dataframe(adopted[show], hide_index=True, width="stretch", height=280,
                         column_config={"단가": NUM(format="%,d"), "납품요구일자": DAY(format="YYYY-MM-DD")})
            with st.expander(f"비교에서 제외한 사례와 이유 ({len(excluded)}건)"):
                st.dataframe(excluded[["제외사유", "납품요구일자", "수요기관", "수량", "단위", "단가", "인도조건",
                                       "납품요구번호", "변경차수"]],
                             hide_index=True, width="stretch",
                             column_config={"단가": NUM(format="%,d"), "납품요구일자": DAY(format="YYYY-MM-DD")})
                st.caption("납품요구번호로 나라장터에서 원자료를 다시 확인할 수 있어요.")
        n1, n2 = st.columns(2)
        if n1.button("← 다른 모델 고르기", width="stretch"):
            go_page("물품 찾기")
        if n2.button("산 기관에 사용 경험 묻기 →", type="primary", width="stretch"):
            go_page("기관 문의")
        ui.footnote("조달청 나라장터쇼핑몰 납품요구 기록 기준 참고자료예요. 가격 적정성 판단은 담당자가 해요.")

# ---------------- ③ 기관 문의 ----------------
if PAGE in ("기관 문의", "검토자료") and ss.model and adopted is None:
    quote, adopted, excluded, summary = make_review(ss.model, review_inputs(ss.model))

if PAGE == "기관 문의":
    if adopted is None:
        need_model()
    else:
        with ui.card("inst"):
            ss.setdefault("my_region", "세종")
            h1, h2 = st.columns([3, 1.2], vertical_alignment="bottom")
            with h2:
                st.selectbox("우리 기관 지역", REGIONS, key="my_region",
                             help="같은 지역 기관을 목록 위쪽에 보여줘요.")
            my_region = None if ss.my_region == "전체" else ss.my_region
            inst = compare.institutions_for_inquiry(adopted, my_region)
            with h1:
                ui.section("이 제품을 산 기관", f"{len(inst)}")
            st.caption("납품요구 기록으로 확인되는 건 '구매한 기관'까지예요. 실제 사용 여부는 회신하는 기관이 직접 골라요. "
                       "같은 지역 기관이 위에 와요.")
            if inst.empty:
                st.info("문의할 기관이 없어요.")
            else:
                st.dataframe(inst, hide_index=True, width="stretch", height=260,
                             column_config={"최근구매": DAY(format="YYYY-MM-DD")})
        if not inst.empty:
            with st.form("ask"):
                ui.section("사용 경험 묻기")
                f1, f2 = st.columns([2, 1])
                target = f1.selectbox("문의할 기관", inst["수요기관"].tolist())
                ss.setdefault("asker", "")
                f2.text_input("담당자(작성자)", key="asker", placeholder="예: 세종시 회계과 김주무관")
                topics = st.multiselect("확인하고 싶은 항목", placeholder="골라 주세요 (여러 개 가능)", options=["설치 범위·추가 비용", "고장·A/S 대응", "실사용 만족도",
                                                         "이용자(어린이·고령자 등) 편의", "납기 준수", "교육·운영"])
                question = st.text_area("질문 내용", placeholder="예: 설치비가 단가에 포함되었는지, 고장 시 대응 기간은 어땠는지 궁금합니다.")
                if st.form_submit_button("문의 등록", type="primary"):
                    if not question.strip() and not topics:
                        st.error("질문을 입력하세요.")
                    else:
                        req_no = inst.loc[inst["수요기관"] == target, "납품요구번호"].iloc[0]
                        full_q = (("[" + ", ".join(topics) + "] ") if topics else "") + question.strip()
                        store.add_inquiry(quote.model_id, ss.model["물품규격명"], target, req_no, ss.asker, full_q)
                        st.success(f"{target}에 문의를 등록했어요.")

        with ui.card("inq"):
            inq = store.inquiries(quote.model_id)
            ui.section("문의 현황", f"{len(inq)}")
            if ss.get("flash"):
                st.success(ss.pop("flash"))
            st.dataframe(inq.fillna("-"), hide_index=True, width="stretch")
            with st.expander("회신 등록 (회신 기관 담당자 화면)"):
                open_q = inq[inq["상태"] == "미회신"]
                if open_q.empty:
                    st.caption("미회신 문의가 없어요.")
                else:
                    with st.form("answer"):
                        qid = st.selectbox("회신할 문의", open_q["문의번호"].tolist(),
                                           format_func=lambda i: f"#{i} {open_q.set_index('문의번호').loc[i, '문의기관']}")
                        responder = st.text_input("회신 기관·담당자")
                        usage = st.radio("이 제품의 사용 여부", store.USAGE_CHOICES, horizontal=True)
                        body = st.text_area("회신 내용")
                        demo = st.checkbox("시연용 가상 회신으로 표시", value=use_sample)
                        if st.form_submit_button("회신 등록", type="primary"):
                            if not body.strip():
                                st.error("회신 내용을 입력하세요.")
                            else:
                                store.add_answer(qid, responder, usage, body.strip(), is_demo=demo)
                                ss.flash = f"#{qid} 문의에 회신을 등록했어요."
                                st.rerun()
        if st.button("검토자료 만들기 →", type="primary", width="stretch"):
            go_page("검토자료")

# ---------------- ④ 검토자료 ----------------
if PAGE == "검토자료":
    if adopted is None:
        need_model()
    elif review_inputs(ss.model)["price"] is None:
        with ui.card("need_quote"):
            st.info("검토자료에는 업체 견적이 들어가요. 견적 비교에서 견적 단가를 먼저 넣어 주세요.")
            if st.button("견적 비교로 가기", type="primary"):
                go_page("견적 비교")
    else:
        with ui.card("report"):
            ui.section("품의서 첨부용 검토자료")
            st.caption("검토요약 · 대안모델비교 · 채택사례 · 제외사례(사유) · 기관문의 5개 시트로 된 엑셀이에요.")
            opinion = st.text_area("담당자 검토 의견", placeholder="예: 인도조건이 같은 사례 기준으로 견적이 중앙값보다 3% 높으나, "
                                                           "설치 범위가 넓어 적정한 수준으로 판단함.")
            inq = store.inquiries(quote.model_id)
            data = report.build_report(ss.model, quote, summary, adopted, excluded, inq, opinion, ss.period,
                                       ss.alts, ss.alt_info)
            st.download_button("엑셀로 받기", data, type="primary",
                               file_name=f"구매검토_{ss.model['물품식별번호']}_{date.today():%Y%m%d}.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

# ---------------- ⑤ 기업 분석 ----------------
if PAGE == "시장 분석":
    if not ss.model:
        need_model()
    else:
        m = ss.model
        kind5 = kind_of(m)
        _sp = compare.spec_of(m["물품규격명"])
        est5 = bool(kind5) and ss.get("kind_loaded") != (m["물품식별번호"], kind5)
        with ui.card("mk_head"):
            ui.hero(f"우리 제품 · {m['물품규격명']}", f"{_sp['label'] if _sp else '같은 규격'} {kind5 or ''} 시장".strip())
            if est5:
                c1, c2 = st.columns([3, 1.2], vertical_alignment="center", gap="medium")
                c1.warning(f"지금은 물품 찾기의 검색 결과만 들어 있어 경쟁사 제품이 빠져 있을 수 있어요. "
                           f"아래 숫자는 추정치예요. 제대로 보려면 '{kind5}' 1년 치 기록을 불러오세요.")
                if c2.button(f"'{kind5}' 1년 치 불러오기", key="load_kind_5", width="stretch", type="primary"):
                    load_kind(m, kind5)
            elif kind5:
                st.caption(kind_loaded_text(kind5))
            tkey5 = (str(m["물품식별번호"]), len(ss.cases))
            if ss.get("tol5_auto_key") != tkey5:   # 같은 크기 업체가 3곳 미만이면 범위를 자동으로 넓힌다
                best5 = 0.0
                for tv in (0.0, 0.05, 0.10):
                    sh = compare.market_targets(ss.cases, str(m["물품식별번호"]), tv)[2].get("업체점유")
                    if sh is not None and len(sh) >= 3:
                        best5 = tv
                        break
                ss.tol5_w, ss.tol5_auto, ss.tol5_auto_key = best5, best5, tkey5
            tol5 = st.select_slider("규격 허용 오차 ", options=[0.0, 0.05, 0.10], key="tol5_w",
                                    format_func=lambda v: "같은 크기" if v == 0 else f"±{v:.0%}")
            if ss.get("tol5_auto") and tol5 == ss.tol5_auto:
                st.caption(f"크기가 완전히 같은 제품을 파는 업체가 적어 ±{tol5:.0%} 범위까지 넓혀 계산했어요.")
        targets, region, mk = compare.market_targets(ss.cases, str(m["물품식별번호"]), tol5)
        if targets.empty:
            st.info("규격명에서 크기를 찾지 못했거나 같은 규격 구매 기록이 없어요.")
        else:
            bands, bi = compare.price_bands(ss.cases, str(m["물품식별번호"]), tol5)
            shares = mk.get("업체점유")
            ours_n = mk.get("우리회사")
            rank = (list(shares.index).index(ours_n) + 1) if shares is not None and ours_n in shares.index else None
            rank_txt = f"{mk['업체수']:,}개 업체 중 {rank}위" if rank else f"판매 업체 {mk['업체수']:,}곳"
            if not bands.empty:
                band_txt = f"{bi['최다가격대']}원"
                band_sub = (f"우리 제품 {ui.won_short(bi['우리가격'])} · " +
                            ("같은 구간" if bi.get("우리가격대") == bi["최다가격대"] else f"{bi.get('우리가격대', '-')}원 구간")
                            if bi.get("우리가격") else f"판매 비중 {bi['최다비중']:.0%}")
            else:
                band_txt, band_sub = "-", ""
            ui.market_tiles(ui.won_short(mk["시장규모"]), mk["우리점유율"], rank_txt, band_txt, band_sub, mk["신규대상"],
                            estimated=est5,
                            period=(f"최근 약 {ss.kind_months}개월" if not est5 and ss.get("kind_months") else "1년"))
            if shares is not None and len(shares):
                with ui.card("shares"):
                    ui.section("점유율 상위 업체")
                    top5 = list(shares.head(5).items())
                    if ours_n in shares.index and ours_n not in dict(top5):
                        top5.append((ours_n, shares[ours_n]))
                    ui.share_bars([(str(n), float(v), n == ours_n) for n, v in top5])
                    st.caption(f"같은 크기 제품 1년 구매금액 기준 · 구매 기관 {mk['기관수']:,}곳")

            # ⑥ 가격대별 판매량
            with ui.card("bands"):
                ui.section("가격대별 판매량")
                if not bands.empty:
                    msg = f"{bi['최다가격대']}원대가 가장 많이 팔려요 ({bi['최다비중']:.0%})."
                    if bi.get("우리가격대"):
                        msg += f" 우리 제품({bi['우리가격']:,.0f}원)은 {bi['우리가격대']}원 구간이에요."
                    st.markdown(msg.replace("~", "\\~"))
                    import altair as alt
                    long = bands.melt(id_vars=["가격대"], value_vars=["우리 제품 가격대", "다른 가격대"],
                                      var_name="구분", value_name="판매 수량")
                    order_ = bands["가격대"].tolist()
                    chart = alt.Chart(long).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
                        x=alt.X("가격대:N", sort=order_, title="단가 구간(원)",
                                axis=alt.Axis(labelAngle=0, labelOverlap="greedy", labelFontSize=11)),
                        y=alt.Y("판매 수량:Q", title="판매 수량", stack=True),
                        color=alt.Color("구분:N", scale=alt.Scale(domain=["우리 제품 가격대", "다른 가격대"],
                                                                range=[ui.BLUE, "#D1D6DB"]),
                                        legend=alt.Legend(orient="bottom", title=None)),
                        tooltip=["가격대", "구분", "판매 수량"]).properties(height=280)
                    st.altair_chart(chart, width="stretch")
                    st.caption("양 끝 5%의 극단적인 가격은 맨 앞·맨 뒤 구간에 합쳤어요.")

            # ⑧ 2단계 경쟁 할인 수준
            ts5 = compare.two_step_discount(ss.cases, str(m["물품식별번호"]), tol5, mk.get("우리회사"))
            with ui.card("twostep"):
                ui.section("2단계 경쟁 할인 수준")
                if ts5.get("모델수"):
                    items = [("같은 크기 전체 평균", f"−{ts5['중앙할인율']:.1%}")]
                    if ts5.get("경쟁사할인율") is not None:
                        items.append(("경쟁사 평균", f"−{ts5['경쟁사할인율']:.1%}"))
                    if ts5.get("우리할인율") is not None:
                        items.append(("우리 회사", f"−{ts5['우리할인율']:.1%}", None, True))
                    ui.kpis(items)
                    with st.expander(f"모델별 할인율 보기 ({ts5['모델수']}개 모델, 2단계 {ts5['2단계건수']}건)"):
                        st.dataframe(ts5["표"].head(20), hide_index=True, width="stretch",
                                     column_config={"일반단가": NUM(format="%,d"), "2단계단가": NUM(format="%,d"),
                                                    "할인율": NUM(format="percent")})
                    st.caption("모델별로 2단계 경쟁 건과 일반 납품요구 건의 단가 중앙값을 비교한 참고치예요.")
                else:
                    st.caption("같은 크기에서 2단계 경쟁과 일반 납품요구 기록이 함께 있는 모델이 없어 계산할 수 없어요.")

            # 영업 대상
            with ui.card("targets"):
                c1, c2 = st.columns([3, 1])
                with c1:
                    ui.section("영업 대상 기관", f"{mk['신규대상']:,}")
                    st.caption("같은 크기 제품을 샀지만 우리 회사 제품은 아직 안 산 기관이에요. 구매금액 순.")
                import io as _io
                buf = _io.BytesIO()
                with pd.ExcelWriter(buf, engine="openpyxl") as xw:
                    targets.to_excel(xw, sheet_name="영업대상기관", index=False)
                    region.reset_index().to_excel(xw, sheet_name="지역별수요", index=False)
                    report.tidy_book(xw.book)
                c2.download_button("엑셀로 받기", buf.getvalue(), width="stretch",
                                   file_name=f"영업대상_{m['물품식별번호']}_{date.today():%Y%m%d}.xlsx",
                                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                c3, c4 = st.columns(2)
                only_new = c3.toggle("신규 영업 대상만", value=True)
                rgn = c4.selectbox("지역", ["전체"] + region.index.tolist(), key="mk_region")
                view = targets[targets["구분"] == "신규 영업 대상"] if only_new else targets
                if rgn != "전체":
                    view = view[view["수요기관지역"].fillna("").str.startswith(rgn)]
                st.dataframe(view, hide_index=True, width="stretch", height=320,
                             column_config={"구매금액": NUM(format="%,d"), "최근구매": DAY(format="YYYY-MM-DD")})

            with ui.card("region"):
                ui.section("지역별 수요")
                import altair as alt
                rg = (region["구매금액"] / 1e6).rename("금액").rename_axis("지역").reset_index()
                rchart = alt.Chart(rg).mark_bar(size=18, color=ui.BLUE, cornerRadiusEnd=4).encode(
                    y=alt.Y("지역:N", sort="-x", title=None,
                            axis=alt.Axis(labelPadding=12, labelLimit=160, labelFontSize=13, ticks=False, domain=False)),
                    x=alt.X("금액:Q", title="구매금액(백만 원)", axis=alt.Axis(labelFontSize=11, grid=True)),
                    tooltip=[alt.Tooltip("지역:N"), alt.Tooltip("금액:Q", title="구매금액(백만 원)", format=",.1f")],
                ).properties(height=max(200, 44 * len(rg)), padding={"left": 28, "right": 28, "top": 8, "bottom": 8})
                st.altair_chart(rchart, width="stretch")


# ---------------- 사전규격 (입찰 전 미리 공개된 구매 계획) ----------------
@st.cache_data(ttl=3600, show_spinner=False)
def bf_specs_cached(_key: str, word: str, days: int):
    return extra_api.bf_specs(_key, word, days)


if PAGE == "사전규격":
    # 사전규격 사업명은 '의자 구입'처럼 넓은 이름으로 적혀서, 세부품명(작업용의자)보다 검색어(의자)가 잘 맞는다
    _kw0, _kind0 = ss.get("kw", "").strip(), (kind_of(ss.model) if ss.model else None)
    default_word = _kw0 if (_kw0 and (not _kind0 or _kw0 in _kind0)) else (_kind0 or _kw0)
    with ui.card("bf_head"):
        if ROLE == "biz":
            ui.hero("입찰 전에 먼저 보기", "곧 사려는 기관을", "미리 찾아요",
                    "사전규격은 입찰공고 전에 기관이 규격을 미리 공개하고 업체 의견을 받는 절차예요. "
                    "의견을 받는 동안 규격서를 보고 영업과 입찰을 준비할 수 있어요.")
        else:
            ui.hero("입찰 전에 먼저 보기", "다른 기관은 규격을", "어떻게 썼을까요?",
                    "사전규격은 입찰공고 전에 규격을 미리 공개하는 절차예요. 같은 물품을 사려는 다른 기관의 "
                    "규격서와 배정예산을 참고해 우리 규격서와 예산을 잡을 수 있어요.")
        b1, b2, b3 = st.columns([2.4, 1.2, 0.8], vertical_alignment="bottom", gap="medium")
        bf_word = b1.text_input("찾을 물품", value=default_word or "", key=f"bf_word_{default_word}",
                                placeholder="예: 책상, 의자, 공기청정기")
        bf_days = b2.selectbox("공개 기간", [30, 60, 90], index=2, format_func=lambda d: f"최근 {d}일")
        b3.button("찾기", type="primary", width="stretch", key="bf_go")
    if not key or use_sample:
        with ui.card("bf_none"):
            st.info("사전규격은 실제 조달청 데이터로만 볼 수 있어요. 인증키를 연결하고 시험용 데이터를 끄세요.")
    elif not bf_word.strip():
        with ui.card("bf_none"):
            st.info("찾을 물품을 입력하세요.")
    else:
        with st.spinner("조달청 사전규격을 찾는 중..."):
            bf, bf_err = bf_specs_cached(key, bf_word.strip(), bf_days)
        if bf_err and bf.empty:
            with ui.card("bf_list"):
                st.error(f"사전규격을 불러오지 못했어요: {bf_err}")
        elif bf.empty:
            with ui.card("bf_list"):
                st.info("이 기간에 공개된 사전규격이 없어요. 기간을 늘리거나 더 넓은 이름(예: 책상 → 가구)으로 찾아보세요.")
        else:
            open_df = bf[bf["상태"] == "의견 접수 중"].sort_values("의견마감")
            with ui.card("bf_open"):
                ui.section(f"'{bf_word.strip()}' 의견 접수 중", f"{len(open_df)}")
                if open_df.empty:
                    st.caption("지금 의견을 받는 사전규격은 없어요. 아래 전체 목록에서 지난 건을 볼 수 있어요.")
                else:
                    st.caption("마감이 가까운 순이에요. 3일 이내 빨강 · 7일 이내 주황.")
                    today_ = date.today()
                    for _, r in open_df.head(8).iterrows():
                        dd = (r["의견마감"].date() - today_).days if pd.notna(r["의견마감"]) else None
                        meta = []
                        if pd.notna(r.get("공개일시")):
                            meta.append(f"공개 {r['공개일시']:%m.%d}")
                        _dn = pd.to_numeric(r.get("납품일수"), errors="coerce")
                        if pd.notna(_dn) and _dn > 0:
                            meta.append(f"납품 {int(_dn)}일")
                        ui.dday_card(dd, str(r["사업명"]), str(r.get("수요기관") or r.get("발주기관") or ""),
                                     " · ".join(meta),
                                     ui.won_short(r["배정예산"]) if pd.notna(r["배정예산"]) and r["배정예산"] > 0 else "예산 미기재",
                                     r.get("규격서") or None)
                    if len(open_df) > 8:
                        st.caption(f"나머지 {len(open_df) - 8}건은 아래 전체 목록에 있어요.")
            with ui.card("bf_list"):
                ui.section("전체 사전규격", f"{len(bf):,}")
                ui.kpis([("의견 접수 중", f"{len(open_df)}건", None, True),
                         ("전체", f"{len(bf)}건", f"최근 {bf_days}일"),
                         ("배정예산 합계", ui.won_short(bf["배정예산"].sum()),
                          f"중앙값 {ui.won_short(bf['배정예산'].median())}")])
                if bf_err:
                    st.caption(f"일부 기간은 불러오지 못했어요 ({bf_err}).")
                st.dataframe(bf, hide_index=True, width="stretch", height=380,
                             column_config={"배정예산": NUM(format="%,d"),
                                            "공개일시": st.column_config.DatetimeColumn(format="YYYY-MM-DD"),
                                            "의견마감": st.column_config.DatetimeColumn(format="YYYY-MM-DD HH:mm"),
                                            "규격서": st.column_config.LinkColumn(display_text="열기"),
                                            "사업명": st.column_config.TextColumn(width="large")})
                st.caption("사업명에 검색어가 들어간 물품 사전규격이에요. '규격서 열기'를 누르면 나라장터 규격서 파일을 받아요. "
                           "입찰공고번호가 있으면 이미 입찰공고가 나온 건이에요.")
                buf = io.BytesIO()
                with pd.ExcelWriter(buf, engine="openpyxl") as xw:
                    bf.to_excel(xw, sheet_name="사전규격", index=False)
                    report.tidy_book(xw.book)
                st.download_button("엑셀로 받기", buf.getvalue(), file_name=f"사전규격_{bf_word.strip()}_{date.today():%Y%m%d}.xlsx",
                                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    ui.footnote("데이터: 조달청 나라장터 사전규격정보서비스 (공공데이터포털 API). 사전규격 내용은 입찰공고 때 바뀔 수 있어요.")

