"""공통 화면 스타일과 작은 부품 (회색 배경 · 흰 카드 · 파란색 하나)."""
from __future__ import annotations

import html

import streamlit as st

BLUE, BLUE_SOFT, BG, CARD, TEXT, SUB, LINE, RED = (
    "#3B6FE8", "#EBF1FE", "#F2F4F6", "#FFFFFF", "#191F28", "#6B7684", "#E5E8EB", "#D63C41")

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700;800&display=swap');
html, body, .stApp, button, input, textarea, select {{font-family:'Noto Sans KR', system-ui, sans-serif;}}
.stApp {{background:{BG};}}
header[data-testid="stHeader"] {{background:transparent;}}
[data-testid="stMainBlockContainer"] {{max-width:1080px; padding-top:1.2rem; padding-bottom:4rem;}}
[data-testid="stSidebar"] {{background:{CARD}; border-right:1px solid {LINE};}}
[data-testid="stSidebar"] [data-testid="stTextInputRootElement"],
[data-testid="stSidebar"] [data-baseweb="select"] > div {{background:{BG};}}

/* 글자 위계 */
.stApp h1 {{font-size:26px; font-weight:800; letter-spacing:-0.3px;}}
.stApp h2, .stApp h3 {{font-size:17px; font-weight:700;}}
[data-testid="stCaptionContainer"], .stApp small {{color:{SUB}; font-size:13px;}}
[data-testid="stWidgetLabel"] p {{font-size:13px; color:{SUB};}}

/* 카드 */
[class*="st-key-card_"] {{background:{CARD}; border:none !important; border-radius:20px; padding:24px 24px 20px;}}
[data-testid="stForm"] {{background:{CARD}; border:none; border-radius:20px; padding:24px;}}
[data-testid="stExpander"] details {{background:{CARD}; border:none; border-radius:16px;}}
[class*="st-key-card_"] [data-testid="stExpander"] details {{background:{BG};}}
[data-testid="stDataFrame"] {{border-radius:12px; overflow:hidden;}}
[data-testid="stCode"] pre {{background:{BG} !important; border-radius:14px;}}
[data-testid="stAlert"] > div {{border-radius:14px; border:none;}}

/* 메뉴 탭 (구버전 baseweb · 신버전 react-aria 모두) */
[data-testid="stTabs"] [role="tablist"] {{background:{CARD}; border-radius:14px; padding:6px; gap:4px;
  flex-wrap:wrap; border:none !important; box-shadow:none !important;}}
[data-testid="stTabs"] [role="tab"] {{border-radius:10px; padding:8px 14px !important; height:auto; color:{SUB};
  border:none !important; margin:0 !important;}}
[data-testid="stTabs"] [role="tab"] p {{font-size:15px; color:{SUB};}}
[data-testid="stTabs"] [role="tab"][aria-selected="true"] {{background:{BG};}}
[data-testid="stTabs"] [role="tab"][aria-selected="true"] p {{font-weight:700; color:{TEXT};}}
[data-testid="stTabs"] [role="tab"]:hover p {{color:{TEXT};}}
[data-testid="stTabs"] .react-aria-SelectionIndicator,
[data-testid="stTabs"] [data-baseweb="tab-highlight"], [data-testid="stTabs"] [data-baseweb="tab-border"] {{display:none !important;}}
[data-testid="stTabs"] [data-orientation="horizontal"]::after, [data-testid="stTabs"] [role="tablist"]::after {{display:none !important;}}
[data-testid="stTabPanel"] {{padding-top:12px;}}
[data-testid="stTabs"] [role="tab"]:focus {{outline:none !important; box-shadow:none !important;}}
[data-testid="stTabs"] [role="tab"][data-focus-visible] {{outline:2px solid {BLUE} !important; outline-offset:2px;}}

/* 버튼 */
.stButton button, .stDownloadButton button, [data-testid="stFormSubmitButton"] button {{
  border-radius:12px; min-height:44px; font-weight:700; border:none;}}
