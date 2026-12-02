"""The entry flow as a fresh visitor meets it: a real server, a fresh headless Chrome profile per page, never a sign-in."""
import re
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path

import pytest
import uvicorn

import app as core

CHROME = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
pytestmark = pytest.mark.skipif(not CHROME, reason="no Chrome here")


def is_show(dom):
    return 'id="skip"' in dom and "data-go" in dom


@pytest.fixture(scope="module")
def dom(tmp_path_factory):
    """dom(path): the page after its scripts ran, as a first-time visitor's browser has it."""
    was, root = core.RESTRICTED, core.ROOT
    core.RESTRICTED, core.ROOT = True, Path(core.__file__).parent        # the harness's ROOT has no index.html
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(core.app, host="127.0.0.1", port=port, log_level="error", lifespan="off"))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    end = time.time() + 15
    while not server.started and time.time() < end:
        time.sleep(0.05)
    assert server.started

    def get(path):
        prof = tmp_path_factory.mktemp("chrome")
        r = subprocess.run([CHROME, "--headless=new", "--no-sandbox", "--disable-gpu", f"--user-data-dir={prof}",
                            "--virtual-time-budget=8000", "--dump-dom", f"http://127.0.0.1:{port}{path}"],
                           capture_output=True, text=True, timeout=60)
        return r.stdout

    yield get
    server.should_exit = True
    t.join(10)
    core.RESTRICTED, core.ROOT = was, root


@pytest.mark.parametrize("path", ["/", "/try", "/try?lang=ru"])
def test_a_fresh_visitor_lands_on_the_slide_show(dom, path):
    assert is_show(dom(path))


@pytest.mark.parametrize("lang,word", [("ru", "Пропустить"), ("en", "Skip to the demo")])     # i18n
def test_skip_goes_to_the_sign_in_in_the_show_s_language(dom, lang, word):
    d = dom(f"/showcase?lang={lang}")
    m = re.search(r'id="skip"[^>]*href="([^"]+)"|href="([^"]+)"[^>]*id="skip"', d)
    href = (m[1] or m[2]).replace("&amp;", "&")
    assert href.endswith(f"/try?from=showcase&lang={lang}") and word in d


@pytest.mark.parametrize("lang,word", [("ru", "[А-Яа-я]{4,}"), ("en", r"\b[Pp]assword\b")])     # i18n
def test_from_the_show_the_visitor_gets_the_password_page_in_that_language(dom, lang, word):
    d = dom(f"/try?from=showcase&lang={lang}")
    assert not is_show(d) and 'type="password"' in d and re.search(word, d)
