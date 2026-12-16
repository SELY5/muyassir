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

# mcp 1.x: streamablehttp_client — mcp 2.x: streamable_http_client (نفس الوظيفة)
try:
    from mcp.client.streamable_http import streamablehttp_client
except ImportError:
    from mcp.client.streamable_http import streamable_http_client as streamablehttp_client

load_dotenv()

TAFSIR_MCP_URL = "https://mcp.tafsir.net/mcp"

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
        "settings_btn": "⚙️ Settings & Vision",
        "font_label": "🔠 Text size",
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
            ("🗣️ لفظ (مَجْر۪ىٰهَا) کا تلفظ", "سورہ ہود میں لفظ (مَجْر۪ىٰهَا) کیسے پڑھا جاتا ہے اور اس کا تجویدی حکم کیا ہے؟"),
            ("📖 سورۃ الفاتحہ کی تجوید", "سورۃ الفاتحہ کی پہلی تین آیات کا درست تلفظ اور تجوید بیان کریں۔"),
            ("💡 تفسیر اور تاویل میں فرق", "علومِ قرآن میں تفسیر اور تاویل کے درمیان کیا فرق ہے؟"),
        ],
        "server_ok": "🟢 سرور فعال اور منسلک ہے",
        "api_label": "🔑 Gemini API کلید:",
        "search_label": "🔎 سورت کا نام اور آیت نمبر یا قرآنی موضوع لکھیں:",
        "search_ph": "مثال: البقرہ 255، سورۃ الملک 1-5، یا صبر کی آیات...",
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
            ("🗣️ Prononcer (مَجْر۪ىٰهَا)", "Comment prononcer le mot coranique (مَجْر۪ىٰهَا) dans la sourate Hud ?"),
            ("📖 Tajwid d'Al-Fatihah", "Expliquez la prononciation et le Tajwid des 3 premiers versets d'Al-Fatihah."),
            ("💡 Tafsir vs Ta'wil", "Quelle est la différence entre Tafsir et Ta'wil ?"),
        ],
        "server_ok": "🟢 Serveur IA Actif",
        "api_label": "🔑 Clé API Gemini :",
        "search_label": "🔎 Entrez le nom de la sourate et le verset, ou un thème coranique :",
        "search_ph": "Exemple : Al-Baqarah 255, Sourate Al-Mulk 1-5...",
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
            ("🗣️ (مَجْر۪ىٰهَا) Telaffuzu", "Hud Suresindeki (مَجْر۪ىٰهَا) kelimesi nasıl telaffuz edilir?"),
            ("📖 Fatiha Tecvidi", "Fatiha Suresinin ilk üç ayetinin telaffuzunu ve tecvidini açıklayın."),
            ("💡 Tefsir ve Tevil Farkı", "Kur'an ilimlerinde tefsir ve tevil arasındaki fark nedir?"),
        ],
        "server_ok": "🟢 Sunucu Aktif",
        "api_label": "🔑 Gemini API Anahtarı:",
        "search_label": "🔎 Sure adı ve ayet numarası veya bir konu yazın:",
        "search_ph": "Örnek: Bakara 255, Mülk Suresi 1-5...",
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
            ("🗣️ Pelafalan (مَجْر۪ىٰهَا)", "Bagaimana cara melafalkan kata (مَجْر۪ىٰهَا) dalam Surah Hud dan hukum tajwidnya?"),
            ("📖 Tajwid Al-Fatihah", "Jelaskan cara baca dan hukum tajwid 3 ayat pertama Surah Al-Fatihah."),
            ("💡 Tafsir vs Ta'wil", "Apa perbedaan antara Tafsir dan Ta'wil dalam ilmu Al-Qur'an?"),
        ],
        "server_ok": "🟢 Server AI Aktif",
        "api_label": "🔑 Kunci API Gemini:",
        "search_label": "🔎 Masukkan nama surah & nomor ayat, atau topik Al-Qur'an:",
        "search_ph": "Contoh: Al-Baqarah 255, Surah Al-Mulk 1-5...",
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

# القيم الافتراضية لتباعد الأسطر وحجم الخط لكل نمط رؤية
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


def trigger_example(prompt_value: str):
    st.session_state.app_mode = "cards"
    st.session_state.trigger_query = prompt_value


