"""The demo in Russian: every name of the flat and every string a guest can read has a ru key, in the dictionary the page really
ends up with (a plug-in may add words, never re-word the core's: web/js/25-plugins.js). The list of what has no Russian on purpose
is here too (STAYS, RAW): a word left English is a decision, not an accident. What the engine draws is the engine's; the engine's
own words are not checked here."""
import importlib.util
import json
import pathlib
import re
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
DEMO = ROOT / "plugins" / "tools" / "demo"
if not DEMO.is_dir():                     # beside the demo's tree, not in run_tests.sh's
    pytest.skip("run through run_tests.sh", allow_module_level=True)
UI = (DEMO / "ui.js").read_text(encoding="utf-8")
NODE = shutil.which("node")
STAYS = {"yashGen", "HDMI 1", "HDMI 2"}   # a product's and a connector's name: the same in Russian
# what ui.js holds in English and never shows: the ids it looks devices up by, the server's feed words
RAW = {"Living room ceiling", "Living room window", "Bedroom climate", "Hallway light", "Hallway motion", "Bedroom window", "Front door",
       "Kids room door", "Who is home arrival", "Who is home departure"}
# i18n() on a value, not a literal: each one's strings are checked by a test of their own
NOT_LITERAL = {"e.title || ''", "e.text", "g.text", "said", "key", "q[0]", "ASK[i][0]", "IS[i][0]", "IS[i][1]"}
LIT = r"'((?:[^'\\\n]|\\.)*)'"


def unquote(s):
    return re.sub(r"\\u([0-9a-f]{4})", lambda m: chr(int(m[1], 16)), s).replace("\\'", "'").replace('\\"', '"')


def own_words():
    return json.loads((DEMO / "i18n.json").read_text(encoding="utf-8"))["ru"]


def core_words():
    assert NODE, "these checks read the engine's dictionary with node"
    stub = "const window={},document={},location={search:''},navigator={language:'ru'},localStorage={getItem(){},setItem(){}};"
    js = (ROOT / "i18n.js").read_text(encoding="utf-8")
    src = stub + "window.HOUSE_LANG='ru';" + js + ";console.log(JSON.stringify({ru:I18N.ru,all:Object.values(I18N).flatMap(t=>Object.keys(t))}))"
    out = json.loads(subprocess.run([NODE], input=src, capture_output=True, text=True, check=True, timeout=20).stdout)
    return out["ru"], set(out["all"])


def loaded_words():
    """The plug-ins the demo runs (compose.demo.yml), the demo's own left out."""
    on = re.search(r"PLUGINS: ([\w,]+)", (DEMO / "setup" / "compose.demo.yml").read_text(encoding="utf-8")).group(1).split(",")
    words = {}
    for f in (ROOT / "plugins").rglob("i18n.json"):
        if f.parent.name in on and f.parent.name != "demo":
            for k, v in json.loads(f.read_text(encoding="utf-8")).get("ru", {}).items():
                words.setdefault(k, v)
    return words


@pytest.fixture(scope="module")
def ru():
    """What I18N.ru holds on the page: the core's, the plug-ins', then the demo's where nobody spoke first."""
    core, every = core_words()
    table = {**loaded_words(), **core}
    for k, v in own_words().items():
        if k not in table and k not in every:
            table[k] = v
    return table


def missing(keys, table):
    return sorted(k for k in keys if k not in table and k not in STAYS)


def wrapped():
    keys = [unquote(k) for k in re.findall(r"\b(?:i18n|alt|fill)\(" + LIT, UI)]
    ask = UI[UI.index("const ASK = ["):UI.index("window.__demoAsk")]
    keys += [unquote(k) for k in re.findall(r"^    \['([^']+)', async", ask, re.M)]
    intro = UI[UI.index("const IS = ["):UI.index("const icss")]
    for title, caption in re.findall(r"^    \['([^']+)', '((?:[^'\\]|\\.)*)', ", intro, re.M):
        keys += [unquote(title), unquote(caption)]
    return set(keys)


