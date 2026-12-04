"""Pure-Python input validation for clarification."""
MAX_CLARIFICATIONS = 3


def normalize_request(args):
    """Validate model-generated payload; fallback to a useful free-text question."""
    question = args.get("question")
    question = question.strip() if isinstance(question, str) else ""
    options = args.get("options")
    if not isinstance(options, list):
        options = []
    clean = []
    for value in options:
        if isinstance(value, str) and value.strip() and value.strip().casefold() not in {v.casefold() for v in clean}:
            clean.append(value.strip()[:300])
    if len(clean) < 2:
        clean = ["Teknik destek (hesap, şifre, giriş)", "Ticari/operasyonel destek (kargo, fiyat, iade)", "Dosya işlemleri"]
    return {"question": question[:500] or "Hangi konuda yardımcı olmamı istersiniz?", "options": clean[:5]}


def parse_selection(payload, raw):
    """Return structured resume value; invalid input raises ValueError."""
    raw = raw.strip()
    if raw.casefold() in {"/cancel", "/iptal"}:
        return {"cancelled": True}
    if not raw:
        raise ValueError("Boş cevap geçersiz.")
    if raw.isdecimal():
        try:
            index = int(raw)
        except ValueError:
            raise ValueError("Geçersiz seçenek numarası.") from None
        if not 1 <= index <= len(payload["options"]):
            raise ValueError("Listeden geçerli bir numara seçin.")
        return {"selected_option": index, "selected_text": payload["options"][index - 1]}
    return {"selected_option": None, "selected_text": raw}


