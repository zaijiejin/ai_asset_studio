"""AI Asset Studio · run from the project root with streamlit run app.py."""

from dataclasses import replace
import sqlite3

import streamlit as st

from studio.config import PROJECT_DIR, load_settings
from studio.editor import Editor, KINDS, reset
from studio.gallery import library, preview
from studio.models import ProviderError
from studio.service import StudioService
from studio.workflow import Job, plan

st.set_page_config(page_title="AI Asset Studio · Create", page_icon=":material/auto_awesome:",
                   layout="wide", initial_sidebar_state="expanded")


def navigate(key):
    st.session_state["page"] = key


def sidebar() -> tuple[StudioService, str]:
    settings = load_settings()
    st.html("""
        <div class="brand">
          <span class="brand-mark" aria-hidden="true">✦</span>
          <div>Create<small>AI Asset Studio</small></div>
        </div>""")
    st.html('<div class="nav-heading">素材创作</div>')
    page = st.session_state["page"]
    for kind, (name, icon) in {**KINDS, "library": ("素材库", "photo_library")}.items():
        if kind == "library":
            st.html('<div class="nav-heading divided">我的空间</div>')
        st.button(name, key=f"nav_{kind}", icon=f":material/{icon}:",
                  width="stretch", type="primary" if page == kind else "secondary",
                  on_click=navigate, args=(kind,))
    st.html('<div class="nav-heading divided">生成设置</div>')
    service = StudioService(settings)
    providers = service.available_providers()
    default = next(p for p in ("ark", "openai", "demo") if service.is_provider_ready(p))
    provider = st.selectbox(
        "生图服务", list(providers), index=list(providers).index(default),
        format_func=lambda p: {"demo": "本地演示", "openai": "OpenAI Images"}.get(p, providers[p].label),
        key="provider", label_visibility="collapsed",
    )
    if provider == "demo":
        st.caption("演示仅生成占位图。切换至豆包或 OpenAI 可生成 AI 图片。")
    elif provider == "ark":
        if not settings.ark_api_key:
            key = st.text_input("火山方舟 API Key", type="password", key="ark_key")
            if key.strip():
                service = StudioService(replace(settings, ark_api_key=key.strip()))
        else:
            st.caption("已读取本地火山方舟密钥")
        st.caption("PNG · 已开启水印 · 按实际生成计费")
    elif provider == "openai":
        st.caption(settings.openai_image_model)
        if not settings.openai_api_key:
            if settings.openai_base_url == "https://api.openai.com/v1":
                key = st.text_input("API Key", type="password", placeholder="仅当前会话使用", key="api_key")
                if key.strip():
                    service = StudioService(replace(settings, openai_api_key=key.strip()))
            else:
                st.caption("已自定义接口地址，请在 .env 中配置对应密钥。")
            st.caption("也可在项目的 .env 中设置 OPENAI_API_KEY。")
        else:
            st.caption("已读取本地 API Key")
    return service, provider


def run_jobs(service: StudioService, provider: str, jobs: list[Job]) -> None:
    saved = []
    error = None
    progress = st.empty()
    for idx, job in enumerate(jobs, 1):
        progress.progress((idx - 1) / len(jobs), text=f"正在生成第 {idx} / {len(jobs)} 张…")
        try:
            saved.append(job.run(service, provider).id)
        except (ProviderError, OSError, ValueError, sqlite3.Error) as exc:
            error = f"第 {idx} 张生成失败。{exc}"
            break
    progress.empty()
    if not saved:
        st.error(error or "未保存任何图片。")
        return
    kind = jobs[0].kind
    st.session_state[f"active_{kind}"] = saved[-1]
    if len(jobs) > 1:
        st.session_state[f"batch_{kind}"] = saved
    st.session_state["notice"] = f"已保存 {len(saved)} 张图片。"
    if error:
        st.session_state["failed"] = error
    st.rerun()


def main():
    st.html(PROJECT_DIR / "assets" / "studio.css")
    kind = st.session_state.setdefault("page", "character")
    try:
        with st.sidebar:
            service, provider = sidebar()
    except (ValueError, OSError, sqlite3.Error) as exc:
        st.error(f"无法打开工作台。请检查存储目录或 .env 配置。{exc}")
        return
    if kind == "library":
        library(service)
        return

    caps = service.available_providers()[provider]
    editor = Editor(kind, caps)
    left, right = st.columns([1.46, 1], gap="medium")
    with left:
        with st.container(horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
            st.title(KINDS[kind][0], anchor=False)
            st.button("重置参数", type="tertiary", icon=":material/restart_alt:",
                      on_click=reset, args=(kind,), key="reset")
        if notice := st.session_state.pop("notice", None):
            st.toast(notice, icon=":material/check_circle:")
        if failed := st.session_state.pop("failed", None):
            st.error(failed)
        with st.container(border=True, key="editor"):
            prompt = editor.render()
            if not caps.available:
                st.warning(caps.unavailable_reason)
            elif not caps.configured:
                st.info("请在左侧填写 API Key，或切换到本地演示。")
            count = len(editor.items) if kind == "feature" else 1
            action = "生成演示图" if provider == "demo" else "生成素材"
            if st.button(f"{action}　·　{count} 张", type="primary", width="stretch",
                         disabled=not service.is_provider_ready(provider) or count == 0,
                         key="generate", icon=":material/auto_awesome:"):
                try:
                    jobs = plan(kind, editor.params, editor.items, prompt, editor.reference)
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    run_jobs(service, provider, jobs)
    with right:
        if repeat := preview(service, editor):
            run_jobs(service, provider, [repeat])


if __name__ == "__main__":
    main()
