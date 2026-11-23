import httpx
from sqlalchemy import text

from data import scrape_youtube as yt

VTT = """WEBVTT
Kind: captions
Language: mg

1
00:00:01.000 --> 00:00:03.000
Salama <c>tsara</c> daholo

00:00:03.000 --> 00:00:05.000
Salama <c>tsara</c> daholo

2
00:00:05.000 --> 00:00:08.000
Ity ny hira gasy
"""

INFO = {"title": "Hira gasy", "uploader": "Tarika Demo", "upload_date": "20240315",
        "webpage_url": "https://www.youtube.com/watch?v=abc", "description": "Description de secours",
        "subtitles": {}, "automatic_captions": {"mg": [{"ext": "json3", "url": "x"}, {"ext": "vtt", "url": "https://sub/mg.vtt"}]}}


def test_vtt_to_text_removes_timestamps_and_repeats():
    assert yt.vtt_to_text(VTT) == "Salama tsara daholo Ity ny hira gasy"


def test_pick_subtitle_prefers_vtt_and_language():
    assert yt.pick_subtitle_url(INFO, ["mg", "fr"]) == ("mg", "https://sub/mg.vtt")
    assert yt.pick_subtitle_url({"subtitles": {}}, ["mg"]) is None


def test_build_record_date_and_fallback():
    rec = yt.build_record(INFO, None)
    assert rec["date_origin"] == "2024-03-15" and rec["content"] == "Description de secours" and not rec["has_subtitles"]


def test_run_inserts_video_with_subtitles(engine):
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, text=VTT)))
    s = yt.run(engine, client, source_id=2, urls=["https://www.youtube.com/watch?v=abc"], langs=["mg"],
               max_items=5, delay=0, language="mg", dry_run=False, fetch=lambda u, n: [INFO], log=lambda *_: None)
    assert s["inserted"] == 1 and s["with_subtitles"] == 1
    again = yt.run(engine, client, source_id=2, urls=["u"], langs=["mg"], max_items=5, delay=0, language="mg",
                   dry_run=False, fetch=lambda u, n: [INFO], log=lambda *_: None)
    assert again["duplicates"] == 1
    with engine.connect() as c:
        r = c.execute(text("SELECT media_type, creator, content FROM texte_brut")).one()
        assert r.media_type == "video" and r.creator == "Tarika Demo" and r.content.startswith("Salama")
