"""Persistent downloads only when launched in single-user loopback mode."""

import os
from pathlib import Path
from datetime import datetime
import re
import uuid
import streamlit as st

ROOT = Path(__file__).resolve().parent / "exports"


def local_mode():
    return (
        os.environ.get("DATAMORPH_LOCAL") == "1"
        and st.get_option("server.address") == "127.0.0.1"
    )


def limit():
    from engine import LOCAL_LIMIT, WEB_LIMIT

    return LOCAL_LIMIT if local_mode() else WEB_LIMIT


def store(name, data, root=ROOT):
    if not local_mode():
        raise PermissionError("Shared storage is disabled.")
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", name)[:100]
    if Path(safe).suffix not in {".txt", ".csv", ".html"}:
        raise ValueError("Choose a CSV, text or HTML file.")
    root.mkdir(exist_ok=True, parents=True)
    tag = datetime.now().strftime("%Y-%m-%d_%H-%M-%S") + "_" + uuid.uuid4().hex[:10]
    dest = root / (tag + "_" + safe)
    temp = dest.with_suffix(".tmp")
    try:
        temp.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)
        os.replace(temp, dest)
    finally:
        temp.unlink(missing_ok=True)
    return dest


def history(root=ROOT):
    if not local_mode() or not root.is_dir():
        return []
    return sorted(
        [
            f
            for f in root.iterdir()
            if f.is_file()
            and not f.is_symlink()
            and f.suffix in {".csv", ".txt", ".html"}
        ],
        key=lambda p: p.stat().st_mtime_ns,
        reverse=True,
    )


def remember(name, data):
    try:
        path = store(name, data)
        st.session_state["_archive_notice"] = (True, path.name)
    except (OSError, ValueError):
        st.session_state["_archive_notice"] = (
            False,
            "Cannot save a local copy. Check folder permissions and your browser downloads.",
        )


def download(label, data, file_name, mime, **options):
    options.pop("on_click", None)
    if not local_mode():
        st.download_button(label, data, file_name, mime, on_click="ignore", **options)
        return
    st.download_button(
        label,
        data,
        file_name,
        mime,
        on_click=remember,
        args=(file_name, data),
        **options,
    )
