from preprocessing import clean, dedupe, language, quality, tokenize_mg

from preprocessing.demo_seed import FR, MG


# ---- nettoyage
def test_clean_normalizes_apostrophes_spaces_and_invisible_chars():
    raw = "Ny\u00a0tantaran\u2019i\u200b  Madagasikara\r\n\r\n\r\n\r\nDia   tsara."
    out = clean.clean_text(raw)
    assert "tantaran'i" in out and "\u200b" not in out and "  " not in out
    assert "\n\n\n" not in out


def test_clean_removes_html_urls_refs_and_keeps_diacritics():
    raw = "<p>Ny fôka &amp; ny àla[1] https://exemple.mg/page dia tsara [modifier]</p>"
    out = clean.clean_text(raw)
    assert out == "Ny fôka & ny àla dia tsara"


def test_clean_drops_short_lines_only_when_asked():
    raw = "Titre\nIty ny andalana lava ampy hijanonana eto\n***"
    assert "Titre" in clean.clean_text(raw)
    assert clean.clean_text(raw, min_line_words=3) == "Ity ny andalana lava ampy hijanonana eto"


# ---- segmentation
def test_words_split_apostrophe_keep_hyphen():
    assert tokenize_mg.words("tantaran'i zava-nitranga 1895") == ["tantaran", "i", "zava-nitranga", "1895"]


def test_sentences_handle_abbreviations_initials_and_ellipsis():
    s = tokenize_mg.sentences("Dr. Rakoto dia nandeha. Izy no tonga any... Ary J. Rabe koa. Ny taona 1895.")
    assert s == ["Dr. Rakoto dia nandeha.", "Izy no tonga any...", "Ary J. Rabe koa.", "Ny taona 1895."]


def test_sentences_verse_mode_keeps_lines():
    assert tokenize_mg.sentences("Hira voalohany\nHira faharoa", mode="verse") == ["Hira voalohany", "Hira faharoa"]


# ---- langue
def test_language_detection():
    assert language.detect_language(MG)[0] == "mg"
    assert language.detect_language(FR)[0] == "fr"
    assert language.detect_language("Salama tsara")[0] == "unknown"   # trop court


# ---- doublons
def test_content_hash_ignores_case_punctuation_and_spacing():
    assert dedupe.content_hash("Ny  Tantara, dia tsara!") == dedupe.content_hash("ny tantara dia   tsara")
    assert dedupe.content_hash("ny tantara") != dedupe.content_hash("ny hira")


def test_near_duplicate_detection():
    base = MG
    variant = MG.replace("maro", "betsaka")                     # un seul mot change
    other = "Ireo vahoaka dia nitaingina sambo hiala tany ivelany ary nandalo ranomasina lavitra be nandritra ny volana maromaro"
    assert dedupe.find_near_duplicate(variant, [(7, base)]) is not None
    assert dedupe.find_near_duplicate(other, [(7, base)]) is None


# ---- qualité
def test_quality_orders_texts_sensibly():
    good = quality.score_text(MG)["score"]
    french = quality.score_text(FR)["score"]
    spam = quality.score_text("tsara " * 60)["score"]
    garbage = quality.score_text("@@## 123 456 $$ %% ^^ 789 ## !! ?? 000 " * 5)["score"]
    assert good > 0.8 > french
    assert spam < good - 0.2
    assert garbage < 0.3
    assert 0.0 <= good <= 1.0


def test_quality_empty_is_zero():
    assert quality.score_text("")["score"] == 0.0


def test_api_text_helpers_match_pipeline():
    """Les fonctions de l'API (comptage, empreinte) doivent donner les mêmes résultats que le pipeline."""
    from app.services import text_utils as api
    for sample in (MG, FR, "Ny tantaran'i Madagasikara, zava-nitranga 1895.", "  Mots   espacés \n et ponctuation !? "):
        assert api.words(sample) == tokenize_mg.words(sample)
        assert api.content_hash(sample) == dedupe.content_hash(sample)
