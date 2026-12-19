import asyncio
import base64
import concurrent.futures
import hashlib
import html
import io
import json
import os
import re
import time
import urllib.parse
import urllib.request
import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv
from google import genai
from google.genai import types
from mcp import ClientSession

# mcp 1.x: streamablehttp_client — mcp 2.x: streamable_http_client (نفس الوظيفة)
try:
    from mcp.client.streamable_http import streamablehttp_client
except ImportError:
    from mcp.client.streamable_http import streamable_http_client as streamablehttp_client

load_dotenv()

TAFSIR_MCP_URL = "https://mcp.tafsir.net/mcp"
TIMINGS = {}   # يُملأ أثناء الطلب ويُعرض للمستخدم لتشخيص البطء

page_icon = "logo.png" if os.path.exists("logo.png") else "🕌"

st.set_page_config(
    page_title="مُيَسِّر | Muyassir - Interactive Quran Tafsir",
    page_icon=page_icon,
    layout="wide",
    initial_sidebar_state="expanded",
)

# ================= قاموس اللغات والترجمة =================
LANGUAGES = {
    "ar": {
        "name": "العربية",
        "dir": "rtl",
        "align": "right",
        "tts_lang": "ar-SA",
        "ai_lang_name": "اللغة العربية",
        "brand_title": "مُيَسِّر",
        "brand_sub": "منصة التفسير والنطق التفاعلي",
        "hero_badge": "متصل مباشرة بخادم Tafsir MCP الموثق",
        "hero_sub": "منصة ذكية ميسّرة لاستكشاف تفسير القرآن الكريم الموثق ومعاني مفرداته، مع شات تفاعلي للتفسير والنطق الصحيح، وتسهيلات بصرية متكاملة.",
        "a11y_bar_title": "👁️ إعدادات اللغة والرؤية (لكبار السن وبُعد وقُصر النظر)",
        "settings_btn": "⚙️ الإعدادات والرؤية",
        "font_label": "🔠 حجم الخط",
        "menu_label": "القائمة",
        "share_btn": "🔗 شارك الموقع",
        "feedback_title": "⭐ قيّم التطبيق",
        "feedback_desc": "رأيك يساعدنا على التحسين، والاستبيان لا يستغرق أكثر من دقيقتين.",
        "feedback_btn": "📝 افتح استبيان التقييم",
        "share_title": "شارك مُيَسِّر مع أحبابك",
        "share_desc": "انشر الخير: أرسل رابط المنصة لأهلك وأصدقائك لينتفعوا بتفسير القرآن الكريم الموثّق.",
        "share_copy": "📋 نسخ الرابط",
        "share_copied": "✅ تم النسخ",
        "share_native": "📤 مشاركة",
        "share_text": "مُيَسِّر — منصة ذكية لتفسير القرآن الكريم الموثّق ومعاني المفردات والنطق والتجويد:",
        "share_mail": "البريد",
        "share_qr": "امسح الرمز للفتح",
        "lang_label": "🌐 لغة الواجهة والشرح:",
        "vision_label": "👓 نمط الرؤية المريح:",
        "vision_modes": {
            "standard": "🎨 قياسي",
            "seniors": "👴 كبار السن وبُعد النظر (خط كبير)",
            "high_contrast": "◐ تباين عالي جداً",
            "dark_comfort": "🌙 ليلي مريح لقُصر النظر",
        },
        "spacing_label": "↕️ تباعد الأسطر:",
        "spacing_options": {"1.95": "عادي", "2.25": "مريح", "2.6": "واسع جداً"},
        "zoom_in": "🔍+ تكبير الخط",
        "zoom_out": "🔍- تصغير الخط",
        "zoom_reset": "↺ 100%",
        "mode_cards": "📖 بطاقات التفسير المنظّم",
        "mode_chat": "💬 شات التفسير والنطق والتجويد",
        "sidebar_book": "📚 مصدر التفسير المعتمد",
        "books": [
            "التفسير الميسر",
            "تفسير ابن كثير",
            "تفسير السعدي",
            "تفسير الطبري",
            "تفسير البغوي",
            "مقارنة شاملة بين أشهر المفسرين",
        ],
        "sidebar_examples": "⚡ أمثلة سريعة للتفسير",
        "examples": [
            ("🌟 آية الكرسي", "آية الكرسي (سورة البقرة: 255)"),
            ("🕌 سورة الإخلاص", "تفسير سورة الإخلاص كاملة"),
            ("🌿 آية السكينة والتوكل", "ومن يتوكل على الله فهو حسبه"),
            ("⏳ سورة العصر (مقارنة)", "تفسير سورة العصر ومقارنة أقوال المفسرين"),
        ],
        "sidebar_chat_ex": "🎙️ أمثلة للشات (التفسير والنطق)",
        "chat_examples": [
            ("🗣️ نطق كلمة (تَأْمَنَّا)", "كيف تُنطق كلمة (تَأْمَنَّا) في سورة يوسف وما حكمها؟"),
            ("📖 تجويد سورة الفاتحة", "اشرح أحكام التجويد وطريقة النطق الصحيح لأول ثلاث آيات من سورة الفاتحة."),
            ("💡 الفرق بين التفسير والتأويل", "ما الفرق بين التفسير والتأويل في علوم القرآن؟"),
        ],
        "server_ok": "🟢 الخادم الذكي مفعّل ومتصل",
        "api_label": "🔑 مفتاح Gemini API:",
        "search_label": "🔎 اختر السورة ثم اكتب رقم الآية (أو مدى مثل 1-5):",
        "search_ph": "مثال: 255 أو 1-5 (تُقبل الأرقام العربية والإنجليزية)",
        "surah_lbl": "السورة",
        "verse_lbl": "رقم الآية",
        "err_nan": "⚠️ اكتب رقماً صحيحاً للآية، أو مدى مثل 1-5.",
        "err_range": "⚠️ هذه السورة فيها {n} آية فقط، اكتب رقماً بين 1 و {n}.",
        "err_many": "⚠️ الحد الأقصى {m} آية في الطلب الواحد. لتفسير جزء محدد اسأل الشات الذكي.",
        "err_need": "⚠️ هذه السورة طويلة، اكتب رقم الآية أو مدى مثل 1-5.",
        "chat_hint": "💬 تريد تفسير كلمة أو جزء معيّن من الآية؟ اسأل الشات الذكي:",
        "chat_hint_btn": "💬 افتح الشات الذكي",
        "search_btn": "✨ فسّر الآية",
        "spinner_tafsir": "جاري استخراج التفسير الموثق من خادم Tafsir MCP...",
        "tab_tafsir": "📖 التفسير الموثق",
        "tab_vocab": "🔤 معاني المفردات",
        "tab_benefits": "💡 أسباب النزول والفوائد",
        "tab_copy": "📋 نسخ سريع",
        "download_btn": "📥 تحميل (TXT)",
        "ask_chat_btn": "💬 اسأل عن تفسيرها أو نطقها",
        "copy_hint": "اضغط على أيقونة النسخ في الزاوية العلوية للصندوق لنسخ التفسير الكامل:",
        "listen_label": "🔊 الاستماع الصوتي للتفسير (مناسب لكبار السن وضعاف البصر):",
        "play_audio": "▶️ استمع للتفسير",
        "stop_audio": "⏹️ إيقاف الصوت",
        "src_title": "📜 النص الأصلي كما رجع من خادم Tafsir MCP (دون تعديل)",
        "src_book": "المصدر المختار:",
        "ai_label": "🤖 الشرح والمفردات والفوائد أدناه كتبها الذكاء الاصطناعي اعتماداً على النص المسترجع؛ هي شرح وليست تفسيراً ولا فتوى. النص الأصلي موجود في الصندوق أعلاه.",
        "recite_label": "🎙️ تلاوة الآية بصوت الشيخ محمد أيوب",
        "recite_fail": "تعذّر تحميل التلاوة حالياً، حاول مرة أخرى.",
        "feat1_t": "📚 مصادر تفسير معتمدة",
        "feat1_d": "يستمد التطبيق إجاباته مباشرة من أمهات كتب التفسير الموثوقة عبر بروتوكول Tafsir MCP دون أي اجتهاد غير موثق.",
        "feat2_t": "👁️ تصميم مريح للنظر",
        "feat2_d": "يدعم أنماطاً مخصصة لكبار السن والمصابين ببُعد وقُصر النظر مع تكبير الخط وتباعد الأسطر والاستماع الصوتي.",
        "feat3_t": "🎙️ شات التفسير والنطق",
        "feat3_d": "مساعد حواري متخصص للإجابة عن أي سؤال في تفسير الآيات أو طريقة نطق الكلمات القرآنية وأحكام التجويد.",
        "chat_box_t": "💬 المساعد الذكي للتفسير والنطق والتجويد",
        "chat_box_d": "اسأل أي سؤال يتعلق بتفسير القرآن الكريم أو طريقة النطق الصحيح للكلمات القرآنية والتشكيل وأحكام التجويد.",
        "clear_chat": "🗑️ مسح المحادثة",
        "chat_ph": "اكتب سؤالك هنا في حدود التفسير أو نطق الآيات والتجويد...",
        "spinner_chat": "جاري البحث في مصادر التفسير والتلاوة...",
        "footer_label": "أنشئ بواسطة",
    },
    "en": {
        "name": "English",
        "dir": "ltr",
        "align": "left",
        "tts_lang": "en-US",
        "ai_lang_name": "English",
        "brand_title": "Muyassir",
        "brand_sub": "Interactive Quran Tafsir & Pronunciation",
        "hero_badge": "Connected directly to verified Tafsir MCP Server",
        "hero_sub": "An accessible AI platform to explore authentic Quranic Tafsir, word meanings, and correct pronunciation/Tajweed, designed for all ages and vision needs.",
        "a11y_bar_title": "👁️ Language & Vision Accessibility (Seniors, Farsighted & Nearsighted)",
        "settings_btn": "⚙️ Settings & Vision",
        "font_label": "🔠 Text size",
        "menu_label": "Menu",
        "share_btn": "🔗 Share site",
        "feedback_title": "⭐ Rate the app",
        "feedback_desc": "Your feedback helps us improve. The survey takes about two minutes.",
        "feedback_btn": "📝 Open the survey",
        "share_title": "Share Muyassir with your loved ones",
        "share_desc": "Spread the benefit: send the link to family and friends to explore authentic Quran Tafsir.",
        "share_copy": "📋 Copy link",
        "share_copied": "✅ Copied",
        "share_native": "📤 Share",
        "share_text": "Muyassir — an AI platform for authentic Quran Tafsir, word meanings, pronunciation and Tajweed:",
        "share_mail": "Email",
        "share_qr": "Scan to open",
        "lang_label": "🌐 Language:",
        "vision_label": "👓 Vision Comfort Mode:",
        "vision_modes": {
            "standard": "🎨 Standard",
            "seniors": "👴 Seniors & Farsighted (Extra Large)",
            "high_contrast": "◐ High Contrast",
            "dark_comfort": "🌙 Night Comfort (Nearsighted)",
        },
        "spacing_label": "↕️ Line Spacing:",
        "spacing_options": {"1.95": "Normal", "2.25": "Relaxed", "2.6": "Extra Wide"},
        "zoom_in": "🔍+ Larger Text",
        "zoom_out": "🔍- Smaller Text",
        "zoom_reset": "↺ 100%",
        "mode_cards": "📖 Structured Tafsir Cards",
        "mode_chat": "💬 Tafsir & Pronunciation Chat",
        "sidebar_book": "📚 Preferred Tafsir Source",
        "books": [
            "Al-Tafsir Al-Muyassar",
            "Tafsir Ibn Kathir",
            "Tafsir Al-Sa'di",
            "Tafsir Al-Tabari",
            "Tafsir Al-Baghawi",
            "Comprehensive Comparison of Scholars",
        ],
        "sidebar_examples": "⚡ Quick Tafsir Examples",
        "examples": [
            ("🌟 Ayat Al-Kursi", "Ayat Al-Kursi (Al-Baqarah: 255)"),
            ("🕌 Surah Al-Ikhlas", "Tafsir of Surah Al-Ikhlas"),
            ("🌿 Verse of Trust (Tawakkul)", "Whoever relies upon Allah – then He is sufficient for him"),
            ("⏳ Surah Al-Asr (Comparison)", "Tafsir of Surah Al-Asr comparing scholars"),
        ],
        "sidebar_chat_ex": "🎙️ Quick Chat Examples",
        "chat_examples": [
            ("🗣️ Pronouncing (تَأْمَنَّا)", "How is the Quranic word (تَأْمَنَّا) in Surah Yusuf pronounced and what is its Tajweed rule?"),
            ("📖 Tajweed of Al-Fatihah", "Explain the pronunciation and Tajweed rules of the first three verses of Surah Al-Fatihah."),
            ("💡 Tafsir vs. Ta'wil", "What is the difference between Tafsir and Ta'wil in Quranic sciences?"),
        ],
        "server_ok": "🟢 AI Server Active & Connected",
        "api_label": "🔑 Gemini API Key:",
        "search_label": "🔎 Pick a Surah, then type the verse number (or a range like 1-5):",
        "search_ph": "Example: 255 or 1-5 (Arabic or English digits)",
        "surah_lbl": "Surah",
        "verse_lbl": "Verse number",
        "err_nan": "⚠️ Enter a valid verse number or a range like 1-5.",
        "err_range": "⚠️ This Surah has only {n} verses. Enter a number between 1 and {n}.",
        "err_many": "⚠️ Maximum {m} verses per request. To explain a specific part, ask the smart chat.",
        "err_need": "⚠️ This Surah is long. Enter a verse number or a range like 1-5.",
        "chat_hint": "💬 Want a specific word or part explained? Ask the smart chat:",
        "chat_hint_btn": "💬 Open smart chat",
        "search_btn": "✨ Explain Verse",
        "spinner_tafsir": "Fetching authentic Tafsir from Tafsir MCP server...",
        "tab_tafsir": "📖 Authentic Tafsir",
        "tab_vocab": "🔤 Word Meanings",
        "tab_benefits": "💡 Revelation & Benefits",
        "tab_copy": "📋 Quick Copy",
        "download_btn": "📥 Download (TXT)",
        "ask_chat_btn": "💬 Ask About Tafsir or Pronunciation",
        "copy_hint": "Click the copy icon in the top corner of the box to copy the full Tafsir:",
        "listen_label": "🔊 Audio Read-Aloud (For Seniors & Low Vision):",
        "play_audio": "▶️ Listen to Tafsir",
        "stop_audio": "⏹️ Stop Audio",
        "src_title": "📜 Original text exactly as returned by the Tafsir MCP server (unaltered)",
        "src_book": "Selected source:",
        "ai_label": "🤖 The explanation, vocabulary and lessons below were written by AI from the retrieved text. They are an explanation, not tafsir and not a fatwa. The original text is in the box above.",
        "recite_label": "🎙️ Verse recitation by Sheikh Muhammad Ayyoub",
        "recite_fail": "Could not load the recitation right now. Please try again.",
        "feat1_t": "📚 Verified Tafsir Sources",
        "feat1_d": "Retrieves explanations directly from classical authentic Tafsir books via Tafsir MCP without hallucination.",
        "feat2_t": "👁️ Vision-Friendly Interface",
        "feat2_d": "Tailored presets for seniors, farsightedness, and nearsightedness with wide font scaling, line spacing, and audio playback.",
        "feat3_t": "🎙️ Tafsir & Pronunciation Chat",
        "feat3_d": "Dedicated interactive assistant for Quranic explanation, Arabic diacritics pronunciation, and Tajweed rules.",
        "chat_box_t": "💬 AI Assistant for Tafsir, Pronunciation & Tajweed",
        "chat_box_d": "Ask any question about Quranic Tafsir, exact Arabic pronunciation, vowel marks, or Tajweed rules.",
        "clear_chat": "🗑️ Clear Chat",
        "chat_ph": "Ask your question about Quran Tafsir or verse pronunciation...",
        "spinner_chat": "Consulting Tafsir and Tajweed sources...",
        "footer_label": "Created by",
    },
    "ur": {
        "name": "اردو",
        "dir": "rtl",
        "align": "right",
        "tts_lang": "ur-PK",
        "ai_lang_name": "Urdu (اردو)",
        "brand_title": "مُيَسِّر",
        "brand_sub": "قرآنی تفسیر اور تلفظ کا انٹرایکٹو پلیٹ فارم",
        "hero_badge": "مستند Tafsir MCP سرور سے براہ راست منسلک",
        "hero_sub": "قرآن کریم کی مستند تفسیر، الفاظ کے معانی، اور درست تلفظ و تجوید سیکھنے کے لیے ایک آسان اور بزرگوں کے لیے موزوں پلیٹ فارم۔",
        "a11y_bar_title": "👁️ زبان اور بصارت کی ترتیبات (بزرگوں اور نظر کی کمزوری کے لیے)",
        "settings_btn": "⚙️ ترتیبات اور بصارت",
        "font_label": "🔠 فونٹ کا سائز",
        "menu_label": "مینو",
        "share_btn": "🔗 سائٹ شیئر کریں",
        "feedback_title": "⭐ ایپ کی رائے دیں",
        "feedback_desc": "آپ کی رائے بہتری میں مدد کرتی ہے، سروے میں دو منٹ لگتے ہیں۔",
        "feedback_btn": "📝 سروے کھولیں",
        "share_title": "مُیَسِّر اپنے پیاروں کے ساتھ شیئر کریں",
        "share_desc": "خیر پھیلائیں: لنک اہلِ خانہ اور دوستوں کو بھیجیں تاکہ وہ مستند تفسیرِ قرآن سے فائدہ اٹھائیں۔",
        "share_copy": "📋 لنک کاپی کریں",
        "share_copied": "✅ کاپی ہو گیا",
        "share_native": "📤 شیئر",
        "share_text": "مُیَسِّر — مستند تفسیرِ قرآن، الفاظ کے معانی، تلفظ اور تجوید کا ذہین پلیٹ فارم:",
        "share_mail": "ای میل",
        "share_qr": "کھولنے کے لیے اسکین کریں",
        "lang_label": "🌐 زبان منتخب کریں:",
        "vision_label": "👓 بصارت کا آرام دہ موڈ:",
        "vision_modes": {
            "standard": "🎨 معیاری",
            "seniors": "👴 بزرگ اور دور کی نظر (بڑا فونٹ)",
            "high_contrast": "◐ ہائی کنٹراسٹ",
            "dark_comfort": "🌙 نائٹ موڈ (قریب کی نظر)",
        },
        "spacing_label": "↕️ سطروں کا فاصلہ:",
        "spacing_options": {"1.95": "عام", "2.25": "آرام دہ", "2.6": "زیادہ کشادہ"},
        "zoom_in": "🔍+ فونٹ بڑا کریں",
        "zoom_out": "🔍- فونٹ چھوٹا کریں",
        "zoom_reset": "↺ 100%",
        "mode_cards": "📖 منظم تفسیر کارڈز",
        "mode_chat": "💬 تفسیر اور تلفظ چیٹ",
        "sidebar_book": "📚 مستند کتابِ تفسیر",
        "books": [
            "التفسير الميسر",
            "تفسير ابن كثير",
            "تفسير السعدي",
            "تفسير الطبري",
            "تفسير البغوي",
            "مفسرین کی آراء کا جامع تقابل",
        ],
        "sidebar_examples": "⚡ فوری مثالیں",
        "examples": [
            ("🌟 آیت الکرسی", "آية الكرسي (سورة البقرة: 255)"),
            ("🕌 سورۃ الاخلاص", "تفسير سورة الإخلاص كاملة"),
            ("🌿 توکل کی آیت", "ومن يتوكل على الله فهو حسبه"),
            ("⏳ سورۃ العصر", "تفسير سورة العصر ومقارنة أقوال المفسرين"),
        ],
        "sidebar_chat_ex": "🎙️ چیٹ کی مثالیں",
        "chat_examples": [
            ("🗣️ لفظ (تَأْمَنَّا) کا تلفظ", "سورہ یوسف میں لفظ (تَأْمَنَّا) کیسے پڑھا جاتا ہے اور اس کا تجویدی حکم کیا ہے؟"),
            ("📖 سورۃ الفاتحہ کی تجوید", "سورۃ الفاتحہ کی پہلی تین آیات کا درست تلفظ اور تجوید بیان کریں۔"),
            ("💡 تفسیر اور تاویل میں فرق", "علومِ قرآن میں تفسیر اور تاویل کے درمیان کیا فرق ہے؟"),
        ],
        "server_ok": "🟢 سرور فعال اور منسلک ہے",
        "api_label": "🔑 Gemini API کلید:",
        "search_label": "🔎 سورت منتخب کریں، پھر آیت نمبر (یا 1-5 جیسی حد) لکھیں:",
        "search_ph": "مثال: 255 یا 1-5 (عربی یا انگریزی ہندسے)",
        "surah_lbl": "سورت",
        "verse_lbl": "آیت نمبر",
        "err_nan": "⚠️ درست آیت نمبر یا 1-5 جیسی حد لکھیں۔",
        "err_range": "⚠️ اس سورت میں صرف {n} آیات ہیں، 1 سے {n} کے درمیان نمبر لکھیں۔",
        "err_many": "⚠️ ایک درخواست میں زیادہ سے زیادہ {m} آیات۔ کسی خاص حصے کی تفسیر کے لیے اسمارٹ چیٹ سے پوچھیں۔",
        "err_need": "⚠️ یہ سورت لمبی ہے، آیت نمبر یا 1-5 جیسی حد لکھیں۔",
        "chat_hint": "💬 کسی خاص لفظ یا حصے کی تفسیر چاہیے؟ اسمارٹ چیٹ سے پوچھیں:",
        "chat_hint_btn": "💬 اسمارٹ چیٹ کھولیں",
        "search_btn": "✨ تفسیر دیکھیں",
        "spinner_tafsir": "مستند تفسیر حاصل کی جا رہی ہے...",
        "tab_tafsir": "📖 مستند تفسیر",
        "tab_vocab": "🔤 الفاظ کے معانی",
        "tab_benefits": "💡 شانِ نزول اور فوائد",
        "tab_copy": "📋 فوری کاپی",
        "download_btn": "📥 ڈاؤن لوڈ (TXT)",
        "ask_chat_btn": "💬 تفسیر یا تلفظ پوچھیں",
        "copy_hint": "مکمل تفسیر کاپی کرنے کے لیے باکس کے اوپری کونے میں کاپی آئیکن دبائیں:",
        "listen_label": "🔊 آڈیو سماعت (بزرگوں اور کمزور بصارت کے لیے):",
        "play_audio": "▶️ تفسیر سنیں",
        "stop_audio": "⏹️ آواز بند کریں",
        "src_title": "📜 Tafsir MCP سرور سے آیا ہوا اصل متن (بغیر تبدیلی)",
        "src_book": "منتخب ماخذ:",
        "ai_label": "🤖 نیچے کی وضاحت، الفاظ اور فوائد مصنوعی ذہانت نے حاصل شدہ متن کی بنیاد پر لکھے ہیں؛ یہ وضاحت ہے، تفسیر یا فتویٰ نہیں۔ اصل متن اوپر والے خانے میں ہے۔",
        "recite_label": "🎙️ شیخ محمد ایوب کی تلاوت",
        "recite_fail": "تلاوت ابھی لوڈ نہیں ہو سکی، دوبارہ کوشش کریں۔",
        "feat1_t": "📚 مستند تفسیری مصادر",
        "feat1_d": "Tafsir MCP پروٹوکول کے ذریعے براہ راست معتبر کتبِ تفسیر سے مستند معلومات فراہم کرتا ہے۔",
        "feat2_t": "👁️ آنکھوں کے لیے آرام دہ ڈیزائن",
        "feat2_d": "بزرگوں اور دور یا قریب کی نظر کے مسائل رکھنے والوں کے لیے بڑے فونٹ اور آڈیو کی سہولت۔",
        "feat3_t": "🎙️ تفسیر اور تلفظ چیٹ",
        "feat3_d": "آیات کی تفسیر، اعراب اور تجوید کے قواعد جاننے کے لیے خصوصی AI معاون۔",
        "chat_box_t": "💬 تفسیر، تلفظ اور تجوید کا ذہین معاون",
        "chat_box_d": "قرآن کریم کی تفسیر یا عربی الفاظ کے درست تلفظ اور تجوید کے بارے میں کوئی بھی سوال پوچھیں۔",
        "clear_chat": "🗑️ گفتگو صاف کریں",
        "chat_ph": "تفسیر یا آیات کے تلفظ کے بارے میں سوال لکھیں...",
        "spinner_chat": "تفسیر اور تجوید کے مصادر دیکھے جا رہے ہیں...",
        "footer_label": "تیار کردہ",
    },
    "fr": {
        "name": "Français",
        "dir": "ltr",
        "align": "left",
        "tts_lang": "fr-FR",
        "ai_lang_name": "French (Français)",
        "brand_title": "Muyassir",
        "brand_sub": "Tafsir Interactif & Prononciation du Coran",
        "hero_badge": "Connecté au serveur authentifié Tafsir MCP",
        "hero_sub": "Une plateforme accessible pour explorer le Tafsir authentique du Coran, le sens des mots et la prononciation (Tajwid), adaptée aux seniors et à tous les besoins visuels.",
        "a11y_bar_title": "👁️ Langue et Accessibilité Visuelle (Seniors, Hypermétropie & Myopie)",
        "settings_btn": "⚙️ Réglages & Vision",
        "font_label": "🔠 Taille du texte",
        "menu_label": "Menu",
        "share_btn": "🔗 Partager le site",
        "feedback_title": "⭐ Évaluer l'application",
        "feedback_desc": "Votre avis nous aide à nous améliorer. Le sondage prend environ deux minutes.",
        "feedback_btn": "📝 Ouvrir le sondage",
        "share_title": "Partagez Muyassir avec vos proches",
        "share_desc": "Faites connaître la plateforme à votre famille et vos amis pour découvrir le Tafsir authentique du Coran.",
        "share_copy": "📋 Copier le lien",
        "share_copied": "✅ Copié",
        "share_native": "📤 Partager",
        "share_text": "Muyassir — plateforme IA pour le Tafsir authentique du Coran, le sens des mots, la prononciation et le Tajwid :",
        "share_mail": "E-mail",
        "share_qr": "Scannez pour ouvrir",
        "lang_label": "🌐 Langue :",
        "vision_label": "👓 Mode de Confort Visuel :",
        "vision_modes": {
            "standard": "🎨 Standard",
            "seniors": "👴 Seniors & Hypermétropie (Grand Texte)",
            "high_contrast": "◐ Contraste Élevé",
            "dark_comfort": "🌙 Mode Nuit (Myopie)",
        },
        "spacing_label": "↕️ Interligne :",
        "spacing_options": {"1.95": "Normal", "2.25": "Confort", "2.6": "Très Large"},
        "zoom_in": "🔍+ Agrandir",
        "zoom_out": "🔍- Réduire",
        "zoom_reset": "↺ 100%",
        "mode_cards": "📖 Cartes de Tafsir Structurées",
        "mode_chat": "💬 Chat Tafsir & Prononciation",
        "sidebar_book": "📚 Source de Tafsir",
        "books": [
            "Al-Tafsir Al-Muyassar",
            "Tafsir Ibn Kathir",
            "Tafsir Al-Sa'di",
            "Tafsir Al-Tabari",
            "Tafsir Al-Baghawi",
            "Comparaison des Savants",
        ],
        "sidebar_examples": "⚡ Exemples Rapides",
        "examples": [
            ("🌟 Ayat Al-Kursi", "Ayat Al-Kursi (Al-Baqarah: 255)"),
            ("🕌 Sourate Al-Ikhlas", "Tafsir de la sourate Al-Ikhlas"),
            ("🌿 Verset de la confiance", "Quiconque place sa confiance en Allah, Il lui suffit"),
            ("⏳ Sourate Al-Asr", "Tafsir comparé de la sourate Al-Asr"),
        ],
        "sidebar_chat_ex": "🎙️ Exemples de Chat",
        "chat_examples": [
            ("🗣️ Prononcer (تَأْمَنَّا)", "Comment prononcer le mot coranique (تَأْمَنَّا) dans la sourate Yusuf ?"),
            ("📖 Tajwid d'Al-Fatihah", "Expliquez la prononciation et le Tajwid des 3 premiers versets d'Al-Fatihah."),
            ("💡 Tafsir vs Ta'wil", "Quelle est la différence entre Tafsir et Ta'wil ?"),
        ],
        "server_ok": "🟢 Serveur IA Actif",
        "api_label": "🔑 Clé API Gemini :",
        "search_label": "🔎 Choisissez une sourate, puis saisissez le numéro du verset (ou une plage comme 1-5) :",
        "search_ph": "Exemple : 255 ou 1-5 (chiffres arabes ou occidentaux)",
        "surah_lbl": "Sourate",
        "verse_lbl": "Numéro du verset",
        "err_nan": "⚠️ Saisissez un numéro de verset valide ou une plage comme 1-5.",
        "err_range": "⚠️ Cette sourate ne compte que {n} versets. Saisissez un nombre entre 1 et {n}.",
        "err_many": "⚠️ Maximum {m} versets par demande. Pour expliquer une partie précise, interrogez le chat intelligent.",
        "err_need": "⚠️ Cette sourate est longue. Saisissez un numéro de verset ou une plage comme 1-5.",
        "chat_hint": "💬 Besoin d'un mot ou d'un passage précis ? Demandez au chat intelligent :",
        "chat_hint_btn": "💬 Ouvrir le chat intelligent",
        "search_btn": "✨ Expliquer",
        "spinner_tafsir": "Extraction du Tafsir authentique...",
        "tab_tafsir": "📖 Tafsir Authentique",
        "tab_vocab": "🔤 Vocabulaire",
        "tab_benefits": "💡 Révélation & Leçons",
        "tab_copy": "📋 Copier",
        "download_btn": "📥 Télécharger (TXT)",
        "ask_chat_btn": "💬 Poser une question",
        "copy_hint": "Cliquez sur l'icône de copie en haut à droite du cadre :",
        "listen_label": "🔊 Lecture Audio (Pour Seniors & Malvoyants) :",
        "play_audio": "▶️ Écouter le Tafsir",
        "stop_audio": "⏹️ Arrêter",
        "src_title": "📜 Texte original tel que renvoyé par le serveur Tafsir MCP (non modifié)",
        "src_book": "Source choisie :",
        "ai_label": "🤖 L'explication, le vocabulaire et les leçons ci-dessous ont été écrits par l'IA à partir du texte récupéré. Ce n'est ni un tafsir ni une fatwa. Le texte original est dans le cadre ci-dessus.",
        "recite_label": "🎙️ Récitation du verset par Cheikh Muhammad Ayyoub",
        "recite_fail": "Impossible de charger la récitation pour le moment. Réessayez.",
        "feat1_t": "📚 Sources Authentiques",
        "feat1_d": "Explications tirées directement des ouvrages classiques reconnus via Tafsir MCP.",
        "feat2_t": "👁️ Confort Visuel",
        "feat2_d": "Modes dédiés aux seniors, hypermétropes et myopes avec zoom et lecture vocale.",
        "feat3_t": "🎙️ Chat Tafsir & Tajwid",
        "feat3_d": "Assistant dédié à l'explication des versets et à la prononciation correcte.",
        "chat_box_t": "💬 Assistant IA pour le Tafsir et la Prononciation",
        "chat_box_d": "Posez vos questions sur l'exégèse du Coran ou la prononciation précise des mots arabes.",
        "clear_chat": "🗑️ Effacer",
        "chat_ph": "Posez votre question sur le Tafsir ou la prononciation...",
        "spinner_chat": "Recherche dans les sources...",
        "footer_label": "Créé par",
    },
    "tr": {
        "name": "Türkçe",
        "dir": "ltr",
        "align": "left",
        "tts_lang": "tr-TR",
        "ai_lang_name": "Turkish (Türkçe)",
        "brand_title": "Muyassir",
        "brand_sub": "Etkileşimli Kur'an Tefsiri ve Telaffuz",
        "hero_badge": "Doğrulanmış Tafsir MCP Sunucusuna Bağlı",
        "hero_sub": "Yaşlılar ve görme zorluğu çekenler için özel erişilebilirlik modlarıyla Kur'an tefsiri, kelime anlamları ve doğru telaffuz (Tecvid) platformu.",
        "a11y_bar_title": "👁️ Dil ve Görme Erişilebilirliği (Yaşlılar, Yakın ve Uzak Görme)",
        "settings_btn": "⚙️ Ayarlar ve Görünüm",
        "font_label": "🔠 Yazı boyutu",
        "menu_label": "Menü",
        "share_btn": "🔗 Siteyi paylaş",
        "feedback_title": "⭐ Uygulamayı değerlendirin",
        "feedback_desc": "Geri bildiriminiz gelişmemize yardımcı olur. Anket yaklaşık iki dakika sürer.",
        "feedback_btn": "📝 Anketi aç",
        "share_title": "Muyassir'i sevdiklerinizle paylaşın",
        "share_desc": "Bağlantıyı aile ve arkadaşlarınıza gönderin; güvenilir Kur'an tefsirinden faydalansınlar.",
        "share_copy": "📋 Bağlantıyı kopyala",
        "share_copied": "✅ Kopyalandı",
        "share_native": "📤 Paylaş",
        "share_text": "Muyassir — güvenilir Kur'an tefsiri, kelime anlamları, telaffuz ve tecvid için yapay zeka platformu:",
        "share_mail": "E-posta",
        "share_qr": "Açmak için tarayın",
        "lang_label": "🌐 Dil Seçimi:",
        "vision_label": "👓 Görünüm Modu:",
        "vision_modes": {
            "standard": "🎨 Standart",
            "seniors": "👴 Yaşlılar ve Yakın Görme (Büyük Yazı)",
            "high_contrast": "◐ Yüksek Kontrast",
            "dark_comfort": "🌙 Gece Modu (Uzak Görme)",
        },
        "spacing_label": "↕️ Satır Aralığı:",
        "spacing_options": {"1.95": "Normal", "2.25": "Rahat", "2.6": "Çok Geniş"},
        "zoom_in": "🔍+ Büyüt",
        "zoom_out": "🔍- Küçült",
        "zoom_reset": "↺ 100%",
        "mode_cards": "📖 Düzenli Tefsir Kartları",
        "mode_chat": "💬 Tefsir ve Telaffuz Sohbeti",
        "sidebar_book": "📚 Tefsir Kaynağı",
        "books": [
            "Et-Tefsirü'l-Müyesser",
            "İbn Kesir Tefsiri",
            "Sa'di Tefsiri",
            "Taberi Tefsiri",
            "Begavi Tefsiri",
            "Müfessirlerin Karşılaştırması",
        ],
        "sidebar_examples": "⚡ Hızlı Örnekler",
        "examples": [
            ("🌟 Ayetü'l-Kürsi", "Ayetü'l-Kürsi (Bakara: 255)"),
            ("🕌 İhlas Suresi", "İhlas Suresi Tefsiri"),
            ("🌿 Tevekkül Ayeti", "Kim Allah'a tevekkül ederse O, ona yeter"),
            ("⏳ Asr Suresi", "Asr Suresi karşılaştırmalı tefsiri"),
        ],
        "sidebar_chat_ex": "🎙️ Sohbet Örnekleri",
        "chat_examples": [
            ("🗣️ (تَأْمَنَّا) Telaffuzu", "Yusuf Suresindeki (تَأْمَنَّا) kelimesi nasıl telaffuz edilir?"),
            ("📖 Fatiha Tecvidi", "Fatiha Suresinin ilk üç ayetinin telaffuzunu ve tecvidini açıklayın."),
            ("💡 Tefsir ve Tevil Farkı", "Kur'an ilimlerinde tefsir ve tevil arasındaki fark nedir?"),
        ],
        "server_ok": "🟢 Sunucu Aktif",
        "api_label": "🔑 Gemini API Anahtarı:",
        "search_label": "🔎 Bir sure seçin, sonra ayet numarasını (veya 1-5 gibi bir aralık) yazın:",
        "search_ph": "Örnek: 255 veya 1-5 (Arap veya Latin rakamları)",
        "surah_lbl": "Sure",
        "verse_lbl": "Ayet numarası",
        "err_nan": "⚠️ Geçerli bir ayet numarası veya 1-5 gibi bir aralık yazın.",
        "err_range": "⚠️ Bu surede yalnızca {n} ayet var. 1 ile {n} arasında bir sayı yazın.",
        "err_many": "⚠️ Her istekte en fazla {m} ayet. Belirli bir bölümü sormak için akıllı sohbeti kullanın.",
        "err_need": "⚠️ Bu sure uzun. Ayet numarası veya 1-5 gibi bir aralık yazın.",
        "chat_hint": "💬 Belirli bir kelime veya bölümün tefsirini mi istiyorsunuz? Akıllı sohbete sorun:",
        "chat_hint_btn": "💬 Akıllı sohbeti aç",
        "search_btn": "✨ Tefsir Et",
        "spinner_tafsir": "Tefsir kaynaklarından getiriliyor...",
        "tab_tafsir": "📖 Güvenilir Tefsir",
        "tab_vocab": "🔤 Kelime Anlamları",
        "tab_benefits": "💡 Nüzul Sebebi ve Hikmetler",
        "tab_copy": "📋 Hızlı Kopyala",
        "download_btn": "📥 İndir (TXT)",
        "ask_chat_btn": "💬 Tefsir veya Telaffuz Sor",
        "copy_hint": "Tam metni kopyalamak için kutunun sağ üst köşesindeki simgeye tıklayın:",
        "listen_label": "🔊 Sesli Dinleme (Yaşlılar ve Görme Zorluğu İçin):",
        "play_audio": "▶️ Tefsiri Dinle",
        "stop_audio": "⏹️ Durdur",
        "src_title": "📜 Tafsir MCP sunucusundan gelen özgün metin (değiştirilmemiş)",
        "src_book": "Seçilen kaynak:",
        "ai_label": "🤖 Aşağıdaki açıklama, kelimeler ve dersler, alınan metne dayanarak yapay zekâ tarafından yazıldı. Bu bir açıklamadır; tefsir ya da fetva değildir. Özgün metin yukarıdaki kutudadır.",
        "recite_label": "🎙️ Şeyh Muhammed Eyyub'dan âyet tilaveti",
        "recite_fail": "Tilavet şu anda yüklenemedi, lütfen tekrar deneyin.",
        "feat1_t": "📚 Güvenilir Kaynaklar",
        "feat1_d": "Tafsir MCP protokolü ile doğrudan klasik tefsir eserlerinden bilgi sunar.",
        "feat2_t": "👁️ Göz Dostu Tasarım",
        "feat2_d": "Yaşlılar, hipermetrop ve miyop kullanıcılar için büyük yazı ve sesli okuma desteği.",
        "feat3_t": "🎙️ Tefsir ve Telaffuz Sohbeti",
        "feat3_d": "Ayet tefsiri, harekeler ve tecvid kuralları için özel yapay zeka asistanı.",
        "chat_box_t": "💬 Tefsir, Telaffuz ve Tecvid Asistanı",
        "chat_box_d": "Kur'an tefsiri veya kelimelerin doğru telaffuzu ve tecvid kuralları hakkında soru sorun.",
        "clear_chat": "🗑️ Sohbeti Temizle",
        "chat_ph": "Tefsir veya ayet telaffuzu hakkında sorunuzu yazın...",
        "spinner_chat": "Kaynaklar inceleniyor...",
        "footer_label": "Oluşturan",
    },
    "id": {
        "name": "Bahasa Indonesia",
        "dir": "ltr",
        "align": "left",
        "tts_lang": "id-ID",
        "ai_lang_name": "Indonesian (Bahasa Indonesia)",
        "brand_title": "Muyassir",
        "brand_sub": "Tafsir Interaktif & Pelafalan Al-Qur'an",
        "hero_badge": "Terhubung langsung ke Server Tafsir MCP",
        "hero_sub": "Platform cerdas untuk mempelajari tafsir Al-Qur'an, arti kosakata, dan cara baca (Tajwid) yang ramah bagi lansia serta penderita rabun jauh maupun rabun dekat.",
        "a11y_bar_title": "👁️ Bahasa & Aksesibilitas Penglihatan (Lansia, Rabun Jauh & Rabun Dekat)",
        "settings_btn": "⚙️ Pengaturan & Penglihatan",
        "font_label": "🔠 Ukuran huruf",
        "menu_label": "Menu",
        "share_btn": "🔗 Bagikan situs",
        "feedback_title": "⭐ Beri penilaian",
        "feedback_desc": "Masukan Anda membantu kami berkembang. Survei hanya sekitar dua menit.",
        "feedback_btn": "📝 Buka survei",
        "share_title": "Bagikan Muyassir kepada orang tercinta",
        "share_desc": "Kirim tautan ke keluarga dan teman agar mereka dapat mempelajari tafsir Al-Qur'an yang tepercaya.",
        "share_copy": "📋 Salin tautan",
        "share_copied": "✅ Tersalin",
        "share_native": "📤 Bagikan",
        "share_text": "Muyassir — platform AI untuk tafsir Al-Qur'an tepercaya, arti kosakata, pelafalan, dan tajwid:",
        "share_mail": "Email",
        "share_qr": "Pindai untuk membuka",
        "lang_label": "🌐 Bahasa:",
        "vision_label": "👓 Mode Kenyamanan Mata:",
        "vision_modes": {
            "standard": "🎨 Standar",
            "seniors": "👴 Lansia & Rabun Dekat (Huruf Besar)",
            "high_contrast": "◐ Kontras Tinggi",
            "dark_comfort": "🌙 Mode Malam (Rabun Jauh)",
        },
        "spacing_label": "↕️ Spasi Baris:",
        "spacing_options": {"1.95": "Normal", "2.25": "Nyaman", "2.6": "Sangat Lebar"},
        "zoom_in": "🔍+ Perbesar",
        "zoom_out": "🔍- Perkecil",
        "zoom_reset": "↺ 100%",
        "mode_cards": "📖 Kartu Tafsir Terstruktur",
        "mode_chat": "💬 Obrolan Tafsir & Pelafalan",
        "sidebar_book": "📚 Kitab Tafsir Utama",
        "books": [
            "Al-Tafsir Al-Muyassar",
            "Tafsir Ibnu Katsir",
            "Tafsir Al-Sa'di",
            "Tafsir Al-Tabari",
            "Tafsir Al-Baghawi",
            "Perbandingan Para Mufassir",
        ],
        "sidebar_examples": "⚡ Contoh Cepat",
        "examples": [
            ("🌟 Ayat Kursi", "Ayat Kursi (Al-Baqarah: 255)"),
            ("🕌 Surah Al-Ikhlas", "Tafsir Surah Al-Ikhlas"),
            ("🌿 Ayat Tawakal", "Barangsiapa bertawakal kepada Allah niscaya Allah akan mencukupkannya"),
            ("⏳ Surah Al-Asr", "Perbandingan tafsir Surah Al-Asr"),
        ],
        "sidebar_chat_ex": "🎙️ Contoh Pertanyaan",
        "chat_examples": [
            ("🗣️ Pelafalan (تَأْمَنَّا)", "Bagaimana cara melafalkan kata (تَأْمَنَّا) dalam Surah Yusuf dan hukum tajwidnya?"),
            ("📖 Tajwid Al-Fatihah", "Jelaskan cara baca dan hukum tajwid 3 ayat pertama Surah Al-Fatihah."),
            ("💡 Tafsir vs Ta'wil", "Apa perbedaan antara Tafsir dan Ta'wil dalam ilmu Al-Qur'an?"),
        ],
        "server_ok": "🟢 Server AI Aktif",
        "api_label": "🔑 Kunci API Gemini:",
        "search_label": "🔎 Pilih surah, lalu ketik nomor ayat (atau rentang seperti 1-5):",
        "search_ph": "Contoh: 255 atau 1-5 (angka Arab atau Latin)",
        "surah_lbl": "Surah",
        "verse_lbl": "Nomor ayat",
        "err_nan": "⚠️ Ketik nomor ayat yang valid atau rentang seperti 1-5.",
        "err_range": "⚠️ Surah ini hanya memiliki {n} ayat. Ketik angka antara 1 dan {n}.",
        "err_many": "⚠️ Maksimal {m} ayat per permintaan. Untuk menafsirkan bagian tertentu, tanyakan ke chat cerdas.",
        "err_need": "⚠️ Surah ini panjang. Ketik nomor ayat atau rentang seperti 1-5.",
        "chat_hint": "💬 Ingin tafsir kata atau bagian tertentu? Tanyakan ke chat cerdas:",
        "chat_hint_btn": "💬 Buka chat cerdas",
        "search_btn": "✨ Tafsirkan",
        "spinner_tafsir": "Mengambil tafsir tepercaya dari Tafsir MCP...",
        "tab_tafsir": "📖 Tafsir Autentik",
        "tab_vocab": "🔤 Arti Kosakata",
        "tab_benefits": "💡 Asbabun Nuzul & Hikmah",
        "tab_copy": "📋 Salin Cepat",
        "download_btn": "📥 Unduh (TXT)",
        "ask_chat_btn": "💬 Tanya Tafsir / Cara Baca",
        "copy_hint": "Klik ikon salin di pojok kanan atas kotak untuk menyalin seluruh tafsir:",
        "listen_label": "🔊 Dengarkan Tafsir (Untuk Lansia & Gangguan Penglihatan):",
        "play_audio": "▶️ Putar Suara",
        "stop_audio": "⏹️ Hentikan",
        "src_title": "📜 Teks asli persis seperti dikembalikan server Tafsir MCP (tanpa diubah)",
        "src_book": "Sumber terpilih:",
        "ai_label": "🤖 Penjelasan, kosakata, dan pelajaran di bawah ditulis oleh AI berdasarkan teks yang diambil. Ini penjelasan, bukan tafsir dan bukan fatwa. Teks asli ada di kotak di atas.",
        "recite_label": "🎙️ Tilawah ayat oleh Syekh Muhammad Ayyub",
        "recite_fail": "Tilawah belum dapat dimuat, silakan coba lagi.",
        "feat1_t": "📚 Sumber Tafsir Tepercaya",
        "feat1_d": "Mengambil penjelasan langsung dari kitab tafsir klasik melalui protokol Tafsir MCP.",
        "feat2_t": "👁️ Ramah Penglihatan & Lansia",
        "feat2_d": "Mode khusus lansia, rabun jauh, dan rabun dekat dengan pembesaran huruf dan pembaca suara.",
        "feat3_t": "🎙️ Obrolan Tafsir & Tajwid",
        "feat3_d": "Asisten interaktif untuk tanya jawab tafsir ayat serta cara pelafalan huruf Arab yang benar.",
        "chat_box_t": "💬 Asisten AI Tafsir, Pelafalan & Tajwid",
        "chat_box_d": "Ajukan pertanyaan seputar tafsir Al-Qur'an atau cara melafalkan ayat dan hukum tajwid.",
        "clear_chat": "🗑️ Hapus Obrolan",
        "chat_ph": "Tulis pertanyaan seputar tafsir atau pelafalan ayat...",
        "spinner_chat": "Mencari referensi tafsir dan tajwid...",
        "footer_label": "Dibuat oleh",
    },
}

