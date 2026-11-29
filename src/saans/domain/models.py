"""Typed domain models for Saans (pure data structures, no I/O)."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class Language(StrEnum):
    """Supported display languages."""

    EN = "en"
    HI = "hi"


class AqiCategory(StrEnum):
    """CPCB National AQI health categories."""

    GOOD = "good"
    SATISFACTORY = "satisfactory"
    MODERATE = "moderate"
    POOR = "poor"
    VERY_POOR = "very_poor"
    SEVERE = "severe"


class VentilationMode(StrEnum):
    """Home window ventilation state."""

    OPEN = "open"
    CLOSED = "closed"


class CoolingMode(StrEnum):
    """Home cooling mode."""

    NONE = "none"
    FAN = "fan"
    AC = "ac"


class PurifierType(StrEnum):
    """Indoor air cleaning equipment."""

    NONE = "none"
    HEPA = "hepa"
    DIY_BOX = "diy_box"


class CookingFuel(StrEnum):
    """Primary household cooking fuel."""

    LPG = "lpg"
    INDUCTION = "induction"
    BIOMASS = "biomass"


class CommuteMode(StrEnum):
    """Primary daily commute mode."""

    WALK_CYCLE = "walk_cycle"
    TWO_WHEELER = "two_wheeler"
    CAR = "car"
    BUS = "bus"
    METRO = "metro"
    WORK_FROM_HOME = "work_from_home"


class ExerciseIntensity(StrEnum):
    """Daily outdoor exercise intensity."""

    NONE = "none"
    WALK = "walk"
    RUN_OR_SPORT = "run_or_sport"


class ExerciseTimeBand(StrEnum):
    """Preferred time band for daily exercise."""

    EARLY_MORNING = "early_morning"
    MORNING = "morning"
    AFTERNOON = "afternoon"
    EVENING = "evening"


class MaskType(StrEnum):
    """Mask worn outdoors."""

    NONE = "none"
    CLOTH = "cloth"
    N95 = "n95"


class ConfidenceLevel(StrEnum):
    """Evidence confidence rating for data assumptions and interventions."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class InterventionCategory(StrEnum):
    """Action recommendation categories."""

    ROUTINE = "routine"
    INDOOR = "indoor"
    SUSTAINABLE = "sustainable"
    COMMUNITY = "community"
    HEALTH = "health"


class EffortLevel(StrEnum):
    """Relative effort to adopt an intervention."""

    NONE = "none"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class CostLevel(StrEnum):
    """Relative financial cost of an intervention."""

    FREE = "free"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class WindowPurpose(StrEnum):
    """Purpose of a contiguous forecast time window."""

    VENTILATE = "ventilate"
    EXERCISE = "exercise"
    COMMUTE = "commute"
    AVOID = "avoid"


class HouseholdProfile(BaseModel):
    """Household composition counts."""

    model_config = ConfigDict(extra="forbid")

    child_under_5: int = Field(default=0, ge=0, le=20)
    child_5_17: int = Field(default=0, ge=0, le=20)
    adult: int = Field(default=1, ge=0, le=20)
    elder_65_plus: int = Field(default=0, ge=0, le=20)


class ConditionsProfile(BaseModel):
    """Sensitive health conditions present in the household."""

    model_config = ConfigDict(extra="forbid")

    asthma_or_lung: bool = False
    heart: bool = False
    pregnancy: bool = False


class HomeProfile(BaseModel):
    """Indoor air environment settings."""

    model_config = ConfigDict(extra="forbid")

    ventilation: VentilationMode = VentilationMode.OPEN
    cooling: CoolingMode = CoolingMode.FAN
    purifier: PurifierType = PurifierType.NONE
    purifier_hours: int = Field(default=0, ge=0, le=24)
    cooking_fuel: CookingFuel = CookingFuel.LPG
    indoor_smoke: bool = False


class MobilityProfile(BaseModel):
    """Daily commute and exercise profile."""

    model_config = ConfigDict(extra="forbid")

    commute_mode: CommuteMode = CommuteMode.TWO_WHEELER
    commute_minutes: int = Field(default=45, ge=0, le=240)
    exercise: ExerciseIntensity = ExerciseIntensity.WALK
    exercise_minutes: int = Field(default=30, ge=0, le=180)
    exercise_time: ExerciseTimeBand = ExerciseTimeBand.MORNING


class UserProfile(BaseModel):
    """Complete household and lifestyle profile (enums and bounded numbers only)."""

    model_config = ConfigDict(extra="forbid")

    household: HouseholdProfile = Field(default_factory=HouseholdProfile)
    conditions: ConditionsProfile = Field(default_factory=ConditionsProfile)
    home: HomeProfile = Field(default_factory=HomeProfile)
    mobility: MobilityProfile = Field(default_factory=MobilityProfile)
    mask: MaskType = MaskType.NONE


