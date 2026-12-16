"""Sign in / register page."""

import streamlit as st

from api_client import ApiError
from session import get_client, sign_in


def render() -> None:
    st.title("💬 RAG Chatbot")

    if flash := st.session_state.pop("flash", None):
        st.warning(flash)

    sign_in_tab, register_tab = st.tabs(["Sign in", "Create account"])

    with sign_in_tab, st.form("login_form"):
        username = st.text_input("Username or email")
        password = st.text_input("Password", type="password")
        if st.form_submit_button("Sign in", type="primary"):
            _login(username, password)

    with register_tab, st.form("register_form"):
        full_name = st.text_input("Full name")
        new_username = st.text_input("Username", help="3-32 letters, digits, '.', '_' or '-'")
        email = st.text_input("Email")
        new_password = st.text_input("Password", type="password", help="At least 8 characters")
        confirm = st.text_input("Confirm password", type="password")
        if st.form_submit_button("Create account"):
            if new_password != confirm:
                st.error("Passwords do not match.")
            else:
                _register(new_username, email, new_password, full_name)


def _login(username: str, password: str) -> None:
    try:
        sign_in(get_client().login(username, password))
    except ApiError as error:
        st.error(error.detail)
    else:
        st.rerun()


def _register(username: str, email: str, password: str, full_name: str) -> None:
    client = get_client()
    try:
        client.register(username, email, password, full_name)
        sign_in(client.login(username, password))
    except ApiError as error:
        st.error(error.detail)
    else:
        st.rerun()