# ================= تهيئة متغيرات الجلسة =================
if "ui_lang" not in st.session_state:
    st.session_state.ui_lang = "ar"
if "vision_mode" not in st.session_state:
    st.session_state.vision_mode = "standard"
if "font_scale" not in st.session_state:
    st.session_state.font_scale = 1.0
if "line_spacing" not in st.session_state:
    st.session_state.line_spacing = "2.25"
if "app_mode" not in st.session_state:
    st.session_state.app_mode = "cards"

# ================= بيانات السور (الاسم، الاسم اللاتيني، عدد الآيات) =================
SURAHS = [
    ("الفاتحة", "Al-Fatihah", 7), ("البقرة", "Al-Baqarah", 286), ("آل عمران", "Ali 'Imran", 200),
    ("النساء", "An-Nisa", 176), ("المائدة", "Al-Ma'idah", 120), ("الأنعام", "Al-An'am", 165),
    ("الأعراف", "Al-A'raf", 206), ("الأنفال", "Al-Anfal", 75), ("التوبة", "At-Tawbah", 129),
    ("يونس", "Yunus", 109), ("هود", "Hud", 123), ("يوسف", "Yusuf", 111),
    ("الرعد", "Ar-Ra'd", 43), ("إبراهيم", "Ibrahim", 52), ("الحجر", "Al-Hijr", 99),
    ("النحل", "An-Nahl", 128), ("الإسراء", "Al-Isra", 111), ("الكهف", "Al-Kahf", 110),
    ("مريم", "Maryam", 98), ("طه", "Taha", 135), ("الأنبياء", "Al-Anbiya", 112),
    ("الحج", "Al-Hajj", 78), ("المؤمنون", "Al-Mu'minun", 118), ("النور", "An-Nur", 64),
    ("الفرقان", "Al-Furqan", 77), ("الشعراء", "Ash-Shu'ara", 227), ("النمل", "An-Naml", 93),
    ("القصص", "Al-Qasas", 88), ("العنكبوت", "Al-'Ankabut", 69), ("الروم", "Ar-Rum", 60),
    ("لقمان", "Luqman", 34), ("السجدة", "As-Sajdah", 30), ("الأحزاب", "Al-Ahzab", 73),
    ("سبأ", "Saba", 54), ("فاطر", "Fatir", 45), ("يس", "Ya-Sin", 83),
    ("الصافات", "As-Saffat", 182), ("ص", "Sad", 88), ("الزمر", "Az-Zumar", 75),
    ("غافر", "Ghafir", 85), ("فصلت", "Fussilat", 54), ("الشورى", "Ash-Shura", 53),
    ("الزخرف", "Az-Zukhruf", 89), ("الدخان", "Ad-Dukhan", 59), ("الجاثية", "Al-Jathiyah", 37),
    ("الأحقاف", "Al-Ahqaf", 35), ("محمد", "Muhammad", 38), ("الفتح", "Al-Fath", 29),
    ("الحجرات", "Al-Hujurat", 18), ("ق", "Qaf", 45), ("الذاريات", "Adh-Dhariyat", 60),
    ("الطور", "At-Tur", 49), ("النجم", "An-Najm", 62), ("القمر", "Al-Qamar", 55),
    ("الرحمن", "Ar-Rahman", 78), ("الواقعة", "Al-Waqi'ah", 96), ("الحديد", "Al-Hadid", 29),
    ("المجادلة", "Al-Mujadila", 22), ("الحشر", "Al-Hashr", 24), ("الممتحنة", "Al-Mumtahanah", 13),
    ("الصف", "As-Saff", 14), ("الجمعة", "Al-Jumu'ah", 11), ("المنافقون", "Al-Munafiqun", 11),
    ("التغابن", "At-Taghabun", 18), ("الطلاق", "At-Talaq", 12), ("التحريم", "At-Tahrim", 12),
    ("الملك", "Al-Mulk", 30), ("القلم", "Al-Qalam", 52), ("الحاقة", "Al-Haqqah", 52),
    ("المعارج", "Al-Ma'arij", 44), ("نوح", "Nuh", 28), ("الجن", "Al-Jinn", 28),
    ("المزمل", "Al-Muzzammil", 20), ("المدثر", "Al-Muddaththir", 56), ("القيامة", "Al-Qiyamah", 40),
    ("الإنسان", "Al-Insan", 31), ("المرسلات", "Al-Mursalat", 50), ("النبأ", "An-Naba", 40),
    ("النازعات", "An-Nazi'at", 46), ("عبس", "'Abasa", 42), ("التكوير", "At-Takwir", 29),
    ("الانفطار", "Al-Infitar", 19), ("المطففين", "Al-Mutaffifin", 36), ("الانشقاق", "Al-Inshiqaq", 25),
    ("البروج", "Al-Buruj", 22), ("الطارق", "At-Tariq", 17), ("الأعلى", "Al-A'la", 19),
    ("الغاشية", "Al-Ghashiyah", 26), ("الفجر", "Al-Fajr", 30), ("البلد", "Al-Balad", 20),
    ("الشمس", "Ash-Shams", 15), ("الليل", "Al-Layl", 21), ("الضحى", "Ad-Duha", 11),
    ("الشرح", "Ash-Sharh", 8), ("التين", "At-Tin", 8), ("العلق", "Al-'Alaq", 19),
    ("القدر", "Al-Qadr", 5), ("البينة", "Al-Bayyinah", 8), ("الزلزلة", "Az-Zalzalah", 8),
    ("العاديات", "Al-'Adiyat", 11), ("القارعة", "Al-Qari'ah", 11), ("التكاثر", "At-Takathur", 8),
    ("العصر", "Al-'Asr", 3), ("الهمزة", "Al-Humazah", 9), ("الفيل", "Al-Fil", 5),
    ("قريش", "Quraysh", 4), ("الماعون", "Al-Ma'un", 7), ("الكوثر", "Al-Kawthar", 3),
    ("الكافرون", "Al-Kafirun", 6), ("النصر", "An-Nasr", 3), ("المسد", "Al-Masad", 5),
    ("الإخلاص", "Al-Ikhlas", 4), ("الفلق", "Al-Falaq", 5), ("الناس", "An-Nas", 6),
]
assert len(SURAHS) == 114 and sum(x[2] for x in SURAHS) == 6236