def trigger_chat_example(prompt_value: str):
    st.session_state.app_mode = "chat"
    st.session_state.pending_chat_prompt = prompt_value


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
    sidebar_bg = "#F4F4F4"
    text_main = "#000000"
    text_muted = "#111111"
    border_col = "#000000"
    border_w = "2.5px"
    accent_bg = "#000000"
    accent_text = "#FFD700"
    primary = "#000000"
    on_primary = "#FFD700"
    quran_bg = "#FFFDF0"
    quran_text = "#000000"
    shadow = "none"
elif v_mode == "dark_comfort":
    app_bg = "#0B1220"
    app_solid = "#0B1220"
    card_bg = "#131C31"
    input_bg = "#0F172A"
    sidebar_bg = "#0F172A"
    text_main = "#F8FAFC"
    text_muted = "#CBD5E1"
    border_col = "#334155"
    border_w = "1.5px"
    accent_bg = "#064E3B"
    accent_text = "#FDE68A"
    primary = "#0B6E53"
    on_primary = "#FFFFFF"
    quran_bg = "#182238"
    quran_text = "#FEF3C7"
    shadow = "0 10px 30px -14px rgba(0, 0, 0, 0.6)"
else:
    app_bg = "radial-gradient(circle at top right, #f2f7f4 0%, #faf9f5 55%, #f3f1ea 100%)"
    app_solid = "#FAF9F5"
    card_bg = "#FFFFFF"
    input_bg = "#FFFFFF"
    sidebar_bg = "#F6F9F7"
    text_main = "#1E293B"
    text_muted = "#475569"
    border_col = "#D8E2DC"
    border_w = "1.2px"
    accent_bg = "linear-gradient(135deg, #042f2e 0%, #064e3b 55%, #0b6e53 100%)"
    accent_text = "#F7E396"
    primary = "#064E3B"
    on_primary = "#FFFFFF"
    quran_bg = "linear-gradient(180deg, #fffdf7 0%, #faf5e6 100%)"
    quran_text = "#042F2E"
    shadow = "0 10px 30px -14px rgba(15, 23, 42, 0.16)"

senior_like = v_mode in ("seniors", "high_contrast")
btn_pad = "0.8rem 1.2rem" if senior_like else "0.6rem 1.1rem"
btn_min_h = "54px" if senior_like else "46px"
verse_font_rem = round(1.8 * scale, 2)
verse_mobile_rem = round(1.4 * scale, 2)
card_font_rem = round(1.08 * scale, 2)
label_font_rem = round(1.0 * scale, 2)
btn_font_rem = round(1.0 * scale, 2)
head_font_rem = round(1.12 * scale, 2)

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
HERO_LOGO_SVG = LOGO_SVG.replace('width="74" height="74"', 'width="64" height="64"')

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
html, body, .stApp {direction: __DIR__;}
html, body, .stApp, .stApp button, .stApp input, .stApp textarea, [data-baseweb],
.stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp h4 {
    font-family: 'Tajawal', sans-serif !important;
}
[data-testid="stIconMaterial"], .material-icons, .material-symbols-rounded {
    font-family: 'Material Symbols Rounded' !important;
}
.stApp {background: __APP_BG__; color: __TEXT__;}
.block-container {max-width: 1080px; padding-top: 1.3rem; padding-bottom: 6.5rem;}
.stApp [data-testid="stMarkdownContainer"],
.stApp [data-testid="stWidgetLabel"] p,
.stApp [data-testid="stCaptionContainer"] {
    color: __TEXT__;
    text-align: __ALIGN__;
}
.stApp [data-testid="stCaptionContainer"] {color: __MUTED__;}

/* ---------- الشريط العلوي النحيف ---------- */
.topbar-brand {
    display: flex; align-items: center; gap: 0.7rem; min-height: 46px;
}
.topbar-title {font-weight: 900; font-size: 1.3rem; color: __TEXT__;}
.topbar-sub {font-weight: 500; font-size: 0.9rem; color: __MUTED__;}