def names():
    return {unquote(k) for k in re.findall(r"\bname\(" + LIT + r"\)", UI)}


def seed_names():
    """Every name of the flat a guest can read: devices, loads, rooms, residents, what the map, the panels and the IR plug-in hold."""
    house = DEMO / "house"
    load = lambda p: json.loads((house / p).read_text(encoding="utf-8"))    # noqa: E731
    spec = importlib.util.spec_from_file_location("demo_catalog", DEMO / "sim" / "catalog.py")
    cat = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cat)
    out = {cat.name_of(d) for d in cat.DEVICES} | set(cat.RESIDENTS) | {"Balcony camera"}
    for d in cat.DEVICES:
        out |= {v[0] for v in (d.get("loads") or {}).values()}
    s = load("settings.json")
    out |= set(s["names"]) | set(s["names"].values()) | {r["name"] for r in s["rooms"]} | {f["alias"] for f in s["favorites"] if f.get("alias")}
    out |= {n for ch in s["channel_names"].values() for n in ch.values()}
    out |= {d["name"] for d in load("mqtt_devices.json")} | {r["name"] for r in load("plugin-data/map/rooms.json")}
    m = load("plugin-data/map/map.json")
    out |= {r["name"] for r in m["rooms"]} | {i["name"] for i in m["items"] if i.get("name")}
    ir = load("plugin-data/ir/settings.json")
    out |= {b["name"] for b in ir["ir_blasters"]} | {a["name"] for a in ir["ir_appliances"]}
    for r in load("plugin-data/ir/ir_remotes.json"):
        out.add(r["name"])
        for g in r["groups"]:
            out |= {g["name"]} | {b["name"] for b in g["buttons"]}
    for p in load("plugin-data/panels/layouts.json").values():
        out |= {p["title"]} | {w["text"] for w in p["widgets"] if w.get("text")}
    return out


def control_words():
    """The controls of the seed's devices and the values they show."""
    out = set()
    for d in json.loads((DEMO / "house" / "mqtt_devices.json").read_text(encoding="utf-8")):
        for c in d.get("controls") or []:
            out |= {c[k] for k in ("label", "text_on", "text_off") if c.get(k)}
            out |= {o for o in c.get("range") or [] if isinstance(o, str) and not o.isdigit()}
    return out


def refusals():
    """What lease.py, limits.py and the sim's routes tell a guest in control; why() in ui.js looks each one up."""
    out = set()
    limits = (DEMO / "limits.py").read_text(encoding="utf-8")
    most = re.search(r"LAYOUT_MAX_BYTES, LAYOUT_MAX_WIDGETS = .*?, (\d+)", limits).group(1)
    for m in re.findall(r'return f?"([^"]+)"', limits):
        out.add(m.replace("{LAYOUT_MAX_WIDGETS}", most))
    out |= set(re.findall(r'Refused\("([^"]+)"', (DEMO / "lease.py").read_text(encoding="utf-8")))
    out.add("the simulator is not reachable")
    return out - {"view", "control"}


def test_every_wrapped_string_has_russian(ru):
    keys = wrapped()
    assert len(keys) > 300, len(keys)                 # the scan itself still finds the file's strings
    assert not missing(keys, ru)


def test_every_name_of_the_flat_has_russian(ru):
    seed = seed_names()
    assert len(seed) > 60, len(seed)
    assert not missing(seed, ru)


def test_a_name_the_page_looks_up_is_a_name_of_the_flat(ru):
    assert names() and names() <= seed_names(), names() - seed_names()
    assert not missing(names(), ru)


def test_the_controls_of_the_seed_have_russian(ru):
    assert not missing(control_words(), ru)


def label_said(s, table):
    """i18nLabel of the engine: the whole label, else its longest known first words and the rest as is."""
    if s in table:
        return table[s]
    w = s.split(" ")
    for n in range(len(w) - 1, 0, -1):
        head = " ".join(w[:n])
        if head in table:
            return table[head] + s[len(head):]
    return s


