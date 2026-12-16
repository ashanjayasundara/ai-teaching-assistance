"""Streamlit entrypoint:  streamlit run frontend/app.py"""

import streamlit as st

from session import current_user, is_logged_in, sign_out
from views import admin, chat, login, profile, usage

st.set_page_config(page_title="RAG Chatbot", page_icon="💬", layout="wide")


def _logout_button() -> None:
    user = current_user() or {}
    with st.sidebar:
        st.markdown(f"**{user.get('full_name') or user.get('username', '')}**")
        st.caption(f"@{user.get('username', '')}")
        if st.button("Sign out", use_container_width=True):
            sign_out()
            st.rerun()
        st.divider()


def main() -> None:
    if not is_logged_in():
        st.navigation([st.Page(login.render, title="Sign in", icon="🔐")]).run()
        return

    pages = [
        st.Page(chat.render, title="Chat", icon="💬", url_path="chat", default=True),
        st.Page(usage.render, title="Token usage", icon="📊", url_path="usage"),
        st.Page(profile.render, title="Profile", icon="👤", url_path="profile"),
    ]
    if (current_user() or {}).get("is_admin"):
        pages.append(st.Page(admin.render, title="Knowledge base", icon="📚", url_path="knowledge"))

    _logout_button()
    st.navigation(pages).run()


main()
