"""
新聞分析模組：輸入網址或上傳 PDF，抽取正文後用 LLM 做結構化分類，輸出 JSON；
並可基於該正文進行多輪問答。

兩種分析類型：
- education：教育類 — 抽取關鍵資訊，評估影響年級／科目／年份／考試
  （DSE、JUPAS、IELTS、TOEFL、SAT、其他）
- finance：金融類 — 抽取金融實體、消息來源、展望影響

輸入來源：
- url：requests + trafilatura 抓取網頁正文
- pdf：PyMuPDF4LLM 讀取 PDF（從 bytes 直接開，不落盤）

設計原則：
- 只依賴 utils.generator.load_config，沿用既有 DeepSeek 設定
- LLM 回覆經過寬鬆 JSON 解析 + 欄位正規化，保證輸出結構穩定
- 所有抽取結果皆附 evidence（原文依據），便於人工覆核
- 問答以正文為唯一知識來源，不引入外部知識
"""

from __future__ import annotations

import json
import re
from typing import Optional

import requests


# ── 常數 ──────────────────────────────────────────────────

CATEGORY_EDUCATION = "education"
CATEGORY_FINANCE = "finance"

CATEGORY_LABELS = {
    CATEGORY_EDUCATION: "教育類",
    CATEGORY_FINANCE: "金融類",
}

# 教育類允許值（用於正規化，避免模型自由發揮）
EXAM_ALLOWED = {"DSE", "JUPAS", "IELTS", "TOEFL", "SAT", "其他"}
GRADE_ALLOWED = {
    "小學", "初中", "高中", "大學", "研究生", "學前", "其他",
    "primary", "secondary", "tertiary", "postgraduate", "other",
}
RELEVANCE_ALLOWED = {"high", "medium", "low"}
TONE_ALLOWED = {"positive", "negative", "neutral", "mixed"}

ENTITY_TYPES = {
    "公司": "company", "股票": "stock", "債券": "bond", "基金": "fund",
    "指數": "index", "貨幣": "currency", "商品": "commodity", "利率": "rate",
    "歐洲央行": "institution", "央行": "institution", "監管機構": "institution",
    "機構": "institution", "人物": "person", "其他": "other",
    "company": "company", "stock": "stock", "bond": "bond", "fund": "fund",
    "index": "index", "currency": "currency", "commodity": "commodity",
    "rate": "rate", "institution": "institution", "person": "person",
    "other": "other",
}
SOURCE_TYPES = {
    "媒體": "media", "官方": "official", "監管文件": "filing", "文件": "filing",
    "分析師": "analyst", "公司聲明": "company_statement", "匿名": "anonymous",
    "其他": "other", "media": "media", "official": "official", "filing": "filing",
    "analyst": "analyst", "company_statement": "company_statement",
    "anonymous": "anonymous",
}
ENTITY_ALLOWED = {
    "company", "stock", "bond", "fund", "index", "currency", "commodity",
    "rate", "institution", "person", "other",
}
SOURCE_ALLOWED = {
    "media", "official", "filing", "analyst", "company_statement",
    "anonymous", "other",
}

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)


# ── Prompt ────────────────────────────────────────────────

