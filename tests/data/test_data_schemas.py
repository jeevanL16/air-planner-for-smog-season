"""Schema, citation, and architectural boundary tests for YAML data catalogs."""

import ast
import re
from pathlib import Path

from saans.domain.catalog import (
    load_aqi_breakpoints,
    load_assumptions,
    load_grap_config,
    load_interventions,
)
from saans.domain.models import ConfidenceLevel, InterventionCategory
from saans.settings import Settings


def test_assumptions_schema_and_citation_rule() -> None:
    catalog = load_assumptions()
    assert catalog.version == Settings().assumptions_version
    assert len(catalog.assumptions) >= 25
    for key, entry in catalog.assumptions.items():
        lo, hi = entry.range
        assert lo <= entry.value <= hi, f"Assumption {key} value out of range"
        if entry.confidence in {ConfidenceLevel.HIGH, ConfidenceLevel.MEDIUM}:
            assert entry.source_url is not None and entry.source_url.startswith("https://"), (
                f"Assumption {key} requires verified source_url for {entry.confidence} confidence"
            )


def test_interventions_schema_categories_and_citation_rule() -> None:
    catalog = load_interventions()
    assert len(catalog.interventions) >= 20
    categories = {item.category for item in catalog.interventions}
    assert categories == set(InterventionCategory)
    seen_ids: set[str] = set()
    for item in catalog.interventions:
        assert item.id not in seen_ids
        seen_ids.add(item.id)
        if item.confidence in {ConfidenceLevel.HIGH, ConfidenceLevel.MEDIUM}:
            assert item.source_url is not None and item.source_url.startswith("https://")


def test_aqi_breakpoints_and_grap_metadata() -> None:
    aqi_cat = load_aqi_breakpoints()
    assert aqi_cat.source_url == "https://cpcb.nic.in/National-Air-Quality-Index/"
    assert aqi_cat.retrieved_on
    assert {"pm2_5", "pm10", "no2", "o3", "co", "so2", "nh3"} <= set(aqi_cat.pollutants.keys())
    for spec in aqi_cat.pollutants.values():
        assert len(spec.bands) == 6

    grap_cat = load_grap_config()
    assert grap_cat.version
    assert grap_cat.effective_date
    assert grap_cat.source_url == "https://caqm.nic.in"
    assert [s.stage for s in grap_cat.stages] == ["I", "II", "III", "IV"]


def test_domain_imports_nothing_from_api_adapters_or_llm() -> None:
    domain_dir = Path("src/saans/domain")
    forbidden_prefixes = ("saans.api", "saans.adapters", "saans.llm")
    for py_file in domain_dir.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith(forbidden_prefixes)
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith(forbidden_prefixes)


def test_readme_traceability_paths_and_tests_exist() -> None:
    readme = Path("README.md").read_text(encoding="utf-8")
    code_paths = re.findall(r"`(src/[^`]+)`", readme)
    test_refs = re.findall(r"`(tests/[^`:]+)::([^`]+)`", readme)

    assert len(code_paths) >= 8
    assert len(test_refs) >= 8
    for path_str in code_paths:
        assert Path(path_str).exists(), f"Traceability path missing: {path_str}"
    for test_file, test_name in test_refs:
        source = Path(test_file).read_text(encoding="utf-8")
        assert f"def {test_name}(" in source, f"Missing {test_name} in {test_file}"
