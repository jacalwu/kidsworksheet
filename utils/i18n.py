"""
多語言支援模組
提供繁體中文和英文的切換功能
"""

from typing import Dict
import streamlit as st


# ── 語言字典 ───────────────────────────────────────────────

TRANSLATIONS: Dict[str, Dict[str, str]] = {
    "zh_TW": {
        # 應用標題與描述
        "app_title": "📚 AI 學習助手",
        "app_subtitle": "上傳復習資料，AI 自動生成練習題與考試卷",
        "app_short_title": "AI 學習助手",

        # 導覽與頁面
        "nav_dashboard": "🏠 首頁",
        "nav_kids": "👶 Kid 管理",
        "nav_upload": "📤 上傳資料",
        "nav_generate": "✨ 生成題目",
        "nav_news": "📰 新聞分析",
        "nav_history": "📋 使用紀錄",
        "nav_change_password": "🔑 修改密碼",
        "nav_admin": "🛠️ 管理員控制台",
        "nav_logout": "🚪 登出",

        # 登入/註冊
        "auth_title": "🔒 隱私系統",
        "auth_subtitle": "請先登入以繼續使用",
        "auth_login_with_google": "🔑 使用 Google 帳號登入",
        "auth_account_login": "📧 帳號登入",
        "auth_quick_login": "🌐 快速登入",
        "auth_login": "🔐 登入",
        "auth_register": "📝 註冊",
        "auth_username": "使用者名稱",
        "auth_password": "密碼",
        "auth_email": "電子郵件",
        "auth_email_optional": "電子郵件（選填）",
        "auth_confirm_password": "確認密碼",
        "auth_login_button": "登入",
        "auth_register_button": "註冊",
        "auth_welcome_back": "歡迎回來，{username}！",
        "auth_register_success": "註冊成功！請前往登入頁面。",
        "auth_register_failed": "註冊失敗，請稍後再試。",
        "auth_username_required": "使用者名稱為必填。",
        "auth_password_required": "密碼為必填。",
        "auth_username_too_short": "使用者名稱至少需要 3 個字元。",
        "auth_password_too_short": "密碼至少需要 6 個字元。",
        "auth_password_mismatch": "兩次輸入的密碼不一致。",
        "auth_username_exists": "此使用者名稱已被使用，請選擇其他名稱。",
        "auth_username_or_password_wrong": "使用者名稱或密碼錯誤。",
        "auth_please_enter_credentials": "請輸入使用者名稱與密碼。",
        "auth_password_required_all": "所有欄位皆為必填。",
        "auth_current_password_wrong": "目前密碼輸入錯誤。",
        "auth_old_password": "目前密碼",
        "auth_new_password": "新密碼",
        "auth_confirm_new_password": "確認新密碼",
        "auth_update_password": "更新密碼",
        "auth_password_updated": "密碼更新成功！",
        "auth_change_password_title": "🔑 修改密碼",
        "auth_quick_login_tip": "💡 提示：使用 Google 快速登入可免記帳號密碼！",
        "auth_core_features": "✨ **核心功能**：",
        "auth_feature_1": "- 📄 上傳 PDF / Word 復習資料",
        "auth_feature_2": "- 🔍 自動解析文件內容（支援 OCR）",
        "auth_feature_3": "- 📝 一鍵生成練習題（Worksheet）",
        "auth_feature_4": "- 📋 自動生成模擬考試卷",
        "auth_feature_5": "- 👶 管理多個孩子的學習資料",
        "auth_feature_6": "- 💯 每位使用者 100 次免費生成",
        "auth_quick_start": "🚀 **快速開始**：",
        "auth_step_1": "1. 註冊帳號或使用第三方登入",
        "auth_step_2": "2. 新增 Kid 並選擇年級",
        "auth_step_3": "3. 上傳復習資料",
        "auth_step_4": "4. 生成練習題或考試卷！",

        # 首頁 Dashboard
        "dashboard_title": "🏠 首頁",
        "dashboard_total_kids": "👶 Kid 數量",
        "dashboard_total_generations": "📄 生成次數",
        "dashboard_remaining_credits": "💯 剩餘配額",
        "dashboard_monthly_usage": "📅 本月使用",
        "dashboard_quick_actions": "### ⚡ 快速操作",
        "dashboard_manage_kids": "👶 管理 Kid",
        "dashboard_upload_materials": "📤 上傳復習資料",
        "dashboard_generate_questions": "✨ 生成練習題",
        "dashboard_your_kids": "### 👶 您的 Kid",
        "dashboard_kid_info": "**年級**：{grade}\n**建立時間**：{created_at}\n**相關生成次數**：{count}",
        "dashboard_no_kids": "👶 還沒有新增 Kid，請先前往「Kid 管理」頁面新增。",
        "dashboard_recent_records": "### 📋 最近使用紀錄",
        "dashboard_record_worksheet": "📝 **練習題** — {file} — *{time}*",
        "dashboard_record_exam": "📋 **考試卷** — {file} — *{time}*",
        "dashboard_no_records": "📋 尚無使用紀錄。",

        # Kid 管理
        "kids_title": "👶 Kid 管理",
        "kids_subtitle": "管理孩子的資料，每位 Kid 可分別上傳復習資料與生成題目。",
        "kids_add_kid": "➕ 新增 Kid",
        "kids_kid_name": "Kid 名稱",
        "kids_grade": "年級",
        "kids_add": "✅ 新增",
        "kids_kid_name_placeholder": "例如：小明",
        "kids_please_enter_name": "請輸入 Kid 名稱。",
        "kids_added": "已新增 Kid：{name}",
        "kids_existing_kids": "### 📋 現有 Kid",
        "kids_no_kids": "尚無 Kid 資料，請點擊上方「新增 Kid」按鈕新增。",
        "kids_save": "💾 儲存",
        "kids_delete": "🗑️ 刪除",
        "kids_updated": "已更新 {name} 的資料。",
        "kids_deleted": "已刪除 {name}。",
        "kids_kid_details": "**年級**：{grade}",

        # 上傳頁面
        "upload_title": "📤 上傳復習資料",
        "upload_subtitle": "上傳 PDF 或 Word (.docx) 復習資料，系統將自動解析內容。",
        "upload_no_kids": "⚠️ 請先新增 Kid 後再上傳資料。",
        "upload_go_to_kids": "前往 Kid 管理",
        "upload_select_kid": "選擇 Kid",
        "upload_select_file": "選擇 PDF 或 Word (.docx) 檔案",
        "upload_file_types": "支援 PDF（含多頁、圖片）與 Word 格式",
        "upload_enable_ocr": "🔍 啟用 OCR 掃描",
        "upload_ocr_help": "對 PDF 中的圖片進行文字辨識（需安裝 Tesseract 與 Poppler）",
        "upload_filename": "📄 檔案名稱",
        "upload_file_size": "📏 檔案大小",
        "upload_page_count": "📑 頁數",
        "upload_preview": "🔍 預覽檔案資料",
        "upload_parsing": "正在解析檔案內容...",
        "upload_parsed_success": "✅ 檔案解析完成！",
        "upload_parse_result": "### 📋 解析結果",
        "upload_content_preview": "📝 內容預覽",
        "upload_preview_info": "💡 解析完成！請前往「✨ 生成題目」頁面，選擇此檔案來生成練習題或考試卷。",
        "upload_upload_history": "### 📚 上傳歷史",
        "upload_history_item": "📄 **{file}** — {type} — {pages} 頁 — *{time}*",
        "upload_no_history": "尚無上傳紀錀。",
        "upload_file_size_kb": "{size:.1f} KB",
        "upload_preview_chars": "...（共 {total} 字元，僅顯示前 3000 字元）",

        # 生成題目
        "generate_title": "✨ 生成題目",
        "generate_subtitle": "根據上傳的復習資料，使用 AI 生成練習題或考試卷。",
        "generate_credits_used_up": "❌ 您的配額已用盡，無法生成新內容。請聯繫管理員。",
        "generate_no_kids": "⚠️ 請先新增 Kid 後再生成題目。",
        "generate_settings": "### ⚙️ 生成設定",
        "generate_select_kid": "選擇 Kid",
        "generate_type": "生成類型",
        "generate_type_worksheet": "📝 練習題（Worksheet）",
        "generate_type_exam": "📋 考試卷（Exam）",
        "generate_use_search": "🌐 使用網路搜尋補充資料",
        "generate_search_help": "啟用後將搜尋相關補充資料，提升題目豐富度",
        "generate_worksheet_desc": "生成包含選擇題、填充題、簡答題的練習題，適合日常復習。",
        "generate_exam_desc": "生成包含選擇題、填充題、申論題的正式考試卷，附配分與評分標準。",
        "generate_material_source": "### 📄 復習資料來源",
        "generate_source_files": "📚 從上傳紀錄選擇（可多選）",
        "generate_source_latest": "🆕 使用最近解析的檔案",
        "generate_source_paste": "📋 直接貼上文字內容",
        "generate_select_files": "選擇要使用的檔案（可多選）",
        "generate_files_help": "選中的檔案內容將會合併後一起生成題目",
        "generate_no_files": "尚無上傳紀錄，請先前往「📤 上傳資料」頁面上傳並解析檔案。",
        "generate_generate_file": "前往上傳頁面",
        "generate_loaded_files": "✅ 已載入 {count} 個檔案（合計 {chars} 字元）",
        "generate_merged_preview": "📝 合併內容預覽",
        "generate_preview_chars": "...（共 {total} 字元，僅顯示前 2000 字元）",
        "generate_please_select_file": "請從上方列表中選擇至少一個檔案。",
        "generate_no_recent_file": "尚未解析任何檔案，請先前往「📤 上傳資料」頁面上傳並解析檔案。",
        "generate_paste_content": "請貼上復習資料內容",
        "generate_paste_placeholder": "在此貼上要生成題目的文字內容...",
        "generate_customize": "### ✏️ 微調選項（選填）",
        "generate_custom_prompt": "自訂生成提示",
        "generate_prompt_placeholder": "例如：題目要簡單一點、多出選擇題、加入生活化的例子、重點放在第三章...",
        "generate_prompt_help": "在此輸入對題目生成的額外要求。輸入內容會經過安全過濾以防注入攻擊。",
        "generate_button": "🚀 生成{type}（消耗 1 點配額）",
        "generate_remaining": "剩餘：{credits} 次",
        "generating": "正在準備生成...",
        "generating_materials": "正在處理復習資料內容...",
        "generating_materials_info": "📝 正在分析復習資料內容...",
        "generating_llm": "正在呼叫 AI 模型...",
        "generating_llm_info": "🤖 正在呼叫 AI 模型生成題目...",
        "generating_document": "正在建立 Word 文件...",
        "generating_document_info": "📄 正在建立 Word 文件...",
        "generate_complete": "完成！",
        "generate_success": "✅ 生成完成！",
        "generate_result": "### 🎉 生成結果",
        "generate_view_content": "📝 查看內容",
        "generate_download": "📥 下載 Word 檔案（{filename}）",
        "generate_model": "🤖 模型：{model} | {status}",
        "generate_real": "🟢 真實生成",
        "generate_mock": "🟡 Mock 模式",
        "generate_credits": "💯 剩餘配額：{credits} 次",
        "generate_token_usage": "🔢 Token 用量：{total:,}（輸入 {prompt:,} + 輸出 {completion:,}）",
        "generate_token_mock": "🔢 Token 用量：Mock 模式，無實際消耗",
        "generate_credits_tip": "💡 配額已更新，請查看側邊欄確認剩餘次數。",
        "generate_failed": "❌ 生成失敗：{error}",
        "generate_error": "生成過程中發生錯誤。請確認 API 設定正確，或將 LEARNING_DEPLOYMENT 設為 'local' 使用 Mock 模式測試。",

        # 使用紀錄
        "history_title": "📋 使用紀錄",
        "history_no_records": "尚無使用紀錄。",
        "history_worksheet_count": "📝 練習題",
        "history_exam_count": "📋 考試卷",
        "history_total": "💯 總計",
        "history_worksheet": "📝 練習題（Worksheet）",
        "history_exam": "📋 考試卷（Exam）",
        "history_record_time": "{emoji} {type} — {time}",
        "history_details": "**類型**：{type}\n**檔案**：{file}\n**消耗配額**：{credits} 點\n**時間**：{time}",

        # 側邊欄
        "sidebar_title": "📚 AI 學習助手",
        "sidebar_welcome": "### 👋 {username}",
        "sidebar_credits": "💯 剩餘配額：{credits} 次",
        "sidebar_credits_low": "⚠️ 配額不足 10 次",
        "sidebar_credits_zero": "⚠️ 配額已用盡，無法生成新內容。請聯繫管理員。",
        "sidebar_credits_admin": "請聯繫管理員",
        "sidebar_navigation": "導覽選單",
        "sidebar_mode_local": "🟡 Mock 模式",
        "sidebar_mode_cloud": "🟢 雲端模式",
        "sidebar_running_mode": "運行模式：{mode}",

        # 限速相關
        "rate_limit_title": "🚫 系統限速中",
        "rate_limit_message": "為控制成本，目前每小時 Token 使用量已超過 100 萬，系統已啟動限速保護。",
        "rate_limit_wait": "請稍後再試，或聯繫管理員。",
        "rate_limit_hourly": "📊 本小時 Token 用量：{tokens:,} / 1,000,000",
        "rate_limit_hour": "小時",
        "rate_limit_tokens": "Token 用量",

        # 語言切換
        "language_switcher": "語言 / Language",
        "language_zh_tw": "繁體中文",
        "language_en": "English",
    },
    "en": {
        # Application Title & Description
        "app_title": "📚 AI Learning Assistant",
        "app_subtitle": "Upload study materials, AI automatically generates worksheets and exams",
        "app_short_title": "AI Learning Assistant",

        # Navigation & Pages
        "nav_dashboard": "🏠 Dashboard",
        "nav_kids": "👶 Kids Management",
        "nav_upload": "📤 Upload",
        "nav_generate": "✨ Generate",
        "nav_news": "📰 News Analysis",
        "nav_history": "📋 History",
        "nav_change_password": "🔑 Change Password",
        "nav_admin": "🛠️ Admin Panel",
        "nav_logout": "🚪 Logout",

        # Login/Register
        "auth_title": "🔒 Private System",
        "auth_subtitle": "Please log in to continue",
        "auth_login_with_google": "🔑 Sign in with Google",
        "auth_account_login": "📧 Account Login",
        "auth_quick_login": "🌐 Quick Login",
        "auth_login": "🔐 Login",
        "auth_register": "📝 Register",
        "auth_username": "Username",
        "auth_password": "Password",
        "auth_email": "Email",
        "auth_email_optional": "Email (optional)",
        "auth_confirm_password": "Confirm Password",
        "auth_login_button": "Login",
        "auth_register_button": "Register",
        "auth_welcome_back": "Welcome back, {username}!",
        "auth_register_success": "Registration successful! Please go to the login page.",
        "auth_register_failed": "Registration failed. Please try again later.",
        "auth_username_required": "Username is required.",
        "auth_password_required": "Password is required.",
        "auth_username_too_short": "Username must be at least 3 characters.",
        "auth_password_too_short": "Password must be at least 6 characters.",
        "auth_password_mismatch": "Passwords do not match.",
        "auth_username_exists": "This username is already taken. Please choose another.",
        "auth_username_or_password_wrong": "Username or password is incorrect.",
        "auth_please_enter_credentials": "Please enter username and password.",
        "auth_password_required_all": "All fields are required.",
        "auth_current_password_wrong": "Current password is incorrect.",
        "auth_old_password": "Current Password",
        "auth_new_password": "New Password",
        "auth_confirm_new_password": "Confirm New Password",
        "auth_update_password": "Update Password",
        "auth_password_updated": "Password updated successfully!",
        "auth_change_password_title": "🔑 Change Password",
        "auth_quick_login_tip": "💡 Tip: Use Google Quick Login to remember fewer passwords!",
        "auth_core_features": "✨ **Core Features**:",
        "auth_feature_1": "- 📄 Upload PDF/Word study materials",
        "auth_feature_2": "- 🔍 Automatic content parsing (OCR supported)",
        "auth_feature_3": "- 📝 One-click worksheet generation",
        "auth_feature_4": "- 📋 Automatic mock exam generation",
        "auth_feature_5": "- 👶 Manage multiple children's materials",
        "auth_feature_6": "- 💯 100 free generations per user",
        "auth_quick_start": "🚀 **Quick Start**:",
        "auth_step_1": "1. Register or use third-party login",
        "auth_step_2": "2. Add Kid and select grade",
        "auth_step_3": "3. Upload study materials",
        "auth_step_4": "4. Generate worksheets or exams!",

        # Dashboard
        "dashboard_title": "🏠 Dashboard",
        "dashboard_total_kids": "👶 Total Kids",
        "dashboard_total_generations": "📄 Total Generations",
        "dashboard_remaining_credits": "💯 Remaining Credits",
        "dashboard_monthly_usage": "📅 Monthly Usage",
        "dashboard_quick_actions": "### ⚡ Quick Actions",
        "dashboard_manage_kids": "👶 Manage Kids",
        "dashboard_upload_materials": "📤 Upload Materials",
        "dashboard_generate_questions": "✨ Generate Questions",
        "dashboard_your_kids": "### 👶 Your Kids",
        "dashboard_kid_info": "**Grade**: {grade}\n**Created**: {created_at}\n**Related Generations**: {count}",
        "dashboard_no_kids": "👶 No kids yet. Please go to \"Kids Management\" to add one first.",
        "dashboard_recent_records": "### 📋 Recent Usage",
        "dashboard_record_worksheet": "📝 **Worksheet** — {file} — *{time}*",
        "dashboard_record_exam": "📋 **Exam** — {file} — *{time}*",
        "dashboard_no_records": "📋 No usage records yet.",

        # Kids Management
        "kids_title": "👶 Kids Management",
        "kids_subtitle": "Manage children's information. Each Kid can have separate materials and generated questions.",
        "kids_add_kid": "➕ Add Kid",
        "kids_kid_name": "Kid Name",
        "kids_grade": "Grade",
        "kids_add": "✅ Add",
        "kids_kid_name_placeholder": "e.g., Ming",
        "kids_please_enter_name": "Please enter a kid name.",
        "kids_added": "Added Kid: {name}",
        "kids_existing_kids": "### 📋 Existing Kids",
        "kids_no_kids": "No kid data yet. Click \"Add Kid\" above to add one.",
        "kids_save": "💾 Save",
        "kids_delete": "🗑️ Delete",
        "kids_updated": "Updated {name}'s information.",
        "kids_deleted": "Deleted {name}.",
        "kids_kid_details": "**Grade**: {grade}",

        # Upload Page
        "upload_title": "📤 Upload Materials",
        "upload_subtitle": "Upload PDF or Word (.docx) study materials. The system will automatically parse the content.",
        "upload_no_kids": "⚠️ Please add a Kid before uploading materials.",
        "upload_go_to_kids": "Go to Kids Management",
        "upload_select_kid": "Select Kid",
        "upload_select_file": "Select PDF or Word (.docx) file",
        "upload_file_types": "Supports PDF (multi-page, images) and Word formats",
        "upload_enable_ocr": "🔍 Enable OCR Scan",
        "upload_ocr_help": "Perform text recognition on images in PDF (requires Tesseract and Poppler)",
        "upload_filename": "📄 File Name",
        "upload_file_size": "📏 File Size",
        "upload_page_count": "📑 Pages",
        "upload_preview": "🔍 Preview File Data",
        "upload_parsing": "Parsing file content...",
        "upload_parsed_success": "✅ File parsed successfully!",
        "upload_parse_result": "### 📋 Parse Result",
        "upload_content_preview": "📝 Content Preview",
        "upload_preview_info": "💡 Parsing complete! Please go to \"Generate Questions\" page to generate worksheets or exams using this file.",
        "upload_upload_history": "### 📚 Upload History",
        "upload_history_item": "📄 **{file}** — {type} — {pages} pages — *{time}*",
        "upload_no_history": "No upload history yet.",
        "upload_file_size_kb": "{size:.1f} KB",
        "upload_preview_chars": "...（{total} characters total, showing first 3000）",

        # Generate Questions
        "generate_title": "✨ Generate Questions",
        "generate_subtitle": "Use AI to generate worksheets or exams based on uploaded study materials.",
        "generate_credits_used_up": "❌ Your credits are exhausted. Please contact the administrator.",
        "generate_no_kids": "⚠️ Please add a Kid before generating questions.",
        "generate_settings": "### ⚙️ Generation Settings",
        "generate_select_kid": "Select Kid",
        "generate_type": "Generation Type",
        "generate_type_worksheet": "📝 Worksheet",
        "generate_type_exam": "📋 Exam",
        "generate_use_search": "🌐 Use Web Search for Supplementary Materials",
        "generate_search_help": "Enable to search for relevant supplementary materials to enrich questions",
        "generate_worksheet_desc": "Generate worksheets with multiple-choice, fill-in-the-blank, and short-answer questions. Suitable for daily review.",
        "generate_exam_desc": "Generate formal exams with multiple-choice, fill-in-the-blank, and essay questions. Includes grading criteria.",
        "generate_material_source": "### 📄 Material Source",
        "generate_source_files": "📚 Select from upload history (multi-select)",
        "generate_source_latest": "🆕 Use recently parsed file",
        "generate_source_paste": "📋 Paste text directly",
        "generate_select_files": "Select files to use (multi-select)",
        "generate_files_help": "Selected files will be merged and used to generate questions together",
        "generate_no_files": "No upload history yet. Please go to \"Upload\" page to upload and parse files first.",
        "generate_generate_file": "Go to Upload Page",
        "generate_loaded_files": "✅ Loaded {count} files ({chars} characters total)",
        "generate_merged_preview": "📝 Merged Content Preview",
        "generate_preview_chars": "...（{total} characters total, showing first 2000）",
        "generate_please_select_file": "Please select at least one file from the list above.",
        "generate_no_recent_file": "No files parsed yet. Please go to \"Upload\" page to upload and parse files first.",
        "generate_paste_content": "Paste study material content",
        "generate_paste_placeholder": "Paste the text content you want to generate questions from...",
        "generate_customize": "### ✏️ Customization Options (Optional)",
        "generate_custom_prompt": "Custom Generation Prompt",
        "generate_prompt_placeholder": "e.g., simpler questions, more multiple-choice, add real-life examples, focus on chapter 3...",
        "generate_prompt_help": "Enter additional requirements for question generation. Input will be filtered for security to prevent injection attacks.",
        "generate_button": "🚀 Generate {type} (consumes 1 credit)",
        "generate_remaining": "Remaining: {credits}",
        "generating": "Preparing generation...",
        "generating_materials": "Processing study materials...",
        "generating_materials_info": "📝 Analyzing study material content...",
        "generating_llm": "Calling AI model...",
        "generating_llm_info": "🤖 Calling AI model to generate questions...",
        "generating_document": "Creating Word document...",
        "generating_document_info": "📄 Creating Word document...",
        "generate_complete": "Complete!",
        "generate_success": "✅ Generation complete!",
        "generate_result": "### 🎉 Generation Result",
        "generate_view_content": "📝 View Content",
        "generate_download": "📥 Download Word File ({filename})",
        "generate_model": "🤖 Model: {model} | {status}",
        "generate_real": "🟢 Real Generation",
        "generate_mock": "🟡 Mock Mode",
        "generate_credits": "💯 Remaining Credits: {credits}",
        "generate_token_usage": "🔢 Token Usage: {total:,} (input {prompt:,} + output {completion:,})",
        "generate_token_mock": "🔢 Token Usage: Mock mode, no actual consumption",
        "generate_credits_tip": "💡 Credits updated. Check sidebar to confirm remaining usage.",
        "generate_failed": "❌ Generation failed: {error}",
        "generate_error": "Error occurred during generation. Please verify API settings, or set LEARNING_DEPLOYMENT to 'local' to test with Mock mode.",

        # History
        "history_title": "📋 History",
        "history_no_records": "No usage records yet.",
        "history_worksheet_count": "📝 Worksheets",
        "history_exam_count": "📋 Exams",
        "history_total": "💯 Total",
        "history_worksheet": "📝 Worksheet",
        "history_exam": "📋 Exam",
        "history_record_time": "{emoji} {type} — {time}",
        "history_details": "**Type**: {type}\n**File**: {file}\n**Credits Used**: {credits}\n**Time**: {time}",

        # Sidebar
        "sidebar_title": "📚 AI Learning Assistant",
        "sidebar_welcome": "### 👋 {username}",
        "sidebar_credits": "💯 Remaining Credits: {credits}",
        "sidebar_credits_low": "⚠️ Less than 10 credits remaining",
        "sidebar_credits_zero": "⚠️ Credits exhausted. Please contact the administrator.",
        "sidebar_credits_admin": "Contact Administrator",
        "sidebar_navigation": "Navigation",
        "sidebar_mode_local": "🟡 Mock Mode",
        "sidebar_mode_cloud": "🟢 Cloud Mode",
        "sidebar_running_mode": "Running Mode: {mode}",

        # Rate Limiting
        "rate_limit_title": "🚫 System Rate Limited",
        "rate_limit_message": "To control costs, the hourly Token usage has exceeded 1 million. Rate limiting protection is now active.",
        "rate_limit_wait": "Please try again later or contact the administrator.",
        "rate_limit_hourly": "📊 Hourly Token Usage: {tokens:,} / 1,000,000",
        "rate_limit_hour": "Hour",
        "rate_limit_tokens": "Token Usage",

        # Language Switcher
        "language_switcher": "語言 / Language",
        "language_zh_tw": "繁體中文",
        "language_en": "English",
    },
}