EDUCATION_SYSTEM_PROMPT = """你是一位教育政策分析師。請從新聞文章中抽取結構化教育資訊。

只輸出一個 JSON 物件，不要輸出解釋、Markdown 程式碼區塊、推理過程或任何額外文字。

硬性規則：
- 只抽取文章中明確出現或可直接推導的資訊，不得編造，不得用外部知識補充。
- 文章沒有對應內容時，陣列留空 []，字串留空 ""。
- evidence / reason 必須是原文片段或緊貼原文的轉述，便於人工追溯。
- 保持文章原本的語言（中文文章用中文，英文文章用英文）。
- 不要輸出重複條目。

欄位說明：
- key_info：關鍵資訊。event 事件概述；date 新聞或事件日期；location 地點；
  people 相關人物；organisations 相關機構；subjects 涉及的學科或知識點。
- impact.grade_levels：受影響年級。level 必須是 小學/初中/高中/大學/研究生/其他 之一；
  note 說明為何受影響。
- impact.subjects：受影響科目。name 科目名稱；relevance 必須是 high/medium/low 之一；
  reason 原文依據。
- impact.years：受影響年份，如 ["2025", "2026"]，未指明則留空。
- impact.exams：受影響考試。name 必須是 DSE / JUPAS / IELTS / TOEFL / SAT / 其他 之一；
  relevance 必須是 high/medium/low 之一；reason 原文依據。
  JUPAS 指香港大學聯合招生辦法；DSE 指香港中學文憑考試。
- tags：主題標籤。

重要：只輸出 JSON 本身。level、relevance 等欄位必須使用上面列出的枚舉值，不要翻譯成其他語言。"""

EDUCATION_TEMPLATE = """{
  "summary": "一句話概括新聞主旨",
  "key_info": {
    "event": "事件概述",
    "date": "日期或空字串",
    "location": "地點或空字串",
    "people": ["相關人物"],
    "organisations": ["相關機構"],
    "subjects": ["涉及學科"]
  },
  "impact": {
    "grade_levels": [{"level": "年級枚舉", "note": "影響說明"}],
    "subjects": [{"name": "科目", "relevance": "high/medium/low", "reason": "原文依據"}],
    "years": ["年份"],
    "exams": [{"name": "考試枚舉", "relevance": "high/medium/low", "reason": "原文依據"}]
  },
  "tags": ["主題標籤"]
}"""

FINANCE_SYSTEM_PROMPT = """你是金融資訊分析助手。請從文章中提取結構化金融資訊。

只輸出一個 JSON 物件，不要輸出解釋、Markdown 程式碼區塊、推理過程或任何額外文字。

硬性規則：
- 只提取文章中明確出現或可直接推導的資訊，不得編造，不得用外部知識補充。
- 文章沒有對應內容時，陣列留空 []，字串留空 ""。
- evidence / quote / impact 必須是原文片段或緊貼原文的轉述，便於人工追溯。
- 保持文章原本的語言（中文文章用中文，英文文章用英文）。
- 不要輸出重複條目；同一實體在多處出現時只寫一條。

欄位說明：
- entities：金融相關實體。type 必須是英文枚舉之一：
  company / stock / bond / fund / index / currency / commodity / rate /
  institution / person / other。
  ticker 僅當原文給出時填寫，否則為空字串。
  sentiment 指文章對該實體的態度（positive/negative/neutral），不是價格走勢預測。
- sources：消息的發布或轉述方。type 必須是英文枚舉之一：
  media / official / filing / analyst / company_statement / anonymous / other。
  quote 用原文引用或緊貼原文的轉述。
- outlook：文章對未來走勢或影響的判斷。direction 用 positive/negative/neutral/
  uncertain；timeframe 用 短期/中期/長期/未指明；confidence 用 high/medium/low。
- tags：主題標籤。

重要：只輸出 JSON 本身。type、direction、confidence 等欄位必須使用上面列出的英文枚舉值，不要翻譯成中文。"""

FINANCE_TEMPLATE = """{
  "summary": "一句話概括主旨",
  "overall_tone": "positive/negative/neutral/mixed 之一",
  "tags": ["主題標籤"],
  "key_points": ["關鍵事實或數據"],
  "entities": [
    {"name":"實體名稱","type":"實體類型英文枚舉","ticker":"代碼或空",
     "sentiment":"positive/negative/neutral 之一","evidence":"原文證據"}
  ],
  "sources": [
    {"name":"來源名稱","type":"來源類型英文枚舉","quote":"原文引用或轉述"}
  ],
  "outlook": [
    {"target":"受影響對象","direction":"positive/negative/neutral/uncertain 之一",
     "timeframe":"短期/中期/長期/未指明 之一","impact":"具體影響",
     "confidence":"high/medium/low 之一","evidence":"原文依據"}
  ]
}"""