# الأمثلة السريعة: (رقم السورة، من آية، إلى آية، تعليمات إضافية). الترتيب يطابق T["examples"].
EXAMPLE_REFS = [
    (2, 255, 255, ""),
    (112, 1, 4, ""),
    (65, 3, 3, ""),
    (103, 1, 3, " Compare the views of the major mufassirs."),
]
MAX_VERSE_SPAN = 10
_DIGIT_MAP = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def normalize_digits(text: str) -> str:
    """يحوّل الأرقام العربية-الهندية والفارسية إلى أرقام إنجليزية، ويوحّد رموز الشرطة."""
    out = (text or "").translate(_DIGIT_MAP)
    for dash in ("–", "—", "ـ", "−", "~", "،"):
        out = out.replace(dash, "-" if dash != "،" else " ")
    return out.strip()


def parse_verse_input(raw: str, ayah_count: int):
    """يرجع (الحالة، من، إلى). الحالات: ok / nan / range / many / need."""
    txt = normalize_digits(raw)
    if not txt:
        if ayah_count <= MAX_VERSE_SPAN:
            return "ok", 1, ayah_count
        return "need", 0, 0
    m = re.fullmatch(r"(\d{1,3})(?:\s*(?:-|to|إلى|الى)\s*(\d{1,3}))?", txt, flags=re.IGNORECASE)
    if not m:
        return "nan", 0, 0
    a = int(m.group(1)); b = int(m.group(2)) if m.group(2) else a
    if a < 1 or b < 1 or b < a:
        return "nan", 0, 0
    if a > ayah_count or b > ayah_count:
        return "range", a, b
    if b - a + 1 > MAX_VERSE_SPAN:
        return "many", a, b
    return "ok", a, b


def build_query(idx: int, a: int, b: int, extra: str = "") -> str:
    ar_name, translit, count = SURAHS[idx]
    n = idx + 1
    rng = f"{a}" if a == b else f"{a}-{b}"
    q_text = f"سورة {ar_name} (Surah {translit}, #{n}) — الآية/الآيات {rng} (Quran {n}:{rng})"
    if a == 1 and b == count:
        q_text += " — the whole Surah"
    return q_text + extra


def surah_label(idx: int) -> str:
    ar_name, translit, _ = SURAHS[idx]
    if st.session_state.get("ui_lang", "ar") == "ar":
        return f"{idx + 1}. {ar_name}"
    return f"{idx + 1}. {ar_name} — {translit}"


# حالة حقول البحث تُحفظ دائماً حتى عند التنقل بين الوضعين
for _k, _d in (("sel_surah", 1), ("verse_in", "")):
    st.session_state[_k] = st.session_state.get(_k, _d)

if "last_query" not in st.session_state:
    st.session_state.last_query = ""
if "last_result" not in st.session_state:
    st.session_state.last_result = ""
if "trigger_query" not in st.session_state:
    st.session_state.trigger_query = ""
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "pending_chat_prompt" not in st.session_state:
    st.session_state.pending_chat_prompt = ""

# القيم الافتراضية لحجم الخط وتباعد الأسطر لكل نمط رؤية
VISION_PRESETS = {
    "standard": (1.0, "2.25"),
    "seniors": (1.35, "2.6"),
    "high_contrast": (1.25, "2.25"),
    "dark_comfort": (1.0, "2.25"),
}


# ================= دوال الاستدعاء (callbacks) لعناصر التحكم =================
def on_lang_change():
    st.session_state.ui_lang = st.session_state.w_lang


def on_vision_change():
    mode = st.session_state.w_vision
    st.session_state.vision_mode = mode
    st.session_state.font_scale, st.session_state.line_spacing = VISION_PRESETS.get(mode, (1.0, "2.25"))


def on_spacing_change():
    st.session_state.line_spacing = st.session_state.w_spacing


def zoom_in():
    if st.session_state.font_scale < 1.75:
        st.session_state.font_scale = round(st.session_state.font_scale + 0.15, 2)


def zoom_out():
    if st.session_state.font_scale > 0.75:
        st.session_state.font_scale = round(st.session_state.font_scale - 0.15, 2)


def zoom_reset():
    st.session_state.font_scale = 1.0
    st.session_state.vision_mode = "standard"
    st.session_state.line_spacing = "2.25"


def set_mode(mode: str):
    st.session_state.app_mode = mode


def trigger_example(example_idx: int):
    surah_no, a, b, extra = EXAMPLE_REFS[example_idx]
    st.session_state.app_mode = "cards"
    st.session_state.sel_surah = surah_no - 1
    st.session_state.verse_in = f"{a}" if a == b else f"{a}-{b}"
    st.session_state.trigger_query = build_query(surah_no - 1, a, b, extra)
    st.session_state.trigger_ref = (surah_no - 1, a, b, extra)
    st.session_state.close_sidebar = True


def trigger_chat_example(prompt_value: str):
    st.session_state.app_mode = "chat"
    st.session_state.pending_chat_prompt = prompt_value
    st.session_state.close_sidebar = True


def ask_chat_about_verse(prompt_value: str):
    st.session_state.app_mode = "chat"
    st.session_state.pending_chat_prompt = prompt_value


def clear_chat():
    st.session_state.chat_history = []
    st.session_state.pending_chat_prompt = ""


T = LANGUAGES[st.session_state.ui_lang]
dir_attr = T["dir"]
align_attr = T["align"]

# حساب الألوان والأحجام بناءً على نمط الرؤية المختار
v_mode = st.session_state.vision_mode
scale = st.session_state.font_scale
line_h = st.session_state.line_spacing

if v_mode == "high_contrast":
    app_bg = "#FFFFFF"
    app_solid = "#FFFFFF"
    card_bg = "#FFFFFF"
    input_bg = "#FFFFFF"
    mint = "#FFFFFF"
    sidebar_bg = "#F4F4F4"
    text_main = "#000000"
    text_muted = "#111111"
    border_col = "#000000"
    border_w = "2.5px"
    accent_bg = "#000000"
    accent_text = "#FFD700"
    primary = "#000000"
    primary_bg = "#000000"
    on_primary = "#FFD700"
    quran_bg = "#FFFDF0"
    quran_text = "#000000"
    shadow = "none"