def test_a_label_reads_whole_after_both_passes_of_the_engine(ru):
    """web/js/30-init.js localizes the labels before the plug-ins' words are in, then again after: "Power draw" is "Питание draw" by
    the core's "Power" at the first pass, so the second one needs that half-way text as a key."""
    core, _ = core_words()
    labels = {c["label"] for d in json.loads((DEMO / "house" / "mqtt_devices.json").read_text(encoding="utf-8")) for c in d.get("controls") or []}
    assert len(labels) > 15
    mixed = {x: label_said(label_said(x, core), ru) for x in labels}
    assert not {x: y for x, y in mixed.items() if re.search("[A-Za-z]{3}", y) and x not in ("CO2",)}, mixed
    assert mixed["Power draw"] == ru["Power draw"] and mixed["Energy today"] == ru["Energy today"]


def test_a_setting_s_options_have_russian_in_the_window_of_a_device(ru):
    """80-modal.js enumWord asks for 'enum:<option>'. The select on a room tab's card draws the option raw: the engine's, in the report."""
    opts = {o for d in json.loads((DEMO / "house" / "mqtt_devices.json").read_text(encoding="utf-8")) for c in d.get("controls") or []
            for o in c.get("range") or [] if isinstance(o, str) and not o.isdigit() and o not in STAYS}
    assert len(opts) >= 10 and not missing({"enum:" + o for o in opts}, ru)


def test_the_server_s_refusals_have_russian(ru):
    keys = refusals()
    assert len(keys) > 30, len(keys)
    assert not missing(keys, ru)


def test_greyed_buttons_and_the_narrow_header_match_the_screen_s_words(ru):
    """applyGrey and markHeader compare a button's drawn text: in Russian it is the key's translation."""
    grey = json.loads((DEMO / "static" / "greyed.json").read_text(encoding="utf-8"))["controls"]
    assert not missing({g["text"] for g in grey if g.get("text")} | {"History", "Health"}, ru)
    assert "el.textContent.trim() !== i18n(g.text)" in UI and "[i18n('History'), i18n('Health')]" in UI


def test_no_word_of_the_demo_is_dropped_for_a_core_one():
    core, every = core_words()
    loaded = loaded_words()
    own = own_words()
    assert not sorted(k for k, v in own.items() if k in every and core.get(k) != v)
    assert not sorted(k for k, v in own.items() if k in loaded and loaded[k] != v)


def test_a_translation_is_russian_and_keeps_its_places():
    english = {unquote(k): unquote(en) for k, en in re.findall(r"\bfill\(" + LIT + ", " + LIT, UI)}     # fill(): the places are in the English
    assert len(english) >= 13 and not [k for k in english if "{" in k]
    for k, v in own_words().items():
        assert v.strip() and (re.search("[А-Яа-яЁё]|°C", v) or k in STAYS), k
        assert set(re.findall(r"\{\d\}", english.get(k, k))) == set(re.findall(r"\{\d\}", v)), k
    assert len(own_words()["action|actions"].split("|")) == 3            # one, few, many


def test_i18n_gets_a_literal_or_a_value_checked_here():
    others = {m.strip() for m in re.findall(r"\bi18n\(((?!')[^,)]*(?:\([^)]*\)[^,)]*)*)[,)]", UI)}
    assert others <= NOT_LITERAL, others - NOT_LITERAL


