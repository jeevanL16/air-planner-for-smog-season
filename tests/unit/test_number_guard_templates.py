"""Unit tests for number_guard (including Devanagari digits) and bilingual templates."""

from saans.domain.catalog import load_interventions
from saans.domain.models import (
    AqiCategory,
    ConfidenceLevel,
    HeadlineSummary,
    ImpactResult,
    Language,
    RankedIntervention,
)
from saans.llm.number_guard import check_text_numbers, extract_numbers, normalize_digits
from saans.llm.templates import (
    all_template_ids,
    format_headline,
    render_action_template,
    render_community_message,
    render_summary_template,
)


def test_number_guard_accepts_allowed_ascii_commas_and_devanagari() -> None:
    assert normalize_digits("११८.५") == "118.5"
    assert check_text_numbers("Estimated AQI 276 cuts PM2.5 by 32.4 µg/m³.", [276, 32.4])
    assert check_text_numbers("अनुमानित AQI २७६ में ३२.४ कम होता है।", [276, 32.4])
    assert check_text_numbers("Wear an N95 mask for CO2e savings of 1,200.", [1200])


def test_number_guard_rejects_hallucinated_numbers_including_devanagari() -> None:
    assert not check_text_numbers("Wait 15 minutes before opening windows.", [276, 32.4])
    assert not check_text_numbers("कम से कम ९५ मिनट तक बाहर न जाएँ।", [276, 32.4])
    assert not check_text_numbers("Saves 2.5 cigarettes a day.", [5.0])
    # Ensure N95 / PM2.5 are ignored while real numbers are extracted
    assert [float(n) for n in extract_numbers("Wear N95 to lower PM2.5 by 40")] == [40.0]


def test_every_intervention_has_english_and_hindi_templates() -> None:
    catalog = load_interventions()
    template_ids = all_template_ids()
    for spec in catalog.interventions:
        assert spec.id in template_ids, f"Missing template for {spec.id}"
        ranked = RankedIntervention(
            id=spec.id,
            category=spec.category,
            title_key=spec.title_key,
            effort=spec.effort,
            cost=spec.cost,
            impact=ImpactResult(
                baseline_ugm3=110.0,
                after_ugm3=77.0,
                delta_ugm3=33.0,
                delta_pct=30.0,
                cigarette_equiv_before=5.0,
                cigarette_equiv_after=3.5,
                co2e_kg_per_day_delta=1.5 if spec.category == "sustainable" else 0.0,
                confidence=ConfidenceLevel.LOW,
            ),
            evidence_note=spec.evidence_note,
            source_url=spec.source_url,
            confidence=spec.confidence,
        )
        for lang in (Language.EN, Language.HI):
            title, body = render_action_template(ranked, lang)
            assert len(title) > 4
            assert len(body) > 10


def test_headline_summary_and_community_messages_render_in_both_languages() -> None:
    headline = HeadlineSummary(
        current_category=AqiCategory.POOR,
        elevated_until_hour=11,
        best_start_hour=14,
        best_end_hour=16,
    )
    en_head = format_headline(headline, Language.EN)
    hi_head = format_headline(headline, Language.HI)
    assert "11 am" in en_head and "2 pm to 4 pm" in en_head
    assert "11 बजे" in hi_head and "दोपहर 2 बजे से शाम 4 बजे" in hi_head

    assert "276" in render_summary_template(276, AqiCategory.POOR, 118.0, Language.EN)
    assert "276" in render_summary_template(276, AqiCategory.POOR, 118.0, Language.HI)
    assert "incomplete" in render_summary_template(None, None, 0.0, Language.EN)
    assert "पूरा नहीं" in render_summary_template(None, None, 0.0, Language.HI)
    assert "Delhi" in render_community_message("Delhi", 276, AqiCategory.POOR, Language.EN)
    assert "Delhi" in render_community_message("Delhi", 276, AqiCategory.POOR, Language.HI)