elif v_mode == "dark_comfort":
    app_bg = "#0B1220"
    app_solid = "#0B1220"
    card_bg = "#131C31"
    input_bg = "#0F172A"
    mint = "#16243C"
    sidebar_bg = "#0F172A"
    text_main = "#F8FAFC"
    text_muted = "#CBD5E1"
    border_col = "#334155"
    border_w = "1.5px"
    accent_bg = "linear-gradient(135deg, #0A5A46 0%, #0B6E53 100%)"
    accent_text = "#FFE9A8"
    primary = "#0C8466"
    primary_bg = "linear-gradient(135deg, #0A7559 0%, #0C8466 100%)"
    on_primary = "#FFFFFF"
    quran_bg = "#182238"
    quran_text = "#FEF3C7"
    shadow = "0 12px 32px -16px rgba(0, 0, 0, 0.7)"
else:
    app_bg = "radial-gradient(circle at 100% 0%, #e4f4ed 0%, #f6fbf8 45%, #fbfaf6 100%)"
    app_solid = "#F6FBF8"
    card_bg = "#FFFFFF"
    input_bg = "#FFFFFF"
    mint = "#EAF6F1"
    sidebar_bg = "#F1F8F5"
    text_main = "#0F172A"
    text_muted = "#3B4A5A"
    border_col = "#D3E6DD"
    border_w = "1.2px"
    accent_bg = "linear-gradient(135deg, #0A6B52 0%, #0B7658 55%, #0C8466 100%)"
    accent_text = "#FFE9A8"
    primary = "#0C8466"
    primary_bg = "linear-gradient(135deg, #0A7559 0%, #0C8466 100%)"
    on_primary = "#FFFFFF"
    quran_bg = "linear-gradient(180deg, #fffdf7 0%, #faf3de 100%)"
    quran_text = "#0A3D31"
    shadow = "0 14px 34px -18px rgba(15, 23, 42, 0.28)"

senior_like = v_mode in ("seniors", "high_contrast")
btn_pad = "0.8rem 1.2rem" if senior_like else "0.6rem 1.1rem"
btn_min_h = "56px" if senior_like else "48px"
verse_font_rem = round(1.9 * scale, 2)
verse_mobile_rem = round(1.45 * scale, 2)
card_font_rem = round(1.12 * scale, 2)
label_font_rem = round(1.05 * scale, 2)
btn_font_rem = round(1.02 * scale, 2)
head_font_rem = round(1.18 * scale, 2)

# نقش هندسي إسلامي خفيف للترويسة
_pattern_svg = (
    "<svg xmlns='http://www.w3.org/2000/svg' width='64' height='64' viewBox='0 0 64 64'>"
    "<g fill='none' stroke='white' stroke-opacity='0.14' stroke-width='1.2'>"
    "<rect x='14' y='14' width='36' height='36'/>"
    "<rect x='14' y='14' width='36' height='36' transform='rotate(45 32 32)'/>"
    "<circle cx='32' cy='32' r='5'/>"
    "</g></svg>"
)
pattern_uri = "data:image/svg+xml;utf8," + urllib.parse.quote(_pattern_svg)

LOGO_SVG = (
    '<svg width="74" height="74" viewBox="0 0 120 120" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<defs>'
    '<linearGradient id="goldGrad" x1="0%" y1="0%" x2="100%" y2="100%">'
    '<stop offset="0%" stop-color="#F7E396"/>'
    '<stop offset="50%" stop-color="#D4AF37"/>'
    '<stop offset="100%" stop-color="#AA821C"/>'
    '</linearGradient>'
    '<linearGradient id="emeraldGrad" x1="0%" y1="0%" x2="100%" y2="100%">'
    '<stop offset="0%" stop-color="#0D6E52"/>'
    '<stop offset="100%" stop-color="#043927"/>'
    '</linearGradient>'
    '</defs>'
    '<circle cx="60" cy="60" r="56" fill="url(#emeraldGrad)" stroke="url(#goldGrad)" stroke-width="2.5"/>'
    '<rect x="26" y="26" width="68" height="68" rx="8" stroke="url(#goldGrad)" stroke-width="2.5" fill="none"/>'
    '<rect x="26" y="26" width="68" height="68" rx="8" transform="rotate(45 60 60)" stroke="url(#goldGrad)" stroke-width="2.5" fill="rgba(212,175,55,0.08)"/>'
    '<path d="M60 46C53 41 42 41 35 44V74C42 71 53 71 60 76C67 71 78 71 85 74V44C78 41 67 41 60 46Z" fill="#FAF8F2" stroke="url(#goldGrad)" stroke-width="2"/>'
    '<line x1="60" y1="46" x2="60" y2="76" stroke="#C59B27" stroke-width="2"/>'
    '<line x1="41" y1="53" x2="54" y2="54" stroke="#064E3B" stroke-width="1.8" stroke-linecap="round"/>'
    '<line x1="41" y1="60" x2="54" y2="61" stroke="#064E3B" stroke-width="1.8" stroke-linecap="round"/>'
    '<line x1="41" y1="67" x2="51" y2="68" stroke="#C59B27" stroke-width="1.8" stroke-linecap="round"/>'
    '<line x1="66" y1="54" x2="79" y2="53" stroke="#064E3B" stroke-width="1.8" stroke-linecap="round"/>'
    '<line x1="66" y1="61" x2="79" y2="60" stroke="#064E3B" stroke-width="1.8" stroke-linecap="round"/>'
    '<line x1="69" y1="68" x2="79" y2="67" stroke="#C59B27" stroke-width="1.8" stroke-linecap="round"/>'
    '<circle cx="60" cy="33" r="3" fill="#F7E396"/>'
    '</svg>'
)

SIDEBAR_LOGO_SVG = LOGO_SVG.replace('width="74" height="74"', 'width="56" height="56"')
HERO_LOGO_SVG = LOGO_SVG.replace('width="74" height="74"', 'width="72" height="72"')

# ================= CSS الديناميكي للغات وأنماط الرؤية =================
# قالب عادي (غير f-string) تُستبدل فيه الرموز __NAME__ بالقيم المحسوبة أعلاه.
CSS_TEMPLATE = """
@import url('https://fonts.googleapis.com/css2?family=Amiri:wght@400;700&family=Tajawal:wght@400;500;700;800;900&display=swap');

#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
[data-testid="stToolbar"] {visibility: hidden;}
[data-testid="stDecoration"] {display: none;}
[data-testid="stHeader"] {background: transparent;}

/* ---------- الأساس: الاتجاه والخط ---------- */
html {-webkit-text-size-adjust: 100%; scroll-behavior: smooth;}
html, body, .stApp {direction: __DIR__;}
html, body, .stApp, .stApp button, .stApp input, .stApp textarea, [data-baseweb],
.stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp h4 {
    font-family: 'Tajawal', sans-serif !important;
}
[data-testid="stIconMaterial"], .material-icons, .material-symbols-rounded {
    font-family: 'Material Symbols Rounded' !important;
}
.stApp {background: __APP_BG__; color: __TEXT__; font-size: 1.05rem;}
.block-container {
    max-width: 1180px;
    padding-top: 1.2rem;
    padding-bottom: 7rem;
    padding-left: clamp(1rem, 3vw, 2.5rem);
    padding-right: clamp(1rem, 3vw, 2.5rem);
}
.stApp [data-testid="stMarkdownContainer"],
.stApp [data-testid="stWidgetLabel"] p,
.stApp [data-testid="stCaptionContainer"] {
    color: __TEXT__;
    text-align: __ALIGN__;
}
.stApp [data-testid="stWidgetLabel"] p {font-weight: 700; font-size: 1rem;}
.stApp [data-testid="stCaptionContainer"] {color: __MUTED__;}
:focus-visible {outline: 3px solid #F5C451 !important; outline-offset: 2px;}

@keyframes riseIn {from {opacity: 0; transform: translateY(10px);} to {opacity: 1; transform: translateY(0);}}
@keyframes pulseDot {0%, 100% {box-shadow: 0 0 0 0 rgba(52, 211, 153, 0.7);} 50% {box-shadow: 0 0 0 7px rgba(52, 211, 153, 0);}}
@media (prefers-reduced-motion: reduce) {
    * {animation: none !important; transition: none !important; scroll-behavior: auto !important;}
}

/* ---------- الشريط العلوي ---------- */
.st-key-topbar [data-testid="stHorizontalBlock"] {align-items: center; gap: 0.7rem;}
.topbar-brand {display: flex; align-items: center; gap: 0.7rem; min-height: 48px;}
.topbar-title {font-weight: 900; font-size: 1.45rem; color: __TEXT__;}
.topbar-sub {font-weight: 600; font-size: 0.95rem; color: __MUTED__;}

[data-testid="stPopover"] {width: 100%;}
[data-testid="stPopover"] button {
    width: 100%;
    min-height: 48px;
    border-radius: 16px !important;
    border: __BW__ solid __BORDER__ !important;
    background: __CARD__ !important;
    box-shadow: __SHADOW__;
    font-weight: 800 !important;
}
[data-testid="stPopover"] button, [data-testid="stPopover"] button * {color: __TEXT__ !important;}
[data-testid="stPopoverBody"] {
    background: __CARD__ !important;
    border: __BW__ solid __BORDER__;
    border-radius: 16px;
    padding: 1.1rem 1.2rem;
    min-width: min(400px, 92vw);
}
.pop-title {font-weight: 800; font-size: 1rem; color: __MUTED__; margin-bottom: 0.6rem; line-height: 1.7;}
.pop-size {font-weight: 800; color: __TEXT__; margin: 0.3rem 0 0.4rem 0;}

/* ---------- الترويسة ---------- */
.hero-container {
    position: relative;
    overflow: hidden;
    background-image: url("__PATTERN__"), radial-gradient(circle at 8% 0%, rgba(255, 233, 168, 0.30) 0%, rgba(255, 233, 168, 0) 42%), __ACCENT_BG__;
    background-size: 64px 64px, auto, auto;
    background-repeat: repeat, no-repeat, no-repeat;
    border: 1.5px solid rgba(255, 233, 168, 0.85);
    border-radius: 16px;
    padding: clamp(1.1rem, 2.4vw, 1.7rem) clamp(1.1rem, 3vw, 2rem);
    margin: 0.6rem 0 1.1rem 0;
    box-shadow: __SHADOW__;
    animation: riseIn 0.5s ease both;
}
.hero-flex {display: flex; align-items: center; gap: clamp(0.9rem, 2.4vw, 1.5rem);}
.hero-logo {
    flex: 0 0 auto; line-height: 0; padding: 6px; border-radius: 50%;
    background: rgba(255, 255, 255, 0.16);
    box-shadow: 0 0 0 1px rgba(255, 233, 168, 0.6), 0 10px 26px -10px rgba(0, 0, 0, 0.5);
}
.hero-text {flex: 1 1 auto; min-width: 0;}
.hero-badge {
    display: inline-flex; align-items: center; gap: 8px;
    background: rgba(255, 255, 255, 0.18);
    border: 1px solid rgba(255, 255, 255, 0.5);
    color: #FFFFFF;
    padding: 4px 14px; border-radius: 999px;
    font-size: 0.88rem; font-weight: 700;
    margin-bottom: 0.45rem;
}
.live-dot {
    width: 9px; height: 9px; background-color: #34d399; border-radius: 50%;
    display: inline-block; animation: pulseDot 2s infinite;
}
.hero-title {
    color: #FFFFFF; font-size: clamp(1.7rem, 4.2vw, 2.5rem); font-weight: 900;
    line-height: 1.2; margin: 0; padding: 0; text-shadow: 0 2px 10px rgba(0, 0, 0, 0.25);
}
.hero-title span {color: __ACCENT_TEXT__; font-weight: 800; font-size: 0.55em; margin: 0 8px; letter-spacing: 0.5px;}
.hero-subtitle {
    color: #FFFFFF; font-size: clamp(0.95rem, 1.9vw, 1.08rem); margin: 0.45rem 0 0 0;
    line-height: 1.75; max-width: 820px; font-weight: 500; opacity: 0.97;
}

/* ---------- التنقل بين الوضعين ---------- */
.st-key-nav {
    background: __CARD__;
    border: __BW__ solid __BORDER__;
    border-radius: 16px;
    padding: 6px;
    box-shadow: __SHADOW__;
    margin: 0 0 1.1rem 0;
}
.st-key-nav [data-testid="stHorizontalBlock"] {gap: 6px; flex-wrap: nowrap !important;}
.st-key-nav [data-testid="stColumn"], .st-key-nav [data-testid="column"] {min-width: 0 !important;}
.st-key-nav .stButton > button {
    width: 100%; border: none !important; border-radius: 12px !important; box-shadow: none !important;
    min-height: __BTN_MIN_H__; font-weight: 800 !important;
}
.st-key-nav .stButton > button[kind="secondary"],
.st-key-nav .stButton > button[data-testid="stBaseButton-secondary"] {background: transparent !important;}
.st-key-nav .stButton > button[kind="secondary"]:hover,
.st-key-nav .stButton > button[data-testid="stBaseButton-secondary"]:hover {background: __MINT__ !important;}

/* ---------- بطاقات الأقسام ---------- */
.st-key-searchcard, .st-key-actions, .st-key-sharecard, .st-key-feedbackcard {
    background: __CARD__;
    border: __BW__ solid __BORDER__;
    border-radius: 16px;
    padding: 1.2rem 1.35rem;
    box-shadow: __SHADOW__;
    margin-bottom: 1.1rem;
}
.st-key-sharecard {background: linear-gradient(135deg, __MINT__ 0%, __CARD__ 70%); margin-top: 1.6rem;}
.search-label {
    color: __TEXT__; font-weight: 800; font-size: __HEAD_REM__rem;
    margin-bottom: 0.7rem; display: block; line-height: 1.7;
}
.chips-label {color: __MUTED__; font-weight: 700; font-size: 0.95rem; margin: 0.9rem 0 0.4rem 0;}
.st-key-chips .stButton > button {
    min-height: 42px !important; border-radius: 999px !important; font-size: 0.95rem !important;
    padding: 0.35rem 1rem !important; background: __MINT__ !important;
    border: __BW__ solid __BORDER__ !important; box-shadow: none !important;
}
.st-key-chips .stButton > button:hover {border-color: __PRIMARY__ !important;}

/* ---------- حقول الإدخال والقوائم ---------- */
.stTextInput [data-baseweb="input"], .stTextInput [data-baseweb="base-input"] {
    border-radius: 16px !important; background: __INPUT_BG__ !important;
}
.stTextInput [data-baseweb="input"] {border: __BW__ solid __BORDER__ !important; overflow: hidden;}
.stTextInput input {
    min-height: __BTN_MIN_H__; padding: 0.7rem 1rem !important; font-size: __CARD_REM__rem !important;
    color: __TEXT__ !important; background: transparent !important; border: none !important;
}
.stTextInput input::placeholder {color: __MUTED__; opacity: 0.8;}
.stTextInput [data-baseweb="input"]:focus-within {
    border-color: __PRIMARY__ !important; box-shadow: 0 0 0 4px rgba(14, 142, 109, 0.20);
}
[data-baseweb="select"] > div {
    border-radius: 16px !important; border: __BW__ solid __BORDER__ !important;
    background: __INPUT_BG__ !important; min-height: __BTN_MIN_H__;
}
[data-baseweb="select"] div, [data-baseweb="select"] span {color: __TEXT__ !important; font-weight: 600;}
/* إجبار ألوان الحقول مهما كان وضع الجهاز (الوضع الداكن في الجوال كان يسوّد الصناديق) */
html {color-scheme: __COLOR_SCHEME__;}
.stApp [data-baseweb="select"] > div, .stApp [data-baseweb="select"] > div > div,
.stApp [data-baseweb="base-input"], .stApp [data-baseweb="input"], .stApp [data-baseweb="textarea"] {
    background-color: __INPUT_BG__ !important; color: __TEXT__ !important;
}
.stApp input, .stApp textarea {
    background-color: transparent !important; color: __TEXT__ !important;
    -webkit-text-fill-color: __TEXT__ !important; caret-color: __TEXT__;
}
.stApp input::placeholder, .stApp textarea::placeholder {color: __MUTED__ !important; -webkit-text-fill-color: __MUTED__ !important; opacity: 0.85;}
[data-baseweb="select"], [data-baseweb="select"] *:not(svg):not(path), [data-baseweb="input"] *, [data-baseweb="base-input"] * {
    background-color: __INPUT_BG__ !important; color: __TEXT__ !important; -webkit-text-fill-color: __TEXT__ !important;
}
html body .stApp [data-baseweb="select"], html body .stApp [data-baseweb="select"] *:not(svg):not(path),
html body .stApp [data-baseweb="input"], html body .stApp [data-baseweb="input"] *,
html body .stApp [data-baseweb="base-input"], html body .stApp [data-baseweb="base-input"] *,
html body .stApp [data-baseweb="textarea"], html body .stApp [data-baseweb="textarea"] * {
    background-color: __INPUT_BG__ !important; background-image: none !important; filter: none !important;
    color: __TEXT__ !important; -webkit-text-fill-color: __TEXT__ !important;
}
html body .stApp input::placeholder, html body .stApp textarea::placeholder {color: __MUTED__ !important; -webkit-text-fill-color: __MUTED__ !important; opacity: 0.9;}
section[data-testid="stSidebar"] [data-baseweb="select"] > div {border: __BW__ solid __BORDER__ !important; border-radius: 16px !important;}
[data-baseweb="select"] svg {fill: __TEXT__ !important;}
[data-baseweb="popover"] > div, [data-baseweb="popover"] [data-baseweb="menu"] {background-color: __CARD__ !important;}
[data-baseweb="popover"] li, [data-baseweb="popover"] [role="option"] {background-color: transparent !important; color: __TEXT__ !important;}
[data-baseweb="popover"] li:hover, [data-baseweb="popover"] [role="option"]:hover {background-color: __MINT__ !important;}
[data-testid="stChatInput"], [data-testid="stChatInput"] > div, [data-testid="stChatInput"] [data-baseweb="textarea"],
[data-testid="stChatInput"] [data-baseweb="base-input"] {background-color: __INPUT_BG__ !important; color: __TEXT__ !important;}
ul[role="listbox"], [data-baseweb="menu"] {background: __CARD__ !important;}
ul[role="listbox"] li, [data-baseweb="menu"] li {color: __TEXT__ !important;}

/* ---------- الأزرار (لون النص صريح على كل العناصر الداخلية) ---------- */
.stButton > button, .stDownloadButton > button {
    min-height: __BTN_MIN_H__ !important;
    padding: __BTN_PAD__ !important;
    font-size: __BTN_REM__rem !important;
    border-radius: 16px !important;
    font-weight: 800 !important;
    transition: transform 0.14s ease, box-shadow 0.14s ease, filter 0.14s ease;
}
.stButton > button:hover, .stDownloadButton > button:hover {
    transform: translateY(-1px); box-shadow: 0 10px 22px -12px rgba(15, 23, 42, 0.5);
}
.stButton > button[kind="primary"], .stButton > button[data-testid="stBaseButton-primary"] {
    background: __PRIMARY_BG__ !important; border: 1.5px solid #E7C766 !important;
}
.stButton > button[kind="primary"]:hover, .stButton > button[data-testid="stBaseButton-primary"]:hover {filter: brightness(1.08);}
.stButton > button[kind="primary"], .stButton > button[kind="primary"] *,
.stButton > button[data-testid="stBaseButton-primary"], .stButton > button[data-testid="stBaseButton-primary"] * {
    color: __ON_PRIMARY__ !important;
}
.stButton > button[kind="secondary"], .stButton > button[data-testid="stBaseButton-secondary"], .stDownloadButton > button {
    background-color: __CARD__ !important; border: __BW__ solid __BORDER__ !important;
}
.stButton > button[kind="secondary"], .stButton > button[kind="secondary"] *,
.stButton > button[data-testid="stBaseButton-secondary"], .stButton > button[data-testid="stBaseButton-secondary"] *,
.stDownloadButton > button, .stDownloadButton > button * {
    color: __TEXT__ !important;
}

/* زر رابط الاستبيان: ألوان صريحة على الرابط وكل ما بداخله */
.stLinkButton a, .stLinkButton a * {color: __ON_PRIMARY__ !important; text-decoration: none !important; font-weight: 800;}
.stLinkButton a {
    background: __PRIMARY_BG__ !important; border: 1.5px solid #E7C766 !important; border-radius: 16px !important;
    min-height: __BTN_MIN_H__; display: flex; align-items: center; justify-content: center;
}
.stLinkButton a:hover {filter: brightness(1.08);}

/* ---------- لافتة الآية ---------- */
.quran-banner {
    position: relative;
    background: __QURAN_BG__;
    border: 1.5px solid #D4AF37;
    outline: 1px solid rgba(212, 175, 55, 0.45); outline-offset: -8px;
    border-radius: 16px;
    padding: clamp(1.3rem, 3vw, 2rem) clamp(1rem, 3vw, 2rem);
    margin: 0.2rem 0 1.1rem 0;
    text-align: center;
    box-shadow: __SHADOW__;
    animation: riseIn 0.45s ease both;
}
.quran-verse-text {
    font-family: 'Amiri', serif !important; font-size: __VERSE_REM__rem; font-weight: 700;
    color: __QURAN_TEXT__ !important; line-height: __LINE_H__; margin: 0; text-align: center; direction: rtl;
}
.quran-meta {
    display: inline-block; margin-top: 0.8rem; background: __PRIMARY_BG__; color: __ON_PRIMARY__ !important;
    padding: 8px 16px; border-radius: 10px; font-size: 0.98rem; font-weight: 800; line-height: 1.7; max-width: 100%;
}

/* ---------- بطاقات التفسير ---------- */
.tafsir-card {
    background-color: __CARD__;
    border: __BW__ solid __BORDER__;
    border-inline-start: 6px solid __PRIMARY__;
    border-radius: 16px;
    padding: clamp(1.1rem, 2.6vw, 1.7rem) clamp(1.1rem, 2.8vw, 2rem);
    line-height: __LINE_H__;
    font-size: __CARD_REM__rem;
    color: __TEXT__;
    margin-top: 0.6rem;
    box-shadow: __SHADOW__;
    animation: riseIn 0.4s ease both;
}
.tafsir-card table {border-collapse: collapse; width: 100%; display: block; overflow-x: auto;}
.tafsir-card th, .tafsir-card td {border: 1px solid __BORDER__; padding: 6px 10px;}

/* ---------- التبويبات ---------- */
.stTabs [data-baseweb="tab-list"] {
    gap: 6px; direction: __DIR__; background: __CARD__; border: __BW__ solid __BORDER__;
    padding: 6px; border-radius: 16px; flex-wrap: wrap; box-shadow: __SHADOW__;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 12px; padding: 9px 18px; font-weight: 800; font-size: __BTN_REM__rem; color: __TEXT__;
}
.stTabs [data-baseweb="tab"]:hover {background: __MINT__;}
.stTabs [aria-selected="true"], .stTabs [aria-selected="true"] p {
    background: __PRIMARY_BG__ !important; color: __ON_PRIMARY__ !important;
}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {display: none;}

/* ---------- الشات ---------- */
.chat-welcome-box {
    background: __CARD__;
    border: __BW__ solid __BORDER__;
    border-inline-start: 6px solid #D4AF37;
    border-radius: 16px;
    padding: 1.2rem 1.5rem;
    box-shadow: __SHADOW__;
}
.chat-welcome-box .cw-title {color: __TEXT__; font-weight: 800; font-size: __HEAD_REM__rem; margin: 0 0 0.35rem 0;}
.chat-welcome-box .cw-desc {color: __MUTED__; margin: 0; font-size: __LABEL_REM__rem; line-height: __LINE_H__;}
[data-testid="stChatMessage"] {
    background-color: __CARD__;
    border: __BW__ solid __BORDER__;
    border-radius: 16px;
    padding: 1.1rem 1.3rem;
    margin-bottom: 0.85rem;
    font-size: __CARD_REM__rem;
    line-height: __LINE_H__;
    color: __TEXT__;
    box-shadow: __SHADOW__;
}
[data-testid="stBottom"], [data-testid="stBottom"] > div {
    background: __APP_SOLID__ !important; padding-bottom: env(safe-area-inset-bottom);
}
[data-testid="stChatInput"] {
    border-radius: 16px; border: __BW__ solid __BORDER__; background: __INPUT_BG__; box-shadow: __SHADOW__;
}
[data-testid="stChatInput"] textarea {color: __TEXT__ !important; direction: __DIR__; font-size: __CARD_REM__rem;}

/* ---------- بطاقات الميزات ---------- */
.feature-box {
    background: __CARD__;
    border: __BW__ solid __BORDER__;
    border-top: 4px solid #D4AF37;
    border-radius: 16px;
    padding: 1.4rem 1.5rem;
    min-height: 185px;
    box-shadow: __SHADOW__;
    transition: transform 0.18s ease, box-shadow 0.18s ease;
    animation: riseIn 0.5s ease both;
}
.feature-box:hover {transform: translateY(-3px);}
.feature-box .fb-title {color: __TEXT__; font-weight: 800; margin: 0 0 0.55rem 0; font-size: __HEAD_REM__rem; line-height: 1.5;}
.feature-box .fb-desc {color: __MUTED__; font-size: __LABEL_REM__rem; margin: 0; line-height: __LINE_H__;}

/* ---------- بطاقة المشاركة ---------- */
.share-title {color: __TEXT__; font-weight: 900; font-size: calc(__HEAD_REM__rem * 1.1); margin: 0 0 0.3rem 0; line-height: 1.5;}
.share-desc {color: __MUTED__; font-size: __LABEL_REM__rem; margin: 0 0 0.6rem 0; line-height: 1.8; font-weight: 500;}

/* ---------- الشريط الجانبي ---------- */
section[data-testid="stSidebar"] {
    background-color: __SIDEBAR_BG__;
    border-inline-end: __BW__ solid __BORDER__;
    direction: __DIR__;
    text-align: __ALIGN__;
}
.sidebar-brand {
    background-image: url("__PATTERN__"), __ACCENT_BG__;
    background-size: 64px 64px, auto;
    border: 1.5px solid rgba(255, 233, 168, 0.85);
    border-radius: 16px;
    padding: 1.1rem 0.9rem;
    text-align: center;
    margin-bottom: 0.8rem;
}
.sidebar-brand-title {color: __ACCENT_TEXT__; margin: 0.4rem 0 0.1rem 0; font-weight: 900; font-size: 1.5rem; text-align: center;}
.sidebar-brand-sub {color: #FFFFFF; margin: 0; font-size: 0.92rem; text-align: center; font-weight: 600;}
.side-h {color: __TEXT__; font-weight: 800; font-size: 1.02rem; margin: 0.9rem 0 0.5rem 0;}
.side-h.sep {border-top: 1px solid __BORDER__; padding-top: 1rem; margin-top: 1.1rem;}
.side-ok {
    background: #DDF3E9; border: 1px solid #A9DCC2; border-radius: 16px; padding: 10px 12px;
    color: #064E3B !important; font-size: 0.95rem; font-weight: 800;
}
section[data-testid="stSidebar"] .stButton > button {
    justify-content: flex-start; text-align: start; min-height: 46px !important;
    padding: 0.5rem 0.9rem !important; margin-bottom: 2px;
}

/* ---------- التذييل ---------- */
.custom-footer {
    margin-top: 2.2rem; padding: 1.2rem 1.4rem;
    background-image: url("__PATTERN__"), __ACCENT_BG__; background-size: 64px 64px, auto;
    border: 1.5px solid rgba(255, 233, 168, 0.85); border-radius: 16px; text-align: center;
}
.custom-footer-label {color: #FFFFFF; font-size: 1rem; font-weight: 700; margin: 0 0 0.2rem 0; text-align: center;}
.custom-footer-author {
    color: __ACCENT_TEXT__; font-size: 1.2rem; font-weight: 900; letter-spacing: 0.6px; margin: 0;
    direction: ltr; display: inline-block;
}

/* ---------- القائمة الجانبية: حالة مستقلة نتحكم بها بأنفسنا (html.muy-closed) ---------- */
.muy-toggle, .muy-backdrop {display: none;}
html.muy-has-toggle [data-testid="stExpandSidebarButton"],
html.muy-has-toggle [data-testid="stSidebarCollapsedControl"],
html.muy-has-toggle [data-testid="collapsedControl"],
html.muy-has-toggle [data-testid="stSidebarCollapseButton"] {display: none !important;}
[style*="col-resize"], [data-testid*="esiz" i] {display: none !important; width: 0 !important; background: none !important;}
html.muy-has-toggle section[data-testid="stSidebar"] {transform: none !important; visibility: visible !important; margin: 0 !important;}
html.muy-has-toggle.muy-closed section[data-testid="stSidebar"] {display: none !important;}
html.muy-has-toggle .muy-toggle {
    display: flex; align-items: center; justify-content: center;
    position: fixed; top: 10px; inset-inline-start: 12px;
    width: 46px; height: 46px; padding: 0; border-radius: 14px;
    border: 1.5px solid #E7C766; background: __PRIMARY_BG__; color: __ON_PRIMARY__;
    font-family: 'Tajawal', sans-serif; font-size: 1.45rem; font-weight: 800; line-height: 1;
    cursor: pointer; z-index: 1000003; box-shadow: 0 10px 22px -10px rgba(0, 0, 0, 0.55);
    -webkit-tap-highlight-color: transparent;
}
/* كمبيوتر وآيباد: مقبض جانبي عند الإغلاق، وزر ✕ داخل القائمة عند الفتح */
@media (min-width: 769px) {
    html.muy-has-toggle .muy-toggle {
        top: 50%; transform: translateY(-50%); inset-inline-start: 8px; width: 40px; height: 72px; font-size: 1.4rem;
    }
    html.muy-has-toggle .muy-toggle:hover {filter: brightness(1.08);}
    html.muy-has-toggle .muy-toggle.muy-open {
        top: 12px; transform: none; width: 38px; height: 38px; font-size: 1.1rem;
        inset-inline-start: calc(var(--muy-sbw, 336px) - 50px);
    }
}
@media (min-width: 769px) {
    html.muy-has-toggle:not(.muy-closed) section[data-testid="stSidebar"] {min-width: 300px !important; width: 21rem !important;}
}
/* جوال: القائمة درج منزلق فوق المحتوى مع خلفية معتمة */
@media (max-width: 768px) {
    html.muy-has-toggle section[data-testid="stSidebar"] {
        position: fixed !important;
        top: 0 !important; bottom: 0 !important;
        height: 100vh !important; height: 100dvh !important;
        width: min(80vw, 320px) !important; min-width: 0 !important; max-width: none !important;
        z-index: 1000001 !important;
        left: auto !important; right: auto !important;
        inset-inline-start: 0 !important;
        overflow-y: auto !important;
        box-shadow: 0 0 44px rgba(0, 0, 0, 0.38);
    }
    html.muy-has-toggle .muy-toggle.muy-open {inset-inline-start: calc(min(80vw, 320px) + 10px);}
    html.muy-has-toggle .muy-backdrop {
        display: block; position: fixed; inset: 0; z-index: 1000000;
        background: rgba(8, 20, 16, 0.55); backdrop-filter: blur(2px); -webkit-backdrop-filter: blur(2px);
        opacity: 0; pointer-events: none; transition: opacity 0.2s ease;
    }
    html.muy-has-toggle .muy-backdrop.muy-show {opacity: 1; pointer-events: auto;}
}

/* ---------- جهاز لوحي (آيباد) ---------- */
@media (min-width: 769px) and (max-width: 1100px) {
    .block-container {max-width: 100%;}
    .feature-box {min-height: 210px;}
}

/* ---------- جوال ---------- */
@media (max-width: 768px) {
    .block-container {padding-top: 4.2rem; padding-bottom: 7.5rem;}
    .hero-logo svg {width: 52px; height: 52px;}
    .hero-flex {align-items: flex-start;}
    .hero-subtitle {line-height: 1.7;}
    .quran-verse-text {font-size: __VERSE_MOBILE_REM__rem;}
    .topbar-sub {display: none;}
    .st-key-topbar [data-testid="stHorizontalBlock"] {flex-wrap: wrap !important; gap: 0.5rem;}
    .st-key-topbar [data-testid="stColumn"]:first-child, .st-key-topbar [data-testid="column"]:first-child {
        flex: 1 1 100% !important; min-width: 100% !important;
    }
    .st-key-topbar [data-testid="stColumn"]:not(:first-child), .st-key-topbar [data-testid="column"]:not(:first-child) {
        flex: 1 1 calc(50% - 0.5rem) !important; min-width: calc(50% - 0.5rem) !important;
    }
    .stTabs [data-baseweb="tab"] {padding: 8px 12px; font-size: 0.95rem;}
    .feature-box {min-height: 0;}
    .st-key-searchcard, .st-key-actions, .st-key-sharecard, .st-key-feedbackcard {padding: 1rem 1rem;}
}
"""

_css_tokens = {
    "DIR": dir_attr,
    "ALIGN": align_attr,
    "APP_BG": app_bg,
    "APP_SOLID": app_solid,
    "CARD": card_bg,
    "INPUT_BG": input_bg,
    "COLOR_SCHEME": "dark" if v_mode == "dark_comfort" else "light",
    "MINT": mint,
    "SIDEBAR_BG": sidebar_bg,
    "TEXT": text_main,
    "MUTED": text_muted,
    "BORDER": border_col,
    "BW": border_w,
    "ACCENT_BG": accent_bg,
    "ACCENT_TEXT": accent_text,
    "PRIMARY": primary,
    "PRIMARY_BG": primary_bg,
    "ON_PRIMARY": on_primary,
    "QURAN_BG": quran_bg,
    "QURAN_TEXT": quran_text,
    "SHADOW": shadow,
    "PATTERN": pattern_uri,
    "BTN_PAD": btn_pad,
    "BTN_MIN_H": btn_min_h,
    "BTN_REM": btn_font_rem,
    "CARD_REM": card_font_rem,
    "LABEL_REM": label_font_rem,
    "HEAD_REM": head_font_rem,
    "VERSE_REM": verse_font_rem,
    "VERSE_MOBILE_REM": verse_mobile_rem,
    "LINE_H": line_h,
}
_css = CSS_TEMPLATE
for _name, _value in _css_tokens.items():
    _css = _css.replace(f"__{_name}__", str(_value))

st.markdown(f"<style>{_css}</style>", unsafe_allow_html=True)


def get_api_key() -> str:
    try:
        if "GEMINI_API_KEY" in st.secrets:
            return st.secrets["GEMINI_API_KEY"]
    except Exception:
        pass
    return os.getenv("GEMINI_API_KEY", "")


def get_app_url() -> str:
    """رابط الموقع للمشاركة. يُقرأ من APP_URL (secrets أو البيئة)، وإلا يُكتشف تلقائياً من المتصفح."""
    try:
        if "APP_URL" in st.secrets:
            return str(st.secrets["APP_URL"]).strip()
    except Exception:
        pass
    return os.getenv("APP_URL", "").strip()


EVERYAYAH_BASE = "https://everyayah.com/data/Muhammad_Ayyoub_128kbps/"


def ayah_mp3_url(surah_no: int, ayah: int) -> str:
    """رابط ملف تلاوة آية واحدة (الشيخ محمد أيوب) بصيغة 3 أرقام لكل من السورة والآية، مثل 002255.mp3"""
    return f"{EVERYAYAH_BASE}{int(surah_no):03d}{int(ayah):03d}.mp3"