[data-testid="stPopover"] {margin-inline-start: auto; width: fit-content;}
[data-testid="stPopover"] button {
    min-height: 46px;
    border-radius: 16px !important;
    border: __BW__ solid __BORDER__ !important;
    background: __CARD__ !important;
    color: __TEXT__ !important;
    font-weight: 800 !important;
    box-shadow: __SHADOW__;
}
[data-testid="stPopoverBody"] {
    background: __CARD__ !important;
    border: __BW__ solid __BORDER__;
    border-radius: 16px;
    padding: 1.1rem 1.2rem;
    min-width: min(380px, 90vw);
}
.pop-title {
    font-weight: 800; font-size: 0.95rem; color: __MUTED__;
    margin-bottom: 0.6rem; line-height: 1.6;
}
.pop-size {font-weight: 800; color: __TEXT__; margin: 0.3rem 0 0.4rem 0;}

/* ---------- الترويسة المدمجة ---------- */
.hero-container {
    background: radial-gradient(circle at 10% 0%, rgba(212, 175, 55, 0.18) 0%, rgba(212, 175, 55, 0) 45%), __ACCENT_BG__;
    border: 1px solid rgba(212, 175, 55, 0.75);
    border-radius: 16px;
    padding: 1.15rem 1.6rem;
    margin: 0.5rem 0 1rem 0;
    box-shadow: __SHADOW__;
}
.hero-flex {display: flex; align-items: center; gap: 1.3rem;}
.hero-logo {flex: 0 0 auto; line-height: 0;}
.hero-text {flex: 1 1 auto; min-width: 0;}
.hero-badge {
    display: inline-flex; align-items: center; gap: 8px;
    background: rgba(212, 175, 55, 0.16);
    border: 1px solid rgba(247, 227, 150, 0.5);
    color: __ACCENT_TEXT__;
    padding: 3px 12px; border-radius: 999px;
    font-size: 0.82rem; font-weight: 700;
    margin-bottom: 0.35rem;
}
.live-dot {
    width: 8px; height: 8px; background-color: #34d399; border-radius: 50%;
    display: inline-block; box-shadow: 0 0 8px #34d399;
}
.hero-title {
    color: #ffffff; font-size: 2rem; font-weight: 900; line-height: 1.25; margin: 0; padding: 0;
}
.hero-title span {color: __ACCENT_TEXT__; font-weight: 700; font-size: 1.15rem; margin: 0 8px;}
.hero-subtitle {
    color: #E2E8F0; font-size: 0.95rem; margin: 0.3rem 0 0 0; line-height: 1.7; max-width: 780px;
}

/* ---------- التنقل بين الوضعين (بديل الراديو) ---------- */
.st-key-nav {
    background: __CARD__;
    border: __BW__ solid __BORDER__;
    border-radius: 16px;
    padding: 6px;
    box-shadow: __SHADOW__;
    margin: 0 0 1.1rem 0;
}
.st-key-nav [data-testid="stHorizontalBlock"] {gap: 6px;}
.st-key-nav .stButton > button {
    width: 100%; border: none !important; border-radius: 12px !important; box-shadow: none !important;
    min-height: __BTN_MIN_H__; font-weight: 800 !important;
}
.st-key-nav .stButton > button[kind="secondary"],
.st-key-nav .stButton > button[data-testid="stBaseButton-secondary"] {
    background: transparent !important; color: __TEXT__ !important;
}
.st-key-nav .stButton > button[kind="primary"],
.st-key-nav .stButton > button[data-testid="stBaseButton-primary"] {
    background: __PRIMARY__ !important; color: __ON_PRIMARY__ !important;
}

/* ---------- بطاقات الأقسام ---------- */
.st-key-searchcard, .st-key-actions {
    background: __CARD__;
    border: __BW__ solid __BORDER__;
    border-radius: 16px;
    padding: 1.1rem 1.25rem;
    box-shadow: __SHADOW__;
    margin-bottom: 1.1rem;
}
.search-label {
    color: __TEXT__; font-weight: 800; font-size: __LABEL_REM__rem;
    margin-bottom: 0.6rem; display: block; line-height: 1.7;
}

