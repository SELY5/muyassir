import asyncio
import concurrent.futures
import json
import os
import re
import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv
from google import genai
from google.genai import types
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

load_dotenv()

TAFSIR_MCP_URL = "https://mcp.tafsir.net/mcp"

page_icon = "logo.png" if os.path.exists("logo.png") else "🕌"

st.set_page_config(
    page_title="مُيَسِّر | Muyassir - Interactive Quran Tafsir",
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
        "lang_label": "🌐 لغة الواجهة والشرح:",
        "vision_label": "👓 نمط الرؤية المريح:",
        "vision_modes": {
            "standard": "🎨 قياسي",
            "seniors": "👴 كبار السن وبُعد النظر (خط كبير)",
            "high_contrast": " kontrast تباين عالي جداً",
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
            ("🗣️ نطق كلمة (مَجْر۪ىٰهَا)", "كيف تُنطق كلمة (مَجْر۪ىٰهَا) في سورة هود وما حكمها؟"),
            ("📖 تجويد سورة الفاتحة", "اشرح أحكام التجويد وطريقة النطق الصحيح لأول ثلاث آيات من سورة الفاتحة."),
            ("💡 الفرق بين التفسير والتأويل", "ما الفرق بين التفسير والتأويل في علوم القرآن؟"),
        ],
        "server_ok": "🟢 الخادم الذكي مفعّل ومتصل",
        "api_label": "🔑 مفتاح Gemini API:",
        "search_label": "🔎 اكتب اسم السورة ورقم الآية، أو جزءاً من آية أو موضوعاً قرآنياً:",
        "search_ph": "مثال: البقرة 255، سورة الملك آية 1-5، أو آيات الصبر والفرج...",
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
        "lang_label": "🌐 Language:",
        "vision_label": "👓 Vision Comfort Mode:",
        "vision_modes": {
            "standard": "🎨 Standard",
            "seniors": "👴 Seniors & Farsighted (Extra Large)",
            "high_contrast": " kontrast High Contrast",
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
            ("🗣️ Pronouncing (مَجْر۪ىٰهَا)", "How is the Quranic word (مَجْر۪ىٰهَا) in Surah Hud pronounced and what is its Tajweed rule?"),
            ("📖 Tajweed of Al-Fatihah", "Explain the pronunciation and Tajweed rules of the first three verses of Surah Al-Fatihah."),
            ("💡 Tafsir vs. Ta'wil", "What is the difference between Tafsir and Ta'wil in Quranic sciences?"),
        ],
        "server_ok": "🟢 AI Server Active & Connected",
        "api_label": "🔑 Gemini API Key:",
        "search_label": "🔎 Enter Surah name & verse number, part of a verse, or a Quranic topic:",
        "search_ph": "Example: Al-Baqarah 255, Surah Al-Mulk 1-5, or verses about patience...",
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
        "feat1_t": "📚 Verified Tafsir Sources",
        "feat1_d": "Retrieves explanations directly from classical authentic Tafsir books via Tafsir MCP without hallucination.",
        "feat2_t": "👁️ Vision-Friendly Interface",
        "feat2_d": "Tailored presets for seniors, farsightedness, and nearsightedness with wide font scaling, line spacing, and audio playback.",
        "feat3_t": "🎙️ Tafsir & Pronunciation
