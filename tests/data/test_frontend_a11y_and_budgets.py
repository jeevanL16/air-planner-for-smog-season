"""Frontend accessibility, WCAG contrast, i18n parity, CSP hygiene, and size budget tests."""

import json
import re
from pathlib import Path

from fastapi.testclient import TestClient

_STATIC_DIR = Path("src/saans/static")
_EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")


def _parse_css_tokens(css_text: str) -> dict[str, str]:
    return dict(re.findall(r"--([a-z0-9-]+)\s*:\s*(#[0-9A-Fa-f]{6})\s*;", css_text))


def _relative_luminance(hex_color: str) -> float:
    rgb = [int(hex_color[i : i + 2], 16) / 255.0 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast_ratio(hex_a: str, hex_b: str) -> float:
    la = _relative_luminance(hex_a)
    lb = _relative_luminance(hex_b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def test_design_tokens_meet_wcag_aa_contrast_thresholds() -> None:
    tokens = _parse_css_tokens((_STATIC_DIR / "app.css").read_text(encoding="utf-8"))

    assert _contrast_ratio(tokens["ink"], tokens["bg-page"]) >= 4.5
    assert _contrast_ratio(tokens["ink"], tokens["panel-bg"]) >= 4.5
    assert _contrast_ratio(tokens["ink-muted"], tokens["bg-page"]) >= 4.5
    assert _contrast_ratio(tokens["ink-muted"], tokens["panel-bg"]) >= 4.5
    assert _contrast_ratio("#FFFFFF", tokens["action"]) >= 4.5
    assert _contrast_ratio("#FFFFFF", tokens["action-hover"]) >= 4.5
    assert _contrast_ratio(tokens["action"], tokens["bg-page"]) >= 4.5
    assert _contrast_ratio(tokens["action"], tokens["panel-bg"]) >= 4.5
    assert _contrast_ratio(tokens["focus-light"], tokens["bg-page"]) >= 3.0
    assert _contrast_ratio(tokens["focus-light"], tokens["panel-bg"]) >= 3.0

    for cat in ("good", "satisfactory", "moderate", "poor", "very-poor", "severe"):
        ratio = _contrast_ratio(tokens[f"cat-{cat}-ink"], tokens[f"cat-{cat}"])
        assert ratio >= 4.5, f"Category {cat} contrast {ratio:.2f} below 4.5:1"

    css_screen = (_STATIC_DIR / "app.css").read_text(encoding="utf-8").split("@media print")[0]
    for val, unit in re.findall(r"font-size:\s*([0-9.]+)(rem|px)\s*;", css_screen):
        px = float(val) * 16.0 if unit == "rem" else float(val)
        assert px >= 14.0, f"Font size {val}{unit} ({px}px) is below 14px"


def test_i18n_en_and_hi_have_identical_non_empty_keys() -> None:
    en = json.loads((_STATIC_DIR / "i18n" / "en.json").read_text(encoding="utf-8"))
    hi = json.loads((_STATIC_DIR / "i18n" / "hi.json").read_text(encoding="utf-8"))

    assert set(en.keys()) == set(hi.keys())
    for key in en:
        assert isinstance(en[key], str) and en[key].strip()
        assert isinstance(hi[key], str) and hi[key].strip()
        assert not _EMOJI_RE.search(en[key])
        assert not _EMOJI_RE.search(hi[key])


def test_static_assets_respect_size_budgets_and_csp_hygiene() -> None:
    css_bytes = (_STATIC_DIR / "app.css").read_bytes()
    js_bytes = (_STATIC_DIR / "app.js").read_bytes()
    html_text = (_STATIC_DIR / "index.html").read_text(encoding="utf-8")

    assert len(js_bytes) <= 30 * 1024
    assert len(css_bytes) <= 20 * 1024

    non_font_total = sum(
        p.stat().st_size for p in _STATIC_DIR.rglob("*") if p.is_file() and "fonts" not in p.parts
    )
    assert non_font_total <= 100 * 1024

    # No inline scripts, inline styles, innerHTML, or emoji
    assert "<style" not in html_text.lower()
    assert "style=" not in html_text.lower()
    assert "onclick=" not in html_text.lower()
    assert html_text.count("<script") == 1
    assert 'src="/static/app.js"' in html_text
    assert ".innerhtml" not in js_bytes.decode("utf-8").lower()
    assert not _EMOJI_RE.search(html_text)
    assert not _EMOJI_RE.search(js_bytes.decode("utf-8"))

    # Landmarks, skip link, single h1 in onboarding/plan, no AI-generated patterns
    assert "<header" in html_text
    assert "<main" in html_text
    assert "<nav" in html_text
    assert "<footer" in html_text
    assert html_text.count("<h1") == 1
    assert 'href="#main-content"' in html_text
    assert "<fieldset>" in html_text and "<legend" in html_text
    assert "ai-powered" not in html_text.lower()
    assert "text-transform: uppercase" not in css_bytes.decode("utf-8").lower()
    assert "linear-gradient" not in css_bytes.decode("utf-8").lower()
    assert "radial-gradient" not in css_bytes.decode("utf-8").lower()
    assert "backdrop-filter" not in css_bytes.decode("utf-8").lower()

    # Self-hosted font files and OFL license present
    assert (_STATIC_DIR / "fonts" / "AtkinsonHyperlegible-Regular.woff2").is_file()
    assert (_STATIC_DIR / "fonts" / "AtkinsonHyperlegible-Bold.woff2").is_file()
    assert (_STATIC_DIR / "fonts" / "OFL.txt").is_file()


def test_static_files_served_with_expected_cache_and_csp_headers(client: TestClient) -> None:
    html_resp = client.get("/")
    assert html_resp.status_code == 200
    assert html_resp.headers["Cache-Control"] == "no-cache"
    assert "CAMS" in html_resp.text and "Open-Meteo" in html_resp.text

    for asset in (
        "/static/app.css",
        "/static/app.js",
        "/static/i18n/en.json",
        "/static/i18n/hi.json",
    ):
        resp = client.get(asset)
        assert resp.status_code == 200
        assert resp.headers["Cache-Control"] == "public, max-age=86400"
        assert "default-src 'self'" in resp.headers["Content-Security-Policy"]