/* ---------- حقول الإدخال والقوائم ---------- */
.stTextInput [data-baseweb="input"], .stTextInput [data-baseweb="base-input"] {
    border-radius: 16px !important; background: __INPUT_BG__ !important;
}
.stTextInput [data-baseweb="input"] {border: __BW__ solid __BORDER__ !important; overflow: hidden;}
.stTextInput input {
    min-height: __BTN_MIN_H__; padding: 0.7rem 1rem !important; font-size: __CARD_REM__rem !important;
    color: __TEXT__ !important; background: transparent !important; border: none !important;
}
.stTextInput [data-baseweb="input"]:focus-within {
    border-color: __PRIMARY__ !important; box-shadow: 0 0 0 3px rgba(6, 78, 59, 0.16);
}
[data-baseweb="select"] > div {
    border-radius: 16px !important; border: __BW__ solid __BORDER__ !important;
    background: __INPUT_BG__ !important; min-height: __BTN_MIN_H__;
}
[data-baseweb="select"] div, [data-baseweb="select"] span {color: __TEXT__ !important;}
ul[role="listbox"], [data-baseweb="menu"] {background: __CARD__ !important;}
ul[role="listbox"] li, [data-baseweb="menu"] li {color: __TEXT__ !important;}

/* ---------- الأزرار ---------- */
.stButton > button, .stDownloadButton > button {
    min-height: __BTN_MIN_H__ !important;
    padding: __BTN_PAD__ !important;
    font-size: __BTN_REM__rem !important;
    border-radius: 16px !important;
    font-weight: 800 !important;
    transition: transform 0.12s ease, box-shadow 0.12s ease;
}
.stButton > button:hover, .stDownloadButton > button:hover {
    transform: translateY(-1px); box-shadow: 0 8px 18px -10px rgba(15, 23, 42, 0.4);
}
.stButton > button p, .stDownloadButton > button p, [data-testid="stPopover"] button p {color: inherit !important;}
.stButton > button[kind="primary"], .stButton > button[data-testid="stBaseButton-primary"] {
    background: __PRIMARY__ !important; color: __ON_PRIMARY__ !important; border: 1.5px solid #D4AF37 !important;
}
.stButton > button[kind="secondary"], .stButton > button[data-testid="stBaseButton-secondary"],
.stDownloadButton > button {
    background-color: __CARD__ !important; color: __TEXT__ !important; border: __BW__ solid __BORDER__ !important;
}

/* ---------- لافتة الآية ---------- */
.quran-banner {
    background: __QURAN_BG__;
    border: 1.5px solid #D4AF37;
    border-radius: 16px;
    padding: 1.5rem 1.8rem;
    margin: 0.2rem 0 1.1rem 0;
    text-align: center;
    box-shadow: __SHADOW__;
}
.quran-verse-text {
    font-family: 'Amiri', serif !important; font-size: __VERSE_REM__rem; font-weight: 700;
    color: __QURAN_TEXT__; line-height: __LINE_H__; margin: 0; text-align: center; direction: rtl;
}
.quran-meta {
    display: inline-block; margin-top: 0.7rem; background: #064e3b; color: #F7E396;
    padding: 4px 16px; border-radius: 999px; font-size: 0.92rem; font-weight: 700;
}

/* ---------- بطاقات التفسير ---------- */
.tafsir-card {
    background-color: __CARD__;
    border: __BW__ solid __BORDER__;
    border-inline-start: 6px solid #064e3b;
    border-radius: 16px;
    padding: 1.5rem 1.8rem;
    line-height: __LINE_H__;
    font-size: __CARD_REM__rem;
    color: __TEXT__;
    margin-top: 0.6rem;
    box-shadow: __SHADOW__;
}
.tafsir-card table {border-collapse: collapse; width: 100%;}
.tafsir-card th, .tafsir-card td {border: 1px solid __BORDER__; padding: 6px 10px;}

/* ---------- التبويبات ---------- */
.stTabs [data-baseweb="tab-list"] {
    gap: 6px; direction: __DIR__; background: __CARD__; border: __BW__ solid __BORDER__;
    padding: 6px; border-radius: 16px; flex-wrap: wrap; box-shadow: __SHADOW__;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 12px; padding: 8px 16px; font-weight: 800; font-size: __BTN_REM__rem; color: __TEXT__;
}
.stTabs [aria-selected="true"] {background: __PRIMARY__ !important; color: __ON_PRIMARY__ !important;}
.stTabs [aria-selected="true"] p {color: __ON_PRIMARY__ !important;}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {display: none;}

