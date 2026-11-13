import re
from html.parser import HTMLParser
from pathlib import Path

WEB = Path(__file__).resolve().parents[2] / "umabot" / "app" / "web"


class _Ids(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.buttons_without_label = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.add(a["id"])


def _ids():
    p = _Ids()
    p.feed((WEB / "index.html").read_text(encoding="utf-8"))
    return p.ids


def test_index_parses_and_ids_exist():
    ids = _ids()
    js = (WEB / "app.js").read_text(encoding="utf-8")
    used = set(re.findall(r"""\$\(['"]#([\w-]+)['"]\)""", js))
    assert used, "app.js should look elements up with $('#id')"
    missing = sorted(used - ids)
    assert not missing, f"ids used in app.js but missing from index.html: {missing}"


def test_css_defines_every_variable_js_sets():
    css = (WEB / "app.css").read_text(encoding="utf-8")
    js = (WEB / "app.js").read_text(encoding="utf-8")
    set_vars = set(re.findall(r"setProperty\(['\"](--[\w-]+)['\"]", js))
    assert set_vars
    defined = set(re.findall(r"(--[\w-]+)\s*:", css))
    assert not sorted(set_vars - defined)


def test_no_remote_scripts():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"<script[^>]+src=['\"]https?:", html)
