"""Architecture tests: layer boundaries, zero external URLs in assets, single env-reader."""

import ast
import re
from pathlib import Path

_SRC_DIR = Path("src/saans")
_STATIC_DIR = _SRC_DIR / "static"


def test_domain_imports_nothing_from_api_adapters_or_llm() -> None:
    """Domain layer must be pure and never import from outer infrastructure layers."""
    domain_dir = _SRC_DIR / "domain"
    forbidden_prefixes = ("saans.api", "saans.adapters", "saans.llm")

    for py_file in domain_dir.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith(forbidden_prefixes), (
                        f"{py_file.name} imports forbidden outer layer: {alias.name}"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith(forbidden_prefixes), (
                    f"{py_file.name} imports forbidden outer layer: {node.module}"
                )


def test_only_settings_reads_os_environ() -> None:
    """Only saans/settings.py is permitted to read environment variables."""
    for py_file in _SRC_DIR.rglob("*.py"):
        if py_file.name == "settings.py":
            continue
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name)
                and node.value.id == "os"
                and node.attr in {"environ", "getenv"}
            ):
                raise AssertionError(
                    f"{py_file.relative_to(_SRC_DIR)} directly accesses os.{node.attr}; "
                    "all env parsing must go through saans.settings"
                )


def test_static_assets_contain_no_external_resource_urls() -> None:
    """Frontend static files must not fetch or link external scripts, styles, or CDNs."""
    # Check JS files for third-party fetch/imports
    for js_file in _STATIC_DIR.rglob("*.js"):
        text = js_file.read_text(encoding="utf-8")
        assert not re.search(r"fetch\s*\(\s*['\"]https?://", text), (
            f"{js_file.name} contains external fetch call"
        )
        assert not re.search(r"import\s+.*from\s+['\"]https?://", text), (
            f"{js_file.name} imports from external URL"
        )

    # Check CSS files for external imports or fonts
    for css_file in _STATIC_DIR.rglob("*.css"):
        text = css_file.read_text(encoding="utf-8")
        assert not re.search(r"@import\s+url\s*\(\s*['\"]?https?://", text), (
            f"{css_file.name} imports external CSS"
        )
        assert not re.search(r"url\s*\(\s*['\"]?https?://", text), (
            f"{css_file.name} references external font/image resource"
        )

    # Check HTML for external script or stylesheet links
    for html_file in _STATIC_DIR.rglob("*.html"):
        text = html_file.read_text(encoding="utf-8")
        assert not re.search(r"<script[^>]+src=['\"]https?://", text), (
            f"{html_file.name} loads external script tag"
        )
        assert not re.search(r"<link[^>]+href=['\"]https?://", text), (
            f"{html_file.name} loads external stylesheet tag"
        )