/* ---------- الشات ---------- */
.chat-welcome-box {
    background: __CARD__;
    border: __BW__ solid __BORDER__;
    border-inline-start: 6px solid #C59B27;
    border-radius: 16px;
    padding: 1.2rem 1.5rem;
    box-shadow: __SHADOW__;
}
.chat-welcome-box .cw-title {
    color: __TEXT__; font-weight: 800; font-size: __HEAD_REM__rem; margin: 0 0 0.35rem 0;
}
.chat-welcome-box .cw-desc {
    color: __MUTED__; margin: 0; font-size: __LABEL_REM__rem; line-height: __LINE_H__;
}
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
[data-testid="stBottom"], [data-testid="stBottom"] > div {background: __APP_SOLID__ !important;}
[data-testid="stChatInput"] {
    border-radius: 16px; border: __BW__ solid __BORDER__; background: __INPUT_BG__; box-shadow: __SHADOW__;
}
[data-testid="stChatInput"] textarea {color: __TEXT__ !important; direction: __DIR__;}

/* ---------- بطاقات الميزات ---------- */
.feature-box {
    background: __CARD__;
    border: __BW__ solid __BORDER__;
    border-top: 4px solid #C59B27;
    border-radius: 16px;
    padding: 1.3rem 1.4rem;
    min-height: 170px;
    box-shadow: __SHADOW__;
}
.feature-box .fb-title {
    color: __TEXT__; font-weight: 800; margin: 0 0 0.5rem 0; font-size: __HEAD_REM__rem;
}
.feature-box .fb-desc {
    color: __MUTED__; font-size: __LABEL_REM__rem; margin: 0; line-height: __LINE_H__;
}

