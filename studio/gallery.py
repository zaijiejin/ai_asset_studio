"""Preview, export and browse images recorded by the local studio."""

from __future__ import annotations

import io
import zipfile
from datetime import datetime
from pathlib import Path

import streamlit as st
from PIL import Image, UnidentifiedImageError

from .config import PROJECT_DIR
from .editor import KINDS, SAMPLE, reset, reuse
from .models import AssetRecord
from .service import StudioService
from .workflow import Job

SAMPLE_FILE = PROJECT_DIR / "assets" / "linxia.png"
PER_PAGE = 9


def time_label(record):
    return datetime.fromisoformat(record.created_at).astimezone().strftime("%m-%d %H:%M")


def label(record):
    return record.metadata.get("label", KINDS.get(record.kind, ("图片",))[0])


def select(key, value):
    st.session_state[key] = value


def badge(text):
    st.html(f'<span class="status">{text}</span>', width="content")


def image(path: Path, thumbnail=False) -> bytes | None:
    try:
        if thumbnail:
            with Image.open(path) as im:
                im.thumbnail((400, 400))
                st.image(im, width="stretch")
                return None
        data = path.read_bytes()
        with Image.open(io.BytesIO(data)) as im:
            im.verify()
        with st.container(key="art"):
            st.image(data, width="stretch")
        return data
    except (OSError, UnidentifiedImageError, SyntaxError, ValueError):
        st.warning("文件已移动或损坏，可以载入原参数重新生成。")
        return None


def download(data: bytes, filename: str):
    st.download_button(
        "下载 PNG", data=data or b"", file_name=filename, mime="image/png",
        disabled=not data, width="stretch", on_click="ignore", icon=":material/download:",
    )


def sample():
    if not SAMPLE_FILE.exists():
        st.info("生成后即可在此预览和下载图片。")
        return
    data = image(SAMPLE_FILE)
    st.markdown("**林夏**　·　半写实动漫　·　半身像")
    st.caption("内置示例图　1024 × 1536　PNG")
    left, right = st.columns(2)
    with left:
        download(data, "linxia.png")
    with right:
        st.button("载入示例", on_click=reset, args=("character", SAMPLE),
                  width="stretch", icon=":material/tune:")
    with st.expander("示例原始 Prompt"):
        text = SAMPLE_FILE.with_name("linxia-prompt.txt").read_text("utf-8")
        st.code(text.split("\n\n", 1)[-1], language=None, wrap_lines=True)


def details(record: AssetRecord, *, editor=None) -> Job | None:
    path = Path(record.file_path)
    data = image(path)
    st.text(label(record))
    model = "演示占位图" if record.provider == "demo" else record.metadata.get("model", record.provider)
    st.caption(f"{record.width} × {record.height}　·　{model}　·　{time_label(record)}")
    left, right = st.columns(2)
    with left:
        download(data, path.name)
    editable = bool(record.metadata.get("params")) and record.kind in KINDS
    with right:
        st.button("载入参数", on_click=reuse, args=(record,), disabled=not editable,
                  icon=":material/tune:", width="stretch", key="reuse")
    if editor is not None and editable:
        caps = editor.caps
        same = (caps.name == record.provider and caps.model == record.metadata.get("model"))
        ready = same and caps.configured and caps.available
        tip = "按预览图原有参数和 Prompt 生成一张新图，不覆盖原图。"
        if not same:
            tip = "当前模型与原图不同，请载入参数后在左侧生成。"
        if st.button("重新生成这张图", key="repeat", icon=":material/replay:",
                     width="stretch", disabled=not ready, help=tip):
            try:
                return Job.repeat(record, editor.reference)
            except ValueError as exc:
                st.warning(str(exc))
        if not same:
            st.caption(tip)
    with st.expander("生成信息"):
        st.caption("实际使用的 Prompt")
        st.code(record.prompt, language=None, wrap_lines=True)
        st.caption("本地文件")
        st.code(str(path), language=None, wrap_lines=True)
        if record.metadata.get("reference_used"):
            st.caption("该图使用过参考图，素材库只保留生成结果。")
    return None