# ── 多語言函數 ───────────────────────────────────────────

def get_language() -> str:
    """取得目前選擇的語言"""
    # 從 session state 取得
    if "language" in st.session_state:
        return st.session_state["language"]

    # 嘗試從 cookie 取得
    try:
        import streamlit.runtime.scriptrunner as scriptrunner
        if hasattr(st, "context") and hasattr(st.context, "cookies"):
            lang_cookie = st.context.cookies.get("app_language")
            if lang_cookie in TRANSLATIONS:
                return lang_cookie
    except Exception:
        pass

    # 預設繁體中文（香港）
    return "zh_TW"


def set_language(lang: str) -> None:
    """設定語言並儲存到 session state"""
    if lang in TRANSLATIONS:
        st.session_state["language"] = lang


def t(key: str, **kwargs) -> str:
    """翻譯函數 - 回傳對應語言的文字

    Args:
        key: 翻譯鍵值
        **kwargs: 格式化參數

    Returns:
        str: 翻譯後的文字
    """
    lang = get_language()
    text = TRANSLATIONS.get(lang, {}).get(key, key)

    # 格式化參數
    if kwargs:
        try:
            return text.format(**kwargs)
        except Exception:
            return text

    return text


def render_language_switcher() -> None:
    """繪製語言切換器"""
    languages = {
        "繁體中文": "zh_TW",
        "English": "en",
    }

    # 取得目前語言
    current_lang = get_language()

    # 找到對應的顯示名稱
    display_names = {v: k for k, v in languages.items()}
    current_display = display_names.get(current_lang, "繁體中文")

    # 使用 selectbox 顯示語言切換
    selected = st.selectbox(
        t("language_switcher"),
        options=list(languages.keys()),
        index=list(languages.keys()).index(current_display),
        key="language_selector",
    )

    # 若選擇不同語言，更新並重新整理
    new_lang = languages[selected]
    if new_lang != current_lang:
        set_language(new_lang)
        st.rerun()