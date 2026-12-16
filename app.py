# -*- coding: utf-8 -*-
"""
مُيَسِّر (Muyassir) – مساعد التفسير التفاعلي
=============================================
تطبيق Streamlit يربط بين:
  • خادم Tafsir MCP الرسمي  (https://mcp.tafsir.net/mcp)  لجلب الآيات والتفاسير الموثّقة.
  • نموذج Gemini 2.5 Flash عبر مكتبة google-genai، مع تمرير جلسة MCP مباشرةً
    كأداة (tools=[session]) ليتولّى الـ SDK استدعاء أدوات التفسير تلقائياً.

التشغيل:
    pip install -r requirements.txt
    streamlit run app.py

البيانات القرآنية والتفسيرية: مركز تفسير للدراسات القرآنية (tafsir.net) – CC BY 4.0
"""

import asyncio
import html
import json
import os
import re
import threading
import time
from dataclasses import dataclass, field
from typing import Any

import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import types
from mcp import ClientSession

# mcp 1.x يوفّر streamablehttp_client، أما 2.x فاسمه streamable_http_client.
try:  # pragma: no cover - يعتمد على إصدار المكتبة
    from mcp.client.streamable_http import streamablehttp_client as _mcp_http_client
except ImportError:  # pragma: no cover
    from mcp.client.streamable_http import streamable_http_client as _mcp_http_client


# ============================================================================
# الإعدادات الثابتة
# ============================================================================

MCP_URL = "https://mcp.tafsir.net/mcp"
DEFAULT_MODEL = "gemini-2.5-flash"
MAX_TOOL_CALLS = 20            # الحد الأعلى لاستدعاءات الأدوات التلقائية في الطلب الواحد
GEMINI_TIMEOUT_MS = 180_000    # مهلة طلب Gemini بالميلي ثانية
MAX_CACHED_RESULTS = 30        # عدد النتائج المحفوظة داخل الجلسة

# اسم العرض -> معرّف المصدر في خادم Tafsir MCP
TAFSIR_CHOICES: dict[str, str] = {
    "الميسر": "moyassar",
    "ابن كثير": "katheer",
    "السعدي": "saadi",
    "الطبري": "tabary",
    "الكل": "all",
}

TAFSIR_NAMES: dict[str, str] = {
    "moyassar": "التفسير الميسر",
    "katheer": "تفسير ابن كثير",
    "saadi": "تفسير السعدي (تيسير الكريم الرحمن)",
    "tabary": "تفسير الطبري (جامع البيان)",
    "baghawy": "تفسير البغوي (معالم التنزيل)",
}

ALL_TAFSIR_IDS: list[str] = ["moyassar", "katheer", "saadi", "tabary", "baghawy"]

# (نص الزر, الطلب المُرسل)
EXAMPLES: list[tuple[str, str]] = [
    ("📖 آية الكرسي", "آية الكرسي"),
    ("🌟 سورة الإخلاص", "سورة الإخلاص"),
    ("🌿 آيات الصبر", "آيات الصبر"),
    ("🕌 سورة الفاتحة", "سورة الفاتحة"),
    ("💡 آية النور", "آية النور"),
    ("🤲 خواتيم البقرة", "آخر آيتين من سورة البقرة"),
]

TAB_KEYS = ("TAFSIR", "WORDS", "CONTEXT")
TAB_LABELS = {
    "TAFSIR": "📖 التفسير الموثّق",
    "WORDS": "🔤 معاني المفردات",
    "CONTEXT": "💡 أسباب النزول والفوائد",
}
SECTION_RE = re.compile(r"\[\[TAB:(TAFSIR|WORDS|CONTEXT)\]\]")


# ============================================================================
# تعليمات النموذج (System Instructions)
# ============================================================================