# ── 正文抽取（網址 / PDF）──────────────────────────────────

def extract_pdf(file_bytes: bytes, filename: str = "") -> tuple[str, dict]:
    """用 PyMuPDF4LLM 從 PDF bytes 抽取 Markdown 正文（不落盤）。

    Args:
        file_bytes: 上傳的 PDF 原始位元組
        filename: 原始檔名，僅用於 metadata

    Returns:
        tuple[str, dict]: (Markdown 正文, metadata)
    """
    if not file_bytes:
        raise ValueError("PDF 檔案內容為空")

    try:
        import pymupdf
        import pymupdf4llm
    except ImportError as exc:
        raise RuntimeError(
            "缺少 pymupdf4llm 相依套件，請確認 requirements.txt 已安裝"
        ) from exc

    try:
        doc = pymupdf.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"無法開啟 PDF：{exc}") from exc

    page_count = doc.page_count
    try:
        if page_count < 1:
            raise ValueError("PDF 沒有任何頁面")
        text = pymupdf4llm.to_markdown(doc) or ""
    except ValueError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"PDF 正文抽取失敗：{exc}") from exc
    finally:
        doc.close()

    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) < 20:
        raise ValueError("無法從 PDF 抽取足夠文字（可能是掃描件，需要 OCR）")

    meta = {
        "source_type": "pdf",
        "source": filename or "uploaded.pdf",
        "title": filename or "",
        "page_count": page_count,
    }
    return text, meta


def fetch_article(url: str, timeout: int = 20) -> tuple[str, dict]:
    """抓取網址並抽取正文與 metadata。

    Returns:
        tuple[str, dict]: (正文 Markdown, metadata)
    """
    url = (url or "").strip()
    if not url:
        raise ValueError("請輸入網址")
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    resp = requests.get(
        url,
        headers={"User-Agent": USER_AGENT, "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8"},
        timeout=timeout,
    )
    resp.raise_for_status()
    html = resp.text

    text, meta = extract_html(html, url=url)
    if len(text.strip()) < 50:
        raise ValueError("無法抽取足夠的正文內容（可能為動態網頁或需要登入）")
    return text, meta


def extract_html(html: str, url: str | None = None) -> tuple[str, dict]:
    """從 HTML 抽取正文與 metadata，去除導覽／頁腳／廣告。"""
    from bs4 import BeautifulSoup
    import trafilatura

    meta: dict = {"source_type": "url", "source": url or ""}
    soup = BeautifulSoup(html, "lxml")

    if soup.title and soup.title.string:
        meta["title"] = soup.title.string.strip()[:500]
    for attr, key in (("author", "author"), ("description", "description"),
                      ("article:published_time", "date")):
        tag = soup.find("meta", attrs={"name": attr}) or soup.find(
            "meta", attrs={"property": attr}
        )
        if tag and tag.get("content"):
            meta[key] = tag["content"].strip()[:500]

    text = trafilatura.extract(
        html, include_comments=False, include_tables=True,
        favor_recall=True, output_format="markdown",
    ) or ""

    # trafilatura 在精簡 HTML 上可能帶入 nav/footer 的獨立噪聲行，逐行移除
    noise: set[str] = set()
    for tag_name in ("nav", "footer", "aside"):
        for tag in soup.find_all(tag_name):
            snippet = tag.get_text(" ", strip=True)
            if snippet:
                noise.add(snippet)
    lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and stripped in noise:
            continue
        lines.append(line)
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return text, meta


# ── JSON 解析與正規化 ─────────────────────────────────────

