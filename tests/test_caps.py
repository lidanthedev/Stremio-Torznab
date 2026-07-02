from __future__ import annotations

from lxml import etree

from app.torznab.caps import render_caps


def test_caps_xml_well_formed() -> None:
    xml = render_caps(title="stremio-torznab", server_url="https://example.test/api")
    etree.fromstring(xml.encode("utf-8"))


def test_caps_advertises_caps_and_tvsearch() -> None:
    xml = render_caps(title="stremio-torznab", server_url="https://example.test/api")
    root = etree.fromstring(xml.encode("utf-8"))
    assert root.tag == "caps"
    searching = root.find("searching")
    assert searching is not None

    fn_map = {child.tag: child.attrib for child in searching}
    assert fn_map["tv-search"]["available"] == "yes"
    assert "season" in fn_map["tv-search"]["supportedParams"]
    assert fn_map["movie-search"]["available"] == "yes"
    assert "imdbid" in fn_map["movie-search"]["supportedParams"]


def test_caps_has_categories() -> None:
    xml = render_caps(title="t", server_url="u")
    root = etree.fromstring(xml.encode("utf-8"))
    cats = root.find("categories")
    assert cats is not None
    cat_ids = [int(c.get("id")) for c in cats.findall("category")]
    assert 2000 in cat_ids
    assert 5000 in cat_ids
