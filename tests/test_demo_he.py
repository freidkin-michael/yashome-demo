"""The demo in Hebrew: what a guest reads (the demo's own strings and the names of the flat) has a he key in the dictionary the
page really ends up with, each one in Hebrew letters and keeping its places; the guest may pick Hebrew (RESTRICTED_LANGS), the
page turns right to left, the sign-in page and the slide show speak it too. The lists of what is checked come from
test_demo_ru.py (one place says what a guest reads)."""
import importlib.util
import json
import re
import subprocess

import pytest

from test_demo_ru import DEMO, NODE, ROOT, STAYS, control_words, label_said, names, refusals, seed_names, sign_in_answers, try_page_says, wrapped

HE = re.compile("[א-ת]")
PLACES = re.compile(r"\{\d+\}|&[a-z]+;")


def own_words():
    return json.loads((DEMO / "i18n.json").read_text(encoding="utf-8"))["he"]


def core_words():
    assert NODE, "these checks read the engine's dictionary with node"
    stub = "const window={},document={},location={search:''},navigator={language:'he'},localStorage={getItem(){},setItem(){}};"
    js = (ROOT / "i18n.js").read_text(encoding="utf-8")
    src = stub + js + ";console.log(JSON.stringify({he:I18N.he,all:Object.values(I18N).flatMap(t=>Object.keys(t))}))"
    out = json.loads(subprocess.run([NODE], input=src, capture_output=True, text=True, check=True, timeout=20).stdout)
    return out["he"], set(out["all"])


def loaded_words():
    on = re.search(r"PLUGINS: ([\w,]+)", (DEMO / "setup" / "compose.demo.yml").read_text(encoding="utf-8")).group(1).split(",")
    words = {}
    for f in (ROOT / "plugins").rglob("i18n.json"):
        if f.parent.name in on and f.parent.name != "demo":
            for k, v in json.loads(f.read_text(encoding="utf-8")).get("he", {}).items():
                words.setdefault(k, v)
    return words


@pytest.fixture(scope="module")
def he():
    """What I18N.he holds on the page: the core's, the plug-ins', then the demo's where nobody spoke first."""
    core, every = core_words()
    table = {**loaded_words(), **core}
    for k, v in own_words().items():
        if k not in table and k not in every:
            table[k] = v
    return table


def missing(keys, table):
    return sorted(k for k in keys if k not in table and k not in STAYS)


def test_every_string_and_name_a_guest_reads_has_hebrew(he):
    assert not missing(wrapped(), he)
    assert not missing(names(), he)
    assert not missing(seed_names(), he)
    assert not missing(control_words(), he)
    assert not missing(refusals(), he)


def test_a_translation_is_hebrew_and_keeps_its_places():
    ru = json.loads((DEMO / "i18n.json").read_text(encoding="utf-8"))["ru"]
    for k, v in own_words().items():
        assert HE.search(v) or k in STAYS or k.startswith("enum:"), (k, v)       # a product's name stays as it is
        # a key may be an id ("task on", "residents out"): the Russian line has the places of the text that fill() really shows
        assert sorted(PLACES.findall(ru.get(k, k))) == sorted(PLACES.findall(v)), (k, v)
        # "(feed)", "(door)" in a key only tell two keys apart: the screen shows the translation, so it is not in it
        assert not re.search(r" \((feed|door|lock|contact|mute|weather|window|doorbell)\)$", k) or "(" not in v, (k, v)


def test_the_guest_may_pick_hebrew_and_the_page_turns_right_to_left():
    assert re.search(r'RESTRICTED_LANGS\.extend\(\["ru", "he"\]\)', (DEMO / "__init__.py").read_text(encoding="utf-8"))
    ui = (DEMO / "ui.js").read_text(encoding="utf-8")
    assert "function langMenu()" in ui and "data-a=\"lang\"" in ui and "[dir=rtl] .demo-side" in ui
    stub = "const window={RESTRICTED:true,RESTRICTED_LANGS:['ru','he']},location={search:'?lang=he'},navigator={language:'en'};"
    stub += "const store={},localStorage={getItem:k=>store[k],setItem:(k,v)=>{store[k]=v}};const el={};globalThis.document={documentElement:el};"
    js = (ROOT / "i18n.js").read_text(encoding="utf-8")
    out = json.loads(subprocess.run([NODE], input=stub + js + ";console.log(JSON.stringify([LANG, el.dir, i18nLangs()]))",
                                    capture_output=True, text=True, check=True, timeout=20).stdout)
    assert out == ["he", "rtl", ["en", "ru", "he"]]


def test_the_sign_in_page_says_every_answer_in_hebrew_and_reads_right_to_left():
    answers = sorted(sign_in_answers())
    said = try_page_says("he", answers)
    assert not [a for a, s in zip(answers, said) if not HE.search(s)]
    page = (DEMO / "static" / "try.html").read_text(encoding="utf-8")
    assert page.count('data-he="') == page.count('data-ru="') and "document.documentElement.dir = 'rtl'" in page


def test_the_slide_show_speaks_hebrew_everywhere_it_speaks_russian():
    page = (DEMO / "static" / "showcase" / "index.html").read_text(encoding="utf-8")
    assert page.count('data-he="') == page.count('data-ru="') >= 250
    for m in re.finditer(r'data-en="([^"]*)"\s+data-ru="[^"]*"\s+data-he="([^"]*)"', page):
        names_only = not re.search("[a-z]{3,}", re.sub(r"\b[A-Z][\w-]*", "", m.group(1)))      # names only (Zigbee, Thread, Matter)
        assert HE.search(m.group(2)) or names_only or m.group(1) in ("Wi-Fi", "beforeend"), m.groups()
    two = r"L\('(?:[^'\\]|\\.)*', '(?:[^'\\]|\\.)*'\)"            # L(en, ru) left without its Hebrew
    assert not re.findall(two, page) and len(re.findall(r"L\('(?:[^'\\]|\\.)*', '(?:[^'\\]|\\.)*', '", page)) >= 30
    assert 'data-lang="he"' in page and "lang === 'he' ? 'rtl' : 'ltr'" in page


def test_a_label_reads_whole_in_hebrew_after_both_passes_of_the_engine(he):
    """As in Russian: the first pass makes "Power draw" "<he Power> draw" by the core's word; the second needs that as a key."""
    core, _ = core_words()
    labels = {c["label"] for d in json.loads((DEMO / "house" / "mqtt_devices.json").read_text(encoding="utf-8")) for c in d.get("controls") or []}
    mixed = {x: label_said(label_said(x, core), he) for x in labels}
    assert not {x: y for x, y in mixed.items() if re.search("[A-Za-z]{3}", y) and x not in ("CO2",)}, mixed
    assert mixed["Power draw"] == he["Power draw"] and mixed["Energy today"] == he["Energy today"]
