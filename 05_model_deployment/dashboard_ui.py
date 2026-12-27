import json
import os
from pathlib import Path
from urllib import error, request

import altair as alt
import pandas as pd
import streamlit as st


NAVY = "#14233E"
BLUE = "#285E9E"
TEAL = "#087D79"
MUTED = "#52647C"
BORDER = "#DBE6F2"
AMBER = "#AE610D"
RED = "#B73D45"

PERSONAS = {
    "Payroll interruption": "Gián đoạn nhận lương",
    "Established active customers": "Khách lâu năm, hoạt động đều",
    "Regular account use": "Sử dụng tài khoản đều đặn",
    "Low recent engagement": "Ít tương tác gần đây",
    "Support backlog": "Tồn đọng hỗ trợ",
}

ACTIONS = {
    "Payroll interruption": "Kiểm tra xem khách có đổi tài khoản nhận lương và đề nghị hỗ trợ thiết lập lại.",
    "Established active customers": "Duy trì chất lượng dịch vụ và giới thiệu tính năng thẻ hoặc tiết kiệm phù hợp.",
    "Regular account use": "Duy trì dịch vụ hiện tại và theo dõi thay đổi trong cách dùng tài khoản.",
    "Low recent engagement": "Hỏi về trở ngại gần đây và hướng dẫn khách hàng sử dụng lại dịch vụ.",
    "Support backlog": "Phân công xử lý yêu cầu đang mở rồi chủ động liên hệ sau khi giải quyết.",
}

PAGES = {
    "overview": "Overview",
    "customer": "Customer 360",
    "campaign": "Campaign Planner",
    "monitoring": "Monitoring",
}

STYLE = """
<style>
:root {
  --navy: #14233e;
  --border: #dbe6f2;
  --text: #23344e;
  --muted: #52647c;
  --teal: #087d79;
}
.stApp, [data-testid="stHeader"] {
  background: #fff;
  color: var(--text);
}
.stApp {
  font-family: "Aptos", "Segoe UI", sans-serif;
}
[data-testid="stMainBlockContainer"] {
  max-width: 1390px;
  padding-top: 2.65rem;
  padding-bottom: 2.5rem;
}
[data-testid="stMainBlockContainer"] h1,
[data-testid="stMainBlockContainer"] h2,
[data-testid="stMainBlockContainer"] h3 {
  color: var(--navy);
  font-family: "Aptos", "Segoe UI", sans-serif;
  letter-spacing: -.025em;
}
[data-testid="stMainBlockContainer"] h1 {
  font-size: clamp(2rem, 4vw, 2.7rem);
  line-height: 1.08;
  padding: 0;
}
[data-testid="stMainBlockContainer"] h2 {
  font-size: 1.46rem;
  padding: .2rem 0;
}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p { color: var(--muted); }
[data-testid="stSidebar"] { background: var(--navy); --nav-inset: .7rem; }
[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] { padding-top: 1.6rem; }
[data-testid="stSidebar"] [data-testid="stSidebarHeader"] button { color: #deebfc; }
.bank-brand {
  color: #fff;
  padding: .15rem var(--nav-inset) .2rem;
  position: relative;
}
.bank-brand::before {
  content: "";
  position: absolute;
  left: 0;
  top: 50%;
  transform: translateY(-50%);
  height: 1.45rem;
  width: 3px;
  border-radius: 2px;
  background: #64d6c4;
}
.bank-brand strong { font-size: 1.28rem; letter-spacing: -.015em; }
[data-testid="stSidebarUserContent"] [data-testid="stVerticalBlock"] { gap: .45rem; }
[data-testid="stSidebarUserContent"] [data-testid="stButton"] button {
  min-height: 2.55rem;
  background: transparent;
  color: #dbe8f9;
  border: 0;
  border-radius: 4px;
  justify-content: flex-start;
  padding: .36rem var(--nav-inset);
}
[data-testid="stSidebarUserContent"] [data-testid="stButton"] button:hover {
  background: #223957;
  color: #fff;
}
[data-testid="stSidebarUserContent"] button[kind="primary"],
[data-testid="stSidebarUserContent"] button[data-testid="stBaseButton-primary"] {
  background: #284569;
  box-shadow: inset 3px 0 #64d6c4;
  color: #fff;
}
[data-testid="stSidebarUserContent"] button:focus-visible {
  outline: 2px solid #9de3d8;
  outline-offset: 2px;
}
[data-testid="stSidebarUserContent"] button p { color: inherit; font-size: .92rem; }
[data-testid="stMetric"] {
  background: #fff;
  border: 1px solid var(--border);
  border-top: 2px solid #a6c4df;
  border-radius: 5px;
  padding: .7rem .9rem .8rem;
  min-height: 89px;
}
[data-testid="stMetricLabel"] p {
  color: var(--muted);
  white-space: normal;
  overflow-wrap: anywhere;
}
[data-testid="stMetricValue"] { color: #1c4c83; font-size: clamp(1.3rem, 2.15vw, 1.95rem); }
[data-testid="stMetricValue"] > div { white-space: normal; overflow-wrap: anywhere; }
@media (max-width: 820px) {
  [data-testid="stMainBlockContainer"] { padding-top: 2.25rem; }
  [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"], [data-testid="stVegaLiteChart"]) { flex-wrap: wrap; }
  [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"], [data-testid="stVegaLiteChart"]) > [data-testid="stColumn"] {
    width: auto !important;
    flex: 1 1 235px !important;
    min-width: 0 !important;
  }
}
</style>
"""


