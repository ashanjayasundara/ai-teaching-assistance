"""User profile: account details, edit profile, change password."""

from datetime import datetime

import streamlit as st

from api_client import ApiError
from session import get_client, handle_api_error, refresh_user


def _fmt(value: str | None) -> str:
    if not value:
        return "—"
    return datetime.fromisoformat(value).astimezone().strftime("%b %d, %Y %H:%M")


def _limit(value: int | None) -> str:
    if value is None:
        return "Server default"
    return "Unlimited" if value == 0 else f"{value:,} tokens"


def render() -> None:
    st.title("👤 Profile")
    client = get_client()

    try:
        user = refresh_user()
    except ApiError as error:
        handle_api_error(error)
        return

    details, edit, password = st.tabs(["Account", "Edit profile", "Password"])

    with details:
        c1, c2 = st.columns(2)
        c1.markdown(f"**Username**  \n{user['username']}")
        c1.markdown(f"**Email**  \n{user['email']}")
        c1.markdown(f"**Full name**  \n{user['full_name'] or '—'}")
        c2.markdown(f"**Role**  \n{'Administrator' if user['is_admin'] else 'User'}")
        c2.markdown(f"**Member since**  \n{_fmt(user['created_at'])}")
        c2.markdown(f"**Last sign-in**  \n{_fmt(user['last_login_at'])}")
        st.divider()
        c3, c4 = st.columns(2)
        c3.markdown(f"**Daily token limit**  \n{_limit(user['daily_token_limit'])}")
        c4.markdown(f"**Monthly token limit**  \n{_limit(user['monthly_token_limit'])}")

    with edit, st.form("profile_form"):
        full_name = st.text_input("Full name", value=user["full_name"])
        email = st.text_input("Email", value=user["email"])
        if st.form_submit_button("Save changes", type="primary"):
            try:
                st.session_state["user"] = client.update_profile(full_name, email)
            except ApiError as error:
                handle_api_error(error)
            else:
                st.success("Profile updated.")

    with password, st.form("password_form", clear_on_submit=True):
        current = st.text_input("Current password", type="password")
        new = st.text_input("New password", type="password", help="At least 8 characters")
        confirm = st.text_input("Confirm new password", type="password")
        if st.form_submit_button("Change password", type="primary"):
            if new != confirm:
                st.error("New passwords do not match.")
            else:
                try:
                    client.change_password(current, new)
                except ApiError as error:
                    handle_api_error(error)
                else:
                    st.success("Password changed.")
