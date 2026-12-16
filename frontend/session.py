"""Streamlit session helpers: shared HTTP client, login state, error handling."""

import httpx
import streamlit as st

from api_client import ApiClient, ApiError, api_url


@st.cache_resource
def _http_client() -> httpx.Client:
    return httpx.Client(base_url=api_url(), timeout=30.0)


def get_client() -> ApiClient:
    return ApiClient(_http_client(), st.session_state.get("token"))


def current_user() -> dict | None:
    return st.session_state.get("user")


def is_logged_in() -> bool:
    return bool(st.session_state.get("token"))


def sign_in(token_response: dict) -> None:
    st.session_state.clear()
    st.session_state["token"] = token_response["access_token"]
    st.session_state["user"] = token_response["user"]


def sign_out(message: str | None = None) -> None:
    st.session_state.clear()
    if message:
        st.session_state["flash"] = message


def refresh_user() -> dict:
    user = get_client().me()
    st.session_state["user"] = user
    return user


def handle_api_error(error: ApiError) -> None:
    """Show an API error; an expired session signs the user out."""
    if error.status_code == 401 and is_logged_in():
        sign_out("Your session has expired. Please sign in again.")
        st.rerun()
    st.error(error.detail)
