"""
AI 學習助手 — Streamlit 主應用程式

功能：
1. 使用者註冊/登入（本地帳號 + OAuth）
2. Kid 管理（新增/編輯/刪除，選擇年級）
3. 上傳 PDF/Word 復習資料（支援 OCR）
4. 內容解析與結構化展示
5. 生成 Worksheet 或考試題目（使用 DeepSeek LLM）
6. 配額管理（每位使用者 100 次免費提問）
7. 管理員功能（查看/調整配額、匯出 CSV）
8. 多語言支援（繁體中文/英文）
9. Token 使用量監控與限速保護
"""

import os
import re
import json
import streamlit as st
from pathlib import Path
from urllib.parse import urlparse
from datetime import datetime, timezone
from typing import Optional

# ── 頁面設定（必須在第一個 st 指令之前） ──────────────────
st.set_page_config(
    page_title="AI Learning Assistant",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── 匯入自訂模組 ─────────────────────────────────────────
from utils.database import (
    init_db,
    set_db_path,
    ensure_admin_user,
    get_user_by_id,
    update_user_credits,
    deduct_credit,
    get_kids_by_user,
    create_kid,
    update_kid,
    delete_kid,
    get_kid_by_id,
    record_usage,
    get_usage_records_by_user,
    get_uploaded_files_by_user,
    get_connection,
    hash_password,
)
from utils.auth import (
    init_session_state,
    get_current_user,
    require_login,
    login_user,
    logout_user,
    render_login_form,
    render_register_form,
    render_change_password_form,
    render_oauth_section,
    _render_inline_oauth_buttons,
    handle_oauth_callback,
)
from utils.i18n import t, get_language, render_language_switcher
from utils.token_tracker import (
    record_token_usage,
    is_rate_limited,
    get_rate_limit_status,
    render_rate_limit_warning,
)
from utils.parsers import (
    parse_file,
    format_parsed_content,
    get_parsed_json_for_display,
    get_pdf_page_count,
)
from utils.generator import (
    load_config,
    generate_document,
    create_docx_download,
    is_real_generation,
)
from utils.admin import render_admin_panel, is_first_login


# ── 初始化 ────────────────────────────────────────────────

def initialize_app() -> dict:
    """初始化應用程式：載入設定、初始化資料庫、建立管理員帳號、設定語言"""
    config = load_config()

    # 初始化語言（預設繁體中文）
    if "language" not in st.session_state:
        st.session_state["language"] = "zh_TW"

    # 設定資料庫路徑
    db_path = config.get("LEARNING_DATABASE_PATH", "learning_app.db")
    set_db_path(db_path)
    init_db()

    # 確保管理員帳號存在
    admin_username = config.get("LEARNING_ADMIN_USERNAME", "jacalwu")
    admin_password = config.get("LEARNING_ADMIN_PASSWORD", "jacalwu123456")
    ensure_admin_user(admin_username, admin_password)

    # 建立上傳目錄
    upload_dir = config.get("LEARNING_UPLOAD_DIR", "uploads")
    os.makedirs(upload_dir, exist_ok=True)

    # 初始化 session state
    init_session_state()

    return config


# ── 自訂 CSS 樣式 ─────────────────────────────────────────

def apply_custom_css() -> None:
    """套用自訂 CSS 樣式"""
    st.markdown(
        """
        <style>
        .main-header {
            font-size: 2rem;
            font-weight: bold;
            color: #1f77b4;
            margin-bottom: 1rem;
        }
        .sub-header {
            font-size: 1.2rem;
            color: #555;
            margin-bottom: 1.5rem;
        }
        .credit-badge {
            background-color: #e8f5e9;
            color: #2e7d32;
            padding: 8px 16px;
            border-radius: 20px;
            font-weight: bold;
            font-size: 0.9rem;
            display: inline-block;
        }
        .credit-low {
            background-color: #fff3e0;
            color: #e65100;
            padding: 8px 16px;
            border-radius: 20px;
            font-weight: bold;
            font-size: 0.9rem;
            display: inline-block;
        }
        .credit-zero {
            background-color: #ffebee;
            color: #c62828;
            padding: 8px 16px;
            border-radius: 20px;
            font-weight: bold;
            font-size: 0.9rem;
            display: inline-block;
        }
        .stButton > button {
            border-radius: 8px;
        }
        footer {visibility: hidden;}
        </style>
        """,
        unsafe_allow_html=True,
    )


# ── Streamlit Authentication (1.42+) ────────────────────────
def check_streamlit_auth() -> bool:
    """檢查是否使用 Streamlit 內建 authentication

    Returns:
        bool: 是否啟用 Streamlit 內建 authentication
    """
    try:
        # 檢查是否有設定 auth secrets
        has_auth_secrets = (
            st.secrets.get("auth", {}).get("client_id") or
            st.secrets.get("GOOGLE_CLIENT_ID") or
            st.secrets.get("auth", {}).get("cookie_secret")
        )
        return bool(has_auth_secrets)
    except Exception:
        return False


def get_streamlit_user() -> Optional[dict]:
    """從 Streamlit 內建 authentication 取得使用者資訊

    Returns:
        Optional[dict]: 使用者資訊，若未登入則回傳 None
    """
    try:
        # Streamlit 1.42+ API
        if hasattr(st, 'user') and st.user.is_logged_in:
            return {
                "username": st.user.email.split('@')[0] if st.user.email else st.user.name,
                "email": st.user.email,
                "name": st.user.name,
                "picture": getattr(st.user, "picture", ""),
                "oauth_provider": "streamlit_native",
                "oauth_id": st.user.email if st.user.email else st.user.id,
                "credits": 100,  # 預設配額
                "is_admin": False,
            }
    except Exception:
        pass
    return None


def sync_streamlit_user_to_db(user_info: dict) -> Optional[dict]:
    """將 Streamlit OAuth 使用者同步到資料庫

    Args:
        user_info: 從 Streamlit st.user 取得的使用者資訊

    Returns:
        Optional[dict]: 資料庫中的使用者資料
    """
    conn = get_connection()

    # 先用 OAuth 查找現有使用者
    row = conn.execute(
        "SELECT * FROM users WHERE oauth_provider = ? AND oauth_id = ?",
        ("streamlit_native", user_info["oauth_id"])
    ).fetchone()

    if row:
        conn.close()
        return dict(row)

    # 若不存在，檢查是否有相同 email 或 username 的使用者
    # 若有相同 email，可能是之前用其他方式登入的使用者
    existing_by_email = conn.execute(
        "SELECT * FROM users WHERE email = ?",
        (user_info["email"],)
    ).fetchone()

    if existing_by_email:
        # 更新現有使用者的 OAuth 資訊
        conn.execute(
            """
            UPDATE users SET oauth_provider = ?, oauth_id = ?
            WHERE email = ?
            """,
            ("streamlit_native", user_info["oauth_id"], user_info["email"])
        )
        conn.commit()
        conn.close()
        return dict(existing_by_email)

    # 建立新帳號，確保 username 唯一
    base_username = user_info["username"]
    username = base_username
    counter = 1

    while True:
        existing = conn.execute(
            "SELECT id FROM users WHERE username = ?", (username,)
        ).fetchone()
        if not existing:
            break
        username = f"{base_username}{counter}"
        counter += 1

    import secrets as secrets_lib
    random_pw = secrets_lib.token_urlsafe(32)

    conn.execute(
        """
        INSERT INTO users (username, password_hash, email, oauth_provider, oauth_id, credits)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (username, hash_password(random_pw), user_info["email"],
         user_info["oauth_provider"], user_info["oauth_id"], 100)
    )
    conn.commit()

    row = conn.execute(
        "SELECT * FROM users WHERE oauth_provider = ? AND oauth_id = ?",
        ("streamlit_native", user_info["oauth_id"])
    ).fetchone()
    conn.close()

    return dict(row) if row else None


# ── 主頁面路由 ────────────────────────────────────────────

def main() -> None:
    """主程式進入點"""
    config = initialize_app()
    apply_custom_css()

    # ── 處理 Streamlit 內建 Authentication ─────────────────
    use_streamlit_auth = check_streamlit_auth()

    if use_streamlit_auth:
        # 檢查是否已登入（Google 或本地帳號）
        is_logged_in_via_streamlit = False
        is_logged_in_via_local = st.session_state.get("logged_in", False)

        # 檢查 Streamlit Google OAuth 登入狀態
        try:
            if hasattr(st, 'user') and st.user.is_logged_in:
                is_logged_in_via_streamlit = True
        except Exception:
            pass

        # 若都未登入，顯示登入頁面
        if not is_logged_in_via_streamlit and not is_logged_in_via_local:
            st.markdown(
                '<div class="main-header">📚 AI 學習助手</div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                '<div class="sub-header">上傳復習資料，AI 自動生成練習題與考試卷</div>',
                unsafe_allow_html=True,
            )

            # 登入 / 註冊分頁
            tab1, tab2 = st.tabs(["🔑 Google 快速登入", "📧 帳號登入"])

            with tab1:
                # Google 快速登入
                left_col, right_col = st.columns([1, 1])

                with left_col:
                    st.markdown("### 🌐 快速登入")
                    st.markdown(
                        """
                        ✨ **核心功能**：
                        - 📄 上傳 PDF / Word 復習資料
                        - 🔍 自動解析文件內容（支援 OCR）
                        - 📝 一鍵生成練習題（Worksheet）
                        - 📋 自動生成模擬考試卷
                        - 👶 管理多個孩子的學習資料
                        - 💯 每位使用者 100 次免費生成
                        """
                    )

                with right_col:
                    st.markdown("### 🔑 Google 登入")
                    st.markdown("點擊下方按鈕，使用您的 Google 帳號快速登入")
                    st.button(
                        "🔑 使用 Google 帳號登入",
                        on_click=st.login,
                        type="primary",
                        use_container_width=True,
                    )

            with tab2:
                # 本地帳號登入/註冊
                left_col, right_col = st.columns([1, 1])

                with left_col:
                    st.markdown("### 🔐 登入")
                    render_login_form()

                with right_col:
                    st.markdown("### 📝 註冊新帳號")
                    render_register_form()

                st.info("💡 提示：使用 Google 快速登入可免記帳號密碼！")

            st.stop()

        # 已登入，處理同步
        if is_logged_in_via_streamlit:
            streamlit_user = get_streamlit_user()
            if streamlit_user:
                db_user = sync_streamlit_user_to_db(streamlit_user)
                if db_user:
                    # 使用資料庫使用者資訊
                    login_user(db_user)
                else:
                    # 若同步失敗，使用 Streamlit 使用者資訊
                    st.session_state["user"] = streamlit_user
                    st.session_state["logged_in"] = True
                    st.session_state["is_admin"] = False
        # 本地帳號已登入，不需要處理（session_state 已設置）
    else:
        # ── 使用自訂 OAuth 實現 ───────────────────────────────
        # 處理 OAuth 回呼（若存在）
        handle_oauth_callback()

        # 根據登入狀態決定顯示哪個頁面
        if not st.session_state.get("logged_in"):
            render_unauthenticated_page(config)
            return

    # ── 顯示已登入的應用程式 ─────────────────────────────────
    render_authenticated_app(config)


# ── 未登入頁面 ────────────────────────────────────────────

def render_unauthenticated_page(config: dict) -> None:
    """繪製未登入頁面（登入/註冊 + OIDC 登錄）"""
    st.markdown(
        '<div class="main-header">📚 AI 學習助手</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="sub-header">上傳復習資料，AI 自動生成練習題與考試卷</div>',
        unsafe_allow_html=True,
    )

    # 登入 / 註冊分頁（先在外部定義）
    tab1, tab2 = st.tabs(["📧 帳號登入", "🌐 快速登入"])

    with tab1:
        # 左右分佈：左邊 email 登錄/註冊，右邊 OIDC 登錄
        left_col, right_col = st.columns([1, 1])

        with left_col:
            st.markdown("### 🔐 登入表單")
            render_login_form()
            st.markdown("---")
            st.markdown("### 📝 註冊新帳號")
            render_register_form()

        with right_col:
            st.markdown("### 🌐 第三方登入")
            _render_inline_oauth_buttons()

            # 分隔線
            st.markdown("---")

            # 功能介紹
            st.markdown("### 功能介紹")
            st.markdown(
                """
                ✨ **核心功能**：
                - 📄 上傳 PDF / Word 復習資料
                - 🔍 自動解析文件內容（支援 OCR）
                - 📝 一鍵生成練習題（Worksheet）
                - 📋 自動生成模擬考試卷
                - 👶 管理多個孩子的學習資料
                - 💯 每位使用者每年 30 次免費生成

                🎯 **專案目的**：
                本專案旨在協助基層家庭學生以經濟的方式獲得補習資料，並無盈利目的。

                📞 **需要更多配額？**
                - 聯繫 jacalwu2000@outlook.com 作特別安排
                - 下載代碼自行部署（GitHub: kidsworksheet）

                🚀 **快速開始**：
                1. 註冊帳號或使用 Google 登入
                2. 新增 Kid 並選擇年級
                3. 上傳復習資料
                4. 生成練習題或考試卷！
                """
            )

    with tab2:
        st.info("此頁面目前與「帳號登入」功能相同，請使用上方的選項卡進行登入或註冊。")

    # 部署模式顯示
    deployment = config.get("LEARNING_DEPLOYMENT", "local")
    if deployment == "local":
        st.info(
            "🔧 **目前為 Mock 模式**：不呼叫真實 API，產生範例內容。"
            "將 `config.toml` 中的 `LEARNING_DEPLOYMENT` 設為 `\"cloud\"` "
            "並設定 API Key 以使用真實服務。"
        )


# ── 已登入應用程式 ────────────────────────────────────────

def render_authenticated_app(config: dict) -> None:
    """繪製已登入的主應用程式"""
    user = get_current_user()

    # 側邊欄
    with st.sidebar:
        render_sidebar(user, config)

    # 檢查是否為管理員首次登入（需修改密碼）
    if user and user.get("is_admin"):
        admin_default_pw = config.get("LEARNING_ADMIN_PASSWORD", "jacalwu123456")
        if is_first_login(user, admin_default_pw):
            st.warning(
                "⚠️ **安全性提醒**：您正在使用預設管理員密碼。"
                "請立即修改密碼以確保帳號安全。"
            )
            render_change_password_form()
            return

    # 根據導覽選擇顯示對應頁面
    page = st.session_state.get("current_page", "dashboard")

    if page == "dashboard":
        render_dashboard(user)
    elif page == "kids":
        render_kids_management(user)
    elif page == "upload":
        render_upload_and_generate_page(user, config)
    elif page == "news":
        render_news_analysis_page(user, config)
    elif page == "history":
        render_history_page(user)
    elif page == "change_password":
        render_change_password_form()
    elif page == "admin":
        render_admin_panel(config)
    else:
        render_dashboard(user)


# ── 側邊欄 ────────────────────────────────────────────────

def render_sidebar(user: dict, config: dict) -> None:
    """繪製側邊導覽欄"""
    st.markdown(f"# {t('app_short_title')}")

    # 使用者資訊
    st.markdown(f"### {t('sidebar_welcome', username=user['username'])}")

    # 配額顯示
    credits = user.get("credits", 0)
    credit_class = "credit-badge"
    if credits <= 0:
        credit_class = "credit-zero"
    elif credits <= 10:
        credit_class = "credit-low"

    st.markdown(
        f'<span class="{credit_class}">💯 {t("sidebar_credits", credits=credits)}</span>',
        unsafe_allow_html=True,
    )
    st.caption("每年配額｜剩餘次數")

    if credits <= 0:
        st.error(t("sidebar_credits_zero") + " jacalwu2000@outlook.com")
    elif credits <= 10:
        st.warning(t("sidebar_credits_low"))

    st.markdown("---")

    # 導覽選單
    nav_options = {
        "dashboard": t("nav_dashboard"),
        "kids": t("nav_kids"),
        "upload": t("nav_upload"),
        "generate": t("nav_generate"),
        "news": t("nav_news"),
        "history": t("nav_history"),
        "change_password": t("nav_change_password"),
    }

    if user.get("is_admin"):
        nav_options["admin"] = t("nav_admin")

    # 使用 radio 作為導覽
    selected_label = st.radio(
        t("sidebar_navigation"),
        options=list(nav_options.keys()),
        format_func=lambda x: nav_options[x],
        label_visibility="collapsed",
        key="nav_radio",
    )

    # 更新 current_page
    if selected_label != st.session_state.get("current_page"):
        st.session_state["current_page"] = selected_label
        st.rerun()

    st.markdown("---")

    # 登出按鈕
    if st.button(t("nav_logout"), use_container_width=True):
        # 使用 Streamlit 內建 logout
        st.logout()

    # 部署模式標籤
    deployment = config.get("LEARNING_DEPLOYMENT", "local")
    mode_label = t("sidebar_mode_local") if deployment == "local" else t("sidebar_mode_cloud")
    st.caption(t("sidebar_running_mode", mode=mode_label))

    # 語言切換器
    st.markdown("---")
    render_language_switcher()

    # Token 使用量顯示（若為管理員）
    if user.get("is_admin"):
        st.markdown("---")
        status = get_rate_limit_status()
        st.caption(
            f"📊 {t('rate_limit_hour')}: {status['hourly_used']:,} / {HOURLY_TOKEN_LIMIT:,}"
        )
        if status['is_limited']:
            st.error("🚫 " + t("rate_limit_title"))


# ── 首頁（Dashboard）───────────────────────────────────────

def render_dashboard(user: dict) -> None:
    """繪製首頁儀表板"""
    st.markdown(
        '<div class="main-header">🏠 首頁</div>',
        unsafe_allow_html=True,
    )

    # 快速統計
    kids = get_kids_by_user(user["id"])
    usage_records = get_usage_records_by_user(user["id"])

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("👶 Kid 數量", len(kids))
    with col2:
        st.metric("📄 生成次數", len(usage_records))
    with col3:
        st.metric("💯 年度配額", f"{user.get('credits', 0)}/30")
    with col4:
        # 本月使用量
        current_month = datetime.now().strftime("%Y-%m")
        monthly = sum(
            1 for r in usage_records
            if r["created_at"] and r["created_at"].startswith(current_month)
        )
        st.metric("📅 本月使用", monthly)

    st.markdown("---")

    # 快速操作
    st.markdown("### ⚡ 快速操作")

    qcol1, qcol2 = st.columns(2)
    with qcol1:
        if st.button("👶 管理 Kid", use_container_width=True):
            st.session_state["current_page"] = "kids"
            st.rerun()
    with qcol2:
        if st.button("📤 上傳並生成題目", use_container_width=True):
            st.session_state["current_page"] = "upload"
            st.rerun()

    # 最近的 Kid 列表
    if kids:
        st.markdown("### 👶 您的 Kid")
        for kid in kids:
            kid_usage = sum(
                1 for r in usage_records
                if r["kid_id"] == kid["id"]
            )
            with st.expander(f"👶 {kid['name']} — {kid['grade']} 年級"):
                st.markdown(f"**年級**：{kid['grade']}")
                st.markdown(f"**建立時間**：{kid['created_at'][:10] if kid['created_at'] else 'N/A'}")
                st.markdown(f"**相關生成次數**：{kid_usage}")
    else:
        st.info("👶 還沒有新增 Kid，請先前往「Kid 管理」頁面新增。")

    # 最近使用紀錄
    if usage_records:
        st.markdown("### 📋 最近使用紀錄")
        for r in usage_records[:5]:
            type_emoji = "📝" if r["type"] == "worksheet" else "📋"
            type_label = "練習題" if r["type"] == "worksheet" else "考試卷"
            st.markdown(
                f"{type_emoji} **{type_label}** — "
                f"{r['file_name'] or '未指定檔案'} — "
                f"*{r['created_at'][:19] if r['created_at'] else 'N/A'}*"
            )
    else:
        st.info("📋 尚無使用紀錄。")

    # 專案說明
    st.markdown("---")
    with st.expander("ℹ️ 關於本專案", expanded=False):
        st.markdown("""
        ### 🎯 專案目的

        本專案（AI Learning Assistant）旨在協助基層家庭學生以經濟的方式獲得補習資料，並無盈利目的。

        ### 💡 功能特色

        - 上傳 PDF/Word 復習資料
        - AI 自動生成練習題與考試卷
        - 支援多種題型（選擇題、填充題、簡答題、申論題）

        ### ⚠️ 配額限制

        為控制成本並確保公平使用：
        - 每位用戶每年可生成 **30 次**
        - 每次生成最多使用 **10,000 tokens**

        ### 🔒 隱私與版權保護

        本平台採取以下措施保護用戶隱私與版權：

        - **不保存文件**：所有上傳的 PDF/Word 檔案僅在本次會話中暫存提取文字內容
        - **不訓練 AI**：上傳內容絕不會用於 AI 模型訓練
        - **不分享資料**：不會分享或公開任何使用者資料
        - **會話清除**：所有處理後的內容會話結束後自動清除

        ### 📄 法律聲明

        本平台僅提供「使用者自行上傳資料 → 系統生成復習題目」的工具服務。
        平台不會：

        - 保存使用者上傳的 PDF / Word 檔案
        - 將內容用於 AI 模型訓練
        - 分享或公開任何使用者資料
        - 將內容提供給第三方（除 AI 模型 API 必要處理外）

        所有上傳內容均由使用者自行提供，使用者需自行確保其資料不侵犯第三方版權或隱私。
        平台僅作為技術工具，不對使用者上傳內容承擔法律責任。

        若使用者上傳受版權保護的教材，本平台僅在使用者授權下進行個人學習用途的內容處理，
        不進行任何形式的再散布或保存。

        ### 📞 需要更多配額？

        若您的孩子有較多的練習資料生成需求，您可以：
        - 📧 聯繫 jacalwu2000@outlook.com 作特別安排
        - 💻 下載本專案代碼自行部署（GitHub: kidsworksheet）

        感謝您的理解與支持！
        """)


# ── Kid 管理頁面 ──────────────────────────────────────────

def render_kids_management(user: dict) -> None:
    """繪製 Kid 管理頁面"""
    st.markdown(
        '<div class="main-header">👶 Kid 管理</div>',
        unsafe_allow_html=True,
    )
    st.caption("管理孩子的資料，每位 Kid 可分別上傳復習資料與生成題目。")

    # 年級選項
    GRADE_OPTIONS = [
        "幼稚園", "小學一年級", "小學二年級", "小學三年級",
        "小學四年級", "小學五年級", "小學六年級",
        "國中一年級", "國中二年級", "國中三年級",
        "高中一年級", "高中二年級", "高中三年級",
        "大學", "其他",
    ]

    kids = get_kids_by_user(user["id"])

    # 新增 Kid
    with st.expander("➕ 新增 Kid", expanded=len(kids) == 0):
        col1, col2, col3 = st.columns([2, 2, 1])
        with col1:
            new_name = st.text_input("Kid 名稱", key="new_kid_name", placeholder="例如：小明")
        with col2:
            new_grade = st.selectbox("年級", GRADE_OPTIONS, key="new_kid_grade")
        with col3:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("✅ 新增", use_container_width=True, key="btn_add_kid"):
                if new_name.strip():
                    create_kid(user["id"], new_name.strip(), new_grade)
                    st.success(f"已新增 Kid：{new_name.strip()}")
                    st.rerun()
                else:
                    st.error("請輸入 Kid 名稱。")

    # 現有 Kid 列表
    if kids:
        st.markdown("---")
        st.markdown("### 📋 現有 Kid")

        for kid in kids:
            with st.expander(
                f"👶 {kid['name']} — {kid['grade']}",
            ):
                # 編輯模式
                edit_col1, edit_col2 = st.columns([2, 2])
                with edit_col1:
                    edit_name = st.text_input(
                        "名稱", value=kid["name"], key=f"edit_name_{kid['id']}"
                    )
                with edit_col2:
                    edit_grade = st.selectbox(
                        "年級",
                        GRADE_OPTIONS,
                        index=GRADE_OPTIONS.index(kid["grade"])
                        if kid["grade"] in GRADE_OPTIONS
                        else 0,
                        key=f"edit_grade_{kid['id']}",
                    )

                btn_col1, btn_col2, btn_col3 = st.columns([1, 1, 2])
                with btn_col1:
                    if st.button("💾 儲存", key=f"save_kid_{kid['id']}"):
                        update_kid(kid["id"], edit_name, edit_grade)
                        st.success(f"已更新 {edit_name} 的資料。")
                        st.rerun()
                with btn_col2:
                    if st.button("🗑️ 刪除", key=f"delete_kid_{kid['id']}"):
                        delete_kid(kid["id"])
                        st.success(f"已刪除 {kid['name']}。")
                        st.rerun()
    else:
        st.info("尚無 Kid 資料，請點擊上方「新增 Kid」按鈕新增。")


# ── 上傳頁面 ──────────────────────────────────────────────

def render_upload_and_generate_page(user: dict, config: dict) -> None:
    """繪製檔案上傳與解析頁面"""
    st.markdown(
        '<div class="main-header">📤 上傳復習資料</div>',
        unsafe_allow_html=True,
    )
    st.caption("上傳 PDF 或 Word (.docx) 復習資料，系統將直接生成題目（不保存文件）")

    # 版權說明
    st.info("""
    🔒 **隱私與版權保護**

    本平台不會保存您上傳的任何文件，僅會暫時提取文字內容用於生成題目。
    所有內容僅在本次會話中處理，會話結束後將自動清除。

    - ❌ 不保存原始 PDF / Word 檔案
    - ❌ 不將內容用於 AI 模型訓練
    - ❌ 不分享或公開任何使用者資料

    如需詳細說明，請參閱「關於本專案」區塊。
    """)

    kids = get_kids_by_user(user["id"])

    if not kids:
        st.warning("⚠️ 請先新增 Kid 後再上傳資料。")
        if st.button("前往 Kid 管理"):
            st.session_state["current_page"] = "kids"
            st.rerun()
        return

    # 選擇 Kid
    kid_options = {f"{k['name']}（{k['grade']}）": k["id"] for k in kids}
    selected_kid_label = st.selectbox(
        "選擇 Kid", list(kid_options.keys()), key="upload_kid_select"
    )
    selected_kid_id = kid_options[selected_kid_label]

    st.markdown("---")

    # 檔案上傳與生成設定
    uploaded_file = st.file_uploader(
        "選擇 PDF 或 Word (.docx) 檔案",
        type=["pdf", "docx", "doc"],
        key="file_uploader",
        help="支援 PDF（含多頁、圖片）與 Word 格式",
        accept_multiple_files=True,
    )

    if uploaded_file:
        if isinstance(uploaded_file, list):
            uploaded_files = uploaded_file
        else:
            uploaded_files = [uploaded_file]

        st.markdown(f"已選擇 **{len(uploaded_files)}** 個檔案")

        # 生成類型選擇
        col_type, col_search = st.columns([2, 1])
        with col_type:
            generate_type = st.radio(
                "生成類型",
                options=["worksheet", "exam"],
                format_func=lambda x: "📝 練習題（Worksheet）" if x == "worksheet" else "📋 考試卷（Exam）",
                horizontal=True,
            )

        with col_search:
            use_search = st.checkbox(
                "🌐 使用網路搜尋補充資料",
                value=False,
                help="啟用後將搜尋相關補充資料，提升題目豐富度",
            )

        # 自訂 Prompt
        user_prompt_hint = st.text_area(
            "自訂生成提示（選填）",
            height=80,
            placeholder="例如：題目要簡單一點、多出選擇題、加入生活化的例子...",
            help="在此輸入對題目生成的額外要求",
        )

        st.markdown("---")

        # 生成按鈕
        if st.button("🚀 開始生成題目", type="primary", use_container_width=True):
            # 檢查配額
            credits = user.get("credits", 0)
            if credits <= 0:
                st.error("❌ 您的配額已用盡，無法生成新內容。請聯繫 jacalwu2000@outlook.com 作特別安排。")
                return

            # 檢查限速
            is_limited, _ = is_rate_limited()
            if is_limited:
                render_rate_limit_warning()
                return

            # 取得選中的 Kid
            selected_kid = None
            for k in kids:
                if k["id"] == selected_kid_id:
                    selected_kid = k
                    break

            if not selected_kid:
                st.error("❌ 無法找到選擇的 Kid")
                return

            # 處理所有上傳的檔案
            all_content = []
            file_names = []

            with st.spinner(f"正在處理 {len(uploaded_files)} 個檔案..."):
                for file in uploaded_files:
                    try:
                        # 判斷是否需要 OCR
                        file_type = os.path.splitext(file.name)[1].lower()
                        use_ocr = file_type == ".pdf"

                        # 解析檔案（不保存，僅提取內容）
                        parsed = parse_file(
                            file.getvalue(),
                            file.name,
                            use_ocr=use_ocr,
                        )

                        # 提取文字內容
                        content = format_parsed_content(parsed)
                        all_content.append(content)
                        file_names.append(file.name)
                    except Exception as e:
                        st.error(f"處理檔案 {file.name} 時發生錯誤：{str(e)}")

            if not all_content:
                st.error("❌ 無法提取任何檔案內容，請檢查檔案格式。")
                return

            # 合併所有內容
            merged_content = "\n\n---\n\n".join(all_content)

            # 顯示內容預覽
            with st.expander("📝 查看提取的內容（會話結束後將清除）"):
                preview = merged_content[:2000]
                if len(merged_content) > 2000:
                    preview += f"\n\n...（共 {len(merged_content)} 字元，僅顯示前 2000 字元）"
                st.text(preview)

            st.markdown("---")

            # 執行生成
            if st.button("✨ 確認生成", type="primary", use_container_width=True, key="btn_confirm_generate"):
                # 扣除配額
                if not deduct_credit(user["id"]):
                    st.error("❌ 配額扣除失敗，請聯繫管理員。")
                    return

                # 顯示進度
                progress_bar = st.progress(0, "正在準備生成...")
                status_text = st.empty()

                try:
                    progress_bar.progress(20, "正在處理復習資料內容...")
                    status_text.info("📝 正在分析復習資料內容...")

                    progress_bar.progress(40, "正在呼叫 AI 模型...")
                    status_text.info("🤖 正在呼叫 AI 模型生成題目...")

                    # 生成
                    markdown_content, model_used, token_usage = generate_document(
                        merged_content,
                        selected_kid["name"],
                        selected_kid["grade"],
                        generate_type,
                        use_search=use_search,
                        config=config,
                        user_prompt_hint=user_prompt_hint,
                    )

                    progress_bar.progress(70, "正在建立下載檔案...")
                    status_text.info("📄 正在建立 Word 文件...")

                    # 建立下載檔案
                    docx_bytes, filename = create_docx_download(
                        markdown_content, generate_type, selected_kid["name"]
                    )

                    # 記錄 token 使用量
                    if token_usage and isinstance(token_usage, dict):
                        record_token_usage(
                            user_id=user["id"],
                            prompt_tokens=token_usage.get("prompt_tokens", 0),
                            completion_tokens=token_usage.get("completion_tokens", 0),
                            total_tokens=token_usage.get("total_tokens", 0),
                            model=model_used,
                        )

                    # 記錄使用記錄（僅記錄檔名，不記錄內容）
                    record_file_name = " + ".join(file_names)
                    token_json = json.dumps(token_usage) if token_usage else None
                    record_usage(
                        user["id"],
                        generate_type,
                        kid_id=selected_kid["id"],
                        file_name=record_file_name,
                        token_usage=token_json,
                    )

                    progress_bar.progress(100, "完成！")
                    status_text.success("✅ 生成完成！")

                    # 更新 session state 中的配額
                    st.session_state["user"]["credits"] -= 1

                    # 顯示結果
                    st.markdown("---")
                    st.markdown("### 🎉 生成結果")

                    # 顯示內容
                    with st.expander("📝 查看內容", expanded=True):
                        st.markdown(markdown_content)

                    # 下載按鈕
                    st.download_button(
                        label=f"📥 下載 Word 檔案（{filename}）",
                        data=docx_bytes,
                        file_name=filename,
                        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        use_container_width=True,
                    )

                    # Token 用量顯示
                    is_real = is_real_generation(config)
                    col_info1, col_info2 = st.columns(2)
                    with col_info1:
                        st.caption(
                            f"🤖 模型：{model_used} | "
                            f"{'🟢 真實生成' if is_real else '🟡 Mock 模式'}"
                        )
                        st.caption(f"💯 剩餘配額：{st.session_state['user']['credits']} 次")
                    with col_info2:
                        if token_usage:
                            prompt_t = token_usage.get("prompt_tokens", 0)
                            completion_t = token_usage.get("completion_tokens", 0)
                            total_t = token_usage.get("total_tokens", 0)
                            st.caption(f"🔢 Token 用量：{total_t:,}（輸入 {prompt_t:,} + 輸出 {completion_t:,}）")
                        else:
                            st.caption("🔢 Token 用量：Mock 模式，無實際消耗")

                    st.info(
                        "💡 **重要提示**：生成的題目僅在本次會話中顯示，"
                        "請務必下載 Word 檔案保存。會話結束後，所有內容將自動清除。"
                    )

                except Exception as e:
                    progress_bar.empty()
                    status_text.error(f"❌ 生成失敗：{str(e)}")
                    st.error(
                        "生成過程中發生錯誤。請確認 API 設定正確，"
                        "或將 LEARNING_DEPLOYMENT 設為 'local' 使用 Mock 模式測試。"
                    )

    st.markdown("---")

    # 會話清除說明
    st.caption("⚠️ 所有上傳的檔案和生成的內容僅在本次瀏覽器會話中暫存，會話結束後將自動清除。")

    # 上傳歷史
    st.markdown("---")
    st.markdown("### 📚 上傳歷史")

    uploads = get_uploaded_files_by_user(user["id"])
    if uploads:
        for u in uploads[:10]:
            st.markdown(
                f"📄 **{u['file_name']}** — "
                f"{u['file_type']} — "
                f"{u['page_count']} 頁 — "
                f"*{u['created_at'][:19] if u['created_at'] else 'N/A'}*"
            )
    else:
        st.info("尚無上傳紀錄。")


# ── 新聞分析頁面 ──────────────────────────────────────────

def render_news_analysis_page(user: dict, config: dict) -> None:
    """繪製新聞分析頁面：來源（網址/PDF）→ 類型 → 抽取 → JSON + 多輪問答"""
    from utils.news_analysis import (
        analyse_url,
        analyse_pdf,
        CATEGORY_EDUCATION,
        CATEGORY_FINANCE,
        CATEGORY_LABELS,
    )

    st.markdown(
        '<div class="main-header">📰 新聞分析</div>',
        unsafe_allow_html=True,
    )
    st.caption("輸入網址或上傳 PDF，AI 抽取結構化資訊並分類，可下載 JSON、基於內容提問")

    st.info("""
    🔒 **隱私說明**

    系統僅處理本次提供的網址正文或上傳的 PDF，不會保存內容，
    分析結果與對話只存在於目前工作階段。
    """)

    # 1. 選擇來源
    source_type = st.radio(
        "📥 內容來源",
        options=["url", "pdf"],
        format_func=lambda x: "🌐 網址" if x == "url" else "📄 上傳 PDF",
        key="news_source_radio",
        horizontal=True,
    )

    url = ""
    uploaded_pdf = None
    if source_type == "url":
        url = st.text_input(
            "🌐 新聞網址",
            placeholder="https://example.com/news/article",
            key="news_url_input",
        )
    else:
        uploaded_pdf = st.file_uploader(
            "📄 選擇 PDF 檔案",
            type=["pdf"],
            key="news_pdf_uploader",
            help="使用 PyMuPDF4LLM 抽取文字；掃描件需先 OCR",
        )
        if uploaded_pdf:
            st.caption(
                f"已選擇：{uploaded_pdf.name}（{len(uploaded_pdf.getvalue()) / 1024:.0f} KB）"
            )

    # 2. 選擇分析類型
    category = st.radio(
        "📂 分析類型",
        options=[CATEGORY_EDUCATION, CATEGORY_FINANCE],
        format_func=lambda x: (
            "1️⃣ 教育類 — 關鍵資訊、影響年級／科目／年份／考試"
            if x == CATEGORY_EDUCATION
            else "2️⃣ 金融類 — 金融實體、消息來源、展望影響"
        ),
        key="news_category_radio",
        horizontal=True,
    )

    st.markdown("---")

    # 3. 執行分析
    if st.button("🔍 開始分析", type="primary", use_container_width=True, key="btn_news_analyse"):
        missing = (
            (source_type == "url" and not (url or "").strip())
            or (source_type == "pdf" and uploaded_pdf is None)
        )
        if missing:
            st.warning(
                "⚠️ 請先輸入新聞網址。" if source_type == "url"
                else "⚠️ 請先上傳 PDF 檔案。"
            )
            return

        if not deduct_credit(user["id"]):
            st.error("❌ 配額扣除失敗，請聯繫管理員。")
            return

        progress = st.progress(0, "正在準備...")
        status = st.empty()

        try:
            if source_type == "url":
                progress.progress(15, "正在抓取網頁正文...")
                status.info("🌐 正在抓取網頁並提取正文...")
                result = analyse_url(url.strip(), category, config=config)
                source_label = url.strip()
            else:
                progress.progress(15, "正在抽取 PDF 正文...")
                status.info("📄 正在用 PyMuPDF4LLM 抽取 PDF 文字...")
                result = analyse_pdf(
                    uploaded_pdf.getvalue(), uploaded_pdf.name, category, config=config
                )
                source_label = uploaded_pdf.name

            progress.progress(85, "正在整理分析結果...")
            status.info("📊 正在整理結構化結果...")

            # 記錄 token 用量
            usage = result["meta"].get("token_usage") or {}
            if usage and isinstance(usage, dict):
                try:
                    record_token_usage(
                        user_id=user["id"],
                        prompt_tokens=usage.get("prompt_tokens", 0),
                        completion_tokens=usage.get("completion_tokens", 0),
                        total_tokens=usage.get("total_tokens", 0),
                        model=result["meta"].get("model", "unknown"),
                    )
                except Exception:
                    pass  # token 記錄失敗不影響分析結果

            if "user" in st.session_state:
                st.session_state["user"]["credits"] -= 1

            progress.progress(100, "完成！")
            status.success("✅ 分析完成！")

            # 正文供問答使用（不落盤）；從 result 剝離避免下載的 JSON 被撐大
            st.session_state["news_article"] = result.pop("article", "")
            st.session_state["news_result"] = result
            st.session_state["news_result_url"] = source_label
            st.session_state["news_chat_messages"] = []

        except ValueError as exc:
            progress.empty()
            status.error(f"⚠️ {exc}")
        except Exception as exc:  # noqa: BLE001 - 顯示給使用者的錯誤訊息
            progress.empty()
            status.error(f"❌ 分析失敗：{exc}")

    # 4. 顯示結果（存在 session state，避免 rerun 後消失）
    result = st.session_state.get("news_result")
    if not result:
        return

    st.markdown("---")
    st.markdown("### 📊 分析結果")

    meta = result["meta"]
    data = result["data"]
    cat_label = meta.get("category_label", CATEGORY_LABELS.get(meta.get("category"), ""))

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("📂 類型", cat_label)
    with col2:
        st.metric("🤖 模型", meta.get("model", "N/A"))
    with col3:
        usage = meta.get("token_usage") or {}
        st.metric("🔢 Token", usage.get("total_tokens", 0))

    st.caption(
        f"來源：{meta.get('source', '')}　|　"
        f"標題：{meta.get('title', 'N/A')}　|　"
        f"正文長度：{meta.get('article_chars', 0)} 字元"
    )

    # 摘要
    st.markdown("#### 📝 摘要")
    st.write(data.get("summary") or "（無）")

    if meta.get("category") == CATEGORY_EDUCATION:
        _render_education_result(data)
    else:
        _render_finance_result(data)

    # JSON 完整內容與下載
    with st.expander("📄 查看完整 JSON"):
        st.json(result)

    json_bytes = json.dumps(result, ensure_ascii=False, indent=2).encode("utf-8")
    source_label = st.session_state.get("news_result_url", "")
    if meta.get("source_type") == "pdf":
        safe_name = re.sub(r"[^A-Za-z0-9_-]", "_", Path(source_label).stem)[:40] or "pdf"
    else:
        safe_name = re.sub(r"[^A-Za-z0-9_-]", "_", urlparse(source_label).netloc)[:40] or "news"
    filename = f"news_{meta.get('category', 'analysis')}_{safe_name}.json"
    st.download_button(
        label="⬇️ 下載 JSON",
        data=json_bytes,
        file_name=filename,
        mime="application/json",
        use_container_width=True,
        key="btn_download_news_json",
    )

    # 5. 基於正文的多輪問答
    _render_news_chat(user, config)


def _render_news_chat(user: dict, config: dict) -> None:
    """顯示基於已抽取正文的多輪問答區"""
    from utils.news_analysis import chat_answer

    article = st.session_state.get("news_article", "")
    if not article:
        return

    st.markdown("---")
    st.markdown("### 💬 內容問答")
    st.caption("可針對剛才的網頁或 PDF 內容連續提問，助理只依據原文回答。")

    messages = st.session_state.setdefault("news_chat_messages", [])

    # 顯示歷史對話
    for msg in messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # 輸入新問題
    question = st.chat_input("輸入你想問的問題…", key="news_chat_input")
    if not question:
        return

    # 立即顯示使用者訊息
    messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        thinking = st.empty()
        thinking.markdown("⏳ 正在根據原文查找答案…")
        try:
            answer, usage = chat_answer(
                question,
                article,
                history=messages[:-1],  # 不含本次問題，函式內部會補上
                config=config,
            )
            thinking.markdown(answer)
            messages.append({"role": "assistant", "content": answer})

            # 記錄 token 用量（問答也計入統計，但不扣配額）
            if usage and isinstance(usage, dict):
                try:
                    record_token_usage(
                        user_id=user["id"],
                        prompt_tokens=usage.get("prompt_tokens", 0),
                        completion_tokens=usage.get("completion_tokens", 0),
                        total_tokens=usage.get("total_tokens", 0),
                        model=config.get("LEARNING_LLM_MODEL", "unknown"),
                    )
                except Exception:
                    pass
        except Exception as exc:  # noqa: BLE001
            thinking.error(f"❌ 回答失敗：{exc}")

    st.rerun()


def _render_education_result(data: dict) -> None:
    """顯示教育類分析結果"""
    key_info = data.get("key_info") or {}
    impact = data.get("impact") or {}

    st.markdown("#### 🔑 關鍵資訊")
    st.write(f"**事件**：{key_info.get('event') or '（無）'}")
    if key_info.get("date"):
        st.write(f"**日期**：{key_info['date']}")
    if key_info.get("location"):
        st.write(f"**地點**：{key_info['location']}")
    for label, key in (("相關人物", "people"), ("相關機構", "organisations"), ("涉及學科", "subjects")):
        items = key_info.get(key) or []
        if items:
            st.write(f"**{label}**：{', '.join(items)}")

    st.markdown("#### 🎓 影響評估")

    grades = impact.get("grade_levels") or []
    if grades:
        st.markdown("**影響年級**")
        for g in grades:
            st.write(f"- {g.get('level', '')}：{g.get('note', '')}")

    subjects = impact.get("subjects") or []
    if subjects:
        st.markdown("**影響科目**")
        for s in subjects:
            st.write(f"- {s.get('name', '')}（{s.get('relevance', '')}）：{s.get('reason', '')}")

    years = impact.get("years") or []
    if years:
        st.write(f"**影響年份**：{', '.join(years)}")

    exams = impact.get("exams") or []
    if exams:
        st.markdown("**影響考試**")
        for e in exams:
            st.write(f"- {e.get('name', '')}（{e.get('relevance', '')}）：{e.get('reason', '')}")

    tags = data.get("tags") or []
    if tags:
        st.write(f"**標籤**：{', '.join(tags)}")


def _render_finance_result(data: dict) -> None:
    """顯示金融類分析結果"""
    st.write(f"**整體語調**：{data.get('overall_tone', 'N/A')}")

    tags = data.get("tags") or []
    if tags:
        st.write(f"**標籤**：{', '.join(tags)}")

    key_points = data.get("key_points") or []
    if key_points:
        st.markdown("#### 🔑 關鍵重點")
        for point in key_points:
            st.write(f"- {point}")

    entities = data.get("entities") or []
    if entities:
        st.markdown("#### 🏢 金融實體")
        for e in entities:
            ticker = f"（{e['ticker']}）" if e.get("ticker") else ""
            st.write(f"- **{e.get('name', '')}**{ticker} — {e.get('type', '')} — {e.get('sentiment', '')}")
            if e.get("evidence"):
                st.caption(f"　依據：{e['evidence']}")

    sources = data.get("sources") or []
    if sources:
        st.markdown("#### 📰 消息來源")
        for s in sources:
            st.write(f"- **{s.get('name', '')}** — {s.get('type', '')}")
            if s.get("quote"):
                st.caption(f"　引用：{s['quote']}")

    outlook = data.get("outlook") or []
    if outlook:
        st.markdown("#### 🔮 展望影響")
        for o in outlook:
            st.write(
                f"- **{o.get('target', '')}** — {o.get('direction', '')} — "
                f"{o.get('timeframe', '')} — 信心度 {o.get('confidence', '')}"
            )
            if o.get("impact"):
                st.caption(f"　影響：{o['impact']}")


# ── 使用紀錄頁面 ──────────────────────────────────────────

def render_history_page(user: dict) -> None:
    """繪製使用紀錄頁面"""
    st.markdown(
        '<div class="main-header">📋 使用紀錄</div>',
        unsafe_allow_html=True,
    )

    records = get_usage_records_by_user(user["id"])

    if not records:
        st.info("尚無使用紀錄。")
        return

    # 統計
    worksheet_count = sum(1 for r in records if r["type"] == "worksheet")
    exam_count = sum(1 for r in records if r["type"] == "exam")

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("📝 練習題", worksheet_count)
    with col2:
        st.metric("📋 考試卷", exam_count)
    with col3:
        st.metric("💯 總計", len(records))

    st.markdown("---")

    # 紀錄列表
    for r in records:
        type_emoji = "📝" if r["type"] == "worksheet" else "📋"
        type_label = "練習題（Worksheet）" if r["type"] == "worksheet" else "考試卷（Exam）"

        with st.expander(
            f"{type_emoji} {type_label} — "
            f"{r['created_at'][:19] if r['created_at'] else 'N/A'}"
        ):
            st.markdown(f"**類型**：{type_label}")
            st.markdown(f"**檔案**：{r['file_name'] or '未指定'}")
            st.markdown(f"**消耗配額**：{r['credits_used']} 點")
            st.markdown(f"**時間**：{r['created_at']}")


# ── 程式進入點 ────────────────────────────────────────────

if __name__ == "__main__":
    main()