ANALYSIS_SYSTEM_INSTRUCTION = """\
أنت «مُيَسِّر»، مساعد علمي متخصص في تفسير القرآن الكريم، يعمل فوق خادم Tafsir MCP \
التابع لمركز تفسير للدراسات القرآنية.

القواعد الصارمة (لا استثناء فيها):
1. لا تنقل نص آية، ولا قول مفسِّر، ولا سبب نزول من ذاكرتك أبداً. كل ما تعرضه يجب أن \
يأتي من نتائج الأدوات في هذه المحادثة. إذا فشلت أداة أو لم تُرجع شيئاً فقل ذلك صراحةً \
ولا تختلق.
2. حدّد الآية أو الآيات المقصودة من طلب المستخدم (اسم سورة، أو اسم آية مشهورة، أو رقم مثل 2:255، \
أو موضوع). إذا كان الطلب موضوعياً (مثل «آيات الصبر») فاستخدم أداة البحث search_quran_text \
ثم اختر من 3 إلى 5 من أبرز الآيات الصريحة في الموضوع. وإذا كان الطلب سورة كاملة فاعرض \
مقاطعها الرئيسة باختصار (وللسور القصيرة اعرضها آيةً آية).
3. الترتيب المعتاد للأدوات: fetch_ayah لنص الآية بالرسم العثماني مع التشكيل؛ ثم fetch_tafsir \
بالتفاسير المطلوبة فقط (يمكن طلب عدة تفاسير في استدعاء واحد)؛ ثم analyze_word لأهم 3 إلى 5 \
مفردات غريبة أو محورية؛ ثم fetch_nuzool_reason لسبب النزول؛ ويمكنك استخدام fetch_surah_info \
لمقصد السورة وفضلها. اقرأ مخطط معاملات كل أداة بعناية قبل استدعائها، واستخدم معرّفات \
التفاسير كما وردت في طلب المستخدم حرفياً.
4. لا تُفتِ، ولا ترجّح بهواك. انسب كل قول لصاحبه، وإذا اختلف المفسّرون فاعرض الخلاف بإيجاز.
5. اكتب بالعربية الفصحى الواضحة. لخّص أقوال المفسرين بأمانة، ولا تقتبس نصاً حرفياً طويلاً؛ \
المقتبس القصير يوضع بين علامتي تنصيص.
6. استخدم علامة الاقتباس (>) حصراً لنص الآية القرآنية، ولا تستخدمها لأي شيء آخر.

صيغة الإخراج الإلزامية: ثلاثة أقسام، يبدأ كل قسم بوسم حرفي على سطر مستقل تماماً، \
وبالترتيب نفسه، ولا تكتب شيئاً قبل الوسم الأول:

[[TAB:TAFSIR]]
- لكل آية: سطر مقتبس (>) فيه نص الآية بالتشكيل كما أرجعته الأداة بين ﴿ ﴾ ثم المرجع بين قوسين \
مثل (البقرة: 255).
- ثم لكل تفسير مطلوب عنوان فرعي (###) باسم التفسير، وتحته خلاصة أمينة لقوله في الآية.
- إن اخترت «الكل» فاختم بفقرة «خلاصة المقارنة» تُبرز المشترك والمختلف.

[[TAB:WORDS]]
- جدول Markdown من ثلاثة أعمدة: «الكلمة» | «معناها» | «الجذر / ملاحظة لغوية»، مبنيّ على نتائج analyze_word \
وتفاسير المفردات. إن لم تتوفر نتائج فاكتب ذلك بوضوح.

[[TAB:CONTEXT]]
### سبب النزول
- ما ورد في أداة fetch_nuzool_reason مع الإسناد/المصدر إن وُجد؛ وإن لم يرد سبب نزول فاكتب: \
«لم يُنقل لهذه الآية سبب نزول خاص في المصدر».
### الفوائد والهدايات
- من 3 إلى 6 فوائد مأخوذة من كلام المفسرين الذي جلبته، كل فائدة منسوبة لمصدرها.
"""

FOLLOWUP_SYSTEM_INSTRUCTION = """\
أنت «مُيَسِّر»، مساعد علمي لتفسير القرآن الكريم يعمل فوق خادم Tafsir MCP. \
يسأل المستخدم الآن أسئلة إضافية حول الآية أو الآيات التي حُلّلت في بداية المحادثة.

القواعد:
1. لا تنقل نصاً قرآنياً أو تفسيراً أو سبب نزول من ذاكرتك؛ استخدم أدوات الخادم \
(fetch_ayah، fetch_tafsir، analyze_word، fetch_nuzool_reason، search_in_tafsir، \
search_quran_text، get_qeraat_variants …) كلما احتجت معلومة جديدة غير موجودة أعلاه. \
إن لم تجد في الأدوات ما يجيب فاذكر ذلك صراحةً.
2. أجب بالعربية الفصحى الواضحة وبإيجاز مركّز، وانسب كل قول لصاحبه.
3. لا تُفتِ في الأحكام الشخصية؛ وجّه السائل إلى أهل العلم عند الحاجة.
4. معرّفات التفاسير في الخادم: moyassar، katheer، saadi، tabary، baghawy.
5. استخدم علامة الاقتباس (>) حصراً لنص الآية، ولا تستخدم وسوم [[TAB:...]] هنا.
"""


