"""Streamlit entry point for the Silent Churn project."""

import altair as alt
import pandas as pd
import streamlit as st

from dashboard_monitoring import monitoring
from dashboard_ui import (
    ACTIONS,
    BLUE,
    MUTED,
    RED,
    TEAL,
    cards,
    euros,
    heading,
    load,
    month,
    number,
    percent,
    persona,
    setup,
    show_chart,
    table,
)


DEFAULT_CAMPAIGN = {"margin": 0.0025, "relative_effect": 0.20, "cost_eur": 6.0, "budget": 150}
EXAMPLE_CUSTOMER = "15619343"
POLICY_NAMES = {
    "no_contact": "Không liên hệ",
    "random": "Chọn ngẫu nhiên",
    "top_risk": "Rủi ro cao nhất",
    "positive_expected_net": "Lợi ích ròng dương",
}


def overview():
    heading("overview", "Theo dõi nguy cơ rời bỏ âm thầm và phân khúc khách hàng của ngân hàng số.")
    data = load("/overview")
    if data is None:
        return
    metrics = data["metrics"]
    population = data["test_customers"]
    payroll = next(
        (row for row in data["personas"] if row["persona"] == "Payroll interruption"),
        None,
    )
    risk_list = load("/retention/simulate", DEFAULT_CAMPAIGN)
    risk_policy = next((row for row in (risk_list or {}).get("policies", []) if row["policy"] == "top_risk"), None)
    contact_count = None
    if risk_policy and payroll:
        payroll_contacts = next(
            (
                row["contacts"]
                for row in risk_list["cluster_breakdown"]
                if row["policy"] == "top_risk" and row["cluster_id"] == payroll["cluster_id"]
            ),
            None,
        )
        if payroll_contacts is not None:
            contact_count = f"{number(payroll_contacts)}/{number(risk_policy['contacts'])}"
    cards([
        ("Khách hàng kiểm thử", number(population), f"{number(data['snapshot_customers'])} khách có hồ sơ trong dữ liệu chốt."),
        ("Churn quan sát", percent(data["observed_churn_rate"]), f"{number(data['observed_churn_count'])}/{number(population)} khách có nhãn churn."),
        ("Average Precision", number(metrics["average_precision"], 3), f"Mốc ngẫu nhiên: {number(data['observed_churn_rate'], 3)}."),
        ("Gián đoạn lương trong nhóm rủi ro cao", contact_count or "NA", "Số khách gián đoạn nhận lương trong danh sách liên hệ theo rủi ro ở giả định cơ sở."),
    ])

    st.subheader("Tỷ lệ churn theo phân khúc")
    points = [
        {
            "Phân khúc": persona(row["persona"]),
            "Tỷ lệ churn": row["observed_churn_rate"],
            "Số ca": row["observed_churn_count"],
            "Khách kiểm thử": row["test_customers"],
            "Gián đoạn lương": row is payroll,
        }
        for row in data["personas"]
    ]
    bars = alt.Chart(pd.DataFrame(points)).mark_bar(size=22, cornerRadiusEnd=3).encode(
        x=alt.X("Tỷ lệ churn:Q", title="Tỷ lệ churn quan sát", axis=alt.Axis(format="%")),
        y=alt.Y("Phân khúc:N", title=None, sort="-x", axis=alt.Axis(labelLimit=260)),
        color=alt.condition("datum['Gián đoạn lương']", alt.value(TEAL), alt.value(BLUE)),
        tooltip=[
            alt.Tooltip("Phân khúc:N"),
            alt.Tooltip("Số ca:Q", format=",d"),
            alt.Tooltip("Khách kiểm thử:Q", format=",d"),
            alt.Tooltip("Tỷ lệ churn:Q", format=".1%"),
        ],
    )
    baseline = alt.Chart(pd.DataFrame([{"Tỷ lệ churn": data["observed_churn_rate"]}])).mark_rule(
        color=MUTED,
        strokeDash=[4, 4],
        strokeWidth=1.6,
    ).encode(x="Tỷ lệ churn:Q")
    show_chart((bars + baseline).properties(height=232))

    st.subheader("Quy mô và hướng xử lý")
    table([
        {
            "Phân khúc": persona(row["persona"]),
            "Khách toàn bộ": row["snapshot_customers"],
            "Khách kiểm thử": row["test_customers"],
            "Ca churn": row["observed_churn_count"],
            "Tỷ lệ churn": percent(row["observed_churn_rate"]),
            "Hướng xử lý": ACTIONS.get(row["persona"], row["action"]),
        }
        for row in data["personas"]
    ])
    with st.expander("Chỉ số đánh giá mô hình"):
        table([
            {"Chỉ số": "ROC-AUC", "Giá trị": number(metrics["roc_auc"], 3)},
            {"Chỉ số": "Brier", "Giá trị": number(metrics["brier"], 3)},
            {"Chỉ số": "Precision@10%", "Giá trị": percent(metrics["precision_at_10"])},
            {"Chỉ số": "Recall@10%", "Giá trị": percent(metrics["recall_at_10"])},
            {"Chỉ số": "Lift@10%", "Giá trị": f"{number(metrics['lift_at_10'], 2)}×"},
        ])


