"""Unit tests for impact scenarios, recommendations, and Delhi-NCR GRAP."""

from datetime import UTC, datetime, timedelta

from saans.domain.forecast import analyze_day_forecast
from saans.domain.grap import evaluate_grap_advisory, is_in_ncr_bbox
from saans.domain.impact import daily_commute_co2e_kg, evaluate_impact
from saans.domain.models import (
    AqiCategory,
    CommuteMode,
    ConfidenceLevel,
    HomeProfile,
    HourlyPollutants,
    HouseholdProfile,
    InterventionChange,
    MaskType,
    MobilityProfile,
    PurifierType,
    UserProfile,
    VentilationMode,
)
from saans.domain.recommend import select_recommendations


def _severe_day_pm25() -> list[float]:
    return [260.0 if 6 <= h <= 10 else 140.0 for h in range(24)]


def test_impact_calculates_exposure_cigarette_and_co2_deltas() -> None:
    pm25 = _severe_day_pm25()
    profile = UserProfile(
        mobility=MobilityProfile(commute_mode=CommuteMode.CAR, commute_minutes=60),
        mask=MaskType.NONE,
    )
    impact = evaluate_impact(
        profile,
        pm25,
        [InterventionChange(set_mask=MaskType.N95, set_commute_mode=CommuteMode.METRO)],
    )
    assert impact.delta_ugm3 > 0.0
    assert impact.delta_pct > 0.0
    assert impact.cigarette_equiv_before == round(impact.baseline_ugm3 / 22.0, 2)
    assert impact.cigarette_equiv_after == round(impact.after_ugm3 / 22.0, 2)
    assert impact.cigarette_equiv_after < impact.cigarette_equiv_before
    # 20 km car (3.4 kg) -> 20 km metro (0.6 kg) saves 2.8 kg CO2e/day
    assert impact.co2e_kg_per_day_delta == 2.8
    assert impact.confidence == ConfidenceLevel.LOW


def test_daily_commute_co2e_edge_cases() -> None:
    wfh_kg, _ = daily_commute_co2e_kg(CommuteMode.WORK_FROM_HOME, 60)
    zero_kg, _ = daily_commute_co2e_kg(CommuteMode.CAR, 0)
    car_kg, conf = daily_commute_co2e_kg(CommuteMode.CAR, 60)
    assert wfh_kg == 0.0
    assert zero_kg == 0.0
    assert round(car_kg, 2) == 3.4
    assert conf == ConfidenceLevel.LOW


def test_recommendations_filter_rank_and_include_community_and_health() -> None:
    pm25 = _severe_day_pm25()
    base = datetime(2026, 11, 20, 0, 0, tzinfo=UTC)
    hourly = [
        HourlyPollutants(timestamp=base + timedelta(hours=h), pm2_5=v) for h, v in enumerate(pm25)
    ]
    windows = analyze_day_forecast(hourly)

    profile = UserProfile(
        household=HouseholdProfile(child_under_5=1, adult=2),
        home=HomeProfile(
            ventilation=VentilationMode.OPEN,
            purifier=PurifierType.NONE,
            indoor_smoke=True,
        ),
        mobility=MobilityProfile(commute_mode=CommuteMode.TWO_WHEELER, commute_minutes=45),
        mask=MaskType.NONE,
    )
    bundle = select_recommendations(profile, AqiCategory.SEVERE, pm25, windows=windows)
    assert len(bundle.actions) == 6
    assert 1 <= len(bundle.community) <= 2
    assert bundle.health_note is not None
    assert bundle.health_note.id == "health_watch_symptoms"
    # Verify non-applicable actions (e.g. open_windows_best_window when open) are excluded
    assert all(item.id != "open_windows_best_window" for item in bundle.actions)


def test_recommendations_handle_closed_windows_biomass_and_n95_profile() -> None:
    pm25 = _severe_day_pm25()
    profile = UserProfile(
        household=HouseholdProfile(adult=1, elder_65_plus=1),
        home=HomeProfile(
            ventilation=VentilationMode.CLOSED,
            purifier=PurifierType.HEPA,
            purifier_hours=20,
            cooking_fuel="biomass",
            indoor_smoke=False,
        ),
        mobility=MobilityProfile(
            commute_mode=CommuteMode.WORK_FROM_HOME,
            commute_minutes=0,
            exercise="none",
            exercise_minutes=0,
        ),
        mask=MaskType.N95,
    )
    bundle = select_recommendations(profile, AqiCategory.MODERATE, pm25)
    ids = {item.id for item in bundle.actions}
    assert "switch_cooking_lpg_induction" in ids
    assert "wear_n95_outdoors" not in ids
    assert "move_exercise_best_window" not in ids
    assert "swap_to_metro" not in ids
    assert "run_purifier_continuous" not in ids


def test_grap_applies_only_inside_ncr_and_poor_or_worse() -> None:
    # Delhi (28.61, 77.21) is inside NCR
    assert is_in_ncr_bbox(28.61, 77.21) is True
    # Mumbai (19.07, 72.88) and Jaipur (26.91, 75.79) are outside NCR
    assert is_in_ncr_bbox(19.07, 72.88) is False
    assert is_in_ncr_bbox(26.91, 75.79) is False


def test_good_and_satisfactory_aqi_have_no_smog_wording_and_at_most_three_tips() -> None:
    from saans.domain.models import HeadlineSummary, Language
    from saans.llm.templates import (
        format_headline,
        render_action_template,
        render_summary_template,
    )

    pm25 = [20.0] * 24
    profile = UserProfile(
        mobility=MobilityProfile(commute_mode=CommuteMode.CAR, commute_minutes=30)
    )
    for cat, aqi in ((AqiCategory.GOOD, 35), (AqiCategory.SATISFACTORY, 80)):
        bundle = select_recommendations(profile, cat, pm25)
        assert 2 <= len(bundle.actions) <= 3
        headline = format_headline(HeadlineSummary(current_category=cat), Language.EN)
        summary = render_summary_template(aqi, cat, 15.0, Language.EN)
        assert "air is fine today" in headline.lower()
        assert "air is fine today" in summary.lower()
        assert "smog" not in headline.lower()
        assert "smog" not in summary.lower()
        for act in bundle.actions:
            title, body = render_action_template(act, Language.EN)
            assert "smog" not in title.lower()
            assert "smog" not in body.lower()

    assert evaluate_grap_advisory(28.61, 77.21, 180) is None
    assert evaluate_grap_advisory(19.07, 72.88, 420) is None
    assert evaluate_grap_advisory(28.61, 77.21, None) is None

    stage_1 = evaluate_grap_advisory(28.61, 77.21, 250)
    stage_2 = evaluate_grap_advisory(28.61, 77.21, 350)
    stage_3 = evaluate_grap_advisory(28.61, 77.21, 430)
    stage_4 = evaluate_grap_advisory(28.61, 77.21, 480)
    assert stage_1 is not None and stage_1.stage == "I"
    assert stage_2 is not None and stage_2.stage == "II"
    assert stage_3 is not None and stage_3.stage == "III"
    assert stage_4 is not None and stage_4.stage == "IV"
    assert "typically invoked" in stage_4.message
    assert "Check CAQM for orders currently in force." in stage_4.message