def strings(js):
    """The string pieces of a JS source: ('q', text) for a quoted string, ('t', text) for the text of a template, ('w', text)
    for a quoted string that is the first argument of i18n, alt or name, with the code before each one skipped."""
    out, n = [], len(js)

    def template(i):
        buf = ""
        while js[i] != "`":
            if js[i] == "\\":
                buf += js[i:i + 2]
                i += 2
            elif js.startswith("${", i):
                out.append(("t", buf))
                buf = ""
                i = code(i + 2, "}")
            else:
                buf += js[i]
                i += 1
        out.append(("t", buf))
        return i + 1

    def code(i, stop):
        depth = 0
        while i < n:
            c = js[i]
            if js.startswith("//", i) and js[i - 1] != ":":
                i = js.index("\n", i)
            elif js.startswith("/*", i):
                i = js.index("*/", i) + 2
            elif c in "'\"":
                j = i + 1
                while js[j] != c:
                    j += 2 if js[j] == "\\" else 1
                before = js[max(0, i - 5):i]
                out.append(("w" if re.search(r"\b(?:i18n|alt|name)\($", before) else "q", js[i + 1:j]))
                i = j + 1
            elif c == "`":
                i = template(i + 1)
            elif c == "/" and re.search(r"[(,=:!&|?{;\n]\s*$", js[max(0, i - 3):i]):     # a regular expression
                i, inside = i + 1, False
                while js[i] != "/" or inside:
                    inside = (inside or js[i] == "[") and js[i] != "]"
                    i += 2 if js[i] == "\\" else 1
                i += 1
            else:
                depth += c == "{"
                if c == "}":
                    if stop and depth == 0:
                        return i + 1
                    depth -= 1
                i += 1
        return i

    code(0, "")
    return out


def prose(text):
    """Words a person reads: what is left without tags, attributes and entities."""
    left = re.sub(r"<[^>]*>|<[a-z/][^<]*$|^[^<>]*>|&\w+;", " ", text)
    if '="' in left or left.strip().startswith(("/", '"', "[", ".", "#")):       # the rest of a tag, an address, a selector
        return ""
    return " ".join(re.findall(r"[A-Za-z][a-z]+", left))


def test_no_string_a_guest_reads_is_left_unwrapped():
    """Whatever is not wrapped must be an id, a route, a class or a table the tests above read."""
    body = UI
    for a, b in (("css.textContent = `", "document.head.appendChild(css);"), ("icss.textContent = `", "document.head.appendChild(icss);")):
        body = body[:body.index(a)] + body[body.index(b):]
    tables = [("const ASK = [", "const NOTE"), ("const IS = [", "const icss")]
    for a, b in tables:                        # their questions, titles and captions are checked above; the answers are code
        i, j = body.index(a), body.index(b)
        rows = re.sub(r"^    \['[^']+', '(?:[^'\\]|\\.)*', ", "    [", body[i:j], flags=re.M)
        body = body[:i] + re.sub(r"^    \['[^']+', async", "    [async", rows, flags=re.M) + body[j:]
    left = set()
    for kind, text in strings(body):
        if kind == "t" and prose(text):
            left.add(prose(text))
        if kind == "q" and " " in text and re.fullmatch(r"[A-Z][a-z]+( [A-Za-z-]+)*[.?!:]*", text):
            left.add(text)
    assert not sorted(left - RAW), sorted(left - RAW)


def feed_said(lines, lang_table):
    """feedLine of ui.js, run as it stands, on these lines with this dictionary."""
    assert NODE
    block = UI[UI.index("  const FEED = {"):UI.index("  async function poll()")]
    table = json.dumps(lang_table, ensure_ascii=False)
    src = (f"const T={table};const i18n=k=>k in T?T[k]:k;const alt=(k,e)=>k in T?T[k]:e;const name=s=>k_name(s);const k_name=s=>s in T?T[s]:s;"
           + block + f"console.log(JSON.stringify({json.dumps(lines)}.map(feedLine)));")
    return json.loads(subprocess.run([NODE], input=src, capture_output=True, text=True, check=True, timeout=20).stdout)


LINES = ["Hallway motion on -> Hallway light on", "Sofa button pressed twice -> Living room wall switch on",
         "Kids room ceiling state -> ON", "Night light state -> ON (schedule)", "Bedroom AC temp -> 24",
         "Living room ceiling brightness -> 120", "Bathroom climate went above its threshold -> Bathroom fan on",
         "Living room TV input -> Live TV", "Living room TV input -> Apps", "Living room TV mute -> ON", "Living room TV volume -> 30",
         "Bedroom AC mode -> dry", "Bedroom AC fan -> med", "Bedroom AC power -> OFF", "Front door lock locked -> ON",
         "Kettle socket state -> OFF (inching)", "Bedside button pressed -> Bedside lamp on, brightness 120",
         "Doorbell pressed -> Hallway light on", "Who is home arrival -> Hallway light on", "Who is home departure -> Living room wall switch off"]