def batch_zip(records):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w") as pack:
        for index, record in enumerate(records, 1):
            pack.write(record.file_path, f"{index:02d}_{record.id}.png")
    return buf.getvalue()


def preview(service: StudioService, editor):
    kind = editor.kind
    records = service.list_assets(limit=30, kind=kind)
    with st.container(horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
        st.subheader("结果预览", anchor=False)
        if records:
            badge("已保存到本地")
        elif kind == "character":
            badge("示例图")
    with st.container(border=True, key="preview"):
        if not records:
            if kind == "character":
                sample()
            else:
                st.html('<div class="empty"><span>✧</span>生成后可在这里预览、下载和重新生成</div>')
            return None

        current_key = f"active_{kind}"
        by_id = {r.id: r for r in records}
        active = st.session_state.get(current_key)
        if active and active not in by_id:
            older = service.get_asset(active)
            if older and older.kind == kind:
                by_id[active] = older
        if active not in by_id:
            active = records[0].id
        if len(by_id) > 1:
            ids = list(by_id)
            active = st.selectbox(
                "选择预览素材", ids, index=ids.index(active),
                format_func=lambda i: f"{label(by_id[i])}　·　{time_label(by_id[i])}　#{i[:5]}",
                key=f"choice_{kind}_{records[0].id}", label_visibility="collapsed",
            )
        st.session_state[current_key] = active
        repeat = details(by_id[active], editor=editor)
        group = st.session_state.get(f"batch_{kind}", [])
        if len(group) > 1 and all(i in by_id and Path(by_id[i].file_path).is_file() for i in group):
            st.download_button(
                f"下载上组全部 {len(group)} 张 · ZIP",
                data=lambda: batch_zip([by_id[i] for i in group]),
                file_name="create-cards.zip", mime="application/zip",
                on_click="ignore", width="stretch", icon=":material/folder_zip:",
            )
        return repeat


def library(service: StudioService):
    st.title("素材库", anchor=False)
    filt, info = st.columns([2, 3], vertical_alignment="center")
    with filt:
        kind = st.selectbox(
            "按类型筛选", ["all", *KINDS],
            format_func=lambda k: "全部类型" if k == "all" else KINDS[k][0],
            label_visibility="collapsed", key="filter",
        )
    category = None if kind == "all" else kind
    count = service.count_assets(kind=category)
    pages = max(1, (count + PER_PAGE - 1) // PER_PAGE)
    page_key = f"library_page_{kind}"
    page = min(st.session_state.get(page_key, 1), pages)
    with info:
        st.caption(f"共 {count} 张　·　第 {page} / {pages} 页")
    if not count:
        st.info("暂无此类素材。生成的图片会自动保存在这里。")
        return
    records = service.list_assets(limit=PER_PAGE, kind=category, offset=(page - 1) * PER_PAGE)
    detail_key = f"detail_{kind}"
    active = st.session_state.get(detail_key)
    selected = next((r for r in records if r.id == active), records[0])
    grid, side = st.columns([1.5, 1], gap="medium")
    with grid, st.container(key="grid"):
        for start in range(0, len(records), 3):
            for col, rec in zip(st.columns(3), records[start:start + 3]):
                with col, st.container(border=True):
                    image(Path(rec.file_path), thumbnail=True)
                    st.text(label(rec))
                    source = "演示" if rec.provider == "demo" else "AI"
                    st.caption(f"{source} · {time_label(rec)}")
                    st.button("预览中" if rec == selected else "查看", key=f"view_{rec.id}",
                              on_click=select, args=(detail_key, rec.id),
                              width="stretch", disabled=rec == selected)
        if pages > 1:
            left, right = st.columns(2)
            left.button("上一页", disabled=page <= 1, on_click=select, args=(page_key, page - 1))
            right.button("下一页", disabled=page >= pages, on_click=select, args=(page_key, page + 1))
    with side, st.container(border=True, key="preview"):
        details(selected)
