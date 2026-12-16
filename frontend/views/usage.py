"""Token usage dashboard: summary, daily, monthly and per-session."""

import pandas as pd
import streamlit as st

from api_client import ApiError
from session import get_client, handle_api_error

_RANGES_DAYS = {"7 days": 7, "14 days": 14, "30 days": 30, "90 days": 90}
_RANGES_MONTHS = {"6 months": 6, "12 months": 12, "24 months": 24}


def _limit_metric(column, label: str, used: int, limit: int) -> None:
    column.metric(label, f"{used:,}")
    if limit:
        column.progress(min(used / limit, 1.0), text=f"{used / limit:.0%} of {limit:,} limit")
    else:
        column.caption("No limit")


def _series(points: list[dict], label_format: str) -> pd.DataFrame:
    frame = pd.DataFrame(points)
    frame["period"] = pd.to_datetime(frame["period"]).dt.strftime(label_format)
    return frame.set_index("period").rename_axis("Period")


def _chart_and_table(points: list[dict], label_format: str) -> None:
    frame = _series(points, label_format)
    if frame["total_tokens"].sum() == 0:
        st.info("No token usage in this period yet.")
        return
    st.bar_chart(frame[["prompt_tokens", "completion_tokens"]], color=["#4C78A8", "#F58518"])
    table = frame.rename(
        columns={
            "prompt_tokens": "Prompt",
            "completion_tokens": "Completion",
            "total_tokens": "Total",
            "requests": "Requests",
        }
    )
    st.dataframe(table.iloc[::-1], use_container_width=True)


def render() -> None:
    st.title("📊 Token usage")
    client = get_client()

    try:
        summary = client.usage_summary()

        c1, c2, c3 = st.columns(3)
        _limit_metric(c1, "Today (UTC)", summary["today"], summary["daily_limit"])
        _limit_metric(c2, "This month", summary["this_month"], summary["monthly_limit"])
        c3.metric("All time", f"{summary['all_time']:,}")

        daily_tab, monthly_tab, session_tab = st.tabs(["Daily", "Monthly", "By session"])

        with daily_tab:
            choice = st.segmented_control(
                "Range", list(_RANGES_DAYS), default="30 days", key="usage_days"
            )
            _chart_and_table(client.usage_daily(_RANGES_DAYS[choice or "30 days"]), "%b %d")

        with monthly_tab:
            choice = st.segmented_control(
                "Range", list(_RANGES_MONTHS), default="12 months", key="usage_months"
            )
            _chart_and_table(client.usage_monthly(_RANGES_MONTHS[choice or "12 months"]), "%b %Y")

        with session_tab:
            sessions = client.usage_by_session()
            if not sessions:
                st.info("No chat sessions have used tokens yet.")
            else:
                frame = pd.DataFrame(sessions)
                frame["mode"] = frame["mode"].map({"rag": "Documents", "sql": "Database"})
                frame["last_used_at"] = pd.to_datetime(frame["last_used_at"]).dt.tz_convert(None)
                st.dataframe(
                    frame[
                        [
                            "title",
                            "mode",
                            "requests",
                            "prompt_tokens",
                            "completion_tokens",
                            "total_tokens",
                            "last_used_at",
                        ]
                    ],
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        "title": "Chat",
                        "mode": "Source",
                        "requests": "Requests",
                        "prompt_tokens": "Prompt",
                        "completion_tokens": "Completion",
                        "total_tokens": "Total",
                        "last_used_at": st.column_config.DatetimeColumn(
                            "Last used", format="MMM D, HH:mm"
                        ),
                    },
                )
        st.caption(
            "Counts come from the model's own usage report; when a model reports nothing "
            "they are estimated. Days and months are in UTC. Answers served from the "
            "cache use no tokens."
        )
    except ApiError as error:
        handle_api_error(error)