def test_the_feed_s_known_lines_are_said_in_russian(ru):
    gestures = re.search(r"_GESTURE = \{(.*?)\}", (DEMO / "__init__.py").read_text(encoding="utf-8"), re.S).group(1)
    gestures = re.findall(r': "([^"]+)"', gestures)
    assert len(gestures) >= 7
    said = feed_said(LINES + [f"Sofa button {g} -> Hallway light on" for g in gestures] + ["Living room TV input -> HDMI 1"], ru)
    assert said.pop() == "Телевизор в гостиной: вход HDMI 1"
    assert said[0] == "Движение в прихожей: включено -> Свет в прихожей: включено"
    assert said[3] == "Ночник: включено по расписанию"
    assert said[4] == "Кондиционер в спальне: температура 24"
    line = dict(zip(LINES, said))
    assert line["Doorbell pressed -> Hallway light on"] == "Дверной звонок: нажатие -> Свет в прихожей: включено"
    assert line["Bedroom AC fan -> med"] == "Кондиционер в спальне: вентилятор средний"
    assert line["Front door lock locked -> ON"] == "Замок входной двери: заперт"
    assert feed_said(["Front door lock locked -> False"], ru) == ["Замок входной двери: отперт"]
    for line in said:
        assert not re.search("[A-Za-z]", line), line


# what the feed really said with the simulator on (0217-test-demo-sim, feed-raw.json), and how it reads
SIM_LINES = {
    "Bathroom climate went above its threshold -> Bathroom fan true": "Климат в ванной: выше порога -> Вытяжка в ванной: включено",
    "Bathroom climate went below its threshold -> Bathroom fan false": "Климат в ванной: ниже порога -> Вытяжка в ванной: выключено",
    "Bathroom radar off -> Bathroom light off": "Радар в ванной: выключено -> Свет в ванной: выключено",
    "Bathroom radar on -> Bathroom light on": "Радар в ванной: включено -> Свет в ванной: включено",
    "Doorbell pressed -> Hallway light on": "Дверной звонок: нажатие -> Свет в прихожей: включено",
    "Hallway light state -> False (timer)": "Свет в прихожей: выключено по таймеру",
    "Kitchen leak on -> Water heater false": "Датчик протечки на кухне: включено -> Водонагреватель: выключено",
    "Kitchen smoke on -> Kitchen light on": "Датчик дыма на кухне: включено -> Свет на кухне: включено",
    "Living room window off -> Living room AC false": "Окно в гостиной: открыто -> Кондиционер в гостиной: выключено",
    "Living room window on -> Living room AC false": "Окно в гостиной: закрыто -> Кондиционер в гостиной: выключено",
    "Who is home arrival -> Hallway light on": "Кто-то пришёл домой -> Свет в прихожей: включено",
    "Who is home departure -> Living room wall switch off": "Все ушли -> Выключатель в гостиной: выключено",
    "Kids room door off -> Living room AC false": "Дверь в детскую: открыта -> Кондиционер в гостиной: выключено",
    "Living room TV mute -> ON": "Телевизор в гостиной: звук выключен",
    "Living room TV mute -> OFF": "Телевизор в гостиной: звук включён",
}


def test_the_lines_of_a_live_flat_read_as_a_person_says_them(ru):
    assert dict(zip(SIM_LINES, feed_said(list(SIM_LINES), ru))) == SIM_LINES
    assert feed_said(list(SIM_LINES), {}) == list(SIM_LINES)             # an English screen: as the server wrote them


def test_every_contact_sensor_of_the_flat_is_said_open_or_closed():
    spec = importlib.util.spec_from_file_location("demo_catalog", DEMO / "sim" / "catalog.py")
    cat = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cat)
    contacts = {cat.name_of(d) for d in cat.DEVICES if d["type"] == "contact"}
    listed = set(re.findall(LIT, re.search(r"const CONTACTS = \[(.*?)\];", UI).group(1)))
    assert contacts and contacts == listed