def parse_json_loose(text: str) -> dict:
    """寬鬆解析 LLM 回覆：去除程式碼區塊、思考段、前後綴文字。"""
    if not isinstance(text, str):
        raise ValueError("LLM 未回傳文字內容")
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I).strip()
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()

    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("LLM 回覆中找不到 JSON 物件")
    candidate = text[start:end + 1]
    try:
        data = json.loads(candidate)
    except json.JSONDecodeError:
        # 常見問題：枚舉值出現在字串外或尾隨逗號，嘗試修補
        fixed = re.sub(r",\s*([}\]])", r"\1", candidate)
        data = json.loads(fixed)
    if not isinstance(data, dict):
        raise ValueError("JSON 最外層必須是物件")
    return data


def _as_list(value) -> list:
    return value if isinstance(value, list) else []


def _as_text(value) -> str:
    return value.strip() if isinstance(value, str) else ""


def _canonical(value: str, mapping: dict, allowed: set) -> str:
    key = _as_text(value)
    mapped = mapping.get(key, key)
    return mapped if mapped in allowed else "other"


def normalise_education(result: dict) -> dict:
    """正規化教育類輸出，保證枚舉值與結構穩定。"""
    key = result.get("key_info") if isinstance(result.get("key_info"), dict) else {}
    impact = result.get("impact") if isinstance(result.get("impact"), dict) else {}

    grades = []
    for item in _as_list(impact.get("grade_levels")):
        if not isinstance(item, dict):
            continue
        level = _as_text(item.get("level"))
        if level and level in GRADE_ALLOWED:
            grades.append({"level": level, "note": _as_text(item.get("note"))})

    subjects = []
    for item in _as_list(impact.get("subjects")):
        if not isinstance(item, dict):
            continue
        name = _as_text(item.get("name"))
        if not name:
            continue
        relevance = _as_text(item.get("relevance")).lower()
        subjects.append({
            "name": name,
            "relevance": relevance if relevance in RELEVANCE_ALLOWED else "medium",
            "reason": _as_text(item.get("reason")),
        })

    exams = []
    for item in _as_list(impact.get("exams")):
        if not isinstance(item, dict):
            continue
        name = _as_text(item.get("name")).upper()
        name = name if name in EXAM_ALLOWED else "其他"
        relevance = _as_text(item.get("relevance")).lower()
        exams.append({
            "name": name,
            "relevance": relevance if relevance in RELEVANCE_ALLOWED else "medium",
            "reason": _as_text(item.get("reason")),
        })

    # 合併同名稱考試，取較高相關度
    merged: dict[str, dict] = {}
    rank = {"high": 3, "medium": 2, "low": 1}
    for item in exams:
        prev = merged.get(item["name"])
        if not prev or rank[item["relevance"]] > rank[prev["relevance"]]:
            merged[item["name"]] = item

    return {
        "summary": _as_text(result.get("summary")),
        "key_info": {
            "event": _as_text(key.get("event")),
            "date": _as_text(key.get("date")),
            "location": _as_text(key.get("location")),
            "people": [p for p in (_as_text(x) for x in _as_list(key.get("people"))) if p],
            "organisations": [o for o in (_as_text(x) for x in _as_list(key.get("organisations"))) if o],
            "subjects": [s for s in (_as_text(x) for x in _as_list(key.get("subjects"))) if s],
        },
        "impact": {
            "grade_levels": grades,
            "subjects": subjects,
            "years": [y for y in (_as_text(x) for x in _as_list(impact.get("years"))) if y],
            "exams": sorted(merged.values(), key=lambda x: -rank[x["relevance"]]),
        },
        "tags": [t for t in (_as_text(x) for x in _as_list(result.get("tags"))) if t],
    }


