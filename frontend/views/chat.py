"""Streaming chat page with session history and arrangeable responses."""

from dataclasses import dataclass
from datetime import datetime

import streamlit as st

from api_client import ApiClient, ApiError
from session import get_client, handle_api_error

MODE_LABELS = {"rag": "📄 Documents", "sql": "🗄️ Database"}
ORDER_OPTIONS = ["Oldest first", "Newest first"]
LAYOUT_OPTIONS = ["Chat", "Q&A cards"]
SQL_PREFIX = "SQL: "


@dataclass
class Exchange:
    question: dict
    answer: dict | None = None


# --------------------------------------------------------------------- helpers
def _init_state() -> None:
    defaults = {
        "chat_session_id": None,
        "chat_mode": "rag",
        "view_order": ORDER_OPTIONS[0],
        "view_layout": LAYOUT_OPTIONS[0],
        "view_details": True,
        "view_search": "",
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def _group(messages: list[dict]) -> list[Exchange]:
    """Pair each question with the answer that follows it."""
    exchanges: list[Exchange] = []
    for message in messages:
        if message["role"] == "user":
            exchanges.append(Exchange(question=message))
        elif exchanges and exchanges[-1].answer is None:
            exchanges[-1].answer = message
    return exchanges


def _matches(exchange: Exchange, needle: str) -> bool:
    text = exchange.question["content"] + (exchange.answer["content"] if exchange.answer else "")
    return needle.lower() in text.lower()


def _time(value: str) -> str:
    return datetime.fromisoformat(value).astimezone().strftime("%b %d, %H:%M")


def _truncate(text: str, length: int = 70) -> str:
    text = " ".join(text.split())
    return text if len(text) <= length else text[: length - 1] + "…"


def _to_markdown(title: str, exchanges: list[Exchange]) -> str:
    lines = [f"# {title}", ""]
    for exchange in exchanges:
        lines += [
            f"**You** ({_time(exchange.question['created_at'])})",
            "",
            exchange.question["content"],
            "",
        ]
        if exchange.answer:
            lines += ["**Assistant**", "", exchange.answer["content"], ""]
            files = [s for s in exchange.answer["sources"] if not s.startswith(SQL_PREFIX)]
            if files:
                lines += [f"_Sources: {', '.join(files)}_", ""]
    return "\n".join(lines)


# ------------------------------------------------------------------- rendering
def _render_details(answer: dict) -> None:
    st.caption(
        f"🪙 {answer['total_tokens']:,} tokens "
        f"({answer['prompt_tokens']:,} in / {answer['completion_tokens']:,} out) "
        f"· {_time(answer['created_at'])}"
    )
    files = [s for s in answer["sources"] if not s.startswith(SQL_PREFIX)]
    queries = [s.removeprefix(SQL_PREFIX) for s in answer["sources"] if s.startswith(SQL_PREFIX)]
    if files:
        st.caption("📎 " + " · ".join(files))
    for query in queries:
        with st.expander("SQL query"):
            st.code(query, language="sql")


def _render_exchange(exchange: Exchange, *, layout: str, details: bool, latest: bool) -> None:
    question, answer = exchange.question, exchange.answer

    def body() -> None:
        with st.chat_message("user"):
            st.markdown(question["content"])
        if answer:
            with st.chat_message("assistant"):
                st.markdown(answer["content"])
                if details:
                    _render_details(answer)

    if layout == "Q&A cards":
        with st.expander(f"💬 {_truncate(question['content'])}", expanded=latest):
            body()
    else:
        body()


def _render_toolbar() -> tuple[str, str, bool, str]:
    """Controls for arranging the displayed responses."""
    with st.expander("🎛️ Arrange responses", expanded=False):
        c1, c2, c3 = st.columns(3)
        order = c1.segmented_control("Order", ORDER_OPTIONS, key="view_order") or ORDER_OPTIONS[0]
        layout = (
            c2.segmented_control("Layout", LAYOUT_OPTIONS, key="view_layout") or LAYOUT_OPTIONS[0]
        )
        details = c3.toggle("Show tokens & sources", key="view_details")
        search = st.text_input(
            "Filter", key="view_search", placeholder="Show only exchanges containing…"
        )
    return order, layout, details, search.strip()


# --------------------------------------------------------------------- sidebar
def _select_session(session_id: str | None) -> None:
    st.session_state["chat_session_id"] = session_id


def _render_sidebar(client: ApiClient, sessions: list[dict]) -> None:
    with st.sidebar:
        st.button(
            "➕ New chat",
            use_container_width=True,
            on_click=_select_session,
            args=(None,),
            key="new_chat",
        )

        if st.session_state["chat_session_id"] is None:
            st.radio(
                "Ask about",
                list(MODE_LABELS),
                format_func=MODE_LABELS.get,
                key="chat_mode",
                help="Documents: answers from the knowledge base. "
                "Database: answers from live data via SQL.",
            )

        st.caption("Recent chats")
        for item in sessions:
            current = item["id"] == st.session_state["chat_session_id"]
            icon = "🗄️" if item["mode"] == "sql" else "📄"
            st.button(
                f"{icon} {_truncate(item['title'], 32)}",
                key=f"session_{item['id']}",
                use_container_width=True,
                type="primary" if current else "secondary",
                on_click=_select_session,
                args=(item["id"],),
            )
        if not sessions:
            st.caption("No chats yet — ask your first question.")

        _render_usage_hint(client)


def _render_usage_hint(client: ApiClient) -> None:
    try:
        summary = client.usage_summary()
    except ApiError:
        return
    st.divider()
    limit = summary["daily_limit"]
    text = f"🪙 Today: {summary['today']:,}" + (f" / {limit:,}" if limit else "") + " tokens"
    st.caption(text)
    if limit:
        st.progress(min(summary["today"] / limit, 1.0))


def _render_session_actions(client: ApiClient, session: dict, exchanges: list[Exchange]) -> None:
    with st.expander("⚙️ Manage this chat"):
        new_title = st.text_input("Title", value=session["title"], key=f"title_{session['id']}")
        c1, c2, c3 = st.columns(3)
        if c1.button("Rename", use_container_width=True) and new_title.strip():
            client.rename_session(session["id"], new_title.strip())
            st.rerun()
        c2.download_button(
            "Export",
            _to_markdown(session["title"], exchanges),
            file_name=f"{_truncate(session['title'], 30)}.md",
            mime="text/markdown",
            use_container_width=True,
        )
        if c3.button("Delete", type="primary", use_container_width=True):
            client.delete_session(session["id"])
            st.session_state["chat_session_id"] = None
            st.rerun()


# ------------------------------------------------------------------- streaming
def _run_turn(client: ApiClient, live, prompt: str) -> None:
    """Stream the answer into ``live``; reload from the server when finished."""
    meta: dict = {}

    with live:
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            status = st.empty()
            status.caption("⏳ Thinking…")

            def tokens():
                first = True
                for event in client.stream_chat(
                    prompt, st.session_state["chat_session_id"], st.session_state["chat_mode"]
                ):
                    kind = event["type"]
                    if kind == "session":
                        st.session_state["chat_session_id"] = event["session_id"]
                    elif kind == "token":
                        if first:
                            status.empty()
                            first = False
                        yield event["content"]
                    elif kind == "error":
                        meta["error"] = event["message"]
                    elif kind == "done":
                        meta["done"] = event

            try:
                st.write_stream(tokens())
            except ApiError as error:
                status.empty()
                handle_api_error(error)
                return

            status.empty()
            if "error" in meta:
                st.error(meta["error"])
                return

    st.rerun()


# ------------------------------------------------------------------------ page
def render() -> None:
    _init_state()
    client = get_client()

    try:
        sessions = client.list_sessions()
        _render_sidebar(client, sessions)

        session = next(
            (s for s in sessions if s["id"] == st.session_state["chat_session_id"]), None
        )
        if session is None:
            st.session_state["chat_session_id"] = None
        messages = client.list_messages(session["id"]) if session else []
    except ApiError as error:
        handle_api_error(error)
        return

    exchanges = _group(messages)

    if session:
        st.title(session["title"])
        st.caption(f"{MODE_LABELS[session['mode']]} · started {_time(session['created_at'])}")
        _render_session_actions(client, session, exchanges)
    else:
        st.title("New chat")
        st.caption(f"Asking about: {MODE_LABELS[st.session_state['chat_mode']]}")

    order, layout, details, search = _render_toolbar()
    visible = [e for e in exchanges if not search or _matches(e, search)]
    newest_first = order == "Newest first"
    ordered = list(reversed(visible)) if newest_first else visible

    if search and not visible and exchanges:
        st.info("No exchanges match the filter.")

    # The live (streaming) turn goes where the newest message belongs.
    live = st.container() if newest_first else None
    latest = visible[-1] if visible else None
    for exchange in ordered:
        _render_exchange(exchange, layout=layout, details=details, latest=exchange is latest)
    if live is None:
        live = st.container()

    if prompt := st.chat_input("Ask a question…"):
        _run_turn(client, live, prompt)