def customer_journey(monthly):
    source = pd.DataFrame(monthly).sort_values("month")
    positions = source["month"].map(month).tolist()
    source["Tháng"] = positions
    source["Lượt đăng nhập"] = source["app_logins"].map(number)
    source["Có nhận lương"] = source["salary_received"].map({True: "Có", False: "Không"}).fillna("NA")
    x_axis = alt.X("Tháng:O", sort=positions, title=None, axis=alt.Axis(labelAngle=0, labelOverlap="greedy"))

    transactions = alt.Chart(source).mark_line(color=BLUE, point=alt.OverlayMarkDef(filled=True, size=36)).encode(
        x=x_axis,
        y=alt.Y("txn_count:Q", title="Giao dịch (lượt)", axis=alt.Axis(tickMinStep=1)),
        tooltip=[
            alt.Tooltip("Tháng:O"),
            alt.Tooltip("txn_count:Q", title="Giao dịch", format=",d"),
            alt.Tooltip("app_txn:Q", title="Giao dịch app", format=",d"),
            alt.Tooltip("Lượt đăng nhập:N"),
        ],
    ).properties(height=133)
    inflows = alt.Chart(source).mark_line(color=TEAL, point=alt.OverlayMarkDef(filled=True, size=36)).encode(
        x=x_axis,
        y=alt.Y("monthly_inflow:Q", title="Tiền vào (EUR)", axis=alt.Axis(format="~s")),
        tooltip=[
            alt.Tooltip("Tháng:O"),
            alt.Tooltip("monthly_inflow:Q", title="Tiền vào (EUR)", format=",.2f"),
            alt.Tooltip("Có nhận lương:N"),
        ],
    ).properties(height=133)
    show_chart(alt.vconcat(transactions, inflows, spacing=8).resolve_scale(x="shared"))