def normalise_finance(result: dict) -> dict:
    """正規化金融類輸出。"""
    entities = []
    for item in _as_list(result.get("entities")):
        if not isinstance(item, dict):
            continue
        name = _as_text(item.get("name"))
        if not name:
            continue
        sentiment = _as_text(item.get("sentiment")).lower()
        entities.append({
            "name": name,
            "type": _canonical(item.get("type"), ENTITY_TYPES, ENTITY_ALLOWED),
            "ticker": _as_text(item.get("ticker")),
            "sentiment": sentiment if sentiment in {"positive", "negative", "neutral"} else "neutral",
            "evidence": _as_text(item.get("evidence")),
        })

    sources = []
    for item in _as_list(result.get("sources")):
        if not isinstance(item, dict):
            continue
        name = _as_text(item.get("name"))
        if not name:
            continue
        sources.append({
            "name": name,
            "type": _canonical(item.get("type"), SOURCE_TYPES, SOURCE_ALLOWED),
            "quote": _as_text(item.get("quote")),
        })

    outlook = []
    for item in _as_list(result.get("outlook")):
        if not isinstance(item, dict):
            continue
        target = _as_text(item.get("target"))
        if not target:
            continue
        direction = _as_text(item.get("direction")).lower()
        confidence = _as_text(item.get("confidence")).lower()
        timeframe = _as_text(item.get("timeframe"))
        outlook.append({
            "target": target,
            "direction": direction if direction in {"positive", "negative", "neutral", "uncertain"} else "uncertain",
            "timeframe": timeframe if timeframe in {"短期", "中期", "長期", "未指明"} else "未指明",
            "impact": _as_text(item.get("impact")),
            "confidence": confidence if confidence in {"high", "medium", "low"} else "medium",
            "evidence": _as_text(item.get("evidence")),
        })

    tone = _as_text(result.get("overall_tone")).lower()
    return {
        "summary": _as_text(result.get("summary")),
        "overall_tone": tone if tone in TONE_ALLOWED else "neutral",
        "tags": [t for t in (_as_text(x) for x in _as_list(result.get("tags"))) if t],
        "key_points": [p for p in (_as_text(x) for x in _as_list(result.get("key_points"))) if p],
        "entities": entities,
        "sources": sources,
        "outlook": outlook,
    }


# ── LLM 呼叫 ──────────────────────────────────────────────

def _build_messages(category: str, article: str) -> list[dict]:
    if category == CATEGORY_EDUCATION:
        system, template = EDUCATION_SYSTEM_PROMPT, EDUCATION_TEMPLATE
    else:
        system, template = FINANCE_SYSTEM_PROMPT, FINANCE_TEMPLATE
    system += "\n\n請依照以下 JSON 結構輸出（欄位名稱與陣列結構需完全一致）：\n" + template
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": "【新聞正文】\n" + article[:12000]},
    ]


def _mock_result(category: str) -> dict:
    if category == CATEGORY_EDUCATION:
        return {
            "summary": "[Mock] 教育局宣布調整中學課程安排",
            "key_info": {
                "event": "教育局調整中學課程",
                "date": "",
                "location": "香港",
                "people": [],
                "organisations": ["教育局"],
                "subjects": ["教育政策"],
            },
            "impact": {
                "grade_levels": [{"level": "高中", "note": "課程調整直接影響高中生"}],
                "subjects": [{"name": "通識教育", "relevance": "high", "reason": "新聞明確提及"}],
                "years": [],
                "exams": [{"name": "DSE", "relevance": "medium", "reason": "可能影響日後考試安排"}],
            },
            "tags": ["教育政策", "香港"],
        }
    return {
        "summary": "[Mock] 公司公布季度業績，市場關注前景",
        "overall_tone": "neutral",
        "tags": ["財報"],
        "key_points": [],
        "entities": [{"name": "示例公司", "type": "company", "ticker": "",
                      "sentiment": "neutral", "evidence": "原文證據"}],
        "sources": [],
        "outlook": [],
    }


