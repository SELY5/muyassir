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
        "lang_label": "🌐 زبان منتخب کریں:",
        "vision_label": "👓 بصارت کا آرام دہ موڈ:",
        "vision_modes": {
            "standard": "🎨 معیاری",
            "seniors": "👴 بزرگ اور دور کی نظر (بڑا فونٹ)",
            "high_contrast": " kontrast ہائی کنٹراسٹ",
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
        "lang_label": "🌐 Langue :",
        "vision_label": "👓 Mode de Confort Visuel :",
        "vision_modes": {
            "standard": "🎨 Standard",
            "seniors": "👴 Seniors & Hypermétropie (Grand Texte)",
            "high_contrast": " kontrast Contraste Élevé",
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
        "lang_label": "🌐 Dil Seçimi:",
        "vision_label": "👓 Görünüm Modu:",
        "vision_modes": {
            "standard": "🎨 Standart",
            "seniors": "👴 Yaşlılar ve Yakın Görme (Büyük Yazı)",
            "high_contrast": " kontrast Yüksek Kontrast",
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
        "lang_label": "🌐 Bahasa:",
        "vision_label": "👓 Mode Kenyamanan Mata:",
        "vision_modes": {
            "standard": "🎨 Standar",
            "seniors": "👴 Lansia & Rabun Dekat (Huruf Besar)",
            "high_contrast": " kontrast Kontras Tinggi",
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
    st.session_state.line_spacing = "2.05"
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

T = LANGUAGES[st.session_state.ui_lang]
dir_attr = T["dir"]
align_attr = T["align"]
opp_align = "left" if align_attr == "right" else "right"

# حساب الألوان والأحجام بناءً على نمط الرؤية المختار
v_mode = st.session_state.vision_mode
scale = st.session_state.font_scale
line_h = st.session_state.line_spacing

if v_mode == "high_contrast":
    app_bg = "#FFFFFF"
    card_bg = "#FFFFFF"
    sidebar_bg = "#F4F4F4"
    text_main = "#000000"
    text_muted = "#111111"
    border_col = "#000000"
    border_w = "2.5px"
    accent_bg = "#000000"
    accent_text = "#FFD700"
    quran_bg = "#FFFDF0"
    quran_text = "#000000"
elif v_mode == "dark_comfort":
    app_bg = "#0B1220"
    card_bg = "#131C31"
    sidebar_bg = "#0F172A"
    text_main = "#F8FAFC"
    text_muted = "#CBD5E1"
    border_col = "#334155"
    border_w = "1.5px"
    accent_bg = "#064E3B"
    accent_text = "#FDE68A"
    quran_bg = "#182238"
    quran_text = "#FEF3C7"
else:
    app_bg = "radial-gradient(circle at top right, #f2f7f4 0%, #faf9f5 55%, #f3f1ea 100%)"
    card_bg = "#FFFFFF"
    sidebar_bg = "#F6F9F7"
    text_main = "#1E293B"
    text_muted = "#475569"
    border_col = "#D8E2DC"
    border_w = "1.2px"
    accent_bg = "linear-gradient(135deg, #042f2e 0%, #064e3b 55%, #0b6e53 100%)"
    accent_text = "#F7E396"
    quran_bg = "linear-gradient(180deg, #fffdf7 0%, #faf5e6 100%)"
    quran_text = "#042F2E"

btn_pad = "0.85rem 1.3rem" if v_mode in ("seniors", "high_contrast") else "0.62rem 1.15rem"
btn_min_h = "54px" if v_mode in ("seniors", "high_contrast") else "44px"
verse_font_rem = round(1.8 * scale, 2)
verse_mobile_rem = round(1.4 * scale, 2)
card_font_rem = round(1.1 * scale, 2)
label_font_rem = round(1.02 * scale, 2)
btn_font_rem = round(1.0 * scale, 2)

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

SIDEBAR_LOGO_SVG = LOGO_SVG.replace('width="74" height="74"', 'width="60" height="60"')

# ================= CSS الديناميكي للغات وأنماط الرؤية =================
st.markdown(
    f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Amiri:wght@400;700&family=Tajawal:wght@400;500;700;800;900&display=swap');

#MainMenu {{visibility: hidden;}}
footer {{visibility: hidden;}}
[data-testid="stToolbar"] {{visibility: hidden;}}
[data-testid="stDecoration"] {{display: none;}}

html, body, [class*="css"], .stMarkdown, .stTextInput, .stButton, .stSelectbox, .stRadio {{
    font-family: 'Tajawal', sans-serif !important;
    direction: {dir_attr};
    text-align: {align_attr};
}}

.stApp {{
    background: {app_bg};
    color: {text_main};
}}

.a11y-header {{
    background: {card_bg};
    border: {border_w} solid {border_col};
    border-radius: 16px;
    padding: 0.75rem 1.1rem;
    margin-bottom: 0.8rem;
    font-weight: 800;
    color: {text_main};
    font-size: {label_font_rem}rem;
}}

.hero-container {{
    background: {accent_bg};
    border: 2px solid #D4AF37;
    border-radius: 22px;
    padding: 1.7rem 2.1rem;
    margin-bottom: 1.2rem;
    box-shadow: 0 18px 40px -12px rgba(4, 47, 46, 0.28);
}}

.hero-flex {{
    display: flex;
    align-items: center;
    gap: 1.4rem;
    flex-wrap: wrap;
}}

.hero-badge {{
    display: inline-flex;
    align-items: center;
    gap: 8px;
    background: rgba(212, 175, 55, 0.18);
    border: 1px solid rgba(247, 227, 150, 0.55);
    color: {accent_text};
    padding: 4px 14px;
    border-radius: 999px;
    font-size: 0.88rem;
    font-weight: 700;
    margin-bottom: 0.45rem;
}}

.live-dot {{
    width: 9px;
    height: 9px;
    background-color: #34d399;
    border-radius: 50%;
    display: inline-block;
    box-shadow: 0 0 8px #34d399;
}}

.hero-title {{
    color: #ffffff;
    font-size: 2.25rem;
    font-weight: 900;
    margin: 0;
    line-height: 1.2;
}}

.hero-title span {{
    color: {accent_text};
    font-weight: 700;
    font-size: 1.3rem;
    margin: 0 8px;
}}

.hero-subtitle {{
    color: #E2E8F0;
    font-size: {label_font_rem}rem;
    margin: 0.45rem 0 0 0;
    line-height: 1.65;
    max-width: 850px;
}}

div[data-testid="stRadio"] > div {{
    background: {card_bg};
    border: {border_w} solid {border_col};
    border-radius: 16px;
    padding: 6px;
    gap: 8px;
    justify-content: center;
}}

div[data-testid="stRadio"] > div > label {{
    border-radius: 12px;
    padding: {btn_pad} !important;
    margin: 0 !important;
    font-weight: 800 !important;
    font-size: {btn_font_rem}rem !important;
    color: {text_main} !important;
}}

div[data-testid="stRadio"] > div > label:has(input:checked) {{
    background: #064e3b !important;
    color: #ffffff !important;
}}

div[data-testid="stRadio"] > div > label:has(input:checked) p {{
    color: #ffffff !important;
    font-weight: 800 !important;
}}

.search-label {{
    color: {text_main};
    font-weight: 800;
    font-size: {label_font_rem}rem;
    margin-bottom: 0.45rem;
    display: block;
}}

.stTextInput > div > div > input {{
    border-radius: 12px !important;
    border: {border_w} solid {border_col} !important;
    padding: 0.8rem 1rem !important;
    min-height: {btn_min_h} !important;
    font-size: {card_font_rem}rem !important;
    background-color: {card_bg} !important;
    color: {text_main} !important;
}}

.stButton > button, .stDownloadButton > button {{
    min-height: {btn_min_h} !important;
    padding: {btn_pad} !important;
    font-size: {btn_font_rem}rem !important;
    border-radius: 12px !important;
    font-weight: 800 !important;
}}

.stButton > button[kind="primary"] {{
    background: #064e3b !important;
    color: #ffffff !important;
    border: 2px solid #D4AF37 !important;
}}

.stButton > button[kind="secondary"], .stDownloadButton > button {{
    background-color: {card_bg} !important;
    color: {text_main} !important;
    border: {border_w} solid {border_col} !important;
}}

.quran-banner {{
    background: {quran_bg};
    border: 2px solid #D4AF37;
    border-radius: 18px;
    padding: 1.5rem 1.8rem;
    margin-top: 0.7rem;
    margin-bottom: 1.2rem;
    text-align: center;
}}

.quran-verse-text {{
    font-family: 'Amiri', serif !important;
    font-size: {verse_font_rem}rem;
    font-weight: 700;
    color: {quran_text};
    line-height: {line_h};
    margin: 0;
    text-align: center;
    direction: rtl;
}}

.quran-meta {{
    display: inline-block;
    margin-top: 0.6rem;
    background: #064e3b;
    color: #F7E396;
    padding: 4px 16px;
    border-radius: 999px;
    font-size: 0.95rem;
    font-weight: 700;
}}

.tafsir-card {{
    background-color: {card_bg};
    border: {border_w} solid {border_col};
    border-{align_attr}: 6px solid #064e3b;
    border-radius: 16px;
    padding: 1.6rem 1.8rem;
    line-height: {line_h};
    font-size: {card_font_rem}rem;
    color: {text_main};
    margin-top: 0.5rem;
}}

.chat-welcome-box {{
    background: {card_bg};
    border: {border_w} solid {border_col};
    border-{align_attr}: 6px solid #C59B27;
    border-radius: 16px;
    padding: 1.3rem 1.5rem;
    margin-bottom: 1rem;
}}

.chat-welcome-box h4 {{
    color: {text_main};
    font-weight: 800;
    font-size: {round(1.15 * scale, 2)}rem;
    margin: 0 0 0.4rem 0;
}}

.chat-welcome-box p {{
    color: {text_muted};
    margin: 0;
    font-size: {label_font_rem}rem;
    line-height: {line_h};
}}

[data-testid="stChatMessage"] {{
    background-color: {card_bg};
    border: {border_w} solid {border_col};
    border-radius: 16px;
    padding: 1.1rem 1.3rem;
    margin-bottom: 0.85rem;
    font-size: {card_font_rem}rem;
    line-height: {line_h};
    color: {text_main};
}}

.stTabs [data-baseweb="tab-list"] {{
    gap: 10px;
    direction: {dir_attr};
    background: {card_bg};
    border: {border_w} solid {border_col};
    padding: 6px;
    border-radius: 14px;
    flex-wrap: wrap;
}}

.stTabs [data-baseweb="tab"] {{
    border-radius: 10px;
    padding: 10px 18px;
    font-weight: 800;
    font-size: {btn_font_rem}rem;
    color: {text_main};
}}

.stTabs [aria-selected="true"] {{
    background: #064e3b !important;
    color: #ffffff !important;
}}

.feature-box {{
    background: {card_bg};
    border: {border_w} solid {border_col};
    border-top: 5px solid #C59B27;
    border-radius: 16px;
    padding: 1.4rem 1.5rem;
    height: 100%;
    margin-top: 0.8rem;
}}

.feature-box h4 {{
    color: {text_main};
    font-weight: 800;
    margin: 0 0 0.5rem 0;
    font-size: {round(1.15 * scale, 2)}rem;
}}

.feature-box p {{
    color: {text_muted};
    font-size: {label_font_rem}rem;
    margin: 0;
    line-height: {line_h};
}}

section[data-testid="stSidebar"] {{
    background-color: {sidebar_bg};
    border-{opp_align}: {border_w} solid {border_col};
    direction: {dir_attr};
    text-align: {align_attr};
}}

.sidebar-brand {{
    background: {accent_bg};
    border: 1.5px solid #D4AF37;
    border-radius: 16px;
    padding: 1.2rem 1rem;
    text-align: center;
    color: #ffffff;
    margin-bottom: 1.1rem;
}}

.sidebar-brand-title {{
    color: {accent_text};
    margin: 0.5rem 0 0.15rem 0;
    font-weight: 900;
    font-size: 1.45rem;
    text-align: center;
}}

.sidebar-brand-sub {{
    color: #E2E8F0;
    margin: 0;
    font-size: 0.88rem;
    text-align: center;
}}

.custom-footer {{
    margin-top: 3rem;
    padding: 1.4rem 1.5rem;
    background: {accent_bg};
    border: 2px solid #D4AF37;
    border-radius: 16px;
    text-align: center;
}}

.custom-footer-label {{
    color: #E2E8F0;
    font-size: 1rem;
    font-weight: 700;
    margin: 0 0 0.3rem 0;
    text-align: center;
}}

.custom-footer-author {{
    color: {accent_text};
    font-size: 1.22rem;
    font-weight: 800;
    letter-spacing: 0.6px;
    margin: 0;
    direction: ltr;
    display: inline-block;
}}

@media (max-width: 768px) {{
    .hero-container {{ padding: 1.3rem 1.2rem; }}
    .hero-title {{ font-size: 1.75rem; }}
    .quran-verse-text {{ font-size: {verse_mobile_rem}rem; }}
}}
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


async def query_tafsir_mcp_single(api_key: str, prompt: str, system_instruction: str) -> str:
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

    async with streamablehttp_client(TAFSIR_MCP_URL) as (read_stream, write_stream, _):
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
      <button onclick="speakText()" style="background:#064e3b; color:#fff; border:2px solid #D4AF37; border-radius:12px; padding:10px 18px; font-size:16px; font-weight:bold; cursor:pointer;">
        {play_label}
      </button>
      <button onclick="stopText()" style="background:#991b1b; color:#fff; border:none; border-radius:12px; padding:10px 18px; font-size:16px; font-weight:bold; cursor:pointer;">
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


# ================= شريط اللغة وإعدادات الرؤية العلوي المباشر =================
st.markdown(f'<div class="a11y-header">{T["a11y_bar_title"]}</div>', unsafe_allow_html=True)

a_col1, a_col2, a_col3, a_col4, a_col5, a_col6 = st.columns([1.3, 1.8, 1.2, 1.0, 1.0, 0.9])

with a_col1:
    lang_codes = list(LANGUAGES.keys())
    selected_lang = st.selectbox(
        T["lang_label"],
        options=lang_codes,
        index=lang_codes.index(st.session_state.ui_lang),
        format_func=lambda code: LANGUAGES[code]["name"],
    )
    if selected_lang != st.session_state.ui_lang:
        st.session_state.ui_lang = selected_lang
        st.rerun()

with a_col2:
    v_keys = list(T["vision_modes"].keys())
    selected_v = st.selectbox(
        T["vision_label"],
        options=v_keys,
        index=v_keys.index(st.session_state.vision_mode),
        format_func=lambda k: T["vision_modes"][k],
    )
    if selected_v != st.session_state.vision_mode:
        st.session_state.vision_mode = selected_v
        if selected_v == "seniors":
            st.session_state.font_scale = 1.35
            st.session_state.line_spacing = "2.5"
        elif selected_v == "high_contrast":
            st.session_state.font_scale = 1.25
            st.session_state.line_spacing = "2.25"
        else:
            st.session_state.font_scale = 1.0
            st.session_state.line_spacing = "2.05"
        st.rerun()

with a_col3:
    sp_keys = list(T["spacing_options"].keys())
    cur_sp = st.session_state.line_spacing if st.session_state.line_spacing in sp_keys else "2.25"
    selected_sp = st.selectbox(
        T["spacing_label"],
        options=sp_keys,
        index=sp_keys.index(cur_sp),
        format_func=lambda k: T["spacing_options"][k],
    )
    if selected_sp != st.session_state.line_spacing:
        st.session_state.line_spacing = selected_sp
        st.rerun()

with a_col4:
    st.markdown("<div style='height:27px;'></div>", unsafe_allow_html=True)
    if st.button(T["zoom_in"], use_container_width=True):
        if st.session_state.font_scale < 1.75:
            st.session_state.font_scale = round(st.session_state.font_scale + 0.15, 2)
            st.rerun()

with a_col5:
    st.markdown("<div style='height:27px;'></div>", unsafe_allow_html=True)
    if st.button(T["zoom_out"], use_container_width=True):
        if st.session_state.font_scale > 0.75:
            st.session_state.font_scale = round(st.session_state.font_scale - 0.15, 2)
            st.rerun()

with a_col6:
    st.markdown("<div style='height:27px;'></div>", unsafe_allow_html=True)
    if st.button(T["zoom_reset"], use_container_width=True):
        st.session_state.font_scale = 1.0
        st.session_state.vision_mode = "standard"
        st.session_state.line_spacing = "2.05"
        st.rerun()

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

    st.markdown(f"#### {T['sidebar_book']}")
    tafsir_choice = st.selectbox(
        T["sidebar_book"],
        T["books"],
        label_visibility="collapsed",
    )

    st.markdown("---")
    st.markdown(f"#### {T['sidebar_examples']}")
    for label, prompt_val in T["examples"]:
        if st.button(label, use_container_width=True):
            st.session_state.app_mode = "cards"
            st.session_state.trigger_query = prompt_val
            st.rerun()

    st.markdown("---")
    st.markdown(f"#### {T['sidebar_chat_ex']}")
    for c_label, c_prompt in T["chat_examples"]:
        if st.button(c_label, use_container_width=True):
            st.session_state.app_mode = "chat"
            st.session_state.pending_chat_prompt = c_prompt
            st.rerun()

    st.markdown("---")
    stored_key = get_api_key()
    if stored_key:
        api_key = stored_key
        st.markdown(
            f'<div style="background:#e8f5ee;border:1px solid #b7dec9;border-radius:12px;padding:10px 12px;color:#064e3b;font-size:0.9rem;font-weight:700;">{T["server_ok"]}</div>',
            unsafe_allow_html=True,
        )
    else:
        api_key = st.text_input(T["api_label"], type="password")

# ================= الترويسة والشعار =================
hero_html = (
    '<div class="hero-container">'
    '<div class="hero-flex">'
    f"<div>{LOGO_SVG}</div>"
    "<div>"
    f'<div class="hero-badge"><span class="live-dot"></span> {T["hero_badge"]}</div>'
    '<h1 class="hero-title">مُيَسِّر <span>| Muyassir</span></h1>'
    f'<p class="hero-subtitle">{T["hero_sub"]}</p>'
    "</div>"
    "</div>"
    "</div>"
)
st.markdown(hero_html, unsafe_allow_html=True)

# ================= شريط التبديل الرئيسي بين الوضعين =================
mode_options = [T["mode_cards"], T["mode_chat"]]
selected_mode_label = st.radio(
    "Mode",
    mode_options,
    index=0 if st.session_state.app_mode == "cards" else 1,
    horizontal=True,
    label_visibility="collapsed",
)
st.session_state.app_mode = "cards" if selected_mode_label == T["mode_cards"] else "chat"

# ==============================================================================
# الوضع الأول: بطاقات التفسير المنظّم
# ==============================================================================
if st.session_state.app_mode == "cards":
    st.markdown("<div style='margin-top:0.6rem;'></div>", unsafe_allow_html=True)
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
            f"Muyassir | مُيَسِّر\n"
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
            if st.button(T["ask_chat_btn"], use_container_width=True):
                st.session_state.app_mode = "chat"
                st.session_state.pending_chat_prompt = (
                    f"Explain the Tafsir and exact Arabic pronunciation/Tajweed of this verse: «{verse_text}» ({verse_meta})"
                )
                st.rerun()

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
                f'<div class="feature-box"><h4>{T["feat1_t"]}</h4><p>{T["feat1_d"]}</p></div>',
                unsafe_allow_html=True,
            )
        with c2:
            st.markdown(
                f'<div class="feature-box"><h4>{T["feat2_t"]}</h4><p>{T["feat2_d"]}</p></div>',
                unsafe_allow_html=True,
            )
        with c3:
            st.markdown(
                f'<div class="feature-box"><h4>{T["feat3_t"]}</h4><p>{T["feat3_d"]}</p></div>',
                unsafe_allow_html=True,
            )

# ==============================================================================
# الوضع الثاني: شات التفسير والنطق والتجويد
# ==============================================================================
else:
    st.markdown("<div style='margin-top:0.6rem;'></div>", unsafe_allow_html=True)

    c_head1, c_head2 = st.columns([4.4, 1.3])
    with c_head1:
        st.markdown(
            f'<div class="chat-welcome-box"><h4>{T["chat_box_t"]}</h4><p>{T["chat_box_d"]}</p></div>',
            unsafe_allow_html=True,
        )
    with c_head2:
        if st.button(T["clear_chat"], use_container_width=True):
            st.session_state.chat_history = []
            st.session_state.pending_chat_prompt = ""
            st.rerun()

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
    f'<p class="custom-footer-label">{T["footer_label"]}</p>'
    '<p class="custom-footer-author">Salim Mubarak - 445006425</p>'
    "</div>"
)
st.markdown(footer_html, unsafe_allow_html=True)