@st.cache_data(show_spinner=False, ttl=60 * 60 * 24, max_entries=300)
def fetch_ayah_mp3(surah_no: int, ayah: int) -> bytes:
    """يجلب ملف MP3 للآية ويحفظه في ذاكرة التخزين المؤقت؛ أي فشل يرفع استثناءً فلا يُخزَّن."""
    req = urllib.request.Request(ayah_mp3_url(surah_no, ayah), headers={"User-Agent": "Muyassir/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = resp.read()
    if not data or len(data) < 1000:
        raise ValueError("empty recitation file")
    return data


def render_recitation_player(ref, label: str, fail_label: str):
    """مشغّل تلاوة الآية أو المدى (surah_no, a, b)؛ الآيات المتعددة تُدمج بالتتابع في ملف واحد."""
    if not ref:
        return
    surah_no, a, b = ref
    st.markdown(f"**{label}**")
    try:
        with st.spinner("…"):
            audio = b"".join(fetch_ayah_mp3(surah_no, n) for n in range(a, b + 1))
        st.audio(audio, format="audio/mp3")
    except Exception:
        if a == b:
            st.audio(ayah_mp3_url(surah_no, a), format="audio/mp3")  # احتياطي: المتصفح يجلب الملف مباشرة
        else:
            st.caption(fail_label)


def readable_source(raw: str):
    """يحوّل ردّ أداة MCP (غالباً JSON) إلى (بيانات وصفية قصيرة، نصوص كاملة) للعرض، بدون أي تغيير في الحروف.
    تُحذف الحقول التقنية (التي تبدأ بـ _ وتعليمات العرض الموجهة للنموذج) والنسخ المكررة."""
    try:
        data = json.loads(raw)
    except Exception:
        return [], [raw.strip()] if raw and raw.strip() else []
    metas, texts, seen = [], [], set()

    def walk(node, key=""):
        if isinstance(node, dict):
            for k, v in node.items():
                if str(k).startswith("_"):
                    continue
                walk(v, str(k))
        elif isinstance(node, list):
            for v in node:
                walk(v, key)
        elif isinstance(node, str):
            val = node.strip()
            if not val or val in seen:
                return
            seen.add(val)
            if len(val) <= 60:
                metas.append(f"{key}: {val}" if key else val)
            else:
                texts.append(val)

    walk(data)
    return metas, texts


SPLIT_RE = re.compile(r"\s*=+\s*SPLIT\s*=+\s*", re.IGNORECASE)


def split_parts(text: str) -> list:
    """يقسّم ناتج النموذج إلى أجزائه مهما اختلف شكل الفاصل (حروف صغيرة، مسافات، عدد علامات =)."""
    return [p.strip() for p in SPLIT_RE.split(text or "")]


def get_feedback_url() -> str:
    """رابط استبيان التقييم (فورم Google). يُقرأ من FEEDBACK_FORM_URL في secrets أو البيئة؛ وإن لم يوجد لا تظهر البطاقة."""
    url = ""
    try:
        if "FEEDBACK_FORM_URL" in st.secrets:
            url = str(st.secrets["FEEDBACK_FORM_URL"]).strip()
    except Exception:
        pass
    url = url or os.getenv("FEEDBACK_FORM_URL", "").strip()
    return url if url.lower().startswith(("https://", "http://")) else ""


def run_async(coro):
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            with concurrent.futures.ThreadPoolExecutor() as pool:
                return pool.submit(asyncio.run, coro).result()
    except RuntimeError:
        pass
    return asyncio.run(coro)


def root_cause(exc: BaseException) -> BaseException:
    """يفك غلاف ExceptionGroup (TaskGroup) ويرجع الخطأ الحقيقي في أعماقه."""
    depth = 0
    while getattr(exc, "exceptions", None) and depth < 12:
        exc = exc.exceptions[0]
        depth += 1
    return exc


def describe_error(exc: BaseException) -> str:
    leaf = root_cause(exc)
    msg = str(leaf).strip() or repr(leaf)
    return f"{type(leaf).__name__}: {msg[:700]}"


_TRANSIENT_NAMES = {
    "ConnectError", "ConnectTimeout", "ReadTimeout", "WriteTimeout", "PoolTimeout", "ReadError",
    "RemoteProtocolError", "TimeoutException", "ServerDisconnectedError", "ClosedResourceError",
}


def _is_transient(exc: BaseException) -> bool:
    leaf = root_cause(exc)
    text = str(leaf)
    return type(leaf).__name__ in _TRANSIENT_NAMES or any(code in text for code in ("502", "503", "504"))


def run_async_retry(coro_factory):
    """يشغّل الاستدعاء، ويعيد المحاولة مرة واحدة فقط عند انقطاع اتصال عابر (مثل إيقاظ الخادم من السكون)."""
    try:
        return run_async(coro_factory())
    except Exception as first_error:
        if not _is_transient(first_error):
            raise
        time.sleep(3)
        return run_async(coro_factory())


# النماذج تتغير بسرعة عند Google، فنجرّب القائمة بالترتيب ونتذكّر أول نموذج يعمل.
# يمكن فرض نموذج معيّن بوضع GEMINI_MODEL في secrets أو في متغيرات البيئة.
DEFAULT_MODELS = ["gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-flash-latest"]


def get_model_pref() -> str:
    try:
        if "GEMINI_MODEL" in st.secrets:
            return str(st.secrets["GEMINI_MODEL"]).strip()
    except Exception:
        pass
    return os.getenv("GEMINI_MODEL", "").strip()


def model_candidates() -> list:
    out = []
    for m in (st.session_state.get("working_model"), get_model_pref(), *DEFAULT_MODELS):
        if m and m not in out:
            out.append(m)
    return _usable(out)


def _is_model_missing(exc: BaseException) -> bool:
    text = str(root_cause(exc))
    return "NOT_FOUND" in text or "no longer available" in text or ("404" in text and "model" in text.lower())


def _is_quota_error(exc: BaseException) -> bool:
    text = str(root_cause(exc))
    return "RESOURCE_EXHAUSTED" in text or ("429" in text and "quota" in text.lower())


def _should_skip_model(exc: BaseException, model: str) -> bool:
    """النموذج غير متاح أو نفدت حصته (الحصة مستقلة لكل نموذج) ⇒ ننتقل للتالي ونتذكّر المستنفد في هذه الجلسة."""
    if _is_quota_error(exc):
        st.session_state.setdefault("exhausted_models", set()).add(model)
        return True
    return _is_model_missing(exc)


def _usable(models: list) -> list:
    dead = st.session_state.get("exhausted_models") or set()
    alive = [m for m in models if m not in dead]
    return alive or models


def run_with_models(make_coro):
    """يجرّب النماذج بالترتيب؛ ينتقل للتالي فقط إذا كان النموذج غير متاح، وأي خطأ آخر يُرفع كما هو."""
    last = None
    for model in model_candidates():
        try:
            result = run_async_retry(lambda: make_coro(model))
            st.session_state.working_model = model
            TIMINGS["model"] = model
            return result
        except Exception as exc:
            if _should_skip_model(exc, model):
                last = exc
                continue
            raise
    raise last


def _thinking_config():
    """تفكير أخفّ لتسريع الرد (مستوى low)، ويُفعَّل فقط إن كانت نسخة المكتبة تقبله حتى لا تفشل النسخ الأقدم."""
    try:
        types.ThinkingConfig(thinking_level="LOW")   # تحقق محلي فقط
        return {"thinking_level": "LOW"}
    except Exception:
        return None


def _gen_config(model: str, system_instruction: str, session, temperature: float) -> dict:
    # قاموس بدل كائن GenerateContentConfig: الكائن يُنسخ (pickle) وجلسة MCP الحيّة تحمل Future غير قابل للنسخ.
    # عائلة Gemini 3 يُنصح فيها بدرجة الحرارة الافتراضية، فلا نضبطها إلا مع الإصدارات 2.x.
    cfg = {"system_instruction": system_instruction, "tools": [session]}
    if model.startswith("gemini-2"):
        cfg["temperature"] = temperature
    else:
        level = _thinking_config()
        if level:
            cfg["thinking_config"] = level
    return cfg


def _record_model_time(seconds: float, response) -> None:
    TIMINGS["model_time"] = round(seconds, 1)
    calls = 0
    try:
        for content in getattr(response, "automatic_function_calling_history", None) or []:
            for part in getattr(content, "parts", None) or []:
                if getattr(part, "function_call", None):
                    calls += 1
    except Exception:
        pass
    TIMINGS["tool_calls"] = calls


def timing_caption() -> str:
    parts = []
    if "mcp_fetch" in TIMINGS:
        parts.append(f"⚡ MCP {TIMINGS['mcp_fetch']}s · Gemini {TIMINGS.get('gen', '?')}s")
    elif "direct" in TIMINGS:
        parts.append(f"⚡ Gemini {TIMINGS['direct']}s (no tools)")
    elif "model_time" in TIMINGS:
        parts.append(f"⏱ MCP {TIMINGS.get('connect', 0)}s · Gemini {TIMINGS['model_time']}s · tools: {TIMINGS.get('tool_calls', 0)}")
    if not parts:
        return ""
    if TIMINGS.get("model"):
        parts.append(TIMINGS["model"])
    if TIMINGS.get("fast_fail"):
        parts.append("↩ fast path failed: " + TIMINGS["fast_fail"])
    return " · ".join(parts)


async def query_tafsir_mcp_single(api_key: str, prompt: str, system_instruction: str, model: str = "gemini-3.6-flash") -> str:
    client = genai.Client(api_key=api_key)
    async with streamablehttp_client(TAFSIR_MCP_URL) as streams:
        read_stream, write_stream = streams[0], streams[1]
        async with ClientSession(read_stream, write_stream) as session:
            _t0 = time.perf_counter()
            await session.initialize()
            TIMINGS["connect"] = round(time.perf_counter() - _t0, 1)
            _t1 = time.perf_counter()
            response = await client.aio.models.generate_content(
                model=model,
                contents=prompt,
                config=_gen_config(model, system_instruction, session, 0.2),
            )
            _record_model_time(time.perf_counter() - _t1, response)
            return response.text or "No matching result found."


async def query_tafsir_mcp_chat(api_key: str, messages: list, system_instruction: str, model: str = "gemini-3.6-flash") -> str:
    client = genai.Client(api_key=api_key)
    contents = []
    for msg in messages:
        role = "user" if msg["role"] == "user" else "model"
        contents.append(
            types.Content(
                role=role,
                parts=[types.Part.from_text(text=msg["content"])],
            )
        )

    async with streamablehttp_client(TAFSIR_MCP_URL) as streams:
        read_stream, write_stream = streams[0], streams[1]
        async with ClientSession(read_stream, write_stream) as session:
            _t0 = time.perf_counter()
            await session.initialize()
            TIMINGS["connect"] = round(time.perf_counter() - _t0, 1)
            _t1 = time.perf_counter()
            response = await client.aio.models.generate_content(
                model=model,
                contents=contents,
                config=_gen_config(model, system_instruction, session, 0.25),
            )
            _record_model_time(time.perf_counter() - _t1, response)
            return response.text or "Please rephrase your question."


def fetch_structured_tafsir(api_key: str, query: str, tafsir_book: str, target_lang: str) -> str:
    system_instruction = (
        "You are an expert Islamic scholar in Quranic sciences and authentic Tafsir. "
        "You MUST always invoke the connected Tafsir MCP server tools to retrieve the exact Quranic verse(s) with full Arabic diacritics (Tashkeel) and authentic Tafsir before answering, with zero fabrication.\n"
        f"CRITICAL LANGUAGE RULE: Write all explanations, metadata, vocabulary definitions, and lessons in ({target_lang}), using clear, simple, well-structured language suitable for elderly readers.\n"
        "Format your output into EXACTLY 5 parts separated ONLY by ===SPLIT=== with no extra text outside:\n"
        "Part 1: The original Quranic verse(s) in Arabic with full Tashkeel ONLY (no decorative brackets).\n"
        "===SPLIT===\n"
        f"Part 2: Surah name, verse number, and Tafsir source name written in ({target_lang}).\n"
        "===SPLIT===\n"
        f"Part 3: Clear, accessible, and authentic Tafsir explanation written in ({target_lang}) in well-spaced paragraphs.\n"
        "===SPLIT===\n"
        f"Part 4: Key Quranic words (in Arabic) followed by their clear meanings in ({target_lang}) as bullet points.\n"
        "===SPLIT===\n"
        f"Part 5: Reasons for revelation (Asbab Al-Nuzul, if documented) and practical spiritual lessons written in ({target_lang}).\n"
        "Never issue a fatwa or a religious legal ruling (halal/haram verdicts, what a person must or must not do). Explain only what the retrieved tafsir says and attribute it to its source; for personal rulings tell the reader to ask a qualified scholar.\n"
        "SPEED RULE: Make ALL the tool calls you need in ONE parallel batch (for example fetch_ayah, fetch_tafsir for the preferred source, and fetch_nuzool_reason together), "
        "never in sequential rounds, and do not call tools that are not needed. Write the final answer right after the results arrive."
    )
    user_prompt = (
        f"Search authentic Tafsir sources for: ({query}).\n"
        f"Preferred Tafsir source: {tafsir_book}.\n"
        f"Output language: {target_lang}.\n"
        "Strictly split the output into 5 parts separated by ===SPLIT===."
    )
    return run_with_models(lambda m: query_tafsir_mcp_single(api_key, user_prompt, system_instruction, m))


def fetch_domain_chat_reply(api_key: str, messages: list, tafsir_book: str, target_lang: str) -> str:
    system_instruction = (
        "You are an AI assistant strictly specialized in ONLY two domains:\n"
        "1. Quranic Tafsir & Sciences (verse explanations, word meanings, reasons for revelation, scholarly comparisons).\n"
        "2. Quranic Pronunciation & Recitation (full Arabic diacritics/Tashkeel, vowel movements, Tajweed rules, articulation points, Qira'at phonetic rules like Imalah, Tashil, Madd, and Wasl).\n\n"
        "STRICT RULES:\n"
        f"- RESPONSE LANGUAGE: Always reply in ({target_lang}) in a clear, patient, easy-to-read structure suitable for seniors and learners, while keeping quoted Quranic words in fully vocalized Arabic script.\n"
        f"- DOMAIN BOUNDARY: If the user asks about anything unrelated to Quranic Tafsir or Quranic pronunciation/Tajweed, politely decline in ({target_lang}) and remind them you only assist with Quran Tafsir and pronunciation.\n"
        f"- VERIFICATION: Use the Tafsir MCP tools (preferred source: {tafsir_book}) ONLY when the answer needs a quoted verse, Tafsir text, or word analysis. "
        "For greetings, thanks, and general questions answer directly WITHOUT calling any tool. When you do need tools, make all the calls in ONE parallel batch.\n"
        "- NO FATWAS: never issue a fatwa or a religious legal ruling (halal/haram verdicts or what someone must do). Explain what the tafsir says, attribute it to its source, and refer personal rulings to a qualified scholar.\n"
        "- PRONUNCIATION GUIDE: When asked how to pronounce a Quranic word or verse, show it with full Tashkeel and break down the pronunciation syllable-by-syllable with clear Tajweed notes."
    )
    return run_with_models(lambda m: query_tafsir_mcp_chat(api_key, messages, system_instruction, m))


# ================= المسار السريع: جلب مباشر من خادم التفسير + ردّ واحد بلا أدوات =================
# بدل أن يدخل Gemini في دورات متتابعة (اطلب أداة ← انتظر ← اطلب أخرى)، نجلب نحن الآية والتفسير مباشرة
# في طلب متوازٍ، ثم نطلب من Gemini صياغة الرد مرة واحدة ببثّ مباشر. أي فشل يعيدنا تلقائياً للمسار القديم.
TAFSIR_IDS = ["moyassar", "katheer", "saadi", "tabary", "baghawy"]
FAST_MODELS = ["gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-flash-latest"]


class FastPathUnavailable(Exception):
    pass


def _schema_types(prop: dict) -> set:
    kinds = set()
    t = prop.get("type")
    if isinstance(t, str):
        kinds.add(t)
    elif isinstance(t, list):
        kinds.update(x for x in t if isinstance(x, str))
    for alt in prop.get("anyOf") or []:
        if isinstance(alt, dict):
            kinds |= _schema_types(alt)
    return kinds


def _coerce(prop: dict, value):
    kinds = _schema_types(prop)
    if isinstance(value, list):
        if "array" in kinds or not kinds:
            return value
        if "string" in kinds:
            return value[0] if len(value) == 1 else ",".join(value)
        return value[0]
    if "integer" in kinds or "number" in kinds:
        return int(value)
    if "string" in kinds:
        return str(value)
    return value


def build_tool_args(schema, surah: int, a: int, b: int, ids=None):
    """يبني معاملات الأداة من مخططها الفعلي على الخادم. يرجع (args, مفتاح_الآية، خاصية_الآية، يدعم_المدى) أو None."""
    props = (schema or {}).get("properties") or {}
    required = set((schema or {}).get("required") or [])
    args, ayah_key, ayah_prop, has_end, has_surah = {}, None, None, False, False
    for name, prop in props.items():
        prop = prop if isinstance(prop, dict) else {}
        n = name.lower()
        value = None
        if any(k in n for k in ("surah", "sura", "chapter")):
            value, has_surah = surah, True
        elif ids is not None and any(k in n for k in ("tafsir", "tafseer", "source", "book")):
            value = ids
        elif n == "to" or any(k in n for k in ("end", "_to", "to_", "until", "last")):
            value, has_end = b, True
        elif n == "from" or any(k in n for k in ("start", "from", "first")):
            value, ayah_key, ayah_prop = a, name, prop
        elif any(k in n for k in ("ayah", "aya", "verse")):
            value, ayah_key, ayah_prop = a, name, prop
        if value is None:
            continue
        args[name] = _coerce(prop, value)
    if not has_surah or ayah_key is None or (required - set(args)):
        return None
    return args, ayah_key, ayah_prop, has_end


def _expand_calls(built, a: int, b: int) -> list:
    args, ayah_key, ayah_prop, has_end = built
    if has_end or a == b:
        return [args]
    calls = []
    for v in range(a, b + 1):
        c = dict(args)
        c[ayah_key] = _coerce(ayah_prop or {}, v)
        calls.append(c)
    return calls


async def collect_from_session(session, surah: int, a: int, b: int, ids: list) -> dict:
    listed = await session.list_tools()
    tools = {t.name: t for t in listed.tools}
    needed = ("fetch_ayah", "fetch_tafsir")
    for name in needed:
        if name not in tools:
            raise FastPathUnavailable(f"tool {name} not found")
    jobs = []
    for name, id_list in (("fetch_ayah", None), ("fetch_tafsir", ids), ("fetch_nuzool_reason", None)):
        if name not in tools:
            continue
        built = build_tool_args(getattr(tools[name], "inputSchema", None), surah, a, b, id_list)
        if built is None:
            if name in needed:
                props = list(((getattr(tools[name], "inputSchema", None) or {}).get("properties") or {}).keys())
                raise FastPathUnavailable(f"cannot map arguments of {name}: {props}")
            continue
        for call_args in _expand_calls(built, a, b):
            jobs.append((name, call_args))

    async def run_one(name, call_args):
        res = await session.call_tool(name, call_args)
        if getattr(res, "isError", False):
            raise FastPathUnavailable(f"{name} returned an error")
        return "\n".join(c.text for c in (res.content or []) if getattr(c, "text", None))

    results = await asyncio.gather(*[run_one(n, c) for n, c in jobs], return_exceptions=True)
    collected = {}
    for (name, _), res in zip(jobs, results):
        if isinstance(res, BaseException):
            if name in needed:
                raise FastPathUnavailable(f"{name}: {describe_error(res)}")
            continue
        collected.setdefault(name, []).append(res)
    texts = {k: "\n".join(v).strip() for k, v in collected.items()}
    if len(texts.get("fetch_ayah", "")) < 5 or len(texts.get("fetch_tafsir", "")) < 20:
        raise FastPathUnavailable("empty tool result")
    return texts


async def mcp_collect(surah: int, a: int, b: int, ids: list) -> dict:
    async with streamablehttp_client(TAFSIR_MCP_URL) as streams:
        async with ClientSession(streams[0], streams[1]) as session:
            await session.initialize()
            return await collect_from_session(session, surah, a, b, ids)


def _cap(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit] + " …"


def build_fast_prompts(query_label: str, texts: dict, tafsir_book: str, target_lang: str, extra: str = ""):
    system_instruction = (
        "You are an expert Islamic scholar in Quranic sciences and authentic Tafsir. "
        "The verse text and Tafsir passages in the user message were retrieved live from the Tafsir MCP server. "
        "Treat them as the ONLY authority: quote the verse exactly as given (with full Arabic Tashkeel), base the explanation strictly on the provided Tafsir text, and never invent content.\n"
        "Never issue a fatwa or a religious legal ruling (halal/haram verdicts, what a person must or must not do). Explain only what the retrieved tafsir says and attribute it to its source; for personal rulings tell the reader to ask a qualified scholar.\n"

        f"CRITICAL LANGUAGE RULE: Write all explanations, metadata, vocabulary definitions, and lessons in ({target_lang}), using clear, simple, well-structured language suitable for elderly readers.\n"
        "Format your output into EXACTLY 5 parts separated ONLY by ===SPLIT=== with no extra text outside:\n"
        "Part 1: The original Quranic verse(s) in Arabic with full Tashkeel ONLY (no decorative brackets).\n"
        "===SPLIT===\n"
        f"Part 2: Surah name, verse number, and Tafsir source name written in ({target_lang}).\n"
        "===SPLIT===\n"
        f"Part 3: Clear, accessible, and authentic Tafsir explanation written in ({target_lang}) in well-spaced paragraphs.\n"
        "===SPLIT===\n"
        f"Part 4: Key Quranic words (in Arabic) followed by their clear meanings in ({target_lang}) as bullet points.\n"
        "===SPLIT===\n"
        f"Part 5: Reasons for revelation (Asbab Al-Nuzul, only if present in the provided data) and practical spiritual lessons written in ({target_lang})."
    )
    nuzool = texts.get("fetch_nuzool_reason", "")
    user_prompt = (
        f"Request: {query_label}\n"
        f"Preferred Tafsir source: {tafsir_book}.\n"
        f"Output language: {target_lang}.{extra}\n\n"
        f"=== VERSE TEXT (fetch_ayah) ===\n{_cap(texts['fetch_ayah'], 4000)}\n\n"
        f"=== TAFSIR (fetch_tafsir) ===\n{_cap(texts['fetch_tafsir'], 16000)}\n\n"
        + (f"=== ASBAB AL-NUZUL (fetch_nuzool_reason) ===\n{_cap(nuzool, 3000)}\n\n" if nuzool else "")
        + "Strictly split the output into 5 parts separated by ===SPLIT===."
    )
    return system_instruction, user_prompt


def stream_gemini(api_key: str, contents, system_instruction: str, on_text=None) -> str:
    """بثّ مباشر (متزامن) من Gemini بلا أدوات. يجرّب النماذج بالترتيب ويتذكّر العامل منها."""
    client = genai.Client(api_key=api_key)
    models = []
    for m in (st.session_state.get("fast_model"), get_model_pref(), *FAST_MODELS):
        if m and m not in models:
            models.append(m)
    last = None
    for model in _usable(models):
        cfg = {"system_instruction": system_instruction}
        if model.startswith("gemini-2"):
            cfg["temperature"] = 0.2
        else:
            level = _thinking_config()
            if level:
                cfg["thinking_config"] = level
        pieces = []
        try:
            for chunk in client.models.generate_content_stream(model=model, contents=contents, config=cfg):
                piece = getattr(chunk, "text", None) or ""
                if piece:
                    pieces.append(piece)
                    if on_text:
                        on_text("".join(pieces))
            text = "".join(pieces).strip()
            if not text:
                raise RuntimeError("Gemini returned an empty response")
            st.session_state.fast_model = model
            TIMINGS["model"] = model
            return text
        except Exception as exc:
            if not pieces and _should_skip_model(exc, model):
                last = exc
                continue
            raise
    raise last


def try_fast_tafsir(api_key: str, ref: tuple, book_idx: int, tafsir_book: str, target_lang: str, query_label: str, on_text=None):
    """يرجع نص الرد، أو None إذا تعذّر الجلب المباشر (فيُستخدم المسار القديم)."""
    idx, a, b, extra = ref
    chosen = TAFSIR_IDS[book_idx] if 0 <= book_idx < len(TAFSIR_IDS) else None
    ids = [chosen] if chosen else TAFSIR_IDS[:4]
    t0 = time.perf_counter()
    try:
        texts = run_async_retry(lambda: mcp_collect(idx + 1, a, b, ids))
    except Exception as exc:
        TIMINGS["fast_fail"] = describe_error(exc)[:300]
        return None
    TIMINGS["mcp_fetch"] = round(time.perf_counter() - t0, 1)
    TIMINGS["src_texts"] = {k: v for k, v in texts.items() if isinstance(v, str)}
    system_instruction, user_prompt = build_fast_prompts(query_label, texts, tafsir_book, target_lang, extra)
    t1 = time.perf_counter()
    text = stream_gemini(api_key, user_prompt, system_instruction, on_text)
    TIMINGS["gen"] = round(time.perf_counter() - t1, 1)
    return text


_CHAT_KEYWORDS = {
    "سورة", "سوره", "آية", "اية", "آيات", "ايات", "ayah", "ayat", "verse", "verses", "surah", "surat", "sourate",
    "verset", "versets", "sure", "ayet", "سورت", "آیت", "آیات", "﴿",
}


def chat_needs_tools(text: str) -> bool:
    """تقدير سريع: هل السؤال يحتاج جلب آية أو تفسير من الخادم؟ التحية والأسئلة العامة لا تحتاج."""
    t = normalize_digits(text)
    if re.search(r"\d", t) or "﴿" in t:
        return True
    low = t.lower()
    tokens = set(re.findall(r"[\w؀-ۿ']+", low))
    if tokens & {k.lower() for k in _CHAT_KEYWORDS}:
        return True
    for ar_name, translit, _ in SURAHS:
        if len(ar_name) < 3:
            continue
        variants = {ar_name, ar_name[2:] if ar_name.startswith("ال") else ar_name, translit.lower()}
        if tokens & variants:
            return True
    return False


def stream_direct_chat(api_key: str, messages: list, target_lang: str, on_text=None) -> str:
    system_instruction = (
        "You are an AI assistant strictly specialized in ONLY two domains: Quranic Tafsir & Sciences, and Quranic Pronunciation & Recitation (Tajweed).\n"
        f"- RESPONSE LANGUAGE: Always reply in ({target_lang}) in a clear, patient, easy-to-read structure suitable for seniors and learners, keeping quoted Quranic words in fully vocalized Arabic script.\n"
        f"- DOMAIN BOUNDARY: If the user asks about anything unrelated to Quranic Tafsir or Quranic pronunciation/Tajweed, politely decline in ({target_lang}) and remind them you only assist with Quran Tafsir and pronunciation.\n"
        "- Do NOT quote verses or Tafsir passages from memory in this reply. If the user needs a specific verse or its Tafsir, ask them for the Surah name and verse number so it can be looked up and verified.\n"
        "- NO FATWAS: never issue a fatwa or a religious legal ruling (halal/haram verdicts or what someone must do). Explain what the tafsir says, attribute it to its source, and refer personal rulings to a qualified scholar.\n"
        "- Greetings and thanks: reply warmly and briefly."
    )
    contents = []
    for msg in messages:
        role = "user" if msg["role"] == "user" else "model"
        contents.append(types.Content(role=role, parts=[types.Part.from_text(text=msg["content"])]))
    return stream_gemini(api_key, contents, system_instruction, on_text)


try:
    import edge_tts
    HAS_EDGE_TTS = True
except ImportError:
    HAS_EDGE_TTS = False

EDGE_VOICES = {
    "ar": "ar-SA-HamedNeural",
    "en": "en-US-AriaNeural",
    "ur": "ur-PK-AsadNeural",
    "fr": "fr-FR-DeniseNeural",
    "tr": "tr-TR-EmelNeural",
    "id": "id-ID-ArdiNeural",
}


def _pick_edge_voice(text: str, tts_lang: str) -> str:
    # إذا كان النص يحتوي على حروف عربية واضحة، نفضّل الصوت العربي حتى لا تُنطق العربية بلكنة أجنبية
    arabic_chars = len(re.findall(r"[\u0600-\u06FF]", text))
    if arabic_chars >= 15 and not tts_lang.lower().startswith("ar"):
        return EDGE_VOICES["ar"]
    prefix = (tts_lang or "ar").split("-")[0].lower()
    return EDGE_VOICES.get(prefix, EDGE_VOICES["ar"])


async def _synth_edge_mp3(text: str, voice: str) -> bytes:
    buf = io.BytesIO()
    communicate = edge_tts.Communicate(text=text, voice=voice, rate="-5%")
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio" and chunk.get("data"):
            buf.write(chunk["data"])
    return buf.getvalue()


def _get_cached_tts_audio(clean_text: str, tts_lang: str) -> bytes | None:
    if not HAS_EDGE_TTS or not clean_text.strip():
        return None
    voice = _pick_edge_voice(clean_text, tts_lang)
    cache_key = hashlib.sha256(f"{voice}:{clean_text}".encode("utf-8")).hexdigest()
    audio_cache = st.session_state.setdefault("tts_audio_cache", {})
    if cache_key in audio_cache:
        return audio_cache[cache_key]
    try:
        audio_bytes = run_async(_synth_edge_mp3(clean_text, voice))
        if audio_bytes:
            # الاحتفاظ بآخر 25 مقطعاً فقط لتجنب استهلاك الذاكرة
            if len(audio_cache) >= 25:
                oldest_key = next(iter(audio_cache))
                del audio_cache[oldest_key]
            audio_cache[cache_key] = audio_bytes
            return audio_bytes
    except Exception:
        return None
    return None


def render_audio_player(text_to_read: str, tts_lang: str, play_label: str, stop_label: str, dir_str: str):
    clean_text = re.sub(r"[#*`_﴿﴾]", "", text_to_read or "").strip()[:2500]
    if not clean_text:
        return

    # صوت edge-tts إن توفر (يُضمَّن في المشغّل ليكون له زر إيقاف واضح)، وإلا قارئ المتصفح الاحتياطي
    mp3_bytes = _get_cached_tts_audio(clean_text, tts_lang)
    btn = ("flex:1 1 0; min-width:0; border-radius:14px; padding:12px 10px; font-size:16px; "
           "font-weight:bold; cursor:pointer; font-family:'Tajawal',Arial,sans-serif;")
    head = (f'<div style="direction:{dir_str}; display:flex; gap:10px; width:100%; box-sizing:border-box;">'
            f'<button id="pl" style="{btn} background:#0C7F61; color:#fff; border:2px solid #E7C766;">{play_label}</button>'
            f'<button id="st" style="{btn} background:#B42318; color:#fff; border:2px solid #7A1710;">{stop_label}</button>'
            '</div>')
    if mp3_bytes:
        b64 = base64.b64encode(mp3_bytes).decode("ascii")
        script = (
            f'<audio id="au" preload="auto" src="data:audio/mpeg;base64,{b64}"></audio>'
            "<script>const a=document.getElementById('au');"
            "document.getElementById('pl').onclick=function(){a.play();};"
            "document.getElementById('st').onclick=function(){a.pause();a.currentTime=0;};"
            "</script>"
        )
    else:
        payload = json.dumps(clean_text, ensure_ascii=False)
        lang_json = json.dumps(tts_lang)
        script = (
            "<script>"
            "document.getElementById('pl').onclick=function(){"
            "if(!('speechSynthesis' in window))return;window.speechSynthesis.cancel();"
            f"const u=new SpeechSynthesisUtterance({payload});u.lang={lang_json};u.rate=0.92;"
            "window.speechSynthesis.speak(u);};"
            "document.getElementById('st').onclick=function(){"
            "if('speechSynthesis' in window)window.speechSynthesis.cancel();};"
            "</script>"
        )
    components.html(
        '<body style="margin:0;padding:2px;background:transparent;">' + head + script + "</body>",
        height=64,
    )


# ================= مكوّن مشاركة الموقع =================
SHARE_TEMPLATE = """
<link href="https://fonts.googleapis.com/css2?family=Tajawal:wght@500;700;800&display=swap" rel="stylesheet">
<style>
* {box-sizing: border-box;}
html, body {margin: 0; padding: 0; background: transparent; font-family: 'Tajawal', system-ui, sans-serif; direction: __S_DIR__; color: __S_TEXT__;}
.wrap {display: flex; gap: 18px; align-items: center; flex-wrap: wrap; padding: 2px;}
.main {flex: 1 1 300px; min-width: 0;}
.urlrow {display: flex; gap: 8px; margin-bottom: 12px;}
.urlrow input {
    flex: 1; min-width: 0; height: 46px; border-radius: 14px; border: 1.5px solid __S_BORDER__;
    background: __S_INPUT__; color: __S_TEXT__; padding: 0 12px; font-size: 14px; direction: ltr; text-align: left;
}
.btn {
    height: 46px; border-radius: 14px; border: 0; cursor: pointer; font-weight: 800; font-size: 15px; padding: 0 16px;
    display: inline-flex; align-items: center; justify-content: center; gap: 6px; text-decoration: none; color: #fff;
    white-space: nowrap; font-family: inherit; transition: transform .12s ease, filter .12s ease;
}
.btn:hover {transform: translateY(-1px); filter: brightness(1.08);}
.btn:focus-visible {outline: 3px solid #F5C451; outline-offset: 2px;}
.copy {background: __S_PRIMARY__; color: __S_ONPRIMARY__;}
.chips {display: flex; flex-wrap: wrap; gap: 8px;}
.chips .btn {height: 44px; padding: 0 16px;}
.wa {background: #0E8A45;} .tg {background: #1778B0;} .x {background: #111827;}
.fb {background: #1565D8;} .mail {background: #475569;} .native {background: __S_PRIMARY__; color: __S_ONPRIMARY__; display: none;}
.qr {flex: 0 0 auto; text-align: center; margin: 0 auto;}
.qrbox {background: #fff; padding: 8px; border-radius: 14px; border: 1.5px solid __S_BORDER__; display: inline-block; line-height: 0; min-width: 60px; min-height: 60px;}
.qrcap {font-size: 13px; margin-top: 6px; color: __S_MUTED__; font-weight: 700;}
</style>
<div class="wrap">
  <div class="main">
    <div class="urlrow">
      <input id="u" type="text" readonly aria-label="URL">
      <button id="copy" class="btn copy" type="button"></button>
    </div>
    <div class="chips">
      <button id="native" class="btn native" type="button"></button>
      <a id="wa" class="btn wa" target="_blank" rel="noopener noreferrer">WhatsApp</a>
      <a id="tg" class="btn tg" target="_blank" rel="noopener noreferrer">Telegram</a>
      <a id="x" class="btn x" target="_blank" rel="noopener noreferrer">X</a>
      <a id="fb" class="btn fb" target="_blank" rel="noopener noreferrer">Facebook</a>
      <a id="mail" class="btn mail" rel="noopener noreferrer"></a>
    </div>
  </div>
  <div class="qr" id="qrwrap">
    <div class="qrbox"><div id="qr"></div></div>
    <div class="qrcap" id="qrcap"></div>
  </div>
</div>
<script>
(function () {
  var OVERRIDE = __S_URL__;
  var MSG = __S_MSG__;
  var TITLE = __S_TITLE__;
  var L = __S_LABELS__;
  var url = OVERRIDE;
  if (!url) { try { var p = window.parent.location; url = p.origin + p.pathname; } catch (e) {} }
  if (!url) { try { url = (document.referrer || "").split("#")[0]; } catch (e) {} }
  var input = document.getElementById("u");
  input.value = url;
  var enc = encodeURIComponent;
  var full = MSG + " " + url;
  function setHref(id, href) { document.getElementById(id).setAttribute("href", href); }
  setHref("wa", "https://wa.me/?text=" + enc(full));
  setHref("tg", "https://t.me/share/url?url=" + enc(url) + "&text=" + enc(MSG));
  setHref("x", "https://twitter.com/intent/tweet?text=" + enc(MSG) + "&url=" + enc(url));
  setHref("fb", "https://www.facebook.com/sharer/sharer.php?u=" + enc(url));
  setHref("mail", "mailto:?subject=" + enc(TITLE) + "&body=" + enc(full));
  document.getElementById("mail").textContent = "✉️ " + L.mail;
  document.getElementById("qrcap").textContent = L.qr;

  var copyBtn = document.getElementById("copy");
  copyBtn.textContent = L.copy;
  function done() { copyBtn.textContent = L.copied; setTimeout(function () { copyBtn.textContent = L.copy; }, 2200); }
  function fallbackCopy() {
    input.removeAttribute("readonly"); input.select(); input.setSelectionRange(0, 99999);
    try { if (document.execCommand("copy")) { done(); } } catch (e) {}
    input.setAttribute("readonly", "readonly");
  }
  copyBtn.addEventListener("click", function () {
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(url).then(done).catch(fallbackCopy);
    } else { fallbackCopy(); }
  });

  var nativeBtn = document.getElementById("native");
  if (navigator.share) {
    nativeBtn.style.display = "inline-flex";
    nativeBtn.textContent = L.native;
    nativeBtn.addEventListener("click", function () {
      navigator.share({ title: TITLE, text: MSG, url: url }).catch(function () {});
    });
  }

  function fit() {
    try { window.frameElement.style.height = (document.documentElement.scrollHeight + 4) + "px"; } catch (e) {}
  }
  var s = document.createElement("script");
  s.src = "https://cdnjs.cloudflare.com/ajax/libs/qrcodejs/1.0.0/qrcode.min.js";
  s.onload = function () {
    try {
      new QRCode(document.getElementById("qr"), { text: url || "https://", width: 124, height: 124, colorDark: "#0A6B52", colorLight: "#ffffff" });
    } catch (e) { document.getElementById("qrwrap").style.display = "none"; }
    fit();
  };
  s.onerror = function () { document.getElementById("qrwrap").style.display = "none"; fit(); };
  document.head.appendChild(s);
  window.addEventListener("load", fit);
  setTimeout(fit, 400);
  try { new ResizeObserver(fit).observe(document.body); } catch (e) {}
})();
</script>
"""


def _js(value) -> str:
    return json.dumps(value, ensure_ascii=False).replace("</", "<\\/")


def render_share(height: int):
    """يعرض خانة المشاركة: رابط قابل للنسخ + واتساب/تيليجرام/X/فيسبوك/بريد + مشاركة الجهاز + رمز QR."""
    labels = {
        "copy": T["share_copy"],
        "copied": T["share_copied"],
        "native": T["share_native"],
        "mail": T["share_mail"],
        "qr": T["share_qr"],
    }
    tokens = {
        "S_DIR": dir_attr,
        "S_TEXT": text_main,
        "S_MUTED": text_muted,
        "S_BORDER": border_col,
        "S_INPUT": input_bg,
        "S_PRIMARY": primary,
        "S_ONPRIMARY": on_primary,
        "S_URL": _js(get_app_url()),
        "S_MSG": _js(T["share_text"]),
        "S_TITLE": _js(T["share_title"]),
        "S_LABELS": _js(labels),
    }
    share_html = SHARE_TEMPLATE
    for name, value in tokens.items():
        share_html = share_html.replace(f"__{name}__", str(value))
    components.html(share_html, height=height)



# ================= مساعد القائمة الجانبية للجوال (زر فتح/إغلاق + إغلاق تلقائي) =================
SIDEBAR_BOOT_JS = r"""
(function () {
  if (window.muySidebar && window.muySidebar.v === 2) { return; }
  var D = document, H = D.documentElement;
  function isMobile() { return window.innerWidth <= 768; }
  function sidebar() { return D.querySelector('section[data-testid="stSidebar"]'); }
  // الحالة لدينا نحن (كلاس على html) ولا نعتمد على آلية الإغلاق الداخلية في ستريمليت.
  function isOpen() { return !H.classList.contains("muy-closed"); }
  var heal = 0;
  var toggle = D.createElement("button");
  toggle.id = "muy-toggle";
  toggle.type = "button";
  toggle.className = "muy-toggle";
  var back = D.createElement("div");
  back.id = "muy-backdrop";
  back.className = "muy-backdrop";
  D.body.appendChild(back);
  D.body.appendChild(toggle);
  function sync() {
    var o = isOpen();
    var icon = o ? "✕" : "☰";
    if (toggle.textContent !== icon) { toggle.textContent = icon; }
    if (o) { toggle.classList.add("muy-open"); back.classList.add("muy-show"); }
    else { toggle.classList.remove("muy-open"); back.classList.remove("muy-show"); }
    var s = sidebar();
    if (o && s) {
      var w = Math.round(s.getBoundingClientRect().width);
      if (w > 0) { H.style.setProperty("--muy-sbw", w + "px"); }
      else if (!isMobile() && heal < 3) {
        heal++;
        var nb = D.querySelector('[data-testid="stExpandSidebarButton"]') || D.querySelector('[data-testid="stSidebarCollapsedControl"] button');
        if (nb) { nb.click(); }
      }
    }
  }
  function setOpen(v) {
    if (v) { H.classList.remove("muy-closed"); } else { H.classList.add("muy-closed"); }
    sync();
    setTimeout(sync, 80);
  }
  toggle.addEventListener("click", function () { setOpen(!isOpen()); });
  back.addEventListener("click", function () { setOpen(false); });
  D.addEventListener("keydown", function (ev) { if (ev.key === "Escape" && isMobile() && isOpen()) { setOpen(false); } });
  window.addEventListener("resize", sync);
  H.classList.add("muy-has-toggle");
  if (isMobile()) { H.classList.add("muy-closed"); }
  window.muySidebar = {
    v: 2,
    setLabel: function (label) { toggle.setAttribute("aria-label", label); toggle.setAttribute("title", label); },
    closeIfMobile: function () { if (isMobile() && isOpen()) { setOpen(false); } },
    sync: sync
  };
  sync();
  setTimeout(sync, 300);
  setTimeout(sync, 1200);
})();
"""

SIDEBAR_HELPER_TEMPLATE = """
<script>
(function () {
  try {
    var P = window.parent;
    var BOOT = __M_BOOT__;
    var LABEL = __M_LABEL__;
    var CLOSE = __M_CLOSE__;
    if (!P.muySidebar) {
      var s = P.document.createElement("script");
      s.id = "muy-sidebar-js";
      s.textContent = BOOT;
      P.document.head.appendChild(s);
    }
    P.muySidebar.setLabel(LABEL);
    P.muySidebar.sync();
    if (CLOSE) { setTimeout(function () { P.muySidebar.closeIfMobile(); }, 180); }
  } catch (e) {}
})();
</script>
<!-- nonce: __M_NONCE__ -->
"""


def render_sidebar_helper(close_now: bool):
    """يحقن زر ☰ ثابتاً في الجوال، ويغلق القائمة الجانبية تلقائياً بعد اختيار مثال منها."""
    if close_now:
        st.session_state.sb_nonce = st.session_state.get("sb_nonce", 0) + 1
    helper_html = SIDEBAR_HELPER_TEMPLATE
    for name, value in {
        "M_BOOT": _js(SIDEBAR_BOOT_JS),
        "M_LABEL": _js(T["menu_label"]),
        "M_CLOSE": "true" if close_now else "false",
        "M_NONCE": str(st.session_state.get("sb_nonce", 0)),
    }.items():
        helper_html = helper_html.replace(f"__{name}__", value)
    components.html(helper_html, height=0)


# ================= الشريط العلوي: عنوان مصغّر + مشاركة + الإعدادات =================
with st.container(key="topbar"):
    top_brand_col, top_share_col, top_settings_col = st.columns([3.2, 1.5, 1.9])

    with top_brand_col:
        st.markdown(
            '<div class="topbar-brand">'
            f'<span class="topbar-title">{T["brand_title"]}</span>'
            f'<span class="topbar-sub">{T["brand_sub"]}</span>'
            "</div>",
            unsafe_allow_html=True,
        )

    with top_share_col:
        with st.popover(T["share_btn"]):
            st.markdown(f'<div class="share-title">{T["share_title"]}</div>', unsafe_allow_html=True)
            st.markdown(f'<div class="share-desc">{T["share_desc"]}</div>', unsafe_allow_html=True)
            render_share(height=330)

    with top_settings_col:
        with st.popover(T["settings_btn"]):
            st.markdown(f'<div class="pop-title">{T["a11y_bar_title"]}</div>', unsafe_allow_html=True)

            lang_codes = list(LANGUAGES.keys())
            st.session_state["w_lang"] = st.session_state.ui_lang
            st.selectbox(
                T["lang_label"],
                options=lang_codes,
                key="w_lang",
                format_func=lambda code: LANGUAGES[code]["name"],
                on_change=on_lang_change,
            )

            v_keys = list(T["vision_modes"].keys())
            st.session_state["w_vision"] = st.session_state.vision_mode
            st.selectbox(
                T["vision_label"],
                options=v_keys,
                key="w_vision",
                format_func=lambda k: T["vision_modes"][k],
                on_change=on_vision_change,
            )

            sp_keys = list(T["spacing_options"].keys())
            closest_sp = min(sp_keys, key=lambda k: abs(float(k) - float(st.session_state.line_spacing)))
            st.session_state["w_spacing"] = closest_sp
            st.selectbox(
                T["spacing_label"],
                options=sp_keys,
                key="w_spacing",
                format_func=lambda k: T["spacing_options"][k],
                on_change=on_spacing_change,
            )

            st.markdown(
                f'<div class="pop-size">{T["font_label"]} · {int(round(scale * 100))}%</div>',
                unsafe_allow_html=True,
            )
            z_out, z_reset, z_in = st.columns(3)
            with z_out:
                st.button("🔍−", key="zoom_out_btn", help=T["zoom_out"], on_click=zoom_out, use_container_width=True)
            with z_reset:
                st.button(T["zoom_reset"], key="zoom_reset_btn", on_click=zoom_reset, use_container_width=True)
            with z_in:
                st.button("🔍+", key="zoom_in_btn", help=T["zoom_in"], on_click=zoom_in, use_container_width=True)

# ================= الشريط الجانبي =================
with st.sidebar:
    sidebar_html = (
        '<div class="sidebar-brand">'
        f"{SIDEBAR_LOGO_SVG}"
        f'<div class="sidebar-brand-title">{T["brand_title"]}</div>'
        f'<div class="sidebar-brand-sub">{T["brand_sub"]}</div>'
        "</div>"
    )
    st.markdown(sidebar_html, unsafe_allow_html=True)

    st.markdown(f'<div class="side-h">{T["sidebar_book"]}</div>', unsafe_allow_html=True)
    tafsir_choice = st.selectbox(
        T["sidebar_book"],
        T["books"],
        label_visibility="collapsed",
    )

    st.markdown(f'<div class="side-h sep">{T["sidebar_examples"]}</div>', unsafe_allow_html=True)
    for i, (label, _unused) in enumerate(T["examples"]):
        st.button(
            label,
            key=f"example_btn_{i}",
            use_container_width=True,
            on_click=trigger_example,
            args=(i,),
        )

    st.markdown(f'<div class="side-h sep">{T["sidebar_chat_ex"]}</div>', unsafe_allow_html=True)
    for j, (c_label, c_prompt) in enumerate(T["chat_examples"]):
        st.button(
            c_label,
            key=f"chat_example_btn_{j}",
            use_container_width=True,
            on_click=trigger_chat_example,
            args=(c_prompt,),
        )

    st.markdown('<div class="side-h sep"></div>', unsafe_allow_html=True)
    stored_key = get_api_key()
    if stored_key:
        api_key = stored_key
        st.markdown(f'<div class="side-ok">{T["server_ok"]}</div>', unsafe_allow_html=True)
    else:
        api_key = st.text_input(T["api_label"], type="password")

# ================= الترويسة والشعار =================
hero_html = (
    '<div class="hero-container">'
    '<div class="hero-flex">'
    f'<div class="hero-logo">{HERO_LOGO_SVG}</div>'
    '<div class="hero-text">'
    f'<div class="hero-badge"><span class="live-dot"></span> {T["hero_badge"]}</div>'
    '<div class="hero-title">مُيَسِّر <span>| Muyassir</span></div>'
    f'<div class="hero-subtitle">{T["hero_sub"]}</div>'
    "</div>"
    "</div>"
    "</div>"
)
st.markdown(hero_html, unsafe_allow_html=True)

# ================= شريط التنقل الرئيسي بين الوضعين (أزرار بدل الراديو) =================
with st.container(key="nav"):
    nav_cards_col, nav_chat_col = st.columns(2)
    with nav_cards_col:
        st.button(
            T["mode_cards"],
            key="nav_cards_btn",
            type="primary" if st.session_state.app_mode == "cards" else "secondary",
            use_container_width=True,
            on_click=set_mode,
            args=("cards",),
        )
    with nav_chat_col:
        st.button(
            T["mode_chat"],
            key="nav_chat_btn",
            type="primary" if st.session_state.app_mode == "chat" else "secondary",
            use_container_width=True,
            on_click=set_mode,
            args=("chat",),
        )

# ==============================================================================
# الوضع الأول: بطاقات التفسير المنظّم
# ==============================================================================
if st.session_state.app_mode == "cards":
    with st.container(key="searchcard"):
        st.markdown(f'<span class="search-label">{T["search_label"]}</span>', unsafe_allow_html=True)

        col_surah, col_verse = st.columns([3, 2])
        with col_surah:
            st.selectbox(
                T["surah_lbl"],
                options=list(range(114)),
                key="sel_surah",
                format_func=surah_label,
            )
        with col_verse:
            st.text_input(T["verse_lbl"], key="verse_in", placeholder=T["search_ph"])
        search_btn = st.button(T["search_btn"], type="primary", use_container_width=True)
        hint_col, hint_btn_col = st.columns([3, 2])
        with hint_col:
            st.markdown(f'<div class="chips-label" style="margin-top:0.4rem">{T["chat_hint"]}</div>', unsafe_allow_html=True)
        with hint_btn_col:
            st.button(T["chat_hint_btn"], key="hint_chat_btn", use_container_width=True, on_click=set_mode, args=("chat",))

        if not st.session_state.last_result:
            st.markdown(f'<div class="chips-label">{T["sidebar_examples"]}</div>', unsafe_allow_html=True)
            with st.container(key="chips"):
                for row_start in range(0, len(T["examples"]), 2):
                    chip_cols = st.columns(2)
                    for offset, chip_col in enumerate(chip_cols):
                        idx = row_start + offset
                        if idx < len(T["examples"]):
                            chip_label, _unused = T["examples"][idx]
                            with chip_col:
                                st.button(
                                    chip_label,
                                    key=f"chip_btn_{idx}",
                                    use_container_width=True,
                                    on_click=trigger_example,
                                    args=(idx,),
                                )

    active_query = ""
    active_ref = None
    if search_btn:
        _idx = int(st.session_state.sel_surah)
        _status, _a, _b = parse_verse_input(st.session_state.verse_in, SURAHS[_idx][2])
        if _status == "ok":
            active_query = build_query(_idx, _a, _b)
            active_ref = (_idx, _a, _b, "")
        elif _status == "range":
            st.warning(T["err_range"].format(n=SURAHS[_idx][2]))
        elif _status == "many":
            st.warning(T["err_many"].format(m=MAX_VERSE_SPAN))
        elif _status == "need":
            st.warning(T["err_need"])
        else:
            st.warning(T["err_nan"])
    elif st.session_state.trigger_query:
        active_query = st.session_state.trigger_query
        st.session_state.trigger_query = ""
        active_ref = st.session_state.pop("trigger_ref", None)

    if active_query:
        if not api_key:
            st.warning("⚠️ GEMINI_API_KEY is missing.")
        else:
            with st.spinner(T["spinner_tafsir"]):
                try:
                    _cache = st.session_state.setdefault("tafsir_cache", {})
                    _ck = (active_query, tafsir_choice, T["ai_lang_name"])
                    if _ck in _cache:
                        raw_output = _cache[_ck]
                    else:
                        TIMINGS.clear()
                        raw_output = None
                        if active_ref:
                            _book_idx = T["books"].index(tafsir_choice) if tafsir_choice in T["books"] else 0
                            _box = st.empty()
                            raw_output = try_fast_tafsir(
                                api_key, active_ref, _book_idx, tafsir_choice, T["ai_lang_name"], active_query,
                                lambda txt: _box.markdown(SPLIT_RE.sub("\n\n---\n\n", txt)),
                            )
                            _box.empty()
                        if raw_output is None:
                            raw_output = fetch_structured_tafsir(
                                api_key, active_query, tafsir_choice, T["ai_lang_name"]
                            )
                        _cache[_ck] = raw_output
                        st.session_state.setdefault("source_cache", {})[_ck] = TIMINGS.get("src_texts")
                        st.session_state.last_timing = timing_caption()
                    st.session_state.last_query = active_query
                    st.session_state.last_result = raw_output
                    st.session_state["last_source"] = st.session_state.get("source_cache", {}).get(_ck)
                    if active_ref:
                        st.session_state["last_verse_ref"] = (int(active_ref[0]) + 1, int(active_ref[1]), int(active_ref[2]))
                except Exception as e:
                    st.error(f"Error: {describe_error(e)}")
                    if TIMINGS.get("fast_fail"):
                        st.caption("↩ fast path failed: " + TIMINGS["fast_fail"])

    if st.session_state.last_result:
        parts = split_parts(st.session_state.last_result)

        if len(parts) >= 3:
            verse_text = re.sub(r"[﴿﴾]", "", parts[0]).strip()
            verse_meta = re.sub(r"\s+", " ", (parts[1].strip().splitlines() or [""])[0]).strip()[:140]
            tafsir_body = parts[2]
            vocab_body = parts[3] if len(parts) > 3 and parts[3] else tafsir_body
            benefits_body = parts[4] if len(parts) > 4 and parts[4] else tafsir_body
        else:
            verse_text = st.session_state.last_query
            verse_meta = tafsir_choice
            tafsir_body = st.session_state.last_result
            vocab_body = st.session_state.last_result
            benefits_body = st.session_state.last_result

        export_text = (
            f"Muyassir | مُيَسِّر\n"
            f"{'=' * 40}\n"
            f"﴿ {verse_text} ﴾\n"
            f"{verse_meta}\n"
            f"{'=' * 40}\n\n"
            f"{tafsir_body}\n\n"
            f"{vocab_body}\n\n"
            f"{benefits_body}\n\n"
            f"{'=' * 40}\n"
            f"Salim Mubarak - 445006425\n"
        )

        # بطاقة الآية بالخط المصحفي الكبير
        banner_html = (
            '<div class="quran-banner">'
            f'<p class="quran-verse-text">﴿ {verse_text} ﴾</p>'
            f'<span class="quran-meta">📖 {verse_meta}</span>'
            "</div>"
        )
        st.markdown(banner_html, unsafe_allow_html=True)
        if st.session_state.get("last_timing"):
            st.caption(st.session_state.last_timing)

        # قارئ صوتي + أزرار التحميل والانتقال للشات
        with st.container(key="actions"):
            act1, act2, act3 = st.columns([2.4, 1.3, 1.8])
            with act1:
                st.markdown(f"**{T['listen_label']}**")
                render_audio_player(
                    tafsir_body, T["tts_lang"], T["play_audio"], T["stop_audio"], dir_attr
                )
                render_recitation_player(
                    st.session_state.get("last_verse_ref"), T["recite_label"], T["recite_fail"]
                )
            with act2:
                st.markdown("<div style='height:26px;'></div>", unsafe_allow_html=True)
                st.download_button(
                    label=T["download_btn"],
                    data=export_text.encode("utf-8"),
                    file_name="tafsir_muyassir.txt",
                    mime="text/plain;charset=utf-8",
                    use_container_width=True,
                )
            with act3:
                st.markdown("<div style='height:26px;'></div>", unsafe_allow_html=True)
                st.button(
                    T["ask_chat_btn"],
                    key="ask_chat_btn",
                    use_container_width=True,
                    on_click=ask_chat_about_verse,
                    args=(
                        f"Explain the Tafsir and exact Arabic pronunciation/Tajweed of this verse: «{verse_text}» ({verse_meta})",
                    ),
                )

        # النص الأصلي كما رجع من أداة Tafsir MCP (بدون أي تعديل) مع اسم المصدر
        _src = st.session_state.get("last_source") or {}
        if _src.get("fetch_tafsir") or _src.get("fetch_ayah"):
            with st.expander(T["src_title"], expanded=False):
                st.caption(f'{T["src_book"]} {tafsir_choice} · Tafsir MCP (mcp.tafsir.net)')
                for _name in ("fetch_ayah", "fetch_tafsir", "fetch_nuzool_reason"):
                    _raw = _src.get(_name)
                    if not _raw:
                        continue
                    _metas, _texts = readable_source(_raw)
                    _lines = []
                    for _m in _metas[:8]:
                        _k, _sep, _v = _m.partition(": ")
                        _lines.append(f"{html.escape(_k)}: <bdi>{html.escape(_v)}</bdi>" if _sep else f"<bdi>{html.escape(_m)}</bdi>")
                    st.markdown(
                        '<div dir="ltr" style="text-align:left; margin-top:0.6rem; line-height:1.8;">'
                        f'<code style="font-weight:700;">{html.escape(_name)}</code>'
                        + ('<div style="font-size:0.9rem; opacity:0.8;">' + "<br>".join(_lines) + "</div>" if _lines else "")
                        + "</div>",
                        unsafe_allow_html=True,
                    )
                    for _t in _texts:
                        st.markdown(
                            '<div dir="rtl" style="white-space:pre-wrap; line-height:2.1; margin-bottom:0.6rem;">'
                            + html.escape(_t) + "</div>",
                            unsafe_allow_html=True,
                        )
        st.info(T["ai_label"])

        tab1, tab2, tab3, tab4 = st.tabs(
            [T["tab_tafsir"], T["tab_vocab"], T["tab_benefits"], T["tab_copy"]]
        )

        with tab1:
            st.markdown(f'<div class="tafsir-card">\n\n{tafsir_body}\n\n</div>', unsafe_allow_html=True)

        with tab2:
            st.markdown(f'<div class="tafsir-card">\n\n{vocab_body}\n\n</div>', unsafe_allow_html=True)

        with tab3:
            st.markdown(f'<div class="tafsir-card">\n\n{benefits_body}\n\n</div>', unsafe_allow_html=True)

        with tab4:
            st.caption(T["copy_hint"])
            st.code(export_text, language=None)
    else:
        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown(
                f'<div class="feature-box"><div class="fb-title">{T["feat1_t"]}</div><div class="fb-desc">{T["feat1_d"]}</div></div>',
                unsafe_allow_html=True,
            )
        with c2:
            st.markdown(
                f'<div class="feature-box"><div class="fb-title">{T["feat2_t"]}</div><div class="fb-desc">{T["feat2_d"]}</div></div>',
                unsafe_allow_html=True,
            )
        with c3:
            st.markdown(
                f'<div class="feature-box"><div class="fb-title">{T["feat3_t"]}</div><div class="fb-desc">{T["feat3_d"]}</div></div>',
                unsafe_allow_html=True,
            )

# ==============================================================================
# الوضع الثاني: شات التفسير والنطق والتجويد
# ==============================================================================
else:
    c_head1, c_head2 = st.columns([4.4, 1.3])
    with c_head1:
        st.markdown(
            f'<div class="chat-welcome-box"><div class="cw-title">{T["chat_box_t"]}</div><div class="cw-desc">{T["chat_box_d"]}</div></div>',
            unsafe_allow_html=True,
        )
    with c_head2:
        st.button(T["clear_chat"], key="clear_chat_btn", use_container_width=True, on_click=clear_chat)

    st.markdown("<div style='height:0.8rem;'></div>", unsafe_allow_html=True)

    for idx, msg in enumerate(st.session_state.chat_history):
        avatar = "🧑‍🎓" if msg["role"] == "user" else "🕌"
        with st.chat_message(msg["role"], avatar=avatar):
            st.markdown(msg["content"])
            if msg["role"] == "assistant":
                render_audio_player(
                    msg["content"], T["tts_lang"], T["play_audio"], T["stop_audio"], dir_attr
                )

    user_chat_input = st.chat_input(T["chat_ph"])

    incoming_prompt = ""
    if user_chat_input and user_chat_input.strip():
        incoming_prompt = user_chat_input.strip()
    elif st.session_state.pending_chat_prompt:
        incoming_prompt = st.session_state.pending_chat_prompt
        st.session_state.pending_chat_prompt = ""

    if incoming_prompt:
        if not api_key:
            st.warning("⚠️ GEMINI_API_KEY is missing.")
        else:
            st.session_state.chat_history.append({"role": "user", "content": incoming_prompt})
            with st.chat_message("user", avatar="🧑‍🎓"):
                st.markdown(incoming_prompt)

            with st.chat_message("assistant", avatar="🕌"):
                with st.spinner(T["spinner_chat"]):
                    try:
                        recent_messages = st.session_state.chat_history[-10:]
                        TIMINGS.clear()
                        if chat_needs_tools(incoming_prompt):
                            ai_reply = fetch_domain_chat_reply(
                                api_key, recent_messages, tafsir_choice, T["ai_lang_name"]
                            )
                        else:
                            _cbox = st.empty()
                            _t0 = time.perf_counter()
                            ai_reply = stream_direct_chat(
                                api_key, recent_messages, T["ai_lang_name"], lambda txt: _cbox.markdown(txt)
                            )
                            _cbox.empty()
                            TIMINGS["direct"] = round(time.perf_counter() - _t0, 1)
                        st.markdown(ai_reply)
                        if timing_caption():
                            st.caption(timing_caption())
                        render_audio_player(
                            ai_reply, T["tts_lang"], T["play_audio"], T["stop_audio"], dir_attr
                        )
                        st.session_state.chat_history.append({"role": "assistant", "content": ai_reply})
                    except Exception as e:
                        st.error(f"Error: {describe_error(e)}")

# ================= بطاقة تقييم التطبيق (تظهر فقط إذا ضُبط FEEDBACK_FORM_URL) =================
_feedback_url = get_feedback_url()
if _feedback_url:
    with st.container(key="feedbackcard"):
        st.markdown(f'<div class="share-title">{T["feedback_title"]}</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="share-desc">{T["feedback_desc"]}</div>', unsafe_allow_html=True)
        st.link_button(T["feedback_btn"], _feedback_url, use_container_width=True)

# ================= بطاقة مشاركة الموقع =================
with st.container(key="sharecard"):
    st.markdown(f'<div class="share-title">{T["share_title"]}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="share-desc">{T["share_desc"]}</div>', unsafe_allow_html=True)
    render_share(height=210)

# ================= التذييل الأكاديمي المطلوب =================
footer_html = (
    '<div class="custom-footer">'
    f'<div class="custom-footer-label">{T["footer_label"]}</div>'
    '<div class="custom-footer-author">Salim Mubarak - 445006425</div>'
    "</div>"
)
st.markdown(footer_html, unsafe_allow_html=True)

# مساعد القائمة الجانبية (يُستدعى آخر شيء حتى لا يؤثر على ترتيب العناصر)
render_sidebar_helper(bool(st.session_state.pop("close_sidebar", False)))