class GeoCandidate(BaseModel):
    """Geocoded location candidate."""

    model_config = ConfigDict(extra="forbid")

    id: int
    name: str
    admin1: str | None = None
    country: str
    lat: float = Field(ge=-90.0, le=90.0)
    lon: float = Field(ge=-180.0, le=180.0)


class HourlyPollutants(BaseModel):
    """Hourly pollutant measurements (ug/m3 for all pollutants including CO before conversion)."""

    model_config = ConfigDict(extra="forbid")

    timestamp: datetime
    pm2_5: float | None = None
    pm10: float | None = None
    no2: float | None = None
    o3: float | None = None
    co: float | None = None
    so2: float | None = None
    nh3: float | None = None


class AirQualityForecast(BaseModel):
    """Hourly air-quality series for a location."""

    model_config = ConfigDict(extra="forbid")

    lat: float = Field(ge=-90.0, le=90.0)
    lon: float = Field(ge=-180.0, le=180.0)
    timezone: str
    fetched_at: datetime
    hourly: list[HourlyPollutants]
    stale: bool = False
    current_index: int | None = None


class AqiBreakpointBand(BaseModel):
    """Single CPCB breakpoint range for one pollutant."""

    model_config = ConfigDict(extra="forbid")

    category: AqiCategory
    i_lo: int = Field(ge=0, le=500)
    i_hi: int = Field(ge=0, le=500)
    bp_lo: float = Field(ge=0.0)
    bp_hi: float = Field(gt=0.0)


class PollutantBreakpoints(BaseModel):
    """Breakpoints and averaging period for a single pollutant."""

    model_config = ConfigDict(extra="forbid")

    unit: str
    averaging_hours: int = Field(ge=1, le=24)
    bands: list[AqiBreakpointBand]


class AqiBreakpointsCatalog(BaseModel):
    """Root schema for data/aqi_breakpoints.yaml."""

    model_config = ConfigDict(extra="forbid")

    source_url: str
    retrieved_on: str
    pollutants: dict[str, PollutantBreakpoints]


class AqiResult(BaseModel):
    """Computed Indian CPCB AQI result."""

    model_config = ConfigDict(extra="forbid")

    aqi: int = Field(ge=0, le=500)
    category: AqiCategory
    dominant_pollutant: str
    sub_indices: dict[str, int]


class HourlyRibbonEntry(BaseModel):
    """Single hourly cell in the 24-hour day ribbon."""

    model_config = ConfigDict(extra="forbid")

    timestamp: datetime
    hour_local: int = Field(ge=0, le=23)
    pm2_5_ugm3: float | None = None
    aqi: int | None = Field(default=None, ge=0, le=500)
    category: AqiCategory | None = None
    is_best_window: bool = False


class TimeWindow(BaseModel):
    """Contiguous multi-hour forecast window."""

    model_config = ConfigDict(extra="forbid")

    purpose: WindowPurpose
    start_hour: int = Field(ge=0, le=23)
    end_hour: int = Field(ge=1, le=24)
    mean_pm2_5_ugm3: float = Field(ge=0.0)
    mean_aqi: int = Field(ge=0, le=500)
    category: AqiCategory


class HeadlineSummary(BaseModel):
    """Deterministic structured slots for the page headline sentence."""

    model_config = ConfigDict(extra="forbid")

    current_category: AqiCategory | None = None
    elevated_until_hour: int | None = Field(default=None, ge=0, le=23)
    best_start_hour: int | None = Field(default=None, ge=0, le=23)
    best_end_hour: int | None = Field(default=None, ge=1, le=24)


class ForecastWindowsResult(BaseModel):
    """Ranked forecast windows and 24-hour ribbon."""

    model_config = ConfigDict(extra="forbid")

    hourly_ribbon: list[HourlyRibbonEntry]
    ventilate: list[TimeWindow]
    exercise: list[TimeWindow]
    commute: list[TimeWindow]
    worst: TimeWindow | None = None
    headline: HeadlineSummary = Field(default_factory=HeadlineSummary)


class AssumptionEntry(BaseModel):
    """Single documented exposure or emission assumption."""

    model_config = ConfigDict(extra="forbid")

    value: float
    range: tuple[float, float]
    unit: str
    source_url: str | None = None
    confidence: ConfidenceLevel
    note: str


