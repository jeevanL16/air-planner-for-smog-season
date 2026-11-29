"""Unit tests for steady-state personal PM2.5 exposure model."""

from saans.domain.exposure import ScheduleOverrides, compute_exposure
from saans.domain.models import (
    CommuteMode,
    CookingFuel,
    CoolingMode,
    ExerciseIntensity,
    HomeProfile,
    MaskType,
    MobilityProfile,
    PurifierType,
    UserProfile,
    VentilationMode,
)


def _sample_pm25() -> list[float]:
    return [180.0 if 6 <= h <= 10 or 19 <= h <= 22 else 110.0 for h in range(24)]


def test_closed_windows_lower_indoor_exposure() -> None:
    pm25 = _sample_pm25()
    open_profile = UserProfile(
        home=HomeProfile(ventilation=VentilationMode.OPEN, cooling=CoolingMode.NONE)
    )
    closed_profile = UserProfile(
        home=HomeProfile(ventilation=VentilationMode.CLOSED, cooling=CoolingMode.NONE)
    )
    closed_ac_profile = UserProfile(
        home=HomeProfile(ventilation=VentilationMode.CLOSED, cooling=CoolingMode.AC)
    )

    exp_open = compute_exposure(open_profile, pm25).average_breathed_ugm3
    exp_closed = compute_exposure(closed_profile, pm25).average_breathed_ugm3
    exp_ac = compute_exposure(closed_ac_profile, pm25).average_breathed_ugm3

    assert exp_ac < exp_closed < exp_open


def test_more_purifier_hours_and_better_purifier_never_increase_exposure() -> None:
    pm25 = _sample_pm25()
    none_p = UserProfile(home=HomeProfile(purifier=PurifierType.NONE, purifier_hours=0))
    diy_8h = UserProfile(home=HomeProfile(purifier=PurifierType.DIY_BOX, purifier_hours=8))
    hepa_8h = UserProfile(home=HomeProfile(purifier=PurifierType.HEPA, purifier_hours=8))
    hepa_24h = UserProfile(home=HomeProfile(purifier=PurifierType.HEPA, purifier_hours=24))

    e_none = compute_exposure(none_p, pm25).average_breathed_ugm3
    e_diy = compute_exposure(diy_8h, pm25).average_breathed_ugm3
    e_hepa8 = compute_exposure(hepa_8h, pm25).average_breathed_ugm3
    e_hepa24 = compute_exposure(hepa_24h, pm25).average_breathed_ugm3

    assert e_hepa24 <= e_hepa8 <= e_diy <= e_none


def test_better_mask_never_increases_exposure() -> None:
    pm25 = _sample_pm25()
    no_mask = UserProfile(
        mobility=MobilityProfile(commute_mode=CommuteMode.TWO_WHEELER, commute_minutes=60),
        mask=MaskType.NONE,
    )
    cloth = no_mask.model_copy(update={"mask": MaskType.CLOTH})
    n95 = no_mask.model_copy(update={"mask": MaskType.N95})

    assert (
        compute_exposure(n95, pm25).average_breathed_ugm3
        <= compute_exposure(cloth, pm25).average_breathed_ugm3
        <= compute_exposure(no_mask, pm25).average_breathed_ugm3
    )


def test_indoor_sources_and_running_exercise_increase_exposure() -> None:
    pm25 = _sample_pm25()
    clean_home = UserProfile(
        home=HomeProfile(cooking_fuel=CookingFuel.INDUCTION, indoor_smoke=False),
        mobility=MobilityProfile(exercise=ExerciseIntensity.NONE, exercise_minutes=0),
    )
    smoky_home = UserProfile(
        home=HomeProfile(cooking_fuel=CookingFuel.BIOMASS, indoor_smoke=True),
        mobility=MobilityProfile(exercise=ExerciseIntensity.RUN_OR_SPORT, exercise_minutes=60),
    )
    assert (
        compute_exposure(smoky_home, pm25).average_breathed_ugm3
        > compute_exposure(clean_home, pm25).average_breathed_ugm3
    )


def test_missing_hours_and_indoor_exercise_override() -> None:
    pm25: list[float | None] = [None] * 24
    pm25[8] = 100.0
    profile = UserProfile(
        home=HomeProfile(ventilation=VentilationMode.CLOSED),
        mobility=MobilityProfile(exercise=ExerciseIntensity.RUN_OR_SPORT, exercise_minutes=60),
    )
    outdoor_ex = compute_exposure(profile, pm25).average_breathed_ugm3
    indoor_ex = compute_exposure(
        profile, pm25, overrides=ScheduleOverrides(exercise_indoors=True)
    ).average_breathed_ugm3
    assert indoor_ex < outdoor_ex


def test_default_user_profile_values() -> None:
    profile = UserProfile()
    assert profile.home.indoor_smoke is False
    assert profile.home.cooking_fuel == CookingFuel.LPG
    assert profile.mask == MaskType.NONE