def _call_llm_json(messages: list[dict], config: dict) -> tuple[str, dict]:
    """呼叫 OpenAI 相容 endpoint 做結構化抽取。

    與 utils.generator.call_llm 的差異：
    - temperature=0，適合資訊抽取而非創作
    - 關閉 DeepSeek 思考模式（thinking=disabled），避免大量思考 token 與緩慢回覆
    - 若 endpoint 不支援 extra_body，自動降級重試
    """
    from openai import OpenAI

    base_url = config.get("LEARNING_LLM_URL", "https://api.deepseek.com/v1")
    api_key = config.get("LEARNING_API_KEY", "")
    model = config.get("LEARNING_LLM_MODEL", "deepseek-flash")

    client = OpenAI(api_key=api_key or "not-set", base_url=base_url)
    extra = {}
    if "deepseek" in base_url.lower():
        extra["thinking"] = {"type": "disabled"}

    usage: dict = {}
    last_error: Exception | None = None
    # 第一次帶 thinking=disabled；若 endpoint 不接受 extra_body 則降級重試
    for attempt_extra in (extra, {}):
        if attempt_extra and last_error is None and extra == {}:
            continue
        try:
            kwargs = dict(
                model=model, messages=messages,
                temperature=0.0, max_tokens=4096, stream=False,
            )
            if attempt_extra:
                kwargs["extra_body"] = attempt_extra
            response = client.chat.completions.create(**kwargs)
            if getattr(response, "usage", None):
                usage = {
                    "prompt_tokens": response.usage.prompt_tokens or 0,
                    "completion_tokens": response.usage.completion_tokens or 0,
                    "total_tokens": response.usage.total_tokens or 0,
                }
            return response.choices[0].message.content or "", usage
        except Exception as exc:  # noqa: BLE001 - 不同 endpoint 錯誤型別各異
            last_error = exc
            if not attempt_extra:
                break
            continue
    raise RuntimeError(f"LLM 呼叫失敗：{last_error}")


def analyse_article(
    article: str,
    category: str,
    config: Optional[dict] = None,
    meta: Optional[dict] = None,
) -> dict:
    """分析新聞正文，回傳結構化 JSON（含 meta）。"""
    from datetime import datetime, timezone
    from utils.generator import load_config

    if category not in CATEGORY_LABELS:
        raise ValueError(f"不支援的分析類型：{category}")

    if config is None:
        config = load_config()

    messages = _build_messages(category, article)

    if config.get("LEARNING_DEPLOYMENT", "local") == "local":
        result = _mock_result(category)
        model = "mock-mode"
        usage: dict = {}
    else:
        llm_text, usage = _call_llm_json(messages, config)
        try:
            result = parse_json_loose(llm_text)
        except (ValueError, json.JSONDecodeError):
            # 一次重試：明確要求只輸出 JSON
            retry_messages = messages + [{
                "role": "user",
                "content": "上一次輸出無法解析為 JSON。請只輸出一個合法的 JSON 物件，不要程式碼區塊或解釋。",
            }]
            llm_text, usage2 = _call_llm_json(retry_messages, config)
            if usage2:
                usage = usage2
            result = parse_json_loose(llm_text)
        model = config.get("LEARNING_LLM_MODEL", "unknown")

    normalised = (
        normalise_education(result) if category == CATEGORY_EDUCATION
        else normalise_finance(result)
    )

    out_meta = dict(meta or {})
    out_meta.update({
        "category": category,
        "category_label": CATEGORY_LABELS[category],
        "model": model,
        "token_usage": usage,
        "article_chars": len(article),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    })
    # article 仅用于后续问答，UI 展示/下载前会剥离，避免 JSON 被正文撑大
    return {"meta": out_meta, "data": normalised, "article": article}


def analyse_url(url: str, category: str, config: Optional[dict] = None) -> dict:
    """抓取網址並分析；失敗時拋出 ValueError 供 UI 顯示。"""
    article, meta = fetch_article(url)
    return analyse_article(article, category, config=config, meta=meta)


def analyse_pdf(
    file_bytes: bytes,
    filename: str,
    category: str,
    config: Optional[dict] = None,
) -> dict:
    """從上傳的 PDF 抽取正文並分析；失敗時拋出 ValueError 供 UI 顯示。"""
    article, meta = extract_pdf(file_bytes, filename)
    return analyse_article(article, category, config=config, meta=meta)