class AssumptionsCatalog(BaseModel):
    """Root schema for data/assumptions.yaml."""

    model_config = ConfigDict(extra="forbid")

    version: str
    assumptions: dict[str, AssumptionEntry]


class ExposureBreakdown(BaseModel):
    """Daily personal PM2.5 exposure output."""

    model_config = ConfigDict(extra="forbid")

    average_breathed_ugm3: float = Field(ge=0.0)
    hourly_breathed_ugm3: list[float]
    confidence: ConfidenceLevel


class ImpactResult(BaseModel):
    """Comparison between baseline exposure and an intervention scenario."""

    model_config = ConfigDict(extra="forbid")

    baseline_ugm3: float = Field(ge=0.0)
    after_ugm3: float = Field(ge=0.0)
    delta_ugm3: float
    delta_pct: float
    cigarette_equiv_before: float = Field(ge=0.0)
    cigarette_equiv_after: float = Field(ge=0.0)
    co2e_kg_per_day_delta: float = 0.0
    confidence: ConfidenceLevel


class InterventionChange(BaseModel):
    """Deterministic profile or schedule modification applied by an intervention."""

    model_config = ConfigDict(extra="forbid")

    set_mask: MaskType | None = None
    set_purifier: PurifierType | None = None
    set_purifier_hours: int | None = Field(default=None, ge=0, le=24)
    close_windows_peak: bool = False
    open_windows_best_window: bool = False
    move_exercise_to_best_window: bool = False
    move_exercise_indoors: bool = False
    set_commute_mode: CommuteMode | None = None
    set_cooking_fuel: CookingFuel | None = None
    clear_indoor_smoke: bool = False
    reduce_outdoor_hours_fraction: float | None = Field(default=None, ge=0.0, le=1.0)
    indoor_infiltration_reduction: float | None = Field(default=None, ge=0.0, le=0.5)


class InterventionPredicates(BaseModel):
    """Profile applicability rules for an intervention."""

    model_config = ConfigDict(extra="forbid")

    min_aqi_category: AqiCategory | None = None
    requires_child_under_5: bool = False
    requires_elder_65_plus: bool = False
    requires_sensitive_condition: bool = False
    requires_vulnerable_member: bool = False
    ventilation_in: list[VentilationMode] | None = None
    purifier_in: list[PurifierType] | None = None
    max_purifier_hours: int | None = None
    cooking_fuel_in: list[CookingFuel] | None = None
    requires_indoor_smoke: bool = False
    commute_mode_in: list[CommuteMode] | None = None
    min_commute_minutes: int | None = None
    exercise_not_none: bool = False
    mask_not_n95: bool = False


class InterventionSpec(BaseModel):
    """Single action item loaded from data/interventions.yaml."""

    model_config = ConfigDict(extra="forbid")

    id: str
    category: InterventionCategory
    title_key: str
    applies_when: InterventionPredicates = Field(default_factory=InterventionPredicates)
    change: InterventionChange | None = None
    effort: EffortLevel
    cost: CostLevel
    evidence_note: str
    source_url: str | None = None
    confidence: ConfidenceLevel


class InterventionsCatalog(BaseModel):
    """Root schema for data/interventions.yaml."""

    model_config = ConfigDict(extra="forbid")

    version: str
    interventions: list[InterventionSpec]


class RankedIntervention(BaseModel):
    """Recommended intervention with calculated personal impact."""

    model_config = ConfigDict(extra="forbid")

    id: str
    category: InterventionCategory
    title_key: str
    effort: EffortLevel
    cost: CostLevel
    impact: ImpactResult | None = None
    evidence_note: str
    source_url: str | None = None
    confidence: ConfidenceLevel


class GrapStageBand(BaseModel):
    """Single GRAP stage definition."""

    model_config = ConfigDict(extra="forbid")

    stage: str
    category_label: str
    aqi_min: int = Field(ge=0)
    aqi_max: int | None = None


class BoundingBox(BaseModel):
    """Geographic bounding box."""

    model_config = ConfigDict(extra="forbid")

    lat_min: float
    lat_max: float
    lon_min: float
    lon_max: float


class GrapCatalog(BaseModel):
    """Root schema for data/grap.yaml."""

    model_config = ConfigDict(extra="forbid")

    version: str
    effective_date: str
    source_url: str
    ncr_bounding_box: BoundingBox
    stages: list[GrapStageBand]


class GrapAdvisory(BaseModel):
    """Non-authoritative GRAP note shown for Delhi-NCR locations."""

    model_config = ConfigDict(extra="forbid")

    stage: str
    category_label: str
    aqi_min: int
    aqi_max: int | None = None
    message: str
    version: str
    effective_date: str
    source_url: str
