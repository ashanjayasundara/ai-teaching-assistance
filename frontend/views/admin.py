"""Knowledge-base administration (administrators only)."""

import pandas as pd
import streamlit as st

from api_client import ApiError
from session import get_client, handle_api_error


def render() -> None:
    st.title("📚 Knowledge base")
    st.caption("Folders are relative to the server's DOCUMENTS_ROOT.")

    folder = st.text_input("Folder", value=".")
    c1, c2 = st.columns(2)
    sync = c1.button(
        "Sync folder",
        type="primary",
        use_container_width=True,
        help="Add or update changed files and remove deleted ones.",
    )
    ingest = c2.button(
        "Re-index everything", use_container_width=True, help="Re-index every file in the folder."
    )

    if not (sync or ingest):
        return

    client = get_client()
    try:
        with st.spinner("Indexing documents…"):
            if sync:
                result = client.sync_folder(folder)["result"]
                st.success(
                    f"Indexed {result['indexed']}, unchanged {result['unchanged']}, "
                    f"deleted {result['deleted']}."
                )
                rows = result["results"]
            else:
                response = client.ingest_folder(folder)
                st.success(f"Indexed {response['documents']} documents.")
                rows = response["results"]
    except ApiError as error:
        handle_api_error(error)
        return

    if rows:
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