def test_a_feed_line_with_a_name_a_guest_typed_stays_as_sent(ru):
    lines = ["Kitchen lamp 2 state -> ON", "Hallway motion on -> Kitchen lamp 2 on", "a -> b -> c", "no arrow here"]
    assert feed_said(lines, ru) == lines


def test_an_english_screen_reads_the_feed_as_the_server_wrote_it():
    assert feed_said(LINES, {}) == LINES


def server_messages():
    """What the engine and the demo refuse with, placeholders as a word: HTTPException, detail=, _refuse(), Refused()."""
    rx = re.compile(r'''(?:HTTPException\(\s*(?:\d+|status\.\w+),\s*|detail=|_refuse\(\d+,\s*|Refused\()f?"([^"\n]+)"''')
    out = set()
    for f in [ROOT / "app.py", *(ROOT / "core").rglob("*.py"), *(ROOT / "plugins").rglob("*.py")]:
        out |= {re.sub(r"\{[^{}]*\}", "word", m) for m in rx.findall(f.read_text(encoding="utf-8"))}
    return out


def test_no_key_of_the_demo_takes_a_server_message_for_itself(ru):
    """The engine's i18nTemplate (web/js/15-auth.js) tries a server message against every {0} key on the page: a short one of ours
    would turn "<name>: its plug-in is off" into "...: выключено". An exact key goes first, so those are out of it."""
    messages = [m for m in server_messages() if m not in ru]
    assert len(messages) > 200, len(messages)
    taken = []
    for k in own_words():
        if re.search(r"\{\d\}", k):
            rx = re.compile("^" + "(.+?)".join(re.escape(p) for p in re.split(r"\{\d\}", k)) + "$")
            taken += [(k, m) for m in messages + ["word: its plug-in is off"] if rx.match(m)]
    assert not taken, taken


def why_says(e):
    """why() of ui.js, run as it stands, with the dictionary given."""
    assert NODE
    block = UI[UI.index("  function why(e) {"):UI.index("  const notYours")]
    src = (f"const T={json.dumps(own_words(), ensure_ascii=False)};const i18n=k=>k in T?T[k]:k;" + block + f"console.log(JSON.stringify(why({json.dumps(e)})));")
    return json.loads(subprocess.run([NODE], input=src, capture_output=True, text=True, check=True, timeout=20).stdout)


def test_a_refusal_is_said_from_the_dictionary_or_as_the_engine_translated_it():
    assert why_says({"detail": "no such tab", "message": "no such tab"}) == "такой вкладки нет"
    assert why_says({"detail": "the name word is taken", "message": "Имя word занято"}) == "Имя word занято"
    assert why_says({"detail": "something new"}) == "something new"
    assert why_says({"status": 429}).startswith("Слишком много нажатий")


def test_nothing_needs_a_new_browser():
    """Object.hasOwn: Chrome 93, Safari 15.4; on an older one it throws in the feed, on English screens too."""
    for f in (DEMO / "ui.js", DEMO / "static" / "try.html"):
        assert "Object.hasOwn" not in f.read_text(encoding="utf-8"), f


def test_the_words_of_the_end_of_a_turn_match_the_lease():
    lease = (DEMO / "lease.py").read_text(encoding="utf-8")
    ended = UI[UI.index("const ENDED = {"):UI.index("function roleSeen()")]
    idle = int(re.search(r"^IDLE_S = (\d+)(?: \* (\d+))?", lease, re.M).group(1)) * int(re.search(r"^IDLE_S = (\d+)(?: \* (\d+))?", lease, re.M).group(2) or 1)
    assert f"nothing was pressed for {idle // 60} minutes" in ended
    for why in ("signed out", "released", "time is up", "idle", "tab closed"):
        assert why in lease and why in ended


