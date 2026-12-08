"""Monitoring charts and post-label review for the Streamlit demo."""

import altair as alt
import pandas as pd
import streamlit as st

from dashboard_ui import (
    AMBER, BLUE, NAVY, TEAL, cards, heading, load, month,
    number, percent, persona, show_chart, table,
)


SCENARIOS = {
    "normal": "Bình thường",
    "telemetry": "Lỗi ghi nhận hoạt động app",
    "financial": "Thay đổi hành vi tài chính",
}
STATUS = {
    "normal": "Bình thường",
    "warning": "Cảnh báo",
    "critical": "Nghiêm trọng",
    "unavailable": "NA",
}
PERIODS = {"2025Q1": "Quý I/2025 · Kiểm thử", "2025Q2": "Quý II/2025 · Theo dõi"}


def monthly_signals(trends):
    source = pd.DataFrame(trends).sort_values("month")
    source["Tháng"] = source["month"].map(month)
    panels = [
        ("Chất lượng ghi nhận app", [
            ("login_missing_rate", "Thiếu đăng nhập (%)", ".1%", AMBER),
            ("app_txn_per_customer", "Giao dịch app (lượt/khách)", ",.1f", BLUE),
        ]),
        ("Hành vi tài chính", [
            ("median_inflow_eur", "Trung vị tiền vào (EUR)", ",.0f", TEAL),
            ("salary_receipt_rate", "Khách có nhận lương (%)", ".1%", BLUE),
        ]),
    ]
    for group, fields in panels:
        st.subheader(group)
        for column, (field, label, value_format, color) in zip(st.columns(2), fields):
            with column:
                chart = alt.Chart(source).mark_line(color=color, point=alt.OverlayMarkDef(size=48, filled=True)).encode(
                    x=alt.X("Tháng:O", sort=source["Tháng"].tolist(), title=None, axis=alt.Axis(labelAngle=0)),
                    y=alt.Y(f"{field}:Q", title=None, axis=alt.Axis(format=value_format, tickCount=4)),
                    tooltip=[
                        alt.Tooltip("Tháng:O"),
                        alt.Tooltip(f"{field}:Q", title=label, format=value_format),
                        alt.Tooltip("customers:Q", title="Số khách trong tháng", format=",d"),
                    ],
                ).properties(height=128, title=alt.Title(label, anchor="start", color=NAVY, fontSize=12))
                show_chart(chart)


def drift_comparison(rows):
    def change(row, field):
        value = row.get(field)
        if value is None:
            return "NA"
        if row["unit"] == "fraction":
            return f"{number(value * 100, 1)} điểm %"
        return f"{number(value, 2)} lượt/tháng"

    def level(row, field):
        value = row.get(field)
        if row["unit"] == "fraction":
            return percent(value)
        return f"{number(value, 2)} lượt/tháng" if value is not None else "NA"

    table([
        {
            "Chỉ số": row["label"],
            "Huấn luyện T12/2024": level(row, "reference"),
            "Mốc quý II bình thường": level(row, "normal_expected"),
            "Quý II kịch bản": level(row, "current"),
            "Lệch so với mốc quý II": change(row, "deviation_from_normal"),
            "Ngưỡng lệch": change(row, "warning_threshold"),
            "Trạng thái": STATUS.get(row["status"], row["status"]),
        }
        for row in rows
    ])


