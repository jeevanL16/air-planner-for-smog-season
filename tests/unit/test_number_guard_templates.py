"""Unit tests for number_guard (including Devanagari digits) and bilingual templates."""

from saans.domain.catalog import load_interventions
from saans.domain.models import (
    AqiCategory,
    ConfidenceLevel,
    ForecastWindowsResult,
    HeadlineSummary,
    ImpactResult,
    Language,
    RankedIntervention,
    TimeWindow,
    WindowPurpose,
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
            assert "µg/m³" not in body
            assert "cigarettes" not in body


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

    assert "118" in render_summary_template(276, AqiCategory.POOR, 118.4, Language.EN)
    assert "Estimated Indian AQI" not in render_summary_template(
        276, AqiCategory.POOR, 118.4, Language.EN
    )
    assert "118" in render_summary_template(276, AqiCategory.POOR, 118.4, Language.HI)
    assert "incomplete" in render_summary_template(None, None, 0.0, Language.EN)
    assert "पूरा नहीं" in render_summary_template(None, None, 0.0, Language.HI)
    assert "Delhi" in render_community_message("Delhi", 276, AqiCategory.POOR, Language.EN)
    assert "Delhi" in render_community_message("Delhi", 276, AqiCategory.POOR, Language.HI)


def test_impact_line_rounds_numbers_and_uses_friendly_percentage_phrases() -> None:
    from saans.llm.templates import format_impact_line

    impact = ImpactResult(
        baseline_ugm3=110.4,
        after_ugm3=73.6,
        delta_ugm3=36.8,
        delta_pct=33.3,
        cigarette_equiv_before=5.02,
        cigarette_equiv_after=3.35,
        co2e_kg_per_day_delta=0.0,
        confidence=ConfidenceLevel.LOW,
    )
    en = format_impact_line(impact, Language.EN)
    assert "37 µg/m³" in en
    assert "about a third" in en
    assert "5 to 3.4 cigarettes" in en
    assert "estimate" in en.lower()
    assert "36.8" not in en and "33.3" not in en


def test_templates_use_engine_best_window_and_no_fixed_time_words() -> None:
    best = TimeWindow(
        purpose=WindowPurpose.EXERCISE,
        start_hour=9,
        end_hour=11,
        mean_pm2_5_ugm3=45.0,
        mean_aqi=75,
        category=AqiCategory.SATISFACTORY,
    )
    worst = TimeWindow(
        purpose=WindowPurpose.AVOID,
        start_hour=16,
        end_hour=18,
        mean_pm2_5_ugm3=190.0,
        mean_aqi=350,
        category=AqiCategory.VERY_POOR,
    )
    windows = ForecastWindowsResult(
        hourly_ribbon=[],
        exercise=[best],
        ventilate=[best],
        commute=[best],
        worst=worst,
        headline=HeadlineSummary(
            current_category=AqiCategory.MODERATE,
            best_start_hour=9,
            best_end_hour=11,
        ),
    )
    for action_id in (
        "close_windows_peak",
        "open_windows_best_window",
        "move_exercise_best_window",
        "shift_errands_timing",
    ):
        ranked = RankedIntervention(
            id=action_id,
            category="routine",
            title_key=action_id,
            effort="low",
            cost="free",
            impact=None,
            evidence_note="test",
            source_url=None,
            confidence=ConfidenceLevel.MEDIUM,
        )
        en_title, en_body = render_action_template(ranked, Language.EN, windows=windows)
        hi_title, hi_body = render_action_template(ranked, Language.HI, windows=windows)
        assert "9 am to 11 am" in en_body
        assert "सुबह 9 बजे से सुबह 11 बजे" in hi_body
        for fixed in ("afternoon", "midday", "morning", "night"):
            assert fixed not in en_title.lower()
            assert fixed not in en_body.lower()
        for fixed_hi in ("दोपहर", "रात"):
            assert fixed_hi not in hi_title
            assert fixed_hi not in hi_body