def test_texts_a_guest_meets_first_read_right():
    w = own_words()
    assert w["{0} set to {1} degrees"] == "{0}: {1} °C"                  # 21 to 24 would not agree with "градусов"
    assert "«{0}»" in w["When {0} sees someone"]                         # a device's name, not the subject of the sentence
    assert w["Locked (door)"] == "Заперта" and w["task locked"] == "{0}: заперта"
    assert w["resident out"][0].islower() and w["residents out"][0].islower()       # after a semicolon


def test_a_hint_said_for_the_demo_stands_for_a_hint_of_the_engine():
    """A renamed entry in the engine's help would bring its old words back without a word."""
    ids = re.findall(r"^  const HINT = \{(.*)\};$", UI, re.M)
    ids = re.findall(r"'([\w.]+)': i18n", ids[0])
    help_js = (ROOT / "web" / "js" / "20-help.js").read_text(encoding="utf-8")
    assert ids and all(f"id: '{i}'" in help_js for i in ids), ids
    assert "HINT[e.id] || i18n(e.text)" in UI


def sign_in_answers():
    """All that POST /api/demo/login can answer in words: its own refusals, the limiter's attempt(), the lease's login() and _may_join()."""
    def body(path, start):
        src = (DEMO / path).read_text(encoding="utf-8")
        i = src.index(start)
        m = re.compile(r"^\s*(?:def |@core\.)", re.M).search(src, i + len(start))
        return src[i:m.start() if m else len(src)]
    out = set(re.findall(r'HTTPException\(\d+, "([^"]+)"', body("__init__.py", "def demo_login(")))
    out |= set(re.findall(r'return "([^"]+)"', body("limits.py", "def attempt(")))
    out |= set(re.findall(r'Refused\("([^"]+)"', body("lease.py", "def login(") + body("lease.py", "def _may_join(")))
    return out | {"request too large"}                  # the engine's gate, before the route


def try_page_says(lang, texts):
    """said() of try.html, run as it stands."""
    assert NODE
    page = (DEMO / "static" / "try.html").read_text(encoding="utf-8")
    block = page[page.index("const SAY = {"):page.index("document.documentElement.lang = LANG;")]
    src = f"const LANG={json.dumps(lang)};{block}console.log(JSON.stringify({json.dumps(texts)}.map(said)));"
    return json.loads(subprocess.run([NODE], input=src, capture_output=True, text=True, check=True, timeout=20).stdout)


def test_the_sign_in_page_says_every_answer_of_the_sign_in_in_russian():
    answers = sorted(sign_in_answers())
    assert len(answers) >= 9 and "wrong password" in answers and "the line is full: try later" in answers, answers
    said = try_page_says("ru", answers)
    assert not [a for a, s in zip(answers, said) if not re.search("[А-Яа-яЁё]", s) or re.search("[A-Za-z]{2}", s.replace("Yashome", ""))]
    assert try_page_says("en", answers) == answers                       # an English page shows them as sent


def test_an_unknown_answer_stays_as_sent_on_the_sign_in_page():
    texts = ["something new", "error 502", "constructor", "Wrong Password"]
    assert try_page_says("ru", texts) == texts


def test_the_sign_in_page_s_title_and_failed_request_follow_the_page():
    page = (DEMO / "static" / "try.html").read_text(encoding="utf-8")
    assert "if (LANG === 'ru') document.title = '" in page and "<title>Yashome demo - sign in</title>" in page
    assert "err.textContent = said(e.message);" in page and "({ru: 'ошибка ', he: 'שגיאה '}[LANG] || 'error ') + r.status" in page


def test_a_russian_browser_comes_in_russian_through_the_show():
    """The show starts from navigator.language and the sign-in stores its choice: nothing stored is English, HOUSE_LANG ('en') comes first."""
    show = (DEMO / "static" / "showcase" / "index.html").read_text(encoding="utf-8")
    page = (DEMO / "static" / "try.html").read_text(encoding="utf-8")
    assert "lang = pick(qlang || localStorage.getItem('deck.lang') || (navigator.language || '').slice(0, 2))" in show
    assert "const pick = l => ['ru', 'he'].includes(l) ? l : l === 'iw' ? 'he' : 'en';" in show
    assert "localStorage.setItem('lang', LANG);" in page
