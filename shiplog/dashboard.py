"""Streamlit dashboard for Shiplog analytics."""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

from db import ShiplogDB

st.set_page_config(page_title="Shiplog Dashboard", layout="wide")


@st.cache_resource
def get_db() -> ShiplogDB:
    """Return a shared database client."""
    return ShiplogDB.from_env()


@st.cache_data(ttl=300)
def load_data(days: int = 90) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load contents, performance, and weekly analysis into DataFrames."""
    db = get_db()
    start_date = date.today() - timedelta(days=days)
    contents_df = pd.DataFrame(db.get_contents(limit=500))
    performance_df = pd.DataFrame(db.get_performance(start_date=start_date))
    weekly_df = pd.DataFrame(db.get_weekly_analysis(limit=52))
    return contents_df, performance_df, weekly_df


def main() -> None:
    """Render the dashboard UI."""
    st.title("Shiplog")
    contents_df, performance_df, weekly_df = load_data()

    if contents_df.empty:
        st.warning("contents テーブルにデータがありません。")
        return

    menu = st.sidebar.radio("画面", ["メイン", "分析"])
    if menu == "メイン":
        render_main(contents_df, performance_df)
    else:
        render_analysis(contents_df, performance_df, weekly_df)


def render_main(contents_df: pd.DataFrame, performance_df: pd.DataFrame) -> None:
    """Render the main dashboard page."""
    st.subheader("週次推移")
    perf = performance_df.copy()
    if perf.empty:
        st.info("performance テーブルにデータがありません。")
    else:
        perf["measured_date"] = pd.to_datetime(perf["measured_date"])
        merged = perf.merge(
            contents_df[["id", "platform", "title"]],
            left_on="content_id",
            right_on="id",
            how="left",
        )
        weekly = (
            merged.set_index("measured_date")
            .resample("W")[["impressions", "followers_delta"]]
            .sum()
            .reset_index()
        )
        weekly["pv"] = weekly["impressions"]
        line_fig = px.line(
            weekly,
            x="measured_date",
            y=["pv", "impressions", "followers_delta"],
            markers=True,
            title="PV・インプレッション・フォロワー推移",
        )
        st.plotly_chart(line_fig, use_container_width=True)

        platform_perf = (
            merged.groupby("platform")[["impressions", "likes", "comments", "shares", "clicks"]]
            .sum()
            .reset_index()
            .melt(id_vars="platform", var_name="metric", value_name="value")
        )
        bar_fig = px.bar(
            platform_perf,
            x="platform",
            y="value",
            color="metric",
            barmode="group",
            title="プラットフォーム別パフォーマンス比較",
        )
        st.plotly_chart(bar_fig, use_container_width=True)

    st.subheader("直近10件のコンテンツ")
    latest = (
        contents_df.sort_values(by="published_date", ascending=False)
        .head(10)
        .loc[:, ["title", "platform", "phase", "published_date", "status", "url"]]
    )
    st.dataframe(latest, use_container_width=True, hide_index=True)


def render_analysis(
    contents_df: pd.DataFrame,
    performance_df: pd.DataFrame,
    weekly_df: pd.DataFrame,
) -> None:
    """Render the analytics page."""
    st.subheader("Phase別パフォーマンス比較")
    perf = performance_df.copy()
    if not perf.empty:
        merged = perf.merge(
            contents_df[["id", "platform", "phase", "title"]],
            left_on="content_id",
            right_on="id",
            how="left",
        )
        phase_perf = (
            merged.groupby("phase")[["impressions", "likes", "comments", "shares", "clicks"]]
            .sum()
            .reset_index()
        )
        phase_fig = px.bar(
            phase_perf,
            x="phase",
            y=["impressions", "likes", "comments", "shares", "clicks"],
            barmode="group",
            title="Phase別パフォーマンス",
        )
        st.plotly_chart(phase_fig, use_container_width=True)
    else:
        st.info("performance テーブルにデータがありません。")

    st.subheader("週次分析レポート")
    if weekly_df.empty:
        st.info("weekly_analysis テーブルにデータがありません。")
        return

    display_cols = [
        "week_start",
        "week_end",
        "total_impressions",
        "follower_delta",
        "what_worked",
        "what_didnt",
        "next_action",
    ]
    st.dataframe(weekly_df[display_cols], use_container_width=True, hide_index=True)

    left, right = st.columns(2)
    with left:
        st.markdown("### What Worked")
        for item in weekly_df["what_worked"].dropna().tolist():
            st.write(f"- {item}")
    with right:
        st.markdown("### What Didn't")
        for item in weekly_df["what_didnt"].dropna().tolist():
            st.write(f"- {item}")


if __name__ == "__main__":
    main()