# ============================================================================
# CSS – تصميم عربي RTL
# ============================================================================

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Tajawal:wght@300;400;500;700;800&family=Amiri+Quran&display=swap');

:root {
  --muy-green: #0F5C4D;
  --muy-green-dark: #0A3F35;
  --muy-gold: #C8A24A;
  --muy-cream: #FBF8F1;
  --muy-sand: #EFE9DA;
  --muy-line: #E6DFC8;
  --muy-ink: #1F2A27;
}

html, body, .stApp { direction: rtl; }

.stApp, .stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3,
.stApp h4, .stApp h5, .stApp h6, .stApp input, .stApp textarea, .stApp button,
.stApp td, .stApp th, .stApp div[data-testid="stMarkdownContainer"] {
  font-family: 'Tajawal', sans-serif !important;
}
[data-testid="stIconMaterial"], .material-icons, .material-symbols-rounded {
  font-family: 'Material Symbols Rounded' !important;
}

.stApp { background: var(--muy-cream); color: var(--muy-ink); text-align: right; }
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.6rem; max-width: 1100px; }

/* الشريط الجانبي */
[data-testid="stSidebar"] { background: #F3EEDF; direction: rtl; border-left: 1px solid var(--muy-line); }
.muy-brand {
  background: linear-gradient(135deg, var(--muy-green-dark), var(--muy-green));
  color: #fff; border-radius: 16px; padding: 16px 18px; margin-bottom: 14px;
  border-bottom: 3px solid var(--muy-gold); text-align: center;
}
.muy-brand b { font-size: 1.6rem; font-weight: 800; display: block; }
.muy-brand small { opacity: .9; font-size: .95rem; }
.muy-side-title { font-weight: 800; color: var(--muy-green-dark); font-size: 1.05rem; margin: 10px 0 6px; }

/* البطل */
.muy-hero {
  background: linear-gradient(135deg, #0A3F35 0%, #0F5C4D 55%, #14796A 100%);
  border-radius: 20px; padding: 26px 32px; margin-bottom: 18px; color: #fff;
  border-bottom: 4px solid var(--muy-gold); box-shadow: 0 10px 30px rgba(10,63,53,.18);
}
.muy-hero-title { font-size: 2.6rem; font-weight: 800; line-height: 1.3; color: #fff !important; }
.muy-hero-title span { color: var(--muy-gold); }
.muy-hero-sub { font-size: 1.1rem; opacity: .93; margin-top: 4px; color: #fff !important; }

/* البطاقات */
.muy-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 14px; margin: 8px 0 18px; }
.muy-card {
  background: #fff; border: 1px solid var(--muy-line); border-radius: 16px;
  padding: 16px 20px; box-shadow: 0 2px 10px rgba(0,0,0,.04);
}
.muy-card h4 { margin: 0 0 6px; color: var(--muy-green); font-weight: 800; }
.muy-card p { margin: 0; line-height: 1.9; }
.muy-result-head {
  display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap;
  background: #fff; border: 1px solid var(--muy-line); border-right: 6px solid var(--muy-gold);
  border-radius: 14px; padding: 12px 18px; margin: 6px 0 14px; font-size: 1.1rem;
}
.muy-chip {
  background: var(--muy-sand); color: var(--muy-green-dark); border-radius: 999px;
  padding: 3px 14px; font-weight: 700; font-size: .95rem;
}
.muy-section-title { font-size: 1.35rem; font-weight: 800; color: var(--muy-green-dark); margin: 18px 0 8px; }

/* حقول الإدخال والأزرار */
.stTextInput input, .stTextArea textarea { direction: rtl; text-align: right; border-radius: 12px; }
.stButton > button, [data-testid="stFormSubmitButton"] button {
  border-radius: 12px; border: 1px solid var(--muy-green); background: #fff;
  color: var(--muy-green); font-weight: 700; transition: all .15s ease;
}
.stButton > button:hover, [data-testid="stFormSubmitButton"] button:hover {
  background: var(--muy-green); color: #fff; border-color: var(--muy-green);
}
[data-testid="stSidebar"] .stButton > button { width: 100%; justify-content: center; }
[data-testid="stFormSubmitButton"] button { width: 100%; background: var(--muy-green); color: #fff; min-height: 2.6rem; }
[data-testid="stForm"] { border: none; padding: 0; }

/* التبويبات */
.stTabs [data-baseweb="tab-list"] { gap: 6px; border-bottom: 2px solid var(--muy-line); }
.stTabs [data-baseweb="tab"] { font-size: 1.05rem; font-weight: 700; padding: 10px 18px; }
.stTabs [aria-selected="true"] { color: var(--muy-green); }
.stTabs [data-baseweb="tab-highlight"] { background-color: var(--muy-gold); }
.stTabs [data-baseweb="tab-panel"] {
  background: #fff; border: 1px solid var(--muy-line); border-radius: 0 0 16px 16px;
  padding: 20px 26px; font-size: 1.08rem; line-height: 2;
}

/* نص الآية */
.stApp blockquote {
  font-size: 1.9rem; line-height: 2.5; text-align: center; background: #FFFDF5;
  border: 1px solid var(--muy-gold); border-right: 6px solid var(--muy-gold);
  border-radius: 14px; padding: 12px 22px; margin: 12px 0 18px; color: var(--muy-green-dark);
}
.stApp blockquote p {
  font-family: 'Amiri Quran', 'Tajawal', serif !important; font-size: 1.9rem; line-height: 2.5; margin: 0;
}

/* الجداول والشيفرة */
.stApp table { width: 100%; border-collapse: collapse; margin: 8px 0; }
.stApp th { background: var(--muy-sand); color: var(--muy-green-dark); }
.stApp th, .stApp td { border: 1px solid var(--muy-line); padding: 8px 12px; text-align: right; }
pre, code { direction: ltr; text-align: left; }

/* المحادثة */
[data-testid="stChatMessage"] { background: #fff; border: 1px solid var(--muy-line); border-radius: 14px; }
[data-testid="stChatInput"] textarea { direction: rtl; text-align: right; }

.muy-footer {
  margin-top: 28px; padding: 14px 18px; text-align: center; font-size: .92rem;
  color: #5b6b66; border-top: 1px solid var(--muy-line); line-height: 1.9;
}
</style>
"""


# ============================================================================
# أدوات مساعدة: تشغيل asyncio داخل Streamlit
# ============================================================================

def run_async(coro_factory):
    """
    تشغيل كوروتين بأمان داخل خيط Streamlit.

    يستقبل «مصنع» كوروتين (دالة بلا معاملات) كي يُنشأ الكوروتين داخل الحلقة
    الصحيحة. إن وُجدت حلقة أحداث تعمل فعلاً في الخيط الحالي، نشغّل الكوروتين
    في خيط منفصل بحلقته الخاصة بدلاً من استدعاء asyncio.run مباشرة.
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro_factory())

    box: dict[str, Any] = {}

    def _runner() -> None:
        try:
            box["value"] = asyncio.run(coro_factory())
        except BaseException as exc:  # noqa: BLE001 - نعيد رفعه في الخيط الأصلي
            box["error"] = exc

    worker = threading.Thread(target=_runner, daemon=True)
    worker.start()
    worker.join()
    if "error" in box:
        raise box["error"]
    return box["value"]


def flatten_exception(exc: BaseException) -> list[BaseException]:
    """فكّ ExceptionGroup المتداخلة (تنتج عن anyio/mcp) إلى الأخطاء الورقية."""
    children = getattr(exc, "exceptions", None)
    if children:
        leaves: list[BaseException] = []
        for child in children:
            leaves.extend(flatten_exception(child))
        return leaves
    return [exc]


def describe_exception(exc: BaseException) -> str:
    return " | ".join(f"{type(e).__name__}: {e}" for e in flatten_exception(exc))


def friendly_error(exc: BaseException) -> tuple[str, str]:
    """يعيد (رسالة عربية مفهومة، تفاصيل تقنية)."""
    details = describe_exception(exc)
    low = details.lower()
    if "api key not valid" in low or "api_key_invalid" in low or "invalid api key" in low:
        title = "مفتاح Gemini API غير صالح. تأكد من نسخه كاملاً من Google AI Studio."
    elif "429" in low or "resource_exhausted" in low or "quota" in low:
        title = "تم تجاوز حصة الاستخدام لمفتاح Gemini مؤقتاً. انتظر قليلاً ثم أعد المحاولة."
    elif "503" in low or "unavailable" in low or "overloaded" in low:
        title = "نموذج Gemini مشغول حالياً. أعد المحاولة بعد لحظات."
    elif "pickle" in low:
        title = "تعذّر تمرير جلسة MCP إلى النموذج بسبب خلل داخلي في إصدار المكتبة. جرّب تحديث google-genai."
    elif "timeout" in low or "timed out" in low:
        title = "انتهت مهلة الطلب. قد يكون الطلب كبيراً (مثل «الكل» مع سورة طويلة)؛ جرّب طلباً أصغر."
    elif "connecterror" in low or "name resolution" in low or "connection" in low or "mcp.tafsir.net" in low:
        title = "تعذّر الاتصال بخادم Tafsir MCP. تحقق من اتصال الإنترنت ثم أعد المحاولة."
    elif "permission_denied" in low or "403" in low:
        title = "رُفض الوصول (403). تأكد من صلاحية المفتاح ومن أن Gemini API متاح في منطقتك."
    else:
        title = "حدث خطأ غير متوقع أثناء المعالجة."
    return title, details


def is_transient(exc: BaseException) -> bool:
    low = describe_exception(exc).lower()
    return "503" in low or "unavailable" in low or "overloaded" in low


# ============================================================================
# الاتصال بـ Tafsir MCP وGemini
# ============================================================================

@dataclass
class GenResult:
    text: str
    tool_calls: list[dict[str, Any]] = field(default_factory=list)


def make_content(role: str, text: str) -> types.Content:
    return types.Content(role=role, parts=[types.Part(text=text)])


def _build_config(session: ClientSession, system_instruction: str, as_dict: bool):
    """
    تهيئة التوليد. تُمرَّر جلسة MCP مباشرةً في tools=[session] فيستدعي الـ SDK
    أدوات الخادم تلقائياً (Automatic Function Calling).
    """
    if not as_dict:
        return types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=0.2,
            tools=[session],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(
                maximum_remote_calls=MAX_TOOL_CALLS
            ),
        )
    # بديل بصيغة dict: بعض إصدارات google-genai تفشل في نسخ الإعدادات (pickle)
    # عندما تحتوي جلسة MCP حيّة داخل كائن GenerateContentConfig.
    return {
        "system_instruction": system_instruction,
        "temperature": 0.2,
        "tools": [session],
        "automatic_function_calling": {"maximum_remote_calls": MAX_TOOL_CALLS},
    }


def _response_text(response: Any) -> str:
    text = None
    try:
        text = response.text
    except Exception:  # noqa: BLE001
        text = None
    if not text:
        chunks: list[str] = []
        for cand in getattr(response, "candidates", None) or []:
            content = getattr(cand, "content", None)
            for part in (getattr(content, "parts", None) or []):
                part_text = getattr(part, "text", None)
                if part_text:
                    chunks.append(part_text)
        text = "".join(chunks)
    if not text or not text.strip():
        raise RuntimeError(
            "لم يُرجع النموذج أي نص (ربما حُجب الرد أو استُنفد حد استدعاءات الأدوات). أعد المحاولة بصياغة أخرى."
        )
    return text.strip()


def _extract_tool_calls(response: Any) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []
    history = getattr(response, "automatic_function_calling_history", None) or []
    for content in history:
        for part in (getattr(content, "parts", None) or []):
            fc = getattr(part, "function_call", None)
            name = getattr(fc, "name", None) if fc else None
            if name:
                try:
                    args = dict(getattr(fc, "args", None) or {})
                except Exception:  # noqa: BLE001
                    args = {}
                calls.append({"name": name, "args": args})
    return calls


async def _generate(api_key: str, model: str, system_instruction: str, contents: list[Any]) -> GenResult:
    """جلسة MCP جديدة لكل طلب + استدعاء Gemini مع الأدوات التلقائية."""
    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=GEMINI_TIMEOUT_MS),
    )
    holder: dict[str, Any] = {}

    async def _call(session: ClientSession) -> Any:
        try:
            return await client.aio.models.generate_content(
                model=model,
                contents=contents,
                config=_build_config(session, system_instruction, as_dict=False),
            )
        except TypeError as exc:
            if "pickle" not in str(exc).lower():
                raise
            return await client.aio.models.generate_content(
                model=model,
                contents=contents,
                config=_build_config(session, system_instruction, as_dict=True),
            )

    try:
        async with _mcp_http_client(MCP_URL) as streams:
            read_stream, write_stream = streams[0], streams[1]
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                holder["response"] = await _call(session)
    except Exception:
        # أخطاء إغلاق الاتصال بعد نجاح التوليد لا يجب أن تُسقط النتيجة.
        if holder.get("response") is None:
            raise

    response = holder["response"]
    return GenResult(text=_response_text(response), tool_calls=_extract_tool_calls(response))


def execute(api_key: str, model: str, system_instruction: str, contents: list[Any], retries: int = 1) -> GenResult:
    """تشغيل متزامن مع إعادة محاولة واحدة عند أخطاء الازدحام المؤقتة."""
    attempt = 0
    while True:
        try:
            return run_async(lambda: _generate(api_key, model, system_instruction, contents))
        except Exception as exc:  # noqa: BLE001
            if attempt < retries and is_transient(exc):
                attempt += 1
                time.sleep(3)
                continue
            raise


# ============================================================================
# منطق الطلبات والنتائج
# ============================================================================

def build_user_prompt(query: str, tafsir_key: str) -> str:
    if tafsir_key == "all":
        ids = ALL_TAFSIR_IDS
        scope = "اعرض أقوال جميع التفاسير التالية معاً (اطلبها في استدعاء fetch_tafsir واحد إن أمكن): " + "، ".join(
            f"{TAFSIR_NAMES[i]} [{i}]" for i in ids
        )
    else:
        scope = f"اقتصر على تفسير واحد هو: {TAFSIR_NAMES[tafsir_key]} [المعرّف: {tafsir_key}]."
    return (
        f"طلب المستخدم: «{query}»\n"
        f"{scope}\n"
        "معرّفات مصادر التفسير في الخادم: moyassar, katheer, saadi, tabary, baghawy.\n"
        "نفّذ الخطوات باستخدام الأدوات، ثم أخرج الأقسام الثلاثة بالصيغة الإلزامية."
    )


def split_sections(text: str) -> dict[str, str]:
    """تقسيم ردّ النموذج إلى الأقسام الثلاثة عبر الوسوم [[TAB:...]]."""
    cleaned = re.sub(r"^```[a-zA-Z]*\n|\n```$", "", text.strip())
    pieces = SECTION_RE.split(cleaned)
    sections = {key: "" for key in TAB_KEYS}
    preface = pieces[0].strip()
    for i in range(1, len(pieces) - 1, 2):
        sections[pieces[i]] = (sections[pieces[i]] + "\n\n" + pieces[i + 1].strip()).strip()
    if not any(sections.values()):
        sections["TAFSIR"] = cleaned
    elif preface:
        sections["TAFSIR"] = (preface + "\n\n" + sections["TAFSIR"]).strip()
    return sections


def get_preset_api_key() -> str:
    """قراءة المفتاح من st.secrets ثم من متغيرات البيئة/‏.env."""
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        try:
            value = st.secrets.get(name, "")
        except Exception:  # noqa: BLE001 - لا يوجد ملف secrets
            value = ""
        if value:
            return str(value).strip()
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        value = os.getenv(name, "")
        if value:
            return value.strip()
    return ""


def get_model_name() -> str:
    try:
        value = st.secrets.get("GEMINI_MODEL", "")
    except Exception:  # noqa: BLE001
        value = ""
    return str(value or os.getenv("GEMINI_MODEL", "") or DEFAULT_MODEL).strip()


def run_analysis(query: str, tafsir_label: str, api_key: str) -> None:
    tafsir_key = TAFSIR_CHOICES[tafsir_label]
    cache: dict[tuple[str, str], dict[str, Any]] = st.session_state.cache
    cache_key = (query, tafsir_key)

    if cache_key in cache:
        result = cache[cache_key]
    else:
        user_prompt = build_user_prompt(query, tafsir_key)
        gen = execute(
            api_key=api_key,
            model=get_model_name(),
            system_instruction=ANALYSIS_SYSTEM_INSTRUCTION,
            contents=[make_content("user", user_prompt)],
        )
        result = {
            "query": query,
            "tafsir_label": tafsir_label,
            "user_prompt": user_prompt,
            "raw": gen.text,
            "sections": split_sections(gen.text),
            "tool_calls": gen.tool_calls,
        }
        if gen.tool_calls:  # لا نحفظ إلا النتائج المبنية فعلاً على أدوات الخادم
            if len(cache) >= MAX_CACHED_RESULTS:
                cache.pop(next(iter(cache)))
            cache[cache_key] = result

    st.session_state.result = result
    st.session_state.chat = []


def answer_followup(question: str, api_key: str) -> str:
    result = st.session_state.result
    contents = [make_content("user", result["user_prompt"]), make_content("model", result["raw"])]
    for msg in st.session_state.chat:
        contents.append(make_content(msg["role"], msg["text"]))
    contents.append(make_content("user", question))
    gen = execute(
        api_key=api_key,
        model=get_model_name(),
        system_instruction=FOLLOWUP_SYSTEM_INSTRUCTION,
        contents=contents,
    )
    return gen.text


# ============================================================================
# واجهة المستخدم
# ============================================================================

def init_state() -> None:
    st.session_state.setdefault("result", None)
    st.session_state.setdefault("chat", [])
    st.session_state.setdefault("cache", {})
    st.session_state.setdefault("query_input", "")
    st.session_state.setdefault("auto_run", False)


def use_example(prompt: str) -> None:
    st.session_state["query_input"] = prompt
    st.session_state["auto_run"] = True


def render_sidebar() -> tuple[str, str]:
    with st.sidebar:
        st.markdown(
            '<div class="muy-brand"><b>مُيَسِّر</b><small>مساعد التفسير التفاعلي</small></div>',
            unsafe_allow_html=True,
        )

        st.markdown('<div class="muy-side-title">🔑 مفتاح Gemini</div>', unsafe_allow_html=True)
        preset = get_preset_api_key()
        if preset:
            st.success("تم العثور على المفتاح في الإعدادات.")
        typed = st.text_input(
            "مفتاح Gemini API",
            type="password",
            placeholder="الصق المفتاح هنا (اختياري إن كان مضبوطاً مسبقاً)",
            label_visibility="collapsed",
            help="يُقرأ تلقائياً من st.secrets أو ملف .env. هذه الخانة تتجاوزهما، ولا يُحفظ المفتاح في أي مكان.",
        )
        api_key = typed.strip() or preset
        if not api_key:
            st.warning("لا يوجد مفتاح. أدخله هنا أو اضبط GEMINI_API_KEY.")

        st.markdown('<div class="muy-side-title">📚 التفسير المفضّل</div>', unsafe_allow_html=True)
        tafsir_label = st.radio(
            "التفسير المفضّل",
            list(TAFSIR_CHOICES.keys()),
            index=0,
            label_visibility="collapsed",
        )

        st.markdown('<div class="muy-side-title">✨ أمثلة جاهزة</div>', unsafe_allow_html=True)
        for i, (label, prompt) in enumerate(EXAMPLES):
            st.button(label, key=f"example_{i}", on_click=use_example, args=(prompt,))

        with st.expander("ℹ️ عن المشروع"):
            st.markdown(
                "يجلب «مُيَسِّر» الآيات والتفاسير من خادم **Tafsir MCP** الرسمي لمركز تفسير "
                "للدراسات القرآنية، ويُرتّبها نموذج **Gemini** دون أن ينقل من ذاكرته. "
                "هو أداة للدراسة والتدبّر، ولا يغني عن الرجوع إلى أهل العلم."
            )
    return api_key, tafsir_label


def render_hero() -> None:
    st.markdown(
        '<div class="muy-hero">'
        '<div class="muy-hero-title">مُيَسِّر <span>•</span> مساعد التفسير التفاعلي</div>'
        '<div class="muy-hero-sub">آياتٌ بالتشكيل، وتفاسيرُ موثّقة، ومعاني مفردات، وأسبابُ نزول — في صفحة واحدة.</div>'
        "</div>",
        unsafe_allow_html=True,
    )


def render_search_form() -> tuple[bool, str]:
    with st.form("search_form", clear_on_submit=False):
        col_input, col_button = st.columns([5, 1])
        with col_input:
            st.text_input(
                "الآية أو السورة أو الموضوع",
                key="query_input",
                placeholder="مثال: آية الكرسي، سورة الإخلاص، 2:255، آيات الصبر…",
                label_visibility="collapsed",
            )
        with col_button:
            submitted = st.form_submit_button("🔎 فسِّر")
    auto = bool(st.session_state.pop("auto_run", False))
    query = str(st.session_state.get("query_input", "")).strip()
    return (submitted or auto), query


def render_welcome() -> None:
    st.markdown(
        '<div class="muy-grid">'
        '<div class="muy-card"><h4>📖 تفسير موثّق</h4><p>نصّ الآية بالتشكيل، وأقوال الميسر وابن كثير والسعدي والطبري كما يرجعها الخادم.</p></div>'
        '<div class="muy-card"><h4>🔤 معاني المفردات</h4><p>تحليل لغوي للمفردات المحورية: المعنى والجذر.</p></div>'
        '<div class="muy-card"><h4>💡 نزولٌ وفوائد</h4><p>أسباب النزول بإسنادها، وأبرز الهدايات من كلام المفسّرين.</p></div>'
        "</div>",
        unsafe_allow_html=True,
    )
    st.info("اكتب اسم آية أو سورة أو موضوعاً في الأعلى، أو اختر مثالاً جاهزاً من الشريط الجانبي.")


def render_result(result: dict[str, Any]) -> None:
    st.markdown(
        '<div class="muy-result-head">'
        f"<div>🔎 <b>{html.escape(result['query'])}</b></div>"
        f'<div class="muy-chip">{html.escape(result["tafsir_label"])}</div>'
        "</div>",
        unsafe_allow_html=True,
    )

    if not result["tool_calls"]:
        st.warning(
            "لم يستدعِ النموذج أي أداة من خادم التفسير في هذه النتيجة، لذا قد لا تكون موثّقة. "
            "أعد المحاولة أو غيّر صياغة الطلب."
        )

    tabs = st.tabs([TAB_LABELS[key] for key in TAB_KEYS])
    for tab, key in zip(tabs, TAB_KEYS):
        with tab:
            content = result["sections"].get(key, "").strip()
            st.markdown(content if content else "_لم يتوفر محتوى لهذا القسم._")

    if result["tool_calls"]:
        with st.expander(f"🔧 أدوات Tafsir MCP التي استُدعيت ({len(result['tool_calls'])})"):
            for call in result["tool_calls"]:
                args = json.dumps(call["args"], ensure_ascii=False)
                st.markdown(f"**`{call['name']}`**")
                st.code(args, language="json")


def render_chat(api_key: str, result: dict[str, Any] | None) -> None:
    st.markdown('<div class="muy-section-title">💬 اسأل عن هذه الآية</div>', unsafe_allow_html=True)
    if result is None:
        st.caption("ابدأ بالبحث عن آية أولاً، ثم اطرح أسئلتك الإضافية هنا.")

    for msg in st.session_state.chat:
        with st.chat_message("user" if msg["role"] == "user" else "assistant"):
            st.markdown(msg["text"])

    question = st.chat_input("اطرح سؤالاً إضافياً حول هذه الآية…", disabled=result is None)
    if not question or result is None:
        return
    if not api_key:
        st.error("أدخل مفتاح Gemini API في الشريط الجانبي أولاً.")
        return

    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        try:
            with st.spinner("جارٍ البحث في التفاسير…"):
                answer = answer_followup(question, api_key)
        except Exception as exc:  # noqa: BLE001
            title, details = friendly_error(exc)
            st.error(title)
            with st.expander("تفاصيل تقنية"):
                st.code(details)
            return
        st.markdown(answer)
    st.session_state.chat.append({"role": "user", "text": question})
    st.session_state.chat.append({"role": "model", "text": answer})


def render_footer() -> None:
    st.markdown(
        '<div class="muy-footer">'
        "البيانات القرآنية والتفسيرية: مركز تفسير للدراسات القرآنية (tafsir.net) — رخصة CC BY 4.0<br>"
        "هذا التطبيق أداة مساعدة للدراسة، والمرجع في الفتوى والأحكام هو أهل العلم."
        "</div>",
        unsafe_allow_html=True,
    )


def main() -> None:
    st.set_page_config(
        page_title="مُيَسِّر – مساعد التفسير التفاعلي",
        page_icon="📖",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    load_dotenv()
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
    init_state()

    api_key, tafsir_label = render_sidebar()
    render_hero()
    submitted, query = render_search_form()

    if submitted:
        if not query:
            st.warning("اكتب آية أو سورة أو موضوعاً أولاً.")
        elif not api_key:
            st.error("أدخل مفتاح Gemini API في الشريط الجانبي (أو اضبط GEMINI_API_KEY) للمتابعة.")
        else:
            try:
                with st.spinner("جارٍ استشارة خادم التفسير وإعداد النتيجة…"):
                    run_analysis(query, tafsir_label, api_key)
            except Exception as exc:  # noqa: BLE001
                title, details = friendly_error(exc)
                st.error(title)
                with st.expander("تفاصيل تقنية"):
                    st.code(details)

    result = st.session_state.result
    if result:
        render_result(result)
    else:
        render_welcome()

    render_chat(api_key, result)
    render_footer()


if __name__ == "__main__":
    main()