.stButton button[kind="secondary"], .stDownloadButton button[kind="secondary"],
[data-testid="stFormSubmitButton"] button[kind="secondaryFormSubmit"] {{background:{BG}; color:#4E5968;}}

/* 직접 만든 부품 */
.app-head {{display:flex; align-items:center; gap:10px; margin:4px 0 2px;}}
.app-logo {{width:30px; height:30px; border-radius:9px; background:{BLUE}; display:flex; align-items:center; justify-content:center;}}
.app-name {{font-size:19px; font-weight:800; color:{TEXT};}}
.app-desc {{font-size:14px; color:{SUB}; margin:2px 0 14px;}}
.sec {{font-size:17px; font-weight:700; color:{TEXT}; margin:0 0 4px;}}
.sec .cnt {{color:{SUB}; font-weight:500; margin-left:4px;}}
.eyebrow {{font-size:14px; font-weight:500; color:{BLUE};}}
.hero-title {{font-size:26px; font-weight:800; line-height:1.4; letter-spacing:-0.3px; color:{TEXT}; margin:6px 0 4px;}}
.hero-title .em {{color:{BLUE};}}
.hero-sub {{font-size:14px; color:{SUB};}}
.kpis {{display:flex; flex-wrap:wrap; gap:12px; margin:16px 0 4px;}}
.kpi {{flex:1 1 180px; background:#F9FAFB; border-radius:14px; padding:16px; display:flex; flex-direction:column; gap:4px;}}
.kpi.white {{background:{CARD}; border-radius:20px; padding:20px;}}
.kpi .l {{font-size:13px; color:{SUB};}}
.kpi .v {{font-size:20px; font-weight:700; color:{TEXT};}}
.kpi.white .v {{font-size:24px; font-weight:800;}}
.kpi .v.blue {{color:{BLUE};}}
.kpi .s {{font-size:12px; color:{SUB};}}
.badges {{display:flex; gap:6px; flex-wrap:wrap; margin-bottom:6px;}}
.badge {{font-size:12px; font-weight:700; padding:3px 8px; border-radius:6px; background:{BG}; color:#4E5968;}}
.badge.blue {{background:{BLUE_SOFT}; color:{BLUE};}}
.pname {{font-size:22px; font-weight:700; line-height:1.35; color:{TEXT}; margin:0 0 4px;}}
.note {{font-size:12px; color:{SUB}; text-align:center; margin-top:16px; line-height:1.7;}}
.home-eyebrow {{font-size:15px; font-weight:700; color:{BLUE};}}
.home-title {{font-size:36px; font-weight:800; line-height:1.35; letter-spacing:-0.6px; color:{TEXT}; margin:10px 0 8px;}}
.home-title .em {{color:{BLUE};}}
.home-sub {{font-size:16px; color:#4E5968; line-height:1.6; margin-bottom:8px;}}
.roles {{display:flex; flex-wrap:wrap; gap:16px; margin-top:4px;}}
.role {{flex:1 1 380px; background:{CARD}; border-radius:20px; padding:28px; display:flex; flex-direction:column; gap:18px;}}
.role-head {{display:flex; align-items:center; gap:12px;}}
.role-icon {{width:44px; height:44px; border-radius:14px; display:flex; align-items:center; justify-content:center; flex-shrink:0;}}
.role-who {{font-size:13px; font-weight:700;}}
.role-title {{font-size:19px; font-weight:800; color:{TEXT};}}
.steps {{list-style:none; margin:0; padding:0; display:flex; flex-direction:column; gap:12px;}}
.steps li {{display:flex; gap:12px; align-items:flex-start;}}
.steps .n {{width:24px; height:24px; border-radius:50%; background:{BG}; font-size:13px; font-weight:700; color:#4E5968;
  display:flex; align-items:center; justify-content:center; flex-shrink:0;}}
.steps .t {{font-size:15px; font-weight:700; color:{TEXT}; display:block;}}
.steps .d {{font-size:13px; color:{SUB}; display:block;}}
.role-go {{margin-top:auto; border-radius:12px; padding:12px; text-align:center; font-size:14px; font-weight:700;}}
[class*="st-key-card_home"] {{padding:36px 32px 28px !important; border-radius:24px !important;}}
[data-testid="stPills"] button {{border-radius:999px !important;}}
.role.flat {{padding:4px 2px 0; background:transparent;}}
.st-key-card_land {{max-width:960px; margin:40px auto 0; padding:52px 64px 56px !important; border-radius:28px !important; box-shadow:0 2px 12px rgba(0,0,0,.03);}}
.land-logo {{display:flex; flex-direction:column; align-items:center; gap:12px; margin:40px 0 16px;}}
.land-logo .row {{display:flex; align-items:center; gap:10px;}}
.land-logo .mark {{width:34px; height:34px; border-radius:10px; background:{BLUE}; display:flex; align-items:center; justify-content:center;}}
.land-logo .name {{font-size:20px; font-weight:800; letter-spacing:-0.3px; color:{TEXT};}}
.land-logo .desc {{font-size:15px; color:#8B95A1;}}
.land-head {{display:flex; flex-direction:column; align-items:center; text-align:center; gap:16px; margin-bottom:40px;}}
.land-head .eb {{font-size:15px; font-weight:700; color:{BLUE};}}
.land-head h1 {{margin:0; padding:0; font-size:40px; font-weight:800; line-height:1.35; letter-spacing:-0.8px; color:{TEXT};}}
.land-head p {{margin:0; font-size:17px; line-height:1.75; color:#4E5968;}}
[class*="st-key-rp_"] {{border:1px solid {LINE}; border-radius:22px; padding:36px 32px 32px; height:100%; justify-content:space-between; transition:border-color .15s, box-shadow .15s;}}
[class*="st-key-rp_"]:hover {{border-color:#C9D6F8; box-shadow:0 6px 20px rgba(59,111,232,.08);}}
[data-testid="stColumn"]:has([class*="st-key-rp_"]) > [data-testid="stVerticalBlock"] {{height:100%;}}
[data-testid="stLayoutWrapper"]:has(> [class*="st-key-rp_"]) {{flex:1 1 auto;}}
[class*="st-key-rp_"] button {{height:56px; border-radius:14px !important; font-size:16px !important; font-weight:700;}}
.rp-icon {{width:52px; height:52px; border-radius:16px; display:flex; align-items:center; justify-content:center; margin-bottom:22px;}}
.rp-who {{font-size:14px; font-weight:700; margin-bottom:8px;}}
.rp-title {{font-size:23px; font-weight:800; line-height:1.4; letter-spacing:-0.4px; color:{TEXT}; margin-bottom:32px;}}
.rp-steps {{list-style:none; margin:0 0 32px; padding:0; display:flex; flex-direction:column; gap:24px;}}
.rp-steps li {{display:flex; gap:14px; align-items:flex-start; margin:0;}}
.rp-steps .n {{flex-shrink:0; width:26px; height:26px; border-radius:50%; background:{BG}; font-size:13px; font-weight:700; color:#4E5968; display:flex; align-items:center; justify-content:center;}}
.rp-steps .t {{display:block; font-size:16px; font-weight:700; color:{TEXT}; margin-bottom:4px;}}
.rp-steps .d {{display:block; font-size:14.5px; line-height:1.6; color:{SUB};}}
.land-foot {{text-align:center; font-size:13px; line-height:1.7; color:#8B95A1; margin:36px 0 24px;}}
.land {{padding:8px 4px 4px;}}
.st-key-scrolltop {{height:0; overflow:hidden; margin:-1rem 0 0;}}
.role-chip {{display:inline-block; font-size:13px; font-weight:700; border-radius:999px; padding:7px 14px; margin-top:6px;}}
.role-chip.gov {{background:{BLUE_SOFT}; color:{BLUE};}}
.role-chip.biz {{background:#E5E8EB; color:#333D4B;}}
[class*="st-key-nav"] button {{border-radius:12px !important; font-weight:700;}}

/* ===== 여유 있는 간격 (전체 화면) ===== */
[data-testid="stMainBlockContainer"] {{padding-top:1.6rem; padding-bottom:5rem;}}
[data-testid="stMainBlockContainer"] > div > [data-testid="stVerticalBlock"] {{gap:28px;}}
[class*="st-key-card_"] {{padding:44px 48px 40px; border-radius:28px; gap:20px; box-shadow:0 2px 12px rgba(0,0,0,.03);}}
[data-testid="stForm"] {{padding:36px 48px 40px; border-radius:28px; box-shadow:0 2px 12px rgba(0,0,0,.03);}}
[data-testid="stForm"] [data-testid="stVerticalBlock"] {{gap:18px;}}
[data-testid="stWidgetLabel"] {{margin-bottom:4px;}}
[data-testid="stWidgetLabel"] p {{font-size:14px; font-weight:500; color:#4E5968;}}
[data-testid="stCaptionContainer"] p {{font-size:13.5px; line-height:1.75;}}
.stApp [data-baseweb="input"], .stApp [data-baseweb="select"] > div, [data-testid="stNumberInputContainer"],
.stApp [data-baseweb="textarea"] {{border-radius:14px !important;}}
.stApp [data-baseweb="input"], .stApp [data-baseweb="select"] > div, [data-testid="stNumberInputContainer"] {{min-height:52px;}}
.stApp [data-baseweb="input"] input, .stApp [data-baseweb="select"] div {{font-size:15.5px;}}
.stButton button, .stDownloadButton button, [data-testid="stFormSubmitButton"] button,
[data-testid="stPopover"] button {{min-height:52px; border-radius:14px; font-size:15px;}}
[data-testid="stPills"] [data-testid="stButtonGroup"] > div:last-child,
[data-testid="stButtonGroup"]:has(button[data-variant="pills"]) > div:last-child {{gap:10px;}}
button[data-variant="pills"] {{min-height:42px; padding:0 20px !important; border:1px solid {LINE} !important; background:{CARD} !important;}}
button[data-variant="pills"] p {{font-size:15px; color:#333D4B;}}
button[data-variant="pills"]:hover {{background:{BLUE_SOFT} !important; border-color:#C9D6F8 !important;}}
[data-testid="stExpander"] summary {{padding:16px 20px;}}
[data-testid="stDataFrame"] {{border-radius:16px;}}
.sec {{font-size:20px; font-weight:800; letter-spacing:-0.3px; margin:0 0 6px;}}
.hero-title {{font-size:30px; line-height:1.45; margin:10px 0 8px;}}
.hero-sub {{font-size:14.5px; line-height:1.7;}}
.kpis {{gap:16px; margin:24px 0 8px;}}
.kpi {{padding:20px 22px; gap:6px; border-radius:18px;}}
.kpi .l {{font-size:14px;}}
.kpi .v {{font-size:22px;}}
.kpi .s {{font-size:12.5px;}}
.pname {{font-size:24px; line-height:1.4; margin:4px 0 8px;}}
.badges {{gap:8px; margin-bottom:10px;}}
.badge {{padding:4px 10px;}}
.note {{font-size:13px; margin:8px 0 24px;}}
[class*="st-key-card_home"] {{padding:56px 56px 48px !important; border-radius:28px !important;}}
.home-eyebrow {{font-size:15px;}}
.home-title {{font-size:38px; line-height:1.4; letter-spacing:-0.8px; margin:14px 0 14px;}}
.home-sub {{font-size:17px; line-height:1.75; margin-bottom:28px;}}

[data-testid="stSelectbox"] [role="group"], [data-testid="stMultiSelect"] [role="group"] {{min-height:52px; border-radius:14px !important;}}
[data-testid="stSelectbox"] [role="group"] input {{font-size:15.5px;}}
[data-testid="stTextInputRootElement"], [data-testid="stDateInputField"], [data-testid="stDateInput"] [data-baseweb="input"] {{height:52px; min-height:52px; border-radius:14px !important;}}
[data-testid="stTextInputRootElement"] > div, [data-testid="stTextInputRootElement"] input {{height:100%;}}
[data-testid="stTextInputRootElement"] input {{font-size:15.5px;}}
/* 상단 바 */
.st-key-topbar {{background:{CARD}; border-radius:20px; padding:10px 14px 10px 24px; box-shadow:0 2px 12px rgba(0,0,0,.03);}}
.tb-logo {{display:flex; align-items:center; gap:10px; white-space:nowrap;}}
.tb-logo .mark {{width:30px; height:30px; border-radius:9px; background:{BLUE}; display:flex; align-items:center; justify-content:center; flex-shrink:0;}}
.tb-logo .name {{font-size:17px; font-weight:800; letter-spacing:-0.3px; color:{TEXT};}}
.st-key-nav [data-testid="stButtonGroup"] > div:last-child {{gap:8px; flex-wrap:wrap;}}
.st-key-nav button {{border:none !important; background:transparent !important; border-radius:12px !important;
  padding:10px 18px !important; min-height:44px; box-shadow:none !important;}}
.st-key-nav button p {{font-size:15px; font-weight:500; color:#4E5968;}}
.st-key-nav button:hover {{background:{BG} !important;}}
.st-key-nav button[aria-checked="true"] {{background:{BLUE_SOFT} !important;}}
.st-key-nav button[aria-checked="true"] p {{color:{BLUE}; font-weight:700;}}
.role-tag {{display:inline-block; white-space:nowrap; font-size:13px; font-weight:700; border-radius:999px; padding:7px 14px;}}
.role-tag.gov {{background:{BLUE_SOFT}; color:{BLUE};}}
.role-tag.biz {{background:{BG}; color:#333D4B;}}
.st-key-rolechg button {{background:transparent !important; color:{SUB} !important; font-weight:500; min-height:44px;}}
.st-key-rolechg button:hover {{background:{BG} !important;}}
.st-key-rolechg button p {{font-size:14px; white-space:nowrap;}}

/* 조회 기간 줄 */
.st-key-periodrow {{border-top:1px solid {BG}; padding-top:28px;}}
.pr-t {{font-size:15px; font-weight:700; color:{TEXT};}}
.pr-d {{font-size:14px; color:{SUB}; margin-top:4px;}}
[data-testid="stPopover"] button {{background:{BG} !important; border:none !important; color:#4E5968; font-weight:700; min-height:44px;}}

/* ===== 창 크기 대응 ===== */
.st-key-topbar [data-testid="stMarkdownContainer"] {{margin-bottom:0 !important;}}
.st-key-topbar [data-testid="stHorizontalBlock"] {{flex-wrap:wrap; row-gap:6px; align-items:center;}}
.st-key-topbar [data-testid="stColumn"] {{width:auto !important; flex:0 0 auto !important; min-width:0 !important;}}
.st-key-topbar [data-testid="stColumn"]:nth-child(2) {{flex:1 1 auto !important;}}
.st-key-topbar [data-testid="stColumn"]:nth-child(3) {{margin-left:auto;}}
.st-key-nav [data-testid="stButtonGroup"] > div:last-child {{flex-wrap:nowrap;}}
.st-key-nav button p, .st-key-rolechg button p, .tb-logo .name {{white-space:nowrap;}}
[data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"] {{flex-wrap:wrap;}}
[data-testid="stMainBlockContainer"] [data-testid="stColumn"] {{min-width:min(180px, 100%);}}
@media (max-width: 1100px) {{
  .st-key-topbar [data-testid="stColumn"]:nth-child(2) {{order:4; flex:1 1 100% !important;}}
  .st-key-topbar [data-testid="stColumn"]:nth-child(3) {{margin-left:auto;}}
  .st-key-topbar {{padding:12px 16px;}}
}}
@media (max-width: 900px) {{
  [class*="st-key-card_"], [data-testid="stForm"] {{padding:32px 28px 28px !important; border-radius:24px !important;}}
  .st-key-card_land {{padding:40px 28px !important;}}
  .home-title, .land-head h1 {{font-size:30px;}}
  .hero-title {{font-size:24px;}}
}}
@media (max-width: 640px) {{
  [class*="st-key-card_"], [data-testid="stForm"] {{padding:24px 20px !important;}}
  .st-key-nav button {{padding:8px 12px !important;}}
  .home-title, .land-head h1 {{font-size:26px;}}
}}

/* 상단 바 통일: 높이 40px · 모서리 12px · 같은 가운데 줄 */
.st-key-topbar [data-testid="stMarkdownContainer"] p {{margin:0 !important;}}
.st-key-topbar [data-testid="stColumn"] > [data-testid="stVerticalBlock"] {{justify-content:center;}}
.st-key-nav button {{height:40px !important; min-height:40px !important; padding:0 16px !important; display:inline-flex; align-items:center;}}
.role-tag {{display:inline-flex !important; align-items:center; height:40px; padding:0 16px !important; border-radius:12px !important; font-size:14px !important; vertical-align:middle;}}
.st-key-rolechg button {{height:40px !important; min-height:40px !important; padding:0 16px !important; border-radius:12px !important;
  background:transparent !important; border:1px solid {LINE} !important;}}
.st-key-rolechg button:hover {{background:{BG} !important;}}
.st-key-rolechg button p {{font-size:14px !important; font-weight:500; color:#4E5968;}}
.tb-logo {{height:40px;}}

/* 제품 카드: 사진은 왼쪽 작게, 설명은 오른쪽 */
.st-key-card_product [data-testid="stHorizontalBlock"] {{flex-wrap:nowrap !important; gap:32px !important; align-items:flex-start;}}
.st-key-card_product [data-testid="stColumn"]:first-child {{flex:0 0 168px !important; width:168px !important; min-width:168px !important;}}
.st-key-card_product [data-testid="stColumn"]:last-child {{flex:1 1 auto !important; width:auto !important; min-width:0 !important;}}
.st-key-card_product [data-testid="stImage"] img {{border-radius:16px; border:1px solid {LINE}; background:{CARD}; max-height:168px; object-fit:contain;}}
.st-key-card_product .stButton button {{min-height:40px; height:40px; font-size:14px;}}
@media (max-width: 520px) {{
  .st-key-card_product [data-testid="stHorizontalBlock"] {{flex-wrap:wrap !important;}}
  .st-key-card_product [data-testid="stColumn"]:first-child {{flex:0 0 140px !important; width:140px !important; min-width:140px !important;}}
}}

/* 검색 카드 아래쪽(자주 찾는 물품 · 조회 기간)은 촘촘하게 */
.st-key-kw_watch, [class*="st-key-kw_watch"] {{display:none !important;}}
.st-key-card_home [data-testid="stElementContainer"]:has(> [class*="st-key-kw_watch"]) {{display:none !important;}}
.st-key-periodrow {{padding-top:16px !important; margin-top:-6px;}}
.st-key-periodrow [data-testid="stHorizontalBlock"] {{flex-wrap:nowrap !important;}}
.st-key-periodrow [data-testid="stColumn"]:last-child {{flex:0 0 auto !important; width:auto !important; min-width:0 !important;}}
.st-key-periodrow [data-testid="stPopover"] button {{min-height:40px; height:40px; padding:0 16px;}}
.st-key-card_home [data-testid="stPills"] {{margin-top:-4px;}}

/* ===== 구분 색 (모든 화면 공통) ===== */
.badge {{display:inline-flex; align-items:center; gap:5px;}}
.badge i {{width:6px; height:6px; border-radius:50%; display:inline-block;}}
.badge.inno {{background:#F1ECFF; color:#6B3FE0;}} .badge.inno i {{background:#7C4DFF;}}
.badge.exc {{background:#FFF1E3; color:#C25E05;}} .badge.exc i {{background:#F08A24;}}
.badge.sme {{background:#E6F6EE; color:#0B7A45;}} .badge.sme i {{background:#12A660;}}
.badge.mas {{background:{BLUE_SOFT}; color:#2E5CCB;}} .badge.mas i {{background:{BLUE};}}

/* 구매 조건 버튼: 색 점 + 고르면 그 색으로 채움 */
.st-key-cond button[data-variant="pills"] {{position:relative;}}
.st-key-cond button[data-variant="pills"]::before {{content:""; width:8px; height:8px; border-radius:50%; margin-right:8px; display:inline-block; flex-shrink:0;}}
.st-key-cond button[data-variant="pills"]:nth-of-type(1)::before {{background:#7C4DFF;}}
.st-key-cond button[data-variant="pills"]:nth-of-type(2)::before {{background:#F08A24;}}
.st-key-cond button[data-variant="pills"]:nth-of-type(3)::before {{background:#12A660;}}
.st-key-cond button[data-variant="pills"]:nth-of-type(4)::before {{background:{BLUE};}}
.st-key-cond button[data-variant="pills"]:nth-of-type(1)[aria-checked="true"], .st-key-cond button[data-variant="pills"]:nth-of-type(1)[aria-pressed="true"] {{background:#7C4DFF !important; border-color:#7C4DFF !important;}}
.st-key-cond button[data-variant="pills"]:nth-of-type(2)[aria-checked="true"], .st-key-cond button[data-variant="pills"]:nth-of-type(2)[aria-pressed="true"] {{background:#F08A24 !important; border-color:#F08A24 !important;}}
.st-key-cond button[data-variant="pills"]:nth-of-type(3)[aria-checked="true"], .st-key-cond button[data-variant="pills"]:nth-of-type(3)[aria-pressed="true"] {{background:#12A660 !important; border-color:#12A660 !important;}}
.st-key-cond button[data-variant="pills"]:nth-of-type(4)[aria-checked="true"], .st-key-cond button[data-variant="pills"]:nth-of-type(4)[aria-pressed="true"] {{background:{BLUE} !important; border-color:{BLUE} !important;}}
.st-key-cond button[data-variant="pills"][aria-checked="true"] p, .st-key-cond button[data-variant="pills"][aria-pressed="true"] p {{color:#fff !important; font-weight:700;}}
.st-key-cond button[data-variant="pills"][aria-checked="true"]::before, .st-key-cond button[data-variant="pills"][aria-pressed="true"]::before {{background:#fff !important;}}

/* 한눈에 보기 띠 */
.ss {{display:grid; grid-template-columns:repeat(4, minmax(0,1fr)); gap:14px; margin-top:8px;}}
.ss-t {{background:#F9FAFB; border-radius:18px; padding:18px 20px; min-width:0;}}
.ss-t .l {{font-size:13px; color:{SUB};}}
.ss-t .v {{font-size:22px; font-weight:800; color:{TEXT}; margin-top:6px; letter-spacing:-0.4px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}}
.ss-t .v span {{font-size:14px; font-weight:500; color:#8B95A1; margin-left:2px;}}
.ss-t .nb {{font-size:15px; font-weight:800; color:#333D4B; margin-top:8px; line-height:1.5;}}
.ss-t.inno {{background:#F1ECFF;}} .ss-t.inno .l {{color:#6B3FE0;}} .ss-t.inno .nb {{color:#4B2BA8;}}
@media (max-width: 900px) {{ .ss {{grid-template-columns:repeat(2, minmax(0,1fr));}} }}

/* 사진 카드 (카드 전체가 버튼) */
[class*="st-key-pc_"] {{position:relative; border:1px solid {LINE}; border-radius:20px; overflow:hidden; background:{CARD};
  gap:0 !important; transition:transform .15s, box-shadow .15s, border-color .15s;}}
[class*="st-key-pc_"]:hover {{transform:translateY(-3px); box-shadow:0 10px 24px rgba(25,31,40,.08); border-color:#C9D6F8;}}
[class*="st-key-pc_"] [data-testid="stElementContainer"]:has(.stButton) {{position:absolute !important; inset:0 !important; z-index:3;
  margin:0 !important; width:100% !important; max-width:none !important; height:100% !important;}}
[class*="st-key-pc_"] .stButton, [class*="st-key-pc_"] .stButton button {{width:100% !important; height:100% !important; max-width:none !important;
  opacity:0; cursor:pointer;}}
[class*="st-key-pc_"] [data-testid="stMarkdownContainer"] {{margin-bottom:0 !important;}}
.pc-img {{height:160px; background:#F6F7F9; display:flex; align-items:center; justify-content:center;}}
.pc-img img {{max-width:88%; max-height:140px; object-fit:contain;}}
.pc-noimg {{font-size:13px; color:#B0B8C1;}}
.pc-body {{padding:14px 18px 18px;}}
.pc-body .badges {{min-height:24px; margin-bottom:8px;}}
.pc-name {{font-size:15px; font-weight:700; line-height:1.45; height:44px; overflow:hidden; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; color:{TEXT};}}
.pc-foot {{display:flex; align-items:baseline; justify-content:space-between; margin-top:12px; gap:8px;}}
.pc-price {{font-size:19px; font-weight:800; color:{TEXT}; white-space:nowrap;}}
.pc-sub {{font-size:12.5px; color:#8B95A1; white-space:nowrap;}}
.st-key-card_pcards [data-testid="stHorizontalBlock"] {{row-gap:16px;}}

/* 사진 카드 작은 버전 · 견적 대비 */
.pc.small .pc-img {{height:120px;}} .pc.small .pc-img img {{max-height:104px;}}
.pc-delta {{font-size:14px; font-weight:800; color:#0B7A45; white-space:nowrap;}}
.pc-sub2 {{font-size:12px; color:#8B95A1; margin-top:4px;}}
/* 가격 위치 막대 */
.pp {{padding:8px 4px 0;}}
.pp-bar {{position:relative; height:64px;}}
.pp-track {{position:absolute; left:0; right:0; top:30px; height:10px; border-radius:6px; background:linear-gradient(90deg,#E6F6EE,#F2F4F6 50%,#FDECEC);}}
.pp-mid {{position:absolute; top:22px; width:2px; height:26px; background:#8B95A1; transform:translateX(-1px);}}
.pp-midl {{position:absolute; top:0; font-size:12px; color:{SUB}; transform:translateX(-50%); white-space:nowrap;}}
.pp-dot {{position:absolute; top:20px; width:30px; height:30px; border-radius:50%; border:4px solid #fff; box-shadow:0 2px 8px rgba(0,0,0,.2); transform:translateX(-50%); box-sizing:border-box;}}
.pp-lab {{display:flex; justify-content:space-between; gap:8px; font-size:12.5px; color:#8B95A1; margin-top:4px;}}
.st-key-card_hero [data-testid="stHorizontalBlock"] {{align-items:center;}}
/* D-day 카드 */
.dd {{display:grid; grid-template-columns:78px 1fr auto; gap:18px; align-items:center; border:1px solid {LINE}; border-radius:18px; padding:16px 20px; margin-bottom:12px; background:{CARD};}}
.dd-day {{text-align:center; border-radius:14px; padding:10px 0;}}
.dd-day .t {{font-size:11px; font-weight:700;}} .dd-day .d {{font-size:21px; font-weight:800; letter-spacing:-0.4px;}}
.dd-day.red {{background:#FDECEC; color:#D63C41;}} .dd-day.orange {{background:#FFF1E3; color:#C25E05;}} .dd-day.gray {{background:{BG}; color:#4E5968;}}
.dd-title {{font-size:15.5px; font-weight:700; color:{TEXT}; line-height:1.45;}}
.dd-meta {{font-size:13px; color:#8B95A1; margin-top:4px;}}
.dd-right {{text-align:right; white-space:nowrap;}}
.dd-budget {{font-size:18px; font-weight:800; color:{TEXT};}}
.dd-link {{display:inline-block; margin-top:4px; font-size:13px; font-weight:700; color:{BLUE} !important; text-decoration:none;}}
@media (max-width: 640px) {{ .dd {{grid-template-columns:64px 1fr;}} .dd-right {{grid-column:1 / -1; text-align:left;}} }}
/* 시장 분석 */
.ss-t.blue {{background:{BLUE_SOFT};}} .ss-t.blue .l, .ss-t.blue .mk-s {{color:#2E5CCB;}} .ss-t.blue .v {{color:{BLUE};}}
.ss-t.green {{background:#E6F6EE;}} .ss-t.green .l, .ss-t.green .mk-s {{color:#0B7A45;}} .ss-t.green .v {{color:#0B7A45;}}
.ss-t .v.sm {{font-size:19px;}}
.mk-bar {{height:6px; border-radius:4px; background:#D6E2FC; margin-top:10px;}} .mk-bar div {{height:6px; border-radius:4px; background:{BLUE};}}
.mk-s {{font-size:11.5px; margin-top:6px; line-height:1.45;}} .mk-s.gray {{color:#8B95A1;}}
.sbs {{display:flex; flex-direction:column; gap:10px;}}
.sb {{display:grid; grid-template-columns:minmax(120px, 200px) 1fr 56px; align-items:center; gap:12px; font-size:13.5px; color:#333D4B;}}
.sb .n {{overflow:hidden; text-overflow:ellipsis; white-space:nowrap;}}
.sb .t {{height:10px; border-radius:5px; background:{BG};}} .sb .t div {{height:10px; border-radius:5px; background:#B0B8C1;}}
.sb .p {{text-align:right; font-weight:700;}}
.sb.ours {{color:{BLUE}; font-weight:700;}} .sb.ours .t {{background:{BLUE_SOFT};}} .sb.ours .t div {{background:{BLUE};}}
.hero-title .em.red {{color:#D63C41;}} .hero-title .em.green {{color:#0B7A45;}}

/* 검색칸 한 줄 (좁은 화면에서만 줄바꿈) */
.st-key-searchrow [data-testid="stHorizontalBlock"] {{flex-wrap:nowrap !important;}}
.st-key-searchrow [data-testid="stColumn"] {{min-width:0 !important;}}
@media (max-width: 760px) {{
  .st-key-searchrow [data-testid="stHorizontalBlock"] {{flex-wrap:wrap !important;}}
  .st-key-searchrow [data-testid="stColumn"] {{flex:1 1 45% !important; min-width:45% !important;}}
  .st-key-searchrow [data-testid="stColumn"]:last-child {{flex:1 1 100% !important;}}
}}
/* 표가 카드 밖으로 나가지 않게 */
[data-testid="stDataFrame"], [data-testid="stElementContainer"]:has(> [data-testid="stDataFrame"]) {{max-width:100% !important;}}
[class*="st-key-card_"] {{min-width:0; max-width:100%;}}
[data-testid="stColumn"] {{min-width:0;}}
.pc-noimg {{display:flex; flex-direction:column; align-items:center; gap:6px; font-size:12px; color:#B0B8C1;}}
.est {{display:inline-block; margin-left:6px; font-size:11px; font-weight:700; color:#C25E05; background:#FFF1E3; border-radius:6px; padding:1px 6px; vertical-align:1px;}}

/* 시장 분석: 숫자 칸과 아래 카드 사이, 점유율 막대 사이 여유 */
.ss.mk {{margin-bottom:28px;}}
.sbs {{gap:16px !important; margin:14px 0 18px;}}
.sb {{font-size:14.5px !important;}}
.sb .t {{height:12px !important; border-radius:6px !important;}} .sb .t div {{height:12px !important; border-radius:6px !important;}}
.st-key-card_shares .sec {{margin-bottom:4px;}}
</style>
"""

LOGO = ('<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.4" '
        'stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M6 7l1 12h10l1-12M9 7V5h6v2"/></svg>')


def setup():
    st.markdown(CSS, unsafe_allow_html=True)


def _md(x: str):
    st.markdown(x, unsafe_allow_html=True)


def esc(x) -> str:
    return html.escape(str(x)) if x is not None else ""


def card(name: str):
    """흰 카드 하나 (with 문으로 사용)."""
    return st.container(border=True, key=f"card_{name}")


def header(desc: str):
    _md(f'<div class="app-head"><div class="app-logo">{LOGO}</div>'
        f'<span class="app-name">물품 구매검토</span></div><div class="app-desc">{esc(desc)}</div>')


def section(title: str, count=None):
    c = f'<span class="cnt">{esc(count)}</span>' if count is not None else ""
    _md(f'<div class="sec">{esc(title)}{c}</div>')


def verdict_tone(text: str) -> str:
    """'비싸요' → 빨강, '싸요' → 초록 (가격 막대의 점 색과 같게)."""
    t = str(text or "")
    if "비싸" in t:
        return "red"
    if "싸" in t:
        return "green"
    return ""


def hero(eyebrow: str, line1: str, line2: str = "", sub: str = "", tone: str = ""):
    l2 = f'<br><span class="em {tone}">{esc(line2)}</span>' if line2 else ""
    s = f'<div class="hero-sub">{esc(sub)}</div>' if sub else ""
    _md(f'<div class="eyebrow">{esc(eyebrow)}</div><div class="hero-title">{esc(line1)}{l2}</div>{s}')


def kpis(items: list, white: bool = False):
    """items: (라벨, 값) 또는 (라벨, 값, 보조, 파란색여부)."""
    cells = []
    for it in items:
        label, value = it[0], it[1]
        sub = it[2] if len(it) > 2 else None
        blue = it[3] if len(it) > 3 else False
        cells.append(f'<div class="kpi{" white" if white else ""}"><span class="l">{esc(label)}</span>'
                     f'<span class="v{" blue" if blue else ""}">{esc(value)}</span>'
                     + (f'<span class="s">{esc(sub)}</span>' if sub else "") + "</div>")
    _md(f'<div class="kpis">{"".join(cells)}</div>')


TAG_COLOR = (("혁신", "inno"), ("우수", "exc"), ("중소", "sme"), ("MAS", "mas"), ("다수공급", "mas"))


def tag_class(label: str) -> str:
    """구분 배지 색: 보라 혁신 · 주황 우수 · 초록 중소 · 파랑 다수공급자(MAS). 모든 화면 공통."""
    for word, cls in TAG_COLOR:
        if word in label:
            return cls
    return ""


def badge_html(label: str, blue: bool = False) -> str:
    cls = tag_class(label) or ("blue" if blue else "")
    dot = "<i></i>" if tag_class(label) else ""
    return f'<span class="badge {cls}">{dot}{esc(label)}</span>'


def badges(tags: list[tuple[str, bool]]):
    if not tags:
        return
    _md('<div class="badges">' + "".join(badge_html(t, b) for t, b in tags) + "</div>")


def won_short(v) -> str:
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "-"
    if v != v:
        return "-"
    if v >= 1e8:
        return f"{v / 1e8:,.1f}억".replace(".0억", "억") + " 원"
    if v >= 1e4:
        t = f"{v / 1e4:,.1f}".rstrip("0").rstrip(".")
        return f"{t}만 원"
    return f"{v:,.0f}원"


def won_range(lo, hi) -> str:
    """가격 범위를 짧게: 17.9만~42만 원"""
    try:
        lo, hi = float(lo), float(hi)
    except (TypeError, ValueError):
        return "-"
    if lo >= 1e4 and hi >= 1e4 and hi < 1e8:
        f = lambda v: f"{v / 1e4:,.1f}".rstrip("0").rstrip(".")
        return f"{f(lo)}~{f(hi)}만 원"
    return f"{won_short(lo)}~{won_short(hi)}"


def summary_strip(tiles: list[tuple[str, str, str]], note: tuple[str, str, str] | None = None):
    """검색 결과 한눈에 보기 띠: (라벨, 큰 숫자, 단위) 3개 + 안내 칸."""
    cells = "".join(f'<div class="ss-t"><div class="l">{esc(l)}</div><div class="v">{esc(v)}<span>{esc(u)}</span></div></div>'
                    for l, v, u in tiles)
    if note:
        l, body, kind = note
        cells += f'<div class="ss-t {kind}"><div class="l">{esc(l)}</div><div class="nb">{body}</div></div>'
    _md(f'<div class="ss">{cells}</div>')


def product_card(img: str | None, tags: list[str], name: str, price: str, sub: str, delta: str | None = None,
                 small: bool = False):
    pic = (f'<img src="{esc(img)}" alt="">' if img else
           '<div class="pc-noimg"><svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="#C4CBD3" '
           'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="3"/>'
           '<circle cx="9" cy="10" r="1.8"/><path d="M21 16l-5-5-8 8"/></svg><span>등록된 사진이 없어요</span></div>')
    tg = "".join(badge_html(t) for t in tags)
    right = (f'<span class="pc-delta">{esc(delta)}</span>' if delta else f'<span class="pc-sub">{esc(sub)}</span>')
    _md(f'<div class="pc{" small" if small else ""}"><div class="pc-img">{pic}</div><div class="pc-body">'
        f'<div class="badges">{tg}</div><div class="pc-name">{esc(name)}</div>'
        f'<div class="pc-foot"><span class="pc-price">{esc(price)}</span>{right}</div>'
        + (f'<div class="pc-sub2">{esc(sub)}</div>' if delta else "") + '</div></div>')


def price_position(lo: float, mid: float, hi: float, quote: float, tone: str | None = None):
    """싼 편 ~ 비싼 편 사이에서 견적이 어디쯤인지 보여주는 막대."""
    a, b = min(lo, quote), max(hi, quote)
    span = (b - a) or 1
    pos = lambda v: max(0.0, min(100.0, (v - a) / span * 100))
    if tone is not None:     # 결론 문장과 같은 색 (빨강 비싸요 · 초록 싸요 · 파랑 비슷해요)
        color = {"red": "#D63C41", "green": "#0B7A45"}.get(tone, "#3B6FE8")
    else:
        color = "#D63C41" if quote > mid * 1.02 else ("#0B7A45" if quote < mid * 0.98 else "#3B6FE8")
    _md(f'<div class="pp"><div class="pp-bar"><div class="pp-track"></div>'
        f'<div class="pp-mid" style="left:{pos(mid):.1f}%"></div>'
        f'<div class="pp-midl" style="left:{pos(mid):.1f}%">보통 {esc(won_short(mid))}</div>'
        f'<div class="pp-dot" style="left:{pos(quote):.1f}%;background:{color}"></div></div>'
        f'<div class="pp-lab"><span>싼 편 {esc(won_short(lo))}</span>'
        f'<span style="color:{color};font-weight:700">우리 견적 {esc(won_short(quote))}</span>'
        f'<span>비싼 편 {esc(won_short(hi))}</span></div></div>')


def dday_card(days: int | None, title: str, org: str, meta: str, budget: str, url: str | None):
    if days is None:
        cls, top, big = "gray", "의견", "마감"
    else:
        cls = "red" if days <= 3 else ("orange" if days <= 7 else "gray")
        top, big = "의견 마감", ("D-DAY" if days == 0 else f"D-{days}")
    link = (f'<a class="dd-link" href="{esc(url)}" target="_blank" rel="noopener">규격서 열기 →</a>' if url else "")
    _md(f'<div class="dd"><div class="dd-day {cls}"><div class="t">{top}</div><div class="d">{big}</div></div>'
        f'<div class="dd-main"><div class="dd-title">{esc(title)}</div><div class="dd-meta">{esc(org)} · {esc(meta)}</div></div>'
        f'<div class="dd-right"><div class="dd-budget">{esc(budget)}</div>{link}</div></div>')


def market_tiles(size: str, share: float, rank: str, band: str, band_sub: str, new_n: int, estimated: bool = False,
                 period: str = "1년"):
    w = max(2.0, min(100.0, share * 100 * 4))   # 25%를 가득 찬 막대로
    est = '<span class="est">추정</span>' if estimated else ""
    _md(f'<div class="ss mk">'
        f'<div class="ss-t"><div class="l">시장 규모 ({esc(period)}){est}</div><div class="v">{esc(size)}</div></div>'
        f'<div class="ss-t blue"><div class="l">우리 점유율{est}</div><div class="v">{share:.1%}</div>'
        f'<div class="mk-bar"><div style="width:{w:.0f}%"></div></div><div class="mk-s">{esc(rank)}</div></div>'
        f'<div class="ss-t"><div class="l">많이 팔리는 가격대</div><div class="v sm">{esc(band)}</div><div class="mk-s gray">{esc(band_sub)}</div></div>'
        f'<div class="ss-t green"><div class="l">새로 영업할 기관{est}</div><div class="v">{new_n:,}<span>곳</span></div>'
        f'<div class="mk-s">같은 크기를 샀지만 우리 제품은 안 산 곳</div></div></div>')


def share_bars(rows: list[tuple[str, float, bool]]):
    top = max([r[1] for r in rows] + [0.0001])
    items = "".join(f'<div class="sb{" ours" if ours else ""}"><span class="n">{esc(name)}{" (우리)" if ours else ""}</span>'
                    f'<div class="t"><div style="width:{max(2, v / top * 100):.0f}%"></div></div><span class="p">{v:.1%}</span></div>'
                    for name, v, ours in rows)
    _md(f'<div class="sbs">{items}</div>')


def product_name(name: str):
    _md(f'<div class="pname">{esc(name)}</div>')


def footnote(text: str):
    _md(f'<div class="note">{esc(text)}</div>')


DOC_ICON = ('<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#3B6FE8" stroke-width="2" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 3h7l5 5v13H7z"/>'
            '<path d="M14 3v5h5M10 13h6M10 17h4"/></svg>')
CHART_ICON = ('<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#4E5968" stroke-width="2" '
              'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/></svg>')


INTRO = {
    "gov": ("수요기관 · 구매 담당", "사려는 물건,<br>다른 기관은 <span class=\"em\">얼마에</span> 샀을까요?",
            "품명이나 모델명을 검색하고, 표에서 모델을 누르면 바로 견적 비교로 넘어가요."),
    "biz": ("조달업체 · 판매 담당", "우리 제품,<br>어느 기관이 <span class=\"em\">얼마에</span> 사고 있을까요?",
            "우리 회사 모델을 검색하고, 표에서 모델을 누르면 바로 시장 분석으로 넘어가요."),
}


def home_intro(role: str = "gov"):
    eb, title, sub = INTRO[role]
    _md(f'<div class="home-eyebrow">{esc(eb)}</div><div class="home-title">{title}</div>'
        f'<div class="home-sub">{esc(sub)}</div>')


def landing_head():
    _md('<div class="land"><div class="home-eyebrow">공공기관 실제 구매 기록으로 확인해요</div>'
        '<div class="home-title">어떤 일로 오셨어요?</div>'
        '<div class="home-sub">고른 쪽에 맞춰 필요한 메뉴만 보여드려요. 나중에 위쪽에서 언제든 바꿀 수 있어요.</div></div>')


def role_card(role: str):
    """첫 화면 역할 선택 카드 (버튼은 app에서 붙인다)."""
    if role == "gov":
        html = _role(DOC_ICON, BLUE_SOFT, "수요기관 · 구매 담당", BLUE, "견적이 적정한지 확인해요",
                     [("물품 찾기", "사려는 모델을 검색하고 눌러요"),
                      ("견적 비교", "같은 크기 다른 제품 보통 가격과 비교해요"),
                      ("기관 문의 · 검토자료", "산 기관에 묻고, 품의서 첨부 엑셀을 받아요")], None, None, None)
    else:
        html = _role(CHART_ICON, BG, "조달업체 · 판매 담당", "#4E5968", "우리 제품 시장을 살펴봐요",
                     [("우리 제품 찾기", "우리 회사 모델을 검색하고 눌러요"),
                      ("시장 · 가격대 보기", "점유율, 많이 팔리는 가격대, 2단계 할인을 봐요"),
                      ("영업 대상 찾기", "같은 크기를 샀지만 우리 제품은 안 산 기관을 받아요")], None, None, None)
    _md(html.replace('class="role"', 'class="role flat"'))


def role_chip(role: str):
    txt = "수요기관(구매)으로 보는 중" if role == "gov" else "조달업체(판매)로 보는 중"
    _md(f'<div class="role-chip {role}">{esc(txt)}</div>')


def _role(icon, icon_bg, who, who_color, title, steps, go, go_bg, go_color):
    li = "".join(f'<li><span class="n">{i}</span><span><span class="t">{esc(t)}</span>'
                 f'<span class="d">{esc(d)}</span></span></li>' for i, (t, d) in enumerate(steps, 1))
    return (f'<div class="role"><div class="role-head"><div class="role-icon" style="background:{icon_bg}">{icon}</div>'
            f'<div><div class="role-who" style="color:{who_color}">{esc(who)}</div><div class="role-title">{esc(title)}</div></div></div>'
            f'<ol class="steps">{li}</ol>'
            + (f'<div class="role-go" style="background:{go_bg};color:{go_color}">{esc(go)}</div>' if go else "")
            + '</div>')


def home_roles():
    _md('<div class="roles">'
        + _role(DOC_ICON, BLUE_SOFT, "공무원 · 구매 담당", BLUE, "견적이 적정한지 확인해요",
                [("물품 찾기", "사려는 모델을 검색하고 골라요"),
                 ("견적 비교", "같은 크기 다른 제품 보통 가격과 비교해요"),
                 ("기관 문의 · 검토자료", "산 기관에 묻고, 품의서 첨부 엑셀을 받아요")],
                "검색 → 모델 선택 → ② 견적 비교", BLUE_SOFT, BLUE)
        + _role(CHART_ICON, BG, "기업 · 판매 담당", "#4E5968", "우리 제품 시장을 살펴봐요",
                [("우리 제품 찾기", "우리 회사 모델을 검색하고 골라요"),
                 ("시장 · 가격대 보기", "점유율, 많이 팔리는 가격대, 2단계 할인을 봐요"),
                 ("영업 대상 찾기", "같은 크기를 샀지만 우리 제품은 안 산 기관을 받아요")],
                "검색 → 모델 선택 → ⑤ 기업 분석", BG, "#333D4B")
        + "</div>")


LAND_ICON = """<svg xmlns="http://www.w3.org/2000/svg" width="112" height="112" viewBox="0 0 112 112" role="img" aria-label="영수증을 살펴보는 돋보기">
  <defs>
    <linearGradient id="rc" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="#E9EEF8"/></linearGradient>
    <linearGradient id="ring" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#6C95F2"/><stop offset="1" stop-color="#2F5FD6"/></linearGradient>
    <radialGradient id="lens" cx="0.35" cy="0.3" r="0.8"><stop offset="0" stop-color="#FFFFFF" stop-opacity="0.95"/><stop offset="1" stop-color="#CFE0FF" stop-opacity="0.75"/></radialGradient>
    <linearGradient id="hd" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#4E5968"/><stop offset="1" stop-color="#191F28"/></linearGradient>
    <filter id="sh" x="-30%" y="-30%" width="160%" height="160%"><feDropShadow dx="0" dy="6" stdDeviation="6" flood-color="#3B6FE8" flood-opacity="0.18"/></filter>
  </defs>
  <ellipse cx="54" cy="102" rx="34" ry="5" fill="#3B6FE8" opacity="0.10"/>
  <g filter="url(#sh)">
    <path d="M22 14a8 8 0 0 1 8-8h40a8 8 0 0 1 8 8v74l-6-5-6 5-6-5-6 5-6-5-6 5-6-5-6 5-4-3z" fill="url(#rc)" stroke="#DDE4F0" stroke-width="1"/>
  </g>
  <rect x="31" y="17" width="22" height="5" rx="2.5" fill="#3B6FE8"/>
  <rect x="31" y="30" width="38" height="4" rx="2" fill="#D1D6DB"/>
  <rect x="31" y="40" width="30" height="4" rx="2" fill="#D1D6DB"/>
  <rect x="31" y="50" width="34" height="4" rx="2" fill="#D1D6DB"/>
  <rect x="31" y="64" width="16" height="5" rx="2.5" fill="#8B95A1"/>
  <rect x="55" y="64" width="14" height="5" rx="2.5" fill="#191F28"/>
  <g transform="rotate(-8 72 62)">
    <rect x="80" y="74" width="10" height="26" rx="5" transform="rotate(-42 85 87)" fill="url(#hd)"/>
    <circle cx="70" cy="60" r="19" fill="url(#lens)"/>
    <circle cx="70" cy="60" r="19" fill="none" stroke="url(#ring)" stroke-width="7"/>
    <path d="M60 53a12 12 0 0 1 9-6" fill="none" stroke="#FFFFFF" stroke-width="3.2" stroke-linecap="round" opacity="0.9"/>
    <path d="M64 63l4 4 8-9" fill="none" stroke="#3B6FE8" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/>
  </g>
  <path d="M95 18l2 5 5 2-5 2-2 5-2-5-5-2 5-2z" fill="#FFC342"/>
  <circle cx="14" cy="34" r="3" fill="#B7CBF8"/>
</svg>"""


def landing_logo():
    _md(f'<div class="land-logo"><div class="row"><div class="mark">{LOGO.replace('width="17" height="17"', 'width="18" height="18"')}</div>'
        '<span class="name">물품 구매검토</span></div>'
        '<span class="desc">공공기관 구매 기록으로 견적을 확인하고, 시장을 살펴봐요</span></div>')


def landing_hero():
    _md(f'<div class="land-head"><div>{LAND_ICON}</div><span class="eb">공공기관 실제 구매 기록으로 확인해요</span>'
        '<h1>어떤 일로 오셨어요?</h1>'
        '<p>고른 쪽에 맞춰 필요한 메뉴만 보여드려요.<br>나중에 위쪽에서 언제든 바꿀 수 있어요.</p></div>')


def role_panel(role: str):
    if role == "gov":
        icon, bg, who, color, title = DOC_ICON, BLUE_SOFT, "수요기관 · 구매 담당", BLUE, "견적이 적정한지<br>확인해요"
        steps = [("물품 찾기", "사려는 모델을 검색하고 눌러요"),
                 ("견적 비교", "같은 크기 다른 제품의 보통 가격과 비교해요"),
                 ("기관 문의 · 검토자료", "산 기관에 묻고, 품의서 첨부 엑셀을 받아요")]
    else:
        icon, bg, who, color, title = CHART_ICON, BG, "조달업체 · 판매 담당", "#4E5968", "우리 제품 시장을<br>살펴봐요"
        steps = [("우리 제품 찾기", "우리 회사 모델을 검색하고 눌러요"),
                 ("시장 · 가격대 보기", "점유율, 많이 팔리는 가격대, 2단계 할인을 봐요"),
                 ("영업 대상 찾기", "같은 크기를 샀지만 우리 제품은 안 산 기관을 받아요")]
    li = "".join(f'<li><span class="n">{i}</span><span><span class="t">{esc(t)}</span><span class="d">{esc(d)}</span></span></li>'
                 for i, (t, d) in enumerate(steps, 1))
    _md(f'<div class="rp-icon" style="background:{bg}">{icon.replace('width="22" height="22"', 'width="24" height="24"')}</div>'
        f'<div class="rp-who" style="color:{color}">{who}</div><div class="rp-title">{title}</div>'
        f'<ol class="rp-steps">{li}</ol>')


def landing_foot():
    _md('<div class="land-foot">데이터: 조달청 나라장터쇼핑몰 납품요구 기록 (공공데이터포털 API) · 전날까지 반영</div>')


def topbar_logo():
    _md(f'<div class="tb-logo"><div class="mark">{LOGO}</div><span class="name">물품 구매검토</span></div>')


def role_tag(role: str):
    _md(f'<span class="role-tag {role}">{"수요기관" if role == "gov" else "조달업체"}</span>')


def period_line(period: str, region: str):
    _md(f'<div class="pr-t">조회 기간 · 지역</div><div class="pr-d">{esc(period)} · {esc(region)}</div>')


def gap(px: int):
    _md(f'<div style="height:{px}px"></div>')