def customer():
    heading("customer", "Đối chiếu điểm rủi ro với lịch sử giao dịch, dòng tiền và yêu cầu hỗ trợ của một khách hàng.")
    st.session_state.setdefault("customer_id", EXAMPLE_CUSTOMER)
    st.session_state.setdefault("customer_search", st.session_state.customer_id)
    search_column, _ = st.columns([1, 2])
    customer_id = search_column.text_input("Mã khách hàng", key="customer_search").strip()
    st.session_state.customer_id = customer_id
    if not customer_id.isascii() or not customer_id.isdecimal():
        st.warning("Nhập mã khách hàng bằng chữ số. Ví dụ 15619343.")
        return
    data = load(f"/customers/{customer_id}")
    if data is None:
        return
    outcome = {0: "Không churn", 1: "Có churn"}.get(data["actual_churn"], "NA")
    cards([
        ("Xác suất churn quý I/2025", percent(data["probability"]), "Xác suất do mô hình B ước tính từ lịch sử đến ngày chốt."),
        ("Phân khúc", persona(data["persona"]), f"Cụm {data['cluster_id']}" if data["cluster_id"] is not None else None),
        ("Nhãn mô phỏng quý I/2025", outcome, "Nhãn quan sát của tập kiểm thử."),
    ])
    monthly = data["monthly"]
    if monthly:
        st.subheader("Giao dịch và dòng tiền theo tháng")
        customer_journey(monthly)
    st.subheader("Tín hiệu và hướng xử lý")
    if data["insights"]:
        table([
            {"Tín hiệu": row["signal"], "Quan sát": row["evidence"], "Hướng xử lý": row["action"]}
            for row in data["insights"]
        ])
    else:
        st.caption("Chưa có tín hiệu cần xử lý riêng trong lịch sử hiển thị.")
    action = ACTIONS.get(data["persona"], data["action"])
    if data["action"] and action:
        st.info(action)

    profile = data.get("profile", {})
    if profile:
        yes_no = {True: "Có", False: "Không"}
        countries = {"France": "Pháp", "Germany": "Đức", "Spain": "Tây Ban Nha"}
        genders = {"Male": "Nam", "Female": "Nữ"}
        st.subheader("Thông tin hồ sơ")
        table([{
            "Tuổi": profile.get("age"),
            "Quốc gia": countries.get(profile.get("country"), profile.get("country")),
            "Giới tính": genders.get(profile.get("gender"), profile.get("gender")),
            "Thâm niên (năm)": profile.get("tenure"),
            "Sản phẩm": profile.get("products_number"),
            "Thẻ tín dụng": yes_no.get(profile.get("credit_card"), "NA"),
            "Thành viên hoạt động": yes_no.get(profile.get("active_member"), "NA"),
        }])
    if monthly:
        st.subheader("Chi tiết giao dịch và hỗ trợ")
        table([
            {
                "Tháng": month(row["month"]),
                "Giao dịch app": row["app_txn"],
                "Lượt đăng nhập": number(row["app_logins"]),
                "Có nhận lương": {True: "Có", False: "Không"}.get(row["salary_received"], "NA"),
                "Yêu cầu mới": row.get("tickets_opened"),
                "Đã xử lý": row.get("tickets_closed"),
                "Còn mở": row["tickets_open_eom"],
            }
            for row in reversed(monthly)
        ])


def campaign_parameters():
    previous = st.session_state.get("campaign_result")
    defaults = previous["parameters"] if previous else DEFAULT_CAMPAIGN
    st.session_state.setdefault("campaign_margin", defaults["margin"] * 100)
    st.session_state.setdefault("campaign_effect", defaults["relative_effect"] * 100)
    st.session_state.setdefault("campaign_cost", defaults["cost_eur"])
    st.session_state.setdefault("campaign_budget", defaults["budget"])
    with st.form("campaign_parameters", border=True):
        columns = st.columns(4)
        margin = columns[0].number_input(
            "Biên giá trị mỗi quý (%)", 0.0, 100.0,
            step=0.125, format="%.3f", key="campaign_margin",
        )
        effect = columns[1].number_input(
            "Giảm rủi ro tương đối (%)", 0.0, 100.0,
            step=5.0, format="%.1f", key="campaign_effect",
        )
        cost = columns[2].number_input(
            "Chi phí mỗi liên hệ (EUR)", min_value=0.0, max_value=10000.0,
            step=1.0, format="%.2f", key="campaign_cost",
        )
        budget = columns[3].number_input(
            "Số khách tối đa", min_value=0, max_value=150,
            step=1, key="campaign_budget",
        )
        submitted = st.form_submit_button("Chạy mô phỏng", type="primary")
    if submitted or previous is None:
        st.session_state.campaign_result = load(
            "/retention/simulate",
            {"margin": margin / 100, "relative_effect": effect / 100, "cost_eur": cost, "budget": budget},
        )
    return st.session_state.get("campaign_result")


