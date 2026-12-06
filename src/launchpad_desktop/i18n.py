"""Qt translation entry point; untranslated German source is the fallback."""
from pathlib import Path


def language_preference(value):
    return value if value in ("system", "de", "en") else "system"


def resolved_language(value, locale_name):
    value = language_preference(value)
    return ("en" if locale_name.lower().startswith("en") else "de") if value == "system" else value


def tr(text):
    # Pure domain/help tests can run without Qt.
    try:
        from PySide6.QtCore import QCoreApplication
    except ImportError:
        return text
    return QCoreApplication.translate("LaunchpadDesktop", text)


def install_language(app, settings):
    from PySide6.QtCore import QLocale, QTranslator

    language = resolved_language(settings.value("appearance/language", "system", type=str"),
                                 QLocale.system().name())
    if language != "en":
        return None
    translator = QTranslator(app)
    catalog = Path(__file__).resolve().parent / "translations" / "launchpad_en.qm"
    if translator.load(str(catalog)) and app.installTranslator(translator):
        return translator
    return None