def setup():
    st.set_page_config(
        page_title="Silent Churn",
        page_icon=str(Path(__file__).with_name("assets") / "favicon.png"),
        layout="wide",
        initial_sidebar_state="auto",
    )
    st.markdown(STYLE, unsafe_allow_html=True)
    st.session_state.setdefault("dashboard_view", "overview")
    with st.sidebar:
        st.markdown(
            '<div class="bank-brand"><strong>Silent Churn</strong></div>',
            unsafe_allow_html=True,
        )
        for page, label in PAGES.items():
            st.button(
                label,
                key=f"nav_{page}",
                type="primary" if page == st.session_state.dashboard_view else "secondary",
                use_container_width=True,
                on_click=lambda selected=page: st.session_state.update(dashboard_view=selected),
            )
    return st.session_state.dashboard_view


def heading(view, description):
    st.title(PAGES[view])
    st.write(description)


def load(path, payload=None):
    base_url = os.environ.get("CAPSTONE_API_URL", "http://localhost:8000").rstrip("/")
    api_request = request.Request(
        base_url + path,
        data=None if payload is None else json.dumps(payload).encode("utf-8"),
        headers={"Accept": "application/json", "Content-Type": "application/json"},
    )
    try:
        with request.urlopen(api_request, timeout=8) as response:
            return json.load(response)
    except error.HTTPError as exc:
        if exc.code == 404 and path.startswith("/customers/"):
            st.warning("Không tìm thấy khách hàng. Kiểm tra mã rồi thử lại.")
        elif exc.code == 503:
            st.error("API chưa có dữ liệu cho màn hình này. Tạo đầu ra của pipeline rồi tải lại trang.")
        else:
            st.error(f"API trả về lỗi {exc.code}. Kiểm tra dịch vụ rồi thử lại.")
    except (error.URLError, OSError, ValueError):
        st.error("Không đọc được dữ liệu từ API. Kiểm tra dịch vụ FastAPI và CAPSTONE_API_URL.")
    return None


def number(value, decimals=0):
    if value is None or pd.isna(value):
        return "NA"
    formatted = f"{value:,.{decimals}f}"
    return formatted.translate(str.maketrans({",": ".", ".": ","}))


def percent(value, decimals=1):
    return f"{number(value * 100, decimals)}%" if value is not None and not pd.isna(value) else "NA"


def euros(value, decimals=2):
    return f"{number(value, decimals)} €" if value is not None and not pd.isna(value) else "NA"


def month(value):
    year, month_number, *_ = value.split("-")
    return f"{month_number}/{year}"


def persona(value):
    return PERSONAS.get(value, value) if value else "—"


def cards(items):
    for column, (label, value, help_text) in zip(st.columns(len(items)), items):
        column.metric(label, value, help=help_text)


def table(rows):
    data = pd.DataFrame(rows)
    if not data.empty:
        st.dataframe(data, hide_index=True, use_container_width=True)


def show_chart(chart):
    styled = (
        chart.configure_view(stroke=None)
        .configure_axis(
            labelColor=MUTED,
            labelFont="Segoe UI",
            labelFontSize=11,
            titleColor=NAVY,
            titleFont="Segoe UI",
            titleFontSize=11,
            domainColor=BORDER,
            tickColor=BORDER,
            gridColor=BORDER,
        )
        .configure_legend(
            labelColor=MUTED,
            labelFont="Segoe UI",
            titleFont="Segoe UI",
            titleColor=NAVY,
            orient="top",
        )
    )
    st.altair_chart(styled, theme=None, use_container_width=True)