def campaign():
    heading("campaign", "So sánh bốn cách chọn khách liên hệ theo ngân sách và giả định giữ chân.")
    data = campaign_parameters()
    if data is None:
        return
    assumed = data["parameters"]
    options = data["policies"]
    preferred = next(row for row in options if row["policy"] == data["preferred_policy"])
    cards([
        ("Chính sách theo lợi ích ròng", POLICY_NAMES[preferred["policy"]], "Phương án có lợi ích ròng kỳ vọng cao nhất."),
        ("Lợi ích ròng kỳ vọng", euros(preferred["net_expected_benefit_eur"]), "Tổng lợi ích kỳ vọng trừ chi phí liên hệ."),
        ("Khách được chọn", number(preferred["contacts"]), f"Tối đa {number(assumed['budget'])} khách."),
    ])
    st.subheader("Lợi ích ròng kỳ vọng")
    st.caption("Xác suất churn × mức giảm rủi ro giả định × giá trị giữ chân, trừ chi phí liên hệ.")
    estimates = pd.DataFrame([
        {
            "Chính sách": POLICY_NAMES[row["policy"]],
            "Lợi ích ròng": row["net_expected_benefit_eur"],
            "Khách được chọn": row["contacts"],
            "Màu": "Âm" if row["net_expected_benefit_eur"] < 0 else ("Ưu tiên" if row is preferred else "Khác"),
        }
        for row in options
    ])
    estimates_chart = alt.Chart(estimates).mark_bar(size=20, cornerRadiusEnd=3).encode(
        x=alt.X("Lợi ích ròng:Q", title="Lợi ích ròng kỳ vọng (EUR)", axis=alt.Axis(format=",.0f")),
        y=alt.Y("Chính sách:N", sort=list(POLICY_NAMES.values()), title=None, axis=alt.Axis(labelLimit=230)),
        color=alt.Color(
            "Màu:N", legend=None,
            scale=alt.Scale(domain=["Âm", "Ưu tiên", "Khác"], range=[RED, TEAL, BLUE]),
        ),
        tooltip=[
            alt.Tooltip("Chính sách:N"),
            alt.Tooltip("Khách được chọn:Q", format=",d"),
            alt.Tooltip("Lợi ích ròng:Q", format=",.2f"),
        ],
    ).properties(height=155)
    show_chart(estimates_chart)
    table([
        {
            "Chính sách": POLICY_NAMES[row["policy"]],
            "Khách được chọn": row["contacts"],
            "Chi phí (EUR)": number(row["contact_cost_eur"], 2),
            "Lợi ích gộp kỳ vọng (EUR)": number(row["gross_expected_benefit_eur"], 2),
            "Lợi ích ròng kỳ vọng (EUR)": number(row["net_expected_benefit_eur"], 2),
            "Phân khúc chính": persona(row["main_cluster_persona"]),
            "Tỷ trọng trong danh sách": percent(row["main_cluster_share"]),
        }
        for row in options
    ])
    st.subheader("Nhãn churn trong danh sách liên hệ")
    if data["labels_available"]:
        table([
            {
                "Chính sách": POLICY_NAMES[row["policy"]],
                "Khách được chọn": row["contacts"],
                "Ca quan sát": number(row["observed_churn_count"], 2 if row["policy"] == "random" else 0),
                "Tỷ lệ trong danh sách": percent(row["observed_churn_rate"]),
            }
            for row in options
        ])
    else:
        st.info("Chưa có nhãn cho kỳ theo dõi. Kết quả kinh tế trên đây dùng các giả định mô phỏng.")
    details = data.get("cluster_breakdown", [])
    if details:
        with st.expander("Chi tiết theo phân khúc"):
            table([
                {
                    "Chính sách": POLICY_NAMES[row["policy"]],
                    "Phân khúc": persona(row["persona"]),
                    "Khách được chọn": number(row["contacts"], 2 if row["policy"] == "random" else 0),
                    "Tỷ trọng trong danh sách": percent(row["contact_share"]),
                    "Lợi ích ròng kỳ vọng (EUR)": number(row["net_expected_benefit_eur"], 2),
                }
                for row in details
                if row["contacts"] > 0
            ])


if __name__ == "__main__":
    page = setup()
    {
        "overview": overview,
        "customer": customer,
        "campaign": campaign,
        "monitoring": monitoring,
    }[page]()