/* ---------- الشريط الجانبي ---------- */
section[data-testid="stSidebar"] {
    background-color: __SIDEBAR_BG__;
    border-inline-end: __BW__ solid __BORDER__;
    direction: __DIR__;
    text-align: __ALIGN__;
}
.sidebar-brand {
    background: __ACCENT_BG__;
    border: 1px solid rgba(212, 175, 55, 0.75);
    border-radius: 16px;
    padding: 1rem 0.9rem;
    text-align: center;
    margin-bottom: 0.8rem;
}
.sidebar-brand-title {
    color: __ACCENT_TEXT__; margin: 0.4rem 0 0.1rem 0; font-weight: 900; font-size: 1.35rem; text-align: center;
}
.sidebar-brand-sub {color: #E2E8F0; margin: 0; font-size: 0.85rem; text-align: center;}
.side-h {
    color: __TEXT__; font-weight: 800; font-size: 1rem; margin: 0.9rem 0 0.5rem 0;
}
.side-h.sep {border-top: 1px solid __BORDER__; padding-top: 1rem; margin-top: 1.1rem;}
.side-ok {
    background: #e8f5ee; border: 1px solid #b7dec9; border-radius: 16px; padding: 10px 12px;
    color: #064e3b !important; font-size: 0.9rem; font-weight: 700;
}
section[data-testid="stSidebar"] .stButton > button {
    justify-content: flex-start; text-align: start; min-height: 44px !important;
    padding: 0.5rem 0.9rem !important; margin-bottom: 2px;
}

/* ---------- التذييل ---------- */
.custom-footer {
    margin-top: 2.5rem; padding: 1.1rem 1.4rem; background: __ACCENT_BG__;
    border: 1px solid rgba(212, 175, 55, 0.75); border-radius: 16px; text-align: center;
}
.custom-footer-label {
    color: #E2E8F0; font-size: 0.95rem; font-weight: 700; margin: 0 0 0.2rem 0; text-align: center;
}
.custom-footer-author {
    color: __ACCENT_TEXT__; font-size: 1.15rem; font-weight: 800; letter-spacing: 0.6px; margin: 0;
    direction: ltr; display: inline-block;
}

/* ---------- الجوال ---------- */
@media (max-width: 768px) {
    .block-container {padding-left: 0.9rem; padding-right: 0.9rem;}
    .hero-container {padding: 1rem 1.1rem;}
    .hero-flex {gap: 0.9rem;}
    .hero-logo svg {width: 46px; height: 46px;}
    .hero-title {font-size: 1.55rem;}
    .hero-subtitle {font-size: 0.88rem;}
    .quran-banner {padding: 1.1rem 1rem;}
    .quran-verse-text {font-size: __VERSE_MOBILE_REM__rem;}
    .tafsir-card {padding: 1.1rem 1.1rem;}
    .topbar-sub {display: none;}
    .feature-box {min-height: 0;}
}
"""

_css_tokens = {
    "DIR": dir_attr,
    "ALIGN": align_attr,
    "APP_BG": app_bg,
    "APP_SOLID": app_solid,
    "CARD": card_bg,
    "INPUT_BG": input_bg,
    "SIDEBAR_BG": sidebar_bg,
    "TEXT": text_main,
    "MUTED": text_muted,
    "BORDER": border_col,
    "BW": border_w,
    "ACCENT_BG": accent_bg,
    "ACCENT_TEXT": accent_text,
    "PRIMARY": primary,
    "ON_PRIMARY": on_primary,
    "QURAN_BG": quran_bg,
    "QURAN_TEXT": quran_text,
    "SHADOW": shadow,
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


def run_async(coro):
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            with concurrent.futures.ThreadPoolExecutor() as pool:
                return pool.submit(asyncio.run, coro).result()
    except RuntimeError:
        pass
    return asyncio.run(coro)


async def query_tafsir_mcp_single(api_key: str, prompt: str, system_instruction: str) -> str:
    client = genai.Client(api_key=api_key)
    async with streamablehttp_client(TAFSIR_MCP_URL) as streams:
        read_stream, write_stream = streams[0], streams[1]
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
            return response.text or "No matching result found."


async def query_tafsir_mcp_chat(api_key: str, messages: list, system_instruction: str) -> str:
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
            await session.initialize()
            response = await client.aio.models.generate_content(
                model="gemini-2.5-flash",
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    tools=[session],
                    temperature=0.25,
                ),
            )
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
        f"Part 5: Reasons for revelation (Asbab Al-Nuzul, if documented) and practical spiritual lessons written in ({target_lang})."
    )
    user_prompt = (
        f"Search authentic Tafsir sources for: ({query}).\n"
        f"Preferred Tafsir source: {tafsir_book}.\n"
        f"Output language: {target_lang}.\n"
        "Strictly split the output into 5 parts separated by ===SPLIT===."
    )
    return run_async(query_tafsir_mcp_single(api_key, user_prompt, system_instruction))


def fetch_domain_chat_reply(api_key: str, messages: list, tafsir_book: str, target_lang: str) -> str:
    system_instruction = (
        "You are an AI assistant strictly specialized in ONLY two domains:\n"
        "1. Quranic Tafsir & Sciences (verse explanations, word meanings, reasons for revelation, scholarly comparisons).\n"
        "2. Quranic Pronunciation & Recitation (full Arabic diacritics/Tashkeel, vowel movements, Tajweed rules, articulation points, Qira'at phonetic rules like Imalah, Tashil, Madd, and Wasl).\n\n"
        "STRICT RULES:\n"
        f"- RESPONSE LANGUAGE: Always reply in ({target_lang}) in a clear, patient, easy-to-read structure suitable for seniors and learners, while keeping quoted Quranic words in fully vocalized Arabic script.\n"
        f"- DOMAIN BOUNDARY: If the user asks about anything unrelated to Quranic Tafsir or Quranic pronunciation/Tajweed, politely decline in ({target_lang}) and remind them you only assist with Quran Tafsir and pronunciation.\n"
        f"- VERIFICATION: Always use the Tafsir MCP tools to verify verses and Tafsir sources (preferred source: {tafsir_book}).\n"
        "- PRONUNCIATION GUIDE: When asked how to pronounce a Quranic word or verse, show it with full Tashkeel and break down the pronunciation syllable-by-syllable with clear Tajweed notes."
    )
    return run_async(query_tafsir_mcp_chat(api_key, messages, system_instruction))


def render_audio_player(text_to_read: str, tts_lang: str, play_label: str, stop_label: str, dir_str: str):
    clean_text = re.sub(r"[#*`_﴿﴾]", "", text_to_read)[:2500]
    payload = json.dumps(clean_text)
    lang_json = json.dumps(tts_lang)
    html_code = f"""
    <div style="direction:{dir_str}; display:flex; gap:10px; align-items:center; flex-wrap:wrap; font-family:sans-serif;">
      <button onclick="speakText()" style="background:#064e3b; color:#fff; border:2px solid #D4AF37; border-radius:14px; padding:10px 18px; font-size:16px; font-weight:bold; cursor:pointer;">
        {play_label}
      </button>
      <button onclick="stopText()" style="background:#991b1b; color:#fff; border:none; border-radius:14px; padding:10px 18px; font-size:16px; font-weight:bold; cursor:pointer;">
        {stop_label}
      </button>
    </div>
    <script>
      function speakText() {{
        if (!('speechSynthesis' in window)) return;
        window.speechSynthesis.cancel();
        const utter = new SpeechSynthesisUtterance({payload});
        utter.lang = {lang_json};
        utter.rate = 0.9;
        window.speechSynthesis.speak(utter);
      }}
      function stopText() {{
        if ('speechSynthesis' in window) window.speechSynthesis.cancel();
      }}
    </script>
    """
    components.html(html_code, height=56)


# ================= الشريط العلوي النحيف: عنوان مصغّر + قائمة الإعدادات المنبثقة =================
top_brand_col, top_settings_col = st.columns([3, 2])

with top_brand_col:
    st.markdown(
        '<div class="topbar-brand">'
        f'<span class="topbar-title">{T["brand_title"]}</span>'
        f'<span class="topbar-sub">{T["brand_sub"]}</span>'
        "</div>",
        unsafe_allow_html=True,
    )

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
    for i, (label, prompt_val) in enumerate(T["examples"]):
        st.button(
            label,
            key=f"example_btn_{i}",
            use_container_width=True,
            on_click=trigger_example,
            args=(prompt_val,),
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

        col_input, col_btn = st.columns([4.8, 1.3])
        with col_input:
            user_query = st.text_input(
                "Query",
                placeholder=T["search_ph"],
                label_visibility="collapsed",
            )
        with col_btn:
            search_btn = st.button(T["search_btn"], type="primary", use_container_width=True)

    active_query = ""
    if search_btn and user_query.strip():
        active_query = user_query.strip()
    elif st.session_state.trigger_query:
        active_query = st.session_state.trigger_query
        st.session_state.trigger_query = ""

    if active_query:
        if not api_key:
            st.warning("⚠️ GEMINI_API_KEY is missing.")
        else:
            with st.spinner(T["spinner_tafsir"]):
                try:
                    raw_output = fetch_structured_tafsir(
                        api_key, active_query, tafsir_choice, T["ai_lang_name"]
                    )
                    st.session_state.last_query = active_query
                    st.session_state.last_result = raw_output
                except Exception as e:
                    st.error(f"Error: {e}")

    if st.session_state.last_result:
        parts = [p.strip() for p in st.session_state.last_result.split("===SPLIT===")]

        if len(parts) >= 3:
            verse_text = re.sub(r"[﴿﴾]", "", parts[0]).strip()
            verse_meta = parts[1]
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

        # قارئ صوتي + أزرار التحميل والانتقال للشات
        with st.container(key="actions"):
            act1, act2, act3 = st.columns([2.4, 1.3, 1.8])
            with act1:
                st.markdown(f"**{T['listen_label']}**")
                render_audio_player(
                    tafsir_body, T["tts_lang"], T["play_audio"], T["stop_audio"], dir_attr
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
                        ai_reply = fetch_domain_chat_reply(
                            api_key, recent_messages, tafsir_choice, T["ai_lang_name"]
                        )
                        st.markdown(ai_reply)
                        render_audio_player(
                            ai_reply, T["tts_lang"], T["play_audio"], T["stop_audio"], dir_attr
                        )
                        st.session_state.chat_history.append({"role": "assistant", "content": ai_reply})
                    except Exception as e:
                        st.error(f"Error: {e}")

# ================= التذييل الأكاديمي المطلوب =================
footer_html = (
    '<div class="custom-footer">'
    f'<div class="custom-footer-label">{T["footer_label"]}</div>'
    '<div class="custom-footer-author">Salim Mubarak - 445006425</div>'
    "</div>"
)
st.markdown(footer_html, unsafe_allow_html=True)
