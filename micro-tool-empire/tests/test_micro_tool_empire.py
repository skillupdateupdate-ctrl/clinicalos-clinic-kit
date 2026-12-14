from html import unescape
import json, re, subprocess, shutil
from pathlib import Path
from decimal import Decimal
import xml.etree.ElementTree as ET
import pytest
from core import (
    tool_website_factory as site,
    confidence_data_extractor as data,
    ugc_matchmaker_studio as ugc,
    voice_and_automation_architect as voice,
    funnel_unit_economics as economics,
)


def test_compile(tmp_path):
    root = tmp_path / "docs"
    urls = site.generate_static_tool_site(root)
    assert len(set(urls)) == 55
    assert (root / "index.html").exists()
    assert [x.text for x in ET.parse(root / "sitemap.xml").findall(".//{*}loc")] == urls
    assert site.BASE in (root / "robots.txt").read_text()
    for path in root.rglob("*.html"):
        html = path.read_text()
        assert html.count("hreflang=") == 5
        assert path.read_bytes() == (Path("docs") / path.relative_to(root)).read_bytes()
        for link in re.findall('<a [^>]*href="(.*?)"', html):
            assert (path.parent / link).is_file()
        if path.parent.name == "tools":
            faq = json.loads(
                html.split('application/ld+json">')[1].split("</script>")[0]
            )
            assert faq["@type"] == "FAQPage" and len(faq["mainEntity"]) == 2


@pytest.mark.parametrize("lang", site.LANG)
def test_localization(tmp_path, lang):
    site.generate_static_tool_site(tmp_path, languages=[lang], tools=["bmi"])
    html = (tmp_path / "index.html").read_text()
    assert f'lang="{lang}"' in html and site.LABELS[lang][32] in unescape(html)
    assert len(list((tmp_path / "tools").iterdir())) == 1


@pytest.mark.parametrize("url", ['"><script>', "javascript:alert(1)", "https://x/?q=1"])
def test_invalid(tmp_path, url):
    with pytest.raises(ValueError):
        site.generate_static_tool_site(tmp_path, url)


def test_audit():
    r = dict(domain="test.org", repo="team/tool", crosslink=False, redirect=False)
    assert not site.audit([r])
    assert (
        site.audit([r, r])
        and site.audit([dict(r, redirect=True)])
        and site.audit([dict(r, crosslink=True)])
    )
    assert site.opportunity(100, 80, "Low", "IN") < site.opportunity(
        5000, 10, "High", "IN"
    )


@pytest.mark.parametrize(
    "raw",
    [
        'date,name,amount\n2026-12-01,Anu,"₹1,200"',
        "2026-12-01 Anu 1200",
        '{"name":"Anu","date":"2026-12-01","value":1200}',
        "date=2026-12-01 name=Anu amount=₹1,200",
    ],
)
def test_clean(raw):
    good, bad = data.process(raw)
    assert not bad and good[0]["amount"] == "1200" and good[0]["confidence"] == 1


@pytest.mark.parametrize(
    "bad",
    [
        "2026-02-29,Anu,2",
        "2026-02-28,,2",
        "2026-02-28,Anu,NaN",
        "2026-02-28,Anu,101",
        "2026-02-28,Anu,1,2",
    ],
)
def test_queue(bad):
    clean, q = data.process("date,name,amount\n2026-02-28,Ana,100\n" + bad, 0, 100)
    assert len(clean) == len(q) == 1 and q[0]["confidence"] < 0.75 and q[0]["issues"]
    assert "source" not in clean[0]


def test_csv():
    assert "'=CMD" in data.export_csv([dict(name="=CMD")])


@pytest.mark.parametrize("pct", [30, 40, 50])
def test_deal(pct):
    d = ugc.deal("a", "b", 10000, pct)
    assert (
        d["commission"] == 2000
        and d["advance"] == 120 * pct
        and d["balance"] + d["advance"] == 12000
    )
    assert ugc.campaign("a", "b", "c", "", "go", 15000).count("9:16") == 4


@pytest.mark.parametrize("sector", voice.SECTORS)
@pytest.mark.parametrize("lang", ["te", "en"])
def test_voice(lang, sector):
    v = json.loads(
        json.dumps(
            voice.config(
                "Office", sector, lang, 4, "Open", "Ask", "Pick-One", True, 15000, 4000
            )
        )
    )
    assert (
        v["language"] == lang
        and v["disclosure"]
        and len(v["schema"]["properties"]["callback_time"]["enum"]) == 3
    )
    assert v["webhook"]["method"] == "POST"


def test_funnel():
    r = economics.funnel(1000, 300, 300)
    assert (
        r["gst"] == 378
        and r["gateway"] == 350
        and r["profit"] == 4172
        and r["break_even_roas"] == Decimal("1.24")
    )
    assert economics.funnel(1180, 300, 300, mode="Inclusive sales")["profit"] == 4487
    assert economics.funnel(100, 0, 100, cost=100)["break_even_roas"] is None
    with pytest.raises(ValueError):
        economics.funnel(100, 10, 0)
    assert not economics.screen([True] * 4, 20, 10, 3)["ready"]


def test_ui():
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(str(Path("app.py").resolve()), default_timeout=25).run()
    for page in app.sidebar.radio[0].options:
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception and app.title[0].value == page


def test_javascript():
    if not shutil.which("node"):
        pytest.skip("Install Node 22+ for optional JS checks")
    subprocess.run(["node", "tests/check.cjs"], check=True)


def test_partial_json_lines():
    good, bad = data.process(
        '{"name":"Anu","date":"2026-10-10","amount":5}\n{malformed'
    )
    assert len(good) == len(bad) == 1 and "malformed" in bad[0]["source"]


def test_no_header():
    good, bad = data.process("2026-10-10,Anu,42\n2026-10-11,Uma,50")
    assert len(good) == 2 and not bad
    assert data.process("2026-10-10 Anu ₹1,200")[0][0]["amount"] == "1200"


def test_alias_audit():
    row = dict(domain="WWW.Test.org", repo="team/tool", crosslink=False, redirect=False)
    assert site.audit([row, dict(row, domain="https://test.org/", repo="team/other")])
