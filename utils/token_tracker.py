"""
Token 使用量統計與限速模組
追蹤每小時的 token 總量，超過 100 萬時啟動限速保護
"""

import sqlite3
from datetime import datetime, timedelta
from typing import Dict, Optional, Tuple
import streamlit as st

from utils.database import get_connection


# ── 常數 ─────────────────────────────────────────────

HOURLY_TOKEN_LIMIT = 1_000_000  # 每小時限制 100 萬 token
RATE_LIMIT_WINDOW = 3600  # 限速視窗（秒），1 小時


# ── Token 統計函數 ──────────────────────────────────────

def record_token_usage(
    user_id: int,
    prompt_tokens: int,
    completion_tokens: int,
    total_tokens: int,
    model: str = "unknown"
) -> None:
    """記錄 token 使用量到資料庫

    Args:
        user_id: 使用者 ID
        prompt_tokens: 輸入 token 數量
        completion_tokens: 輸出 token 數量
        total_tokens: 總 token 數量
        model: 使用的模型名稱
    """
    conn = get_connection()

    # 檢查是否有 token_usage 表
    cursor = conn.cursor()
    cursor.execute("""
        SELECT name FROM sqlite_master
        WHERE type='table' AND name='token_usage_records'
    """)
    table_exists = cursor.fetchone() is not None

    # 若不存在則建立
    if not table_exists:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS token_usage_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                prompt_tokens INTEGER DEFAULT 0,
                completion_tokens INTEGER DEFAULT 0,
                total_tokens INTEGER DEFAULT 0,
                model TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)
        # 建立索引以提高查詢效率
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_token_usage_created_at
            ON token_usage_records(created_at)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_token_usage_user_id
            ON token_usage_records(user_id)
        """)

    # 插入記錄
    cursor.execute(
        """
        INSERT INTO token_usage_records
        (user_id, prompt_tokens, completion_tokens, total_tokens, model)
        VALUES (?, ?, ?, ?, ?)
        """,
        (user_id, prompt_tokens, completion_tokens, total_tokens, model)
    )

    conn.commit()
    conn.close()


def get_hourly_token_usage() -> Dict[str, int]:
    """取得過去一小時的 token 使用量統計

    Returns:
        Dict 包含 total, prompt, completion, count
    """
    conn = get_connection()

    # 檢查表格是否存在
    cursor = conn.cursor()
    cursor.execute("""
        SELECT name FROM sqlite_master
        WHERE type='table' AND name='token_usage_records'
    """)
    table_exists = cursor.fetchone() is not None

    if not table_exists:
        conn.close()
        return {"total": 0, "prompt": 0, "completion": 0, "count": 0}

    # 計算一小時前的時間戳
    one_hour_ago = datetime.now() - timedelta(hours=1)
    timestamp_str = one_hour_ago.strftime("%Y-%m-%d %H:%M:%S")

    # 查詢過去一小時的使用量
    cursor.execute(
        """
        SELECT
            SUM(total_tokens) as total,
            SUM(prompt_tokens) as prompt,
            SUM(completion_tokens) as completion,
            COUNT(*) as count
        FROM token_usage_records
        WHERE created_at > ?
        """,
        (timestamp_str,)
    )

    row = cursor.fetchone()
    conn.close()

    if row and row["total"] is not None:
        return {
            "total": row["total"],
            "prompt": row["prompt"],
            "completion": row["completion"],
            "count": row["count"],
        }

    return {"total": 0, "prompt": 0, "completion": 0, "count": 0}


def get_daily_token_usage() -> Dict[str, int]:
    """取得過去一天的 token 使用量統計

    Returns:
        Dict 包含 total, prompt, completion, count
    """
    conn = get_connection()

    # 檢查表格是否存在
    cursor = conn.cursor()
    cursor.execute("""
        SELECT name FROM sqlite_master
        WHERE type='table' AND name='token_usage_records'
    """)
    table_exists = cursor.fetchone() is not None

    if not table_exists:
        conn.close()
        return {"total": 0, "prompt": 0, "completion": 0, "count": 0}

    # 計算一天前的時間戳
    one_day_ago = datetime.now() - timedelta(days=1)
    timestamp_str = one_day_ago.strftime("%Y-%m-%d %H:%M:%S")

    # 查詢過去一天的使用量
    cursor.execute(
        """
        SELECT
            SUM(total_tokens) as total,
            SUM(prompt_tokens) as prompt,
            SUM(completion_tokens) as completion,
            COUNT(*) as count
        FROM token_usage_records
        WHERE created_at > ?
        """,
        (timestamp_str,)
    )

    row = cursor.fetchone()
    conn.close()

    if row and row["total"] is not None:
        return {
            "total": row["total"],
            "prompt": row["prompt"],
            "completion": row["completion"],
            "count": row["count"],
        }

    return {"total": 0, "prompt": 0, "completion": 0, "count": 0}


def get_user_token_usage(user_id: int, hours: int = 24) -> Dict[str, int]:
    """取得特定使用者在過去 N 小時的 token 使用量

    Args:
        user_id: 使用者 ID
        hours: 查詢小時數，預設 24 小時

    Returns:
        Dict 包含 total, prompt, completion, count
    """
    conn = get_connection()

    # 檢查表格是否存在
    cursor = conn.cursor()
    cursor.execute("""
        SELECT name FROM sqlite_master
        WHERE type='table' AND name='token_usage_records'
    """)
    table_exists = cursor.fetchone() is not None

    if not table_exists:
        conn.close()
        return {"total": 0, "prompt": 0, "completion": 0, "count": 0}

    # 計算 N 小時前的時間戳
    time_ago = datetime.now() - timedelta(hours=hours)
    timestamp_str = time_ago.strftime("%Y-%m-%d %H:%M:%S")

    # 查詢使用量
    cursor.execute(
        """
        SELECT
            SUM(total_tokens) as total,
            SUM(prompt_tokens) as prompt,
            SUM(completion_tokens) as completion,
            COUNT(*) as count
        FROM token_usage_records
        WHERE user_id = ? AND created_at > ?
        """,
        (user_id, timestamp_str)
    )

    row = cursor.fetchone()
    conn.close()

    if row and row["total"] is not None:
        return {
            "total": row["total"],
            "prompt": row["prompt"],
            "completion": row["completion"],
            "count": row["count"],
        }

    return {"total": 0, "prompt": 0, "completion": 0, "count": 0}


# ── 限速函數 ───────────────────────────────────────────

def is_rate_limited() -> Tuple[bool, Dict[str, int]]:
    """檢查是否觸發限速保護

    Returns:
        Tuple[is_limited, usage_dict]
        is_limited: 是否觸發限速
        usage_dict: 包含使用量資訊的字典
    """
    usage = get_hourly_token_usage()
    is_limited = usage["total"] >= HOURLY_TOKEN_LIMIT

    return is_limited, usage


def get_rate_limit_status() -> Dict[str, any]:
    """取得限速狀態資訊

    Returns:
        Dict 包含 limit, used, remaining, percentage, is_limited
    """
    hourly = get_hourly_token_usage()
    daily = get_daily_token_usage()

    is_limited = hourly["total"] >= HOURLY_TOKEN_LIMIT
    remaining = max(0, HOURLY_TOKEN_LIMIT - hourly["total"])
    percentage = min(100, (hourly["total"] / HOURLY_TOKEN_LIMIT) * 100)

    return {
        "limit": HOURLY_TOKEN_LIMIT,
        "hourly_used": hourly["total"],
        "hourly_remaining": remaining,
        "hourly_percentage": percentage,
        "daily_used": daily["total"],
        "is_limited": is_limited,
    }


def render_rate_limit_warning() -> bool:
    """顯示限速警告訊息（若觸發限速）

    Returns:
        bool: 是否觸發限速
    """
    is_limited, usage = is_rate_limited()

    if is_limited:
        from utils.i18n import t

        st.error(t("rate_limit_title"))
        st.warning(t("rate_limit_message"))
        st.info(t("rate_limit_wait"))

        # 顯示用量資訊
        col1, col2 = st.columns(2)
        with col1:
            st.metric(
                t("rate_limit_hour"),
                f"{usage['total']:,} / {HOURLY_TOKEN_LIMIT:,}",
                f"{min(100, (usage['total'] / HOURLY_TOKEN_LIMIT) * 100):.1f}%",
            )
        with col2:
            st.metric(
                t("rate_limit_tokens"),
                f"{usage['prompt']:,} + {usage['completion']:,}",
                f"總計: {usage['total']:,}",
            )

        return True

    return False


def get_token_usage_history(hours: int = 24, interval_minutes: int = 60) -> list:
    """取得 token 使用量歷史（按時間區間統計）

    Args:
        hours: 查詢小時數
        interval_minutes: 時間區間（分鐘），預設 60 分鐘

    Returns:
        list: 每個區間的統計資料
    """
    conn = get_connection()

    # 檢查表格是否存在
    cursor = conn.cursor()
    cursor.execute("""
        SELECT name FROM sqlite_master
        WHERE type='table' AND name='token_usage_records'
    """)
    table_exists = cursor.fetchone() is not None

    if not table_exists:
        conn.close()
        return []

    # 計算開始時間
    start_time = datetime.now() - timedelta(hours=hours)

    # 生成時間區間
    intervals = []
    current = start_time
    while current <= datetime.now():
        interval_end = current + timedelta(minutes=interval_minutes)
        intervals.append({
            "start": current.strftime("%Y-%m-%d %H:%M:%S"),
            "end": min(interval_end, datetime.now()).strftime("%Y-%m-%d %H:%M:%S"),
        })
        current = interval_end

    # 查詢每個區間的使用量
    history = []
    for interval in intervals:
        cursor.execute(
            """
            SELECT
                SUM(total_tokens) as total,
                SUM(prompt_tokens) as prompt,
                SUM(completion_tokens) as completion,
                COUNT(*) as count
            FROM token_usage_records
            WHERE created_at >= ? AND created_at < ?
            """,
            (interval["start"], interval["end"])
        )

        row = cursor.fetchone()
        if row and row["total"] is not None:
            history.append({
                **interval,
                "total_tokens": row["total"],
                "prompt_tokens": row["prompt"],
                "completion_tokens": row["completion"],
                "count": row["count"],
            })
        else:
            history.append({
                **interval,
                "total_tokens": 0,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "count": 0,
            })

    conn.close()
    return history


def get_top_models(hours: int = 24, limit: int = 5) -> list:
    """取得最常用的模型排名

    Args:
        hours: 查詢小時數
        limit: 回傳數量

    Returns:
        list: 模型使用統計
    """
    conn = get_connection()

    # 檢查表格是否存在
    cursor = conn.cursor()
    cursor.execute("""
        SELECT name FROM sqlite_master
        WHERE type='table' AND name='token_usage_records'
    """)
    table_exists = cursor.fetchone() is not None

    if not table_exists:
        conn.close()
        return []

    # 計算開始時間
    start_time = (datetime.now() - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")

    # 查詢模型使用統計
    cursor.execute(
        """
        SELECT
            model,
            COUNT(*) as count,
            SUM(total_tokens) as total_tokens,
            SUM(prompt_tokens) as prompt_tokens,
            SUM(completion_tokens) as completion_tokens
        FROM token_usage_records
        WHERE created_at > ?
        GROUP BY model
        ORDER BY total_tokens DESC
        LIMIT ?
        """,
        (start_time, limit)
    )

    results = cursor.fetchall()
    conn.close()

    return [
        {
            "model": row["model"] or "unknown",
            "count": row["count"],
            "total_tokens": row["total_tokens"],
            "prompt_tokens": row["prompt_tokens"],
            "completion_tokens": row["completion_tokens"],
        }
        for row in results
    ]