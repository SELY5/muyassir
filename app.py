import asyncio
import concurrent.futures
import os
import re
import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import types
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

load_dotenv()

TAFSIR_MCP_URL = "https://mcp.tafsir.net/mcp"

st.set_page_config(
    page_title="مُيَسِّر | منصة التفسير التفاعلي الذكي",
    page_icon="logo.png",
    layout="wide",
    initial_sidebar_state="expanded",
)

# شعار SVG مخصص عالي الدقة (النجمة الثمانية الإسلامية + المصحف المفتوح)
LOGO_SVG = """
<svg width="74" height="74" viewBox="0 0 120 120" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="goldGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#F7E396"/>
      <stop offset="50%" stop-color="#D4AF37"/>
      <stop offset="100%" stop-color="#AA821C"/>
    </linearGradient>
    <linearGradient id="emeraldGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0D6E52"/>
      <stop offset="100%" stop-color="#043927"/>
    </linearGradient>
  </defs>
  <!-- الهالة الخارجية -->
  <circle cx="60" cy="60" r="56" fill="url(#emeraldGrad)" stroke="url(#goldGrad)" stroke-width="2.5"/>
  <!-- النجمة الثمانية الإسلامية (ربع الحزب) -->
  <rect x="26" y="26" width="68" height="68" rx="8" stroke="url(#goldGrad)" stroke-width="2.5" fill="none"/>
  <rect x="26" y="26" width="68" height="68" rx="8" transform="rotate(45 60 60)" stroke="url(#goldGrad)" stroke-width="2.5" fill="rgba(212,175,55,0.08)"/>
  <!-- المصحف المفتوح في المنتصف -->
  <path d="M60 46C53 41 42 41 35 44V74C42 71 53 71 60 76C67 71 78 71 85 74V44C78 41 67 41 60 46Z" fill="#FAF8F2" stroke="url(#goldGrad)" stroke-width="2"/>
  <line x1="60" y1="46" x2="60" y2="76" stroke="#C59B27" stroke-width="2"/>
  <!-- خطوط زخرفية داخل الصفحات -->
  <line x1="41" y1="53" x2="54" y2="54" stroke="#064E3B" stroke-width="1.8" stroke-linecap="round"/>
  <line x1="41" y1="60" x2="54" y2="61" stroke="#064E3B" stroke-width="1.8" stroke-linecap="round"/>
  <line x1="41" y1="67" x2="51" y2="68" stroke="#C59B27" stroke-width="1.8" stroke-linecap="round"/>
  <line x1="66" y1="54" x2="79" y2="53" stroke="#064E3B" stroke-width="1.8" stroke-linecap="round"/>
  <line x1="66" y1="61" x2="79" y2="60" stroke="#064E3B" stroke-width="1.8" stroke-linecap="round"/>
  <line x1="69" y1="68" x2="79" y2="67" stroke="#C59B27" stroke-width="1.8" stroke-linecap="round"/>
  <!-- نجمة علوية -->
  <circle cx="60" cy="33" r="3" fill="#F7E396"/>
</svg>
"""

SIDEBAR_LOGO_SVG = LOGO_SVG.replace('width="74" height="74"', 'width="58" height="58"')

# التنسيق البصري الاحترافي الكامل (RTL + خطوط عربية + إخفاء عناصر Streamlit الافتراضية)
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Amiri:wght@400;700&family=Tajawal:wght@400;500;700;800;900&display=swap');

    /* إخفاء شريط وقوائم Streamlit الافتراضية ليظهر كموقع مستقل */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    [data-testid="stToolbar"] {visibility: hidden;}
    [data-testid="stDecoration"] {display: none;}

    /* إعدادات الخط والاتجاه العام */
    html, body, [class*="css"], .stMarkdown, .stTextInput, .stButton, .stSelectbox, .stRadio {
        font-family: 'Tajawal', sans-serif !important;
        direction: rtl;
        text-align: right;
    }

    .stApp {
        background: radial-gradient(circle at top right, #f2f7f4 0%, #faf9f5 55%, #f3f1ea 100%);
    }

    /* الترويسة الرئيسية الفاخرة */
    .hero-container {
        background: linear-gradient(135deg, #042f2e 0%, #064e3b 55%, #0b6e53 100%);
        border: 1px solid rgba(212, 175, 55, 0.45);
        border-radius: 22px;
        padding: 2rem 2.4rem;
        margin-bottom: 1.6rem;
        box-shadow: 0 18px 40px -12px rgba(4, 47, 46, 0.28);
        position: relative;
        overflow: hidden;
    }

    .hero-container::before {
        content: "";
        position: absolute;
        top: -40%;
        left: -10%;
        width: 320px;
        height: 320px;
        background: radial-gradient(circle, rgba(212, 175, 55, 0.14) 0%, transparent 70%);
        pointer-events: none;
    }

    .hero-flex {
        display: flex;
        align-items: center;
        gap: 1.4rem;
        flex-wrap: wrap;
    }

    .hero-badge {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        background: rgba(212, 175, 55, 0.16);
        border: 1px solid rgba(247, 227, 150, 0.45);
        color: #f7e396;
        padding: 4px 14px;
        border-radius: 999px;
        font-size: 0.85rem;
        font-weight: 700;
        margin-bottom: 0.5rem;
    }

    .live-dot {
        width: 8px;
        height: 8px;
        background-color: #34d399;
        border-radius: 50%;
        display: inline-block;
        box-shadow: 0 0 8px #34d399;
    }

    .hero-title {
        color: #ffffff;
        font-size: 2.35rem;
        font-weight: 900;
        margin: 0;
        line-height: 1.2;
        letter-spacing: -0.3px;
    }

    .hero-title span {
        color: #f7e396;
        font-weight: 700;
        font-size: 1.35rem;
        margin-right: 8px;
    }

    .hero-subtitle {
        color: #d1fae5;
        font-size: 1.05rem;
        margin: 0.45rem 0 0 0;
        line-height: 1.6;
        max-width: 780px;
    }

    /* صندوق البحث المرتفع */
    .search-wrapper {
        background: #ffffff;
        border: 1px solid #e2e8e4;
        border-radius: 18px;
        padding: 1.25rem 1.4rem;
        box-shadow: 0 10px 28px -8px rgba(6, 78, 59, 0.08);
        margin-bottom: 1.4rem;
    }

    .search-label {
        color: #064e3b;
        font-weight: 800;
        font-size: 1.02rem;
        margin-bottom: 0.6rem;
        display: block;
    }

    /* تنسيق حقول الإدخال والأزرار */
    .stTextInput > div > div > input {
        border-radius: 12px !important;
        border: 1.5px solid #cbd5e1 !important;
        padding: 0.7rem 1rem !important;
        font-size: 1.05rem !important;
        background-color: #fcfdfb !important;
        transition: all 0.2s ease;
    }

    .stTextInput > div > div > input:focus {
        border-color: #064e3b !important;
        box-shadow: 0 0 0 3px rgba(6, 78, 59, 0.12) !important;
    }

    .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #064e3b 0%, #0d6e52 100%) !important;
        color: #ffffff !important;
        border: 1px solid #d4af37 !important;
        border-radius: 12px !important;
        padding: 0.62rem 1.2rem !important;
        font-weight: 800 !important;
        font-size: 1.02rem !important;
        box-shadow: 0 6px 16px rgba(6, 78, 59, 0.2) !important;
        transition: transform 0.15s ease, box-shadow 0.15s ease !important;
    }

    .stButton > button[kind="primary"]:hover {
        transform: translateY(-1px);
        box-shadow: 0 8px 20px rgba(6, 78, 59, 0.3) !important;
    }

    .stButton > button[kind="secondary"] {
        background-color: #ffffff !important;
        color: #064e3b !important;
        border: 1px solid #d1dfd8 !important;
        border-radius: 12px !important;
        font-weight: 700 !important;
        transition: all 0.15s ease !important;
    }

    .stButton > button[kind="secondary"]:hover {
        border-color: #c59b27 !important;
        background-color: #fbf9f2 !important;
        color: #042f2e !important;
    }

    /* إطار الآية القرآنية بالخط المصحفي */
    .quran-banner {
        background: linear-gradient(180deg, #fffdf7 0%, #faf5e6 100%);
        border: 1.5px solid #d4af37;
        border-radius: 16px;
        padding: 1.4rem 1.8rem;
        margin-bottom: 1.2rem;
        text-align: center;
        box-shadow: 0 6px 20px rgba(197, 155, 39, 0.1);
    }

    .quran-verse-text {
        font-family: 'Amiri', serif !important;
        font-size: 1.75rem;
        font-weight: 700;
        color: #042f2e;
        line-height: 2.2;
        margin: 0;
        text-align: center;
    }

    .quran-meta {
        display: inline-block;
        margin-top: 0.5rem;
        background: #064e3b;
        color: #f7e396;
        padding: 3px 14px;
        border-radius: 999px;
        font-size: 0.85rem;
        font-weight: 700;
    }

    /* بطاقات عرض التفسير */
    .tafsir-card {
        background-color: #ffffff;
        border: 1px solid #e2e8e4;
        border-right: 5px solid #064e3b;
        border-radius: 16px;
        padding: 1.6rem 1.8rem;
        line-height: 2.0;
        font-size: 1.08rem;
        color: #1e293b;
        box-shadow: 0 8px 24px -6px rgba(0, 0, 0, 0.05);
        margin-top: 0.5rem;
    }

    /* التبويبات الاحترافية */
    .stTabs [data-baseweb="tab-list"] {
        gap: 10px;
        direction: rtl;
        background: #eef3f0;
        padding: 6px;
        border-radius: 14px;
    }

    .stTabs [data-baseweb="tab"] {
        background-color: transparent;
        border-radius: 10px;
        padding: 10px 20px;
        font-weight: 800;
        color: #334155;
        border: none !important;
    }

    .stTabs [aria-selected="true"] {
        background: linear-gradient(135deg, #064e3b 0%, #0d6e52 100%) !important;
        color: #ffffff !important;
        box-shadow: 0 4px 12px rgba(6, 78, 59, 0.2);
    }

    /* بطاقات المزايا في الصفحة الرئيسية */
    .feature-box {
        background: #ffffff;
        border: 1px solid #e5ece8;
        border-top: 4px solid #c59b27;
        border-radius: 16px;
        padding: 1.3rem 1.4rem;
        height: 100%;
        box-shadow: 0 6px 18px rgba(0, 0, 0, 0.03);
    }

    .feature-box h4 {
        color: #064e3b;
        font-weight: 800;
        margin: 0 0 0.45rem 0;
        font-size: 1.1rem;
    }

    .feature-box p {
        color: #475569;
        font-size: 0.95rem;
        margin: 0;
        line-height: 1.65;
    }

    /* الشريط الجانبي */
    section[data-testid="stSidebar"] {
        background-color: #f6f9f7;
        border-left: 1px solid #dfe8e3;
        direction: rtl;
        text-align: right;
    }

    .sidebar-brand {
        background: linear-gradient(135deg, #042f2e 0%, #064e3b 100%);
        border: 1px solid rgba(212, 175, 55, 0.5);
        border-radius: 16px;
        padding: 1.1rem;
        text-align: center;
        color: white;
        margin-bottom: 1.1rem;
    }

    .sidebar-brand h3 {
        color: #f7e396;
        margin: 0.4rem 0 0.1rem 0;
        font-weight: 900;
        font-size: 1.35rem;
    }

    .sidebar-brand p {
        color: #d1fae5;
        margin: 0;
        font-size: 0.82rem;
    }

    /* التذييل الأكاديمي المطلوب في الأسفل */
    .custom-footer {
        margin-top: 3.2rem;
        padding: 1.35rem 1.5rem;
        background: linear-gradient(135deg, #042f2e 0%, #064e3b 100%);
        border: 1px solid rgba(212, 175, 55, 0.55);
        border-radius: 16px;
        text-align: center;
        box-shadow: 0 10px 25px -8px rgba(4, 47, 46, 0.25);
    }

    .custom-footer-label {
        color: #d1fae5;
        font-size: 0.95rem;
        font-weight: 600;
        margin: 0 0 0.3rem 0;
    }

    .custom-footer-author {
        color: #f7e396;
        font-size: 1.18rem;
        font-weight: 800;
        letter-spacing: 0.6px;
        margin: 0;
        direction: ltr;
        display: inline-block;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def get_api_key() -> str:
    try:
        if "GEMINI_API_KEY" in st.secrets:
            return st.secrets["GEMINI_API_KEY"]
    except Exception:
        pass
    return os.getenv("GEMINI_API_KEY", "")


def run_async(coro):
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            with concurrent.futures.ThreadPoolExecutor() as pool:
                return pool.submit(asyncio.run, coro).result()
    except RuntimeError:
        pass
    return asyncio.run(coro)


async def query_tafsir_mcp(api_key: str, prompt: str, system_instruction: str) -> str:
    client = genai.Client(api_key=api_key)
    async with streamablehttp_client(TAFSIR_MCP_URL) as (read_stream, write_stream, _):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            response = await client.aio.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    tools=[session],
                    temperature=0.2,
                ),
            )
            return response.text or "لم يتم العثور على نتيجة مطابقة، يرجى إعادة صياغة البحث."


def fetch_structured_tafsir(api_key: str, query: str, tafsir_book: str) -> str:
    system_instruction = (
        "أنت باحث علمي متخصص في علوم القرآن والتفسير الموثق. "
        "يجب عليك دائماً استدعاء أدوات خادم Tafsir MCP المتاحة لجلب نص الآيات القرآنية بالتشكيل والتفسير الصحيح قبل الإجابة، "
        "والالتزام التام بالنصوص المسترجعة دون أي تأليف أو هلوسة.\n"
        "أخرج إجابتك مقسمة إلى 5 أجزاء دقيقة مفصولة بالرمز ===SPLIT=== فقط وبدون أي مقدمات خارج الأقسام:\n"
        "الجزء الأول: نص الآية أو الآيات بالتشكيل الكامل فقط (بدون أقواس مزخرفة).\n"
        "===SPLIT===\n"
        "الجزء الثاني: اسم السورة ورقم الآية واسم مصدر التفسير المعتمد (مثال: سورة البقرة - آية 255 | التفسير الميسر).\n"
        "===SPLIT===\n"
        "الجزء الثالث: التفسير الواضح والوافي للآية بأسلوب عربي رصين وميسّر ومنسق في فقرات أو نقاط واضحة.\n"
        "===SPLIT===\n"
        "الجزء الرابع: معاني المفردات والكلمات القرآنية الغريبة أو الدقيقة في الآية بشكل نقطي مرتب.\n"
        "===SPLIT===\n"
        "الجزء الخامس: أسباب النزول (إن وُجدت في المصادر المعتمدة) مع أبرز الفوائد التربوية واللطائف البيانية والمقارنة الموجزة بين المفسرين."
    )
    user_prompt = (
        f"ابحث في مصادر التفسير الموثقة عن: ({query}).\n"
        f"التفسير المطلوب التركيز عليه: {tafsir_book}.\n"
        "التزم بتقسيم المخرجات إلى 5 أجزاء مفصولة بـ ===SPLIT===."
    )
    return run_async(query_tafsir_mcp(api_key, user_prompt, system_instruction))


def fetch_followup_answer(api_key: str, original_query: str, previous_result: str, question: str) -> str:
    system_instruction = (
        "أنت مساعد تفسير قرآني موثق متصل بخادم Tafsir MCP. "
        "استخدم أدوات Tafsir MCP عند الحاجة للتحقق من أي آية أو قول مفسر، وأجب باللغة العربية بأسلوب علمي واضح ومختصر."
    )
    user_prompt = (
        f"موضوع البحث الحالي: {original_query}\n"
        f"ملخص النتيجة السابقة:\n{previous_result[:1600]}\n\n"
        f"سؤال المتابعة: {question}"
    )
    return run_async(query_tafsir_mcp(api_key, user_prompt, system_instruction))


# تهيئة حالة الجلسة
if "last_query" not in st.session_state:
    st.session_state.last_query = ""
if "last_result" not in st.session_state:
    st.session_state.last_result = ""
if "followup_messages" not in st.session_state:
    st.session_state.followup_messages = []
if "trigger_query" not in st.session_state:
    st.session_state.trigger_query = ""

# ================= الشريط الجانبي =================
with st.sidebar:
    st.markdown(
        f"""
        <div class="sidebar-brand">
            {SIDEBAR_LOGO_SVG}
            <h3>مُيَسِّر</h3>
            <p>مساعد التفسير القرآني التفاعلي</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("#### 📚 مصدر التفسير المعتمد")
    tafsir_choice = st.selectbox(
        "اختر كتاب التفسير:",
        [
            "التفسير الميسر",
            "تفسير ابن كثير",
            "تفسير السعدي",
            "تفسير الطبري",
            "تفسير البغوي",
            "مقارنة شاملة بين أشهر المفسرين",
        ],
        label_visibility="collapsed",
    )

    st.markdown("---")
    st.markdown("#### ⚡ أمثلة سريعة للعرض الفوري")
    quick_examples = [
        ("🌟 آية الكرسي", "آية الكرسي (سورة البقرة: 255)"),
        ("🕌 سورة الإخلاص", "تفسير سورة الإخلاص كاملة"),
        ("🌿 آية السكينة والتوكل", "ومن يتوكل على الله فهو حسبه"),
        ("⏳ سورة العصر (مقارنة)", "تفسير سورة العصر ومقارنة أقوال المفسرين"),
    ]
    for label, prompt_val in quick_examples:
        if st.button(label, use_container_width=True):
            st.session_state.trigger_query = prompt_val

    st.markdown("---")
    stored_key = get_api_key()
    if stored_key:
        api_key = stored_key
        st.markdown(
            """
            <div style="background:#e8f5ee;border:1px solid #b7dec9;border-radius:12px;padding:10px 12px;color:#064e3b;font-size:0.88rem;font-weight:700;">
                🟢 الخادم الذكي مفعّل ومتصل
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        api_key = st.text_input("🔑 مفتاح Gemini API:", type="password")

# ================= الترويسة والشعار =================
st.markdown(
    f"""
    <div class="hero-container">
        <div class="hero-flex">
            <div>{LOGO_SVG}</div>
            <div>
                <div class="hero-badge">
                    <span class="live-dot"></span>
                    متصل مباشرة بخادم Tafsir MCP الموثق
                </div>
                <h1 class="hero-title">مُيَسِّر <span>| Muyassir</span></h1>
                <p class="hero-subtitle">
                    منصة ذكية لاستكشاف معاني القرآن الكريم وتفسيره الموثق، وتحليل المفردات وأسباب النزول، مع إمكانية الحوار العلمي التفاعلي حول الآيات.
                </p>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ================= شريط البحث الرئيسي =================
st.markdown('<div class="search-wrapper">', unsafe_allow_html=True)
st.markdown('<span class="search-label">🔎 ابحث باسم السورة ورقم الآية، أو اكتب جزءاً من آية أو موضوعاً قرآنياً:</span>', unsafe_allow_html=True)

col_input, col_btn = st.columns([5, 1.15])
with col_input:
    user_query = st.text_input(
        "حقل البحث",
        placeholder="مثال: البقرة 255، سورة الملك آية 1-5، أو آيات الصبر والفرج...",
        label_visibility="collapsed",
    )
with col_btn:
    search_btn = st.button("✨ فسّر الآية", type="primary", use_container_width=True)
st.markdown("</div>", unsafe_allow_html=True)

# تحديد الاستعلام النشط
active_query = ""
if search_btn and user_query.strip():
    active_query = user_query.strip()
elif st.session_state.trigger_query:
    active_query = st.session_state.trigger_query
    st.session_state.trigger_query = ""

if active_query:
    if not api_key:
        st.warning("⚠️ يرجى إضافة مفتاح `GEMINI_API_KEY` في إعدادات الاستضافة أو في الشريط الجانبي.")
    else:
        with st.spinner(f"جاري استخراج التفسير الموثق من خادم Tafsir MCP لـ «{active_query}»..."):
            try:
                raw_output = fetch_structured_tafsir(api_key, active_query, tafsir_choice)
                st.session_state.last_query = active_query
                st.session_state.last_result = raw_output
                st.session_state.followup_messages = []
            except Exception as e:
                st.error(f"تعذر إتمام الاتصال بخادم التفسير: {e}")

# ================= عرض النتائج أو بطاقات الترحيب =================
if st.session_state.last_result:
    parts = [p.strip() for p in st.session_state.last_result.split("===SPLIT===")]

    if len(parts) >= 3:
        verse_text = re.sub(r"[﴿﴾]", "", parts[0]).strip()
        verse_meta = parts[1]
        tafsir_body = parts[2]
        vocab_body = parts[3] if len(parts) > 3 and parts[3] else "تظهر معاني المفردات ضمن الشرح التفصيلي في التبويب الأول."
        benefits_body = parts[4] if len(parts) > 4 and parts[4] else "يمكنك طرح أي سؤال تفصيلي حول أسباب النزول والمقارنة في المحادثة أدناه."
    else:
        verse_text = st.session_state.last_query
        verse_meta = tafsir_choice
        tafsir_body = st.session_state.last_result
        vocab_body = "يمكنك الاستفسار عن معاني المفردات في المحادثة التفاعلية أدناه."
        benefits_body = "يمكنك الاستفسار عن الفوائد وأسباب النزول في المحادثة التفاعلية أدناه."

    # بطاقة الآية بالخط المصحفي
    st.markdown(
        f"""
        <div class="quran-banner">
            <p class="quran-verse-text">﴿ {verse_text} ﴾</p>
            <span class="quran-meta">📖 {verse_meta}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # التبويبات المنظمة
    tab1, tab2, tab3 = st.tabs(
        ["📖 التفسير الموثق", "🔤 معاني المفردات", "💡 أسباب النزول والفوائد"]
    )

    with tab1:
        st.markdown(f'<div class="tafsir-card">{tafsir_body}</div>', unsafe_allow_html=True)

    with tab2:
        st.markdown(f'<div class="tafsir-card">{vocab_body}</div>', unsafe_allow_html=True)

    with tab3:
        st.markdown(f'<div class="tafsir-card">{benefits_body}</div>', unsafe_allow_html=True)

    # قسم الحوار التفاعلي للمتابعة
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("#### 💬 المساعد التفاعلي لمتابعة البحث والمقارنة")

    for msg in st.session_state.followup_messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    followup = st.chat_input("اسأل سؤالاً إضافياً حول الآية (مثال: قارن بين تفسير ابن كثير والسعدي هنا)...")
    if followup:
        st.session_state.followup_messages.append({"role": "user", "content": followup})
        with st.chat_message("user"):
            st.markdown(followup)

        with st.chat_message("assistant"):
            with st.spinner("جاري الرجوع إلى مصادر التفسير..."):
                try:
                    reply = fetch_followup_answer(
                        api_key,
                        st.session_state.last_query,
                        st.session_state.last_result,
                        followup,
                    )
                    st.markdown(reply)
                    st.session_state.followup_messages.append({"role": "assistant", "content": reply})
                except Exception as e:
                    st.error(f"حدث خطأ أثناء معالجة السؤال: {e}")
else:
    # بطاقات تعريفية أنيقة قبل بدء البحث
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(
            """
            <div class="feature-box">
                <h4>📚 مصادر تفسير معتمدة</h4>
                <p>يستمد التطبيق إجاباته مباشرة من أمهات كتب التفسير الموثوقة عبر بروتوكول <strong>Tafsir MCP</strong> دون أي اجتهاد غير موثق.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            """
            <div class="feature-box">
                <h4>🧩 عرض علمي منظّم</h4>
                <p>يقسّم النتيجة تلقائياً إلى نص الآية بالرسم الواضح، التفسير الميسر، معاني المفردات، وأسباب النزول والفوائد.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            """
            <div class="feature-box">
                <h4>💬 حوار ومقارنة فورية</h4>
                <p>يتيح لك طرح أسئلة متابعة تفاعلية ومقارنة أقوال المفسرين في أي آية بضغطة زر واحدة.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

# ================= التذييل الأكاديمي المطلوب =================
st.markdown(
    """
    <div class="custom-footer">
        <p class="custom-footer-label">أنشئ بواسطة</p>
        <p class="custom-footer-author">Salim Mubarak - 445006425</p>
    </div>
    """,
    unsafe_allow_html=True,
)