def transitions(rows):
    st.subheader("Chuyển dịch phân khúc")
    source = pd.DataFrame([
        {
            "Cụm đầu kỳ": f"Cụm {row['from_cluster']}",
            "Cụm cuối kỳ": f"Cụm {row['to_cluster']}",
            "Từ phân khúc": persona(row["from_persona"]),
            "Đến phân khúc": persona(row["to_persona"]),
            "Khách": row["customers"],
            "Tỷ lệ theo hàng": row["row_share"],
        }
        for row in rows
    ])
    origin = alt.Chart(source).encode(
        x=alt.X("Cụm cuối kỳ:O", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("Cụm đầu kỳ:O"),
    )
    tiles = origin.mark_rect(stroke="#fff", strokeWidth=2).encode(
        color=alt.Color(
            "Tỷ lệ theo hàng:Q",
            scale=alt.Scale(domain=[0, 1], range=["#EAF3FB", "#285E9E"]),
            legend=alt.Legend(title="Tỷ lệ theo cụm đầu kỳ", format="%"),
        ),
        tooltip=[
            alt.Tooltip("Từ phân khúc:N"),
            alt.Tooltip("Đến phân khúc:N"),
            alt.Tooltip("Khách:Q", format=",d"),
            alt.Tooltip("Tỷ lệ theo hàng:Q", format=".1%"),
        ],
    )
    counts = origin.mark_text(font="Segoe UI", fontWeight="bold").encode(
        text=alt.Text("Khách:Q", format=",d"),
        color=alt.condition("datum['Tỷ lệ theo hàng'] >= 0.63", alt.value("#fff"), alt.value(NAVY)),
    )
    show_chart((tiles + counts).properties(height=215))


def monitoring():
    heading("monitoring", "Rà soát chất lượng dữ liệu, thay đổi hành vi và kết quả mô hình qua từng quý.")
    scenario = st.selectbox("Kịch bản", list(SCENARIOS), format_func=SCENARIOS.get, key="monitoring_scenario")
    data = load(f"/monitoring?scenario={scenario}")
    if data is None:
        return
    current = next((row for row in data["metrics"] if row["period"] == "2025Q2"), None) or {}
    alerts = data["alerts"]
    cards([
        ("Chất lượng dữ liệu", STATUS.get(data["quality_status"], data["quality_status"]), "Trạng thái ghi nhận dữ liệu qua các mốc theo dõi."),
        ("Cảnh báo", number(len(alerts)), "Số chỉ số vượt ngưỡng hoặc đáp ứng điều kiện rà soát."),
        ("Khách chấm điểm cuối tháng 3", number(current.get("customers")), "Mẫu số kết quả mô hình quý II."),
        ("Khách chịu tác động mô phỏng", number(data["affected_customers"]), "Số khách bị đưa vào thay đổi giả lập trong tập theo dõi."),
    ])
    if scenario == "telemetry":
        st.warning("Đối chiếu tỷ lệ thiếu log với số giao dịch app trước khi kết luận về hành vi khách hàng.")
    elif scenario == "financial":
        st.info("So sánh tiền vào và tỷ lệ nhận lương để đánh giá thay đổi hành vi tài chính.")

    if data["trends"]:
        monthly_signals(data["trends"])
    st.subheader("Biến động so với mốc tham chiếu")
    drift_comparison(data["drift"])
    st.subheader("Cảnh báo và hành động")
    if alerts:
        table([
            {
                "Mức độ": STATUS.get(row["level"], row["level"]),
                "Cảnh báo": row["message"],
                "Hành động": row["action"],
            }
            for row in alerts
        ])
    else:
        st.success("Các chỉ số đang trong ngưỡng theo dõi.")

    if data["transitions"]:
        transitions(data["transitions"])
    st.subheader("Hiệu quả mô hình theo kỳ")
    if not data["q2_outcomes_available"]:
        st.info("Chưa có nhãn quý II. AP, mốc AP và Recall@10% sẽ có khi kỳ theo dõi đủ nhãn.")
    def outcome(row, field):
        if row["period"] == "2025Q2" and not data["q2_outcomes_available"]:
            return None
        return row[field]

    table([
        {
            "Kỳ": PERIODS.get(row["period"], row["period"]),
            "Số khách": row["customers"],
            "Ca churn": number(outcome(row, "positives")),
            "Average Precision": number(outcome(row, "ap"), 3),
            "Mốc AP ngẫu nhiên": number(outcome(row, "ap_baseline"), 3),
            "Recall@10%": percent(outcome(row, "recall_at_10")),
            "Khách được chọn": number(row["selected_contacts"]),
            "Lợi ích ròng kỳ vọng (EUR)": number(row["expected_net_eur"], 2),
        }
        for row in data["metrics"]
    ])