# ── 基於正文的多輪問答 ────────────────────────────────────

CHAT_SYSTEM_PROMPT = """你是一位嚴謹的文件分析助理。請根據【參考正文】回答使用者的問題。

規則：
- 只使用參考正文中明確出現或可直接推導的資訊作答，不得編造，不得引入外部知識。
- 若正文中沒有答案是所需依據，請明確說「文中未提及」，不要猜測。
- 盡量引用原文片段作為依據，讓使用者可以追溯。
- 回答使用繁體中文，除非使用者以其他語言提問。
- 保持簡潔、條理清晰；必要時用條列式。
- 你記得本次對話中先前的所有問答，可據此回答後續追問。"""


def build_chat_messages(
    article: str,
    history: list[dict],
    question: str,
) -> list[dict]:
    """建立問答訊息：system 帶正文 → 歷史問答 → 本次問題。

    history 格式：[{"role": "user"|"assistant", "content": str}, ...]
    """
    clean_history = [
        {"role": m["role"], "content": str(m.get("content", ""))[:4000]}
        for m in (history or [])
        if m.get("role") in ("user", "assistant") and m.get("content")
    ]
    return [
        {"role": "system", "content": CHAT_SYSTEM_PROMPT},
        {"role": "user", "content": "【參考正文】\n" + article[:24000]},
        *clean_history[-12:],  # 最近 6 輪，避免 context 無限增長
        {"role": "user", "content": question},
    ]


def _call_llm_chat(messages: list[dict], config: dict) -> tuple[str, dict]:
    """呼叫 LLM 做一般文字問答（非 JSON 輸出）。

    與 _call_llm_json 差異：temperature=0.3，max_tokens 較小，適合對話。
    """
    from openai import OpenAI

    base_url = config.get("LEARNING_LLM_URL", "https://api.deepseek.com/v1")
    api_key = config.get("LEARNING_API_KEY", "")
    model = config.get("LEARNING_LLM_MODEL", "deepseek-flash")

    client = OpenAI(api_key=api_key or "not-set", base_url=base_url)
    extra = {"thinking": {"type": "disabled"}} if "deepseek" in base_url.lower() else {}

    usage: dict = {}
    last_error: Exception | None = None
    # 有 extra 時先試帶 thinking=disabled，失敗再降級；沒有則直接呼叫一次
    attempts = (extra, {}) if extra else ({},)
    for attempt_extra in attempts:
        try:
            kwargs = dict(
                model=model, messages=messages,
                temperature=0.3, max_tokens=2048, stream=False,
            )
            if attempt_extra:
                kwargs["extra_body"] = attempt_extra
            response = client.chat.completions.create(**kwargs)
            if getattr(response, "usage", None):
                usage = {
                    "prompt_tokens": response.usage.prompt_tokens or 0,
                    "completion_tokens": response.usage.completion_tokens or 0,
                    "total_tokens": response.usage.total_tokens or 0,
                }
            return response.choices[0].message.content or "", usage
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            continue
    raise RuntimeError(f"LLM 呼叫失敗：{last_error}")


def chat_answer(
    question: str,
    article: str,
    history: Optional[list[dict]] = None,
    config: Optional[dict] = None,
) -> tuple[str, dict]:
    """基於正文回答問題（支援多輪）。

    Returns:
        tuple[str, dict]: (回答文字, token 用量)
    """
    from utils.generator import load_config

    question = (question or "").strip()
    if not question:
        raise ValueError("問題不可為空")
    if not article:
        raise ValueError("沒有可用的正文，請先完成分析")

    if config is None:
        config = load_config()

    if config.get("LEARNING_DEPLOYMENT", "local") == "local":
        return (
            "[Mock] 這是模擬回答。請將 LEARNING_DEPLOYMENT 設為 cloud 並設定 API Key "
            "以獲得基於正文的真實回答。",
            {},
        )

    messages = build_chat_messages(article, history or [], question)
    return _call_llm_chat(messages, config)
