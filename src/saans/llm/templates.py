"""Deterministic English and Hindi wording templates for summaries and interventions.

Note: Hindi strings are natural-register drafts and flagged for human review in docs/DECISIONS.md.
"""

from dataclasses import dataclass

from saans.domain.models import (
    AqiCategory,
    HeadlineSummary,
    ImpactResult,
    Language,
    RankedIntervention,
)


@dataclass(frozen=True)
class ActionTemplate:
    """Localized title and concise explanation for one intervention."""

    title_en: str
    body_en: str
    title_hi: str
    body_hi: str


_CATEGORY_LABELS: dict[AqiCategory, tuple[str, str]] = {
    AqiCategory.GOOD: ("Good", "अच्छी"),
    AqiCategory.SATISFACTORY: ("Satisfactory", "संतोषजनक"),
    AqiCategory.MODERATE: ("Moderate", "मध्यम"),
    AqiCategory.POOR: ("Poor", "खराब"),
    AqiCategory.VERY_POOR: ("Very Poor", "बहुत खराब"),
    AqiCategory.SEVERE: ("Severe", "गंभीर"),
}

_ACTION_TEMPLATES: dict[str, ActionTemplate] = {
    "close_windows_peak": ActionTemplate(
        title_en="Keep windows closed during peak smog hours",
        body_en=(
            "Shut outside windows except during today's cleanest afternoon window "
            "to keep indoor soot lower."
        ),
        title_hi="ज्यादा धुंध के समय खिड़कियाँ बंद रखें",
        body_hi=("दोपहर के सबसे साफ समय को छोड़कर बाकी घंटों में खिड़कियाँ बंद रखने से घर की हवा बेहतर रहती है।"),
    ),
    "open_windows_best_window": ActionTemplate(
        title_en="Open windows only in the cleanest window",
        body_en=(
            "Cross-ventilate briefly during today's cleanest afternoon hours "
            "to clear stuffy indoor air."
        ),
        title_hi="सिर्फ सबसे साफ समय में ही खिड़कियाँ खोलें",
        body_hi=("दोपहर के सबसे साफ घंटों में थोड़ी देर हवा आने-जाने दें ताकि घर की घुटन दूर हो सके।"),
    ),
    "run_purifier_continuous": ActionTemplate(
        title_en="Run your purifier continuously in the main room",
        body_en="Keep the purifier running on steady mode in the room your family uses most.",
        title_hi="मुख्य कमरे में एयर प्यूरीफायर लगातार चलाएँ",
        body_hi=("जिस कमरे में परिवार सबसे ज्यादा समय बिताता है, वहाँ प्यूरीफायर लगातार चालू रखें।"),
    ),
    "build_diy_filter_box": ActionTemplate(
        title_en="Make a DIY box-fan filter for one room",
        body_en=(
            "Tape a pleated HEPA or MERV filter to a standard box fan "
            "to clean particles at low cost."
        ),
        title_hi="कम खर्च में एक कमरे के लिए बॉक्स-फैन फ़िल्टर बनाएँ",
        body_hi=("एक साधारण पंखे के आगे HEPA या बढ़िया फ़िल्टर लगाकर कमरे की धूल कम की जा सकती है।"),
    ),
    "use_kitchen_exhaust": ActionTemplate(
        title_en="Use a chimney or exhaust fan while cooking",
        body_en=(
            "Turn on kitchen ventilation before frying or tempering "
            "so cooking smoke vents outdoors."
        ),
        title_hi="खाना बनाते समय चिमनी या एग्जॉस्ट फैन चलाएँ",
        body_hi="तड़का या तलने से पहले एग्जॉस्ट चला दें ताकि रसोई का धुआँ बाहर निकल जाए।",
    ),
    "stop_indoor_smoke": ActionTemplate(
        title_en="Pause incense, coils, and smoking indoors",
        body_en=(
            "Smoke inside closed rooms traps fine particles for hours; "
            "use electric repellents or outdoor areas."
        ),
        title_hi="घर के अंदर धूप, कॉइल और धूम्रपान बंद करें",
        body_hi=("बंद कमरे में धुआँ घंटों तक हवा को भारी रखता है; बिजली वाले विकल्प या खुली जगह चुनें।"),
    ),
    "wet_mop_dust": ActionTemplate(
        title_en="Wet-mop floors instead of dry sweeping",
        body_en=(
            "A damp mop picks up settled smog dust without kicking "
            "fine particles back into the room."
        ),
        title_hi="सूखी झाड़ू की जगह गीला पोंछा लगाएँ",
        body_hi="गीले पोंछे से जमी हुई धूल साफ हो जाती है और हवा में दोबारा नहीं उड़ती।",
    ),
    "seal_door_gaps": ActionTemplate(
        title_en="Seal gaps under doors and loose windows",
        body_en=(
            "Use weatherstripping or a rolled cloth draft stopper "
            "under exterior doors during smoggy hours."
        ),
        title_hi="दरवाज़ों और खिड़कियों के नीचे की दरारें बंद करें",
        body_hi=("बाहरी दरवाज़े के नीचे मुड़ा हुआ कपड़ा या सील पट्टी लगाने से बाहर की धुंध कम अंदर आती है।"),
    ),
    "create_clean_room": ActionTemplate(
        title_en="Set up one clean room for kids and elders",
        body_en=(
            "Keep one bedroom sealed with steady filtration so infants, "
            "elders, and sensitive members rest safely."
        ),
        title_hi="बच्चों और बुज़ुर्गों के लिए एक साफ कमरा तैयार रखें",
        body_hi=(
            "एक कमरे को बंद और फ़िल्टरयुक्त रखें ताकि छोटे बच्चे, बुज़ुर्ग और संवेदनशील लोग सुरक्षित आराम कर सकें।"
        ),
    ),
    "move_exercise_best_window": ActionTemplate(
        title_en="Move outdoor exercise to the cleanest window",
        body_en=(
            "Shift your walk or run out of morning smog into today's "
            "lowest-pollution afternoon slot."
        ),
        title_hi="बाहर की कसरत सबसे साफ समय में करें",
        body_hi="सुबह की धुंध के बजाय दोपहर के सबसे कम प्रदूषण वाले घंटों में टहलें या दौड़ें।",
    ),
    "move_exercise_indoors": ActionTemplate(
        title_en="Shift vigorous exercise indoors today",
        body_en=(
            "Heavy breathing pulls deeper pollution into lungs; "
            "do stretching or indoor workouts until air clears."
        ),
        title_hi="तेज़ कसरत आज घर के अंदर ही करें",
        body_hi=("तेज़ साँस लेने से ज्यादा धूल फेफड़ों में जाती है; हवा सुधरने तक घर के अंदर योग या व्यायाम करें।"),
    ),
    "wear_n95_outdoors": ActionTemplate(
        title_en="Wear a well-fitted N95 mask outdoors",
        body_en=(
            "Pinch the nose bridge snug so fine particles do not leak "
            "around the edges on commutes or errands."
        ),
        title_hi="बाहर निकलते समय सही फिटिंग वाला N95 मास्क पहनें",
        body_hi="मास्क की नाक वाली पट्टी अच्छे से दबाएँ ताकि किनारे से धुंध की हवा अंदर न जाए।",
    ),
    "limit_vulnerable_outdoor": ActionTemplate(
        title_en="Trim outdoor time for young kids and elders",
        body_en=(
            "Keep outdoor play and errands brief for under-5 children, "
            "adults over 65, and anyone with asthma."
        ),
        title_hi="छोटे बच्चों और बुज़ुर्गों को बाहर कम समय रखें",
        body_hi=("छोटे बच्चों, बुज़ुर्गों और साँस की तकलीफ वालों के लिए गैर-ज़रूरी बाहर जाना सीमित रखें।"),
    ),
    "shift_errands_timing": ActionTemplate(
        title_en="Schedule errands outside morning and night peaks",
        body_en=(
            "Batch market trips and pick-ups during midday when sunlight "
            "helps disperse trapped surface smog."
        ),
        title_hi="बाहर के काम सुबह और रात के पीक समय से हटाएँ",
        body_hi="खरीदारी और अन्य काम दोपहर में निपटाएँ जब धुंध थोड़ा छँटती है।",
    ),
    "swap_to_metro": ActionTemplate(
        title_en="Take the metro instead of driving or riding",
        body_en="Metro travel lowers roadside particle inhalation and cuts daily tailpipe carbon.",
        title_hi="गाड़ी या स्कूटर की जगह मेट्रो से सफ़र करें",
        body_hi="मेट्रो से सड़क के धुएँ से बचाव होता है और रोज़ाना कार्बन उत्सर्जन भी घटता है।",
    ),
    "swap_to_bus": ActionTemplate(
        title_en="Take a city bus instead of a private vehicle",
        body_en=(
            "Switching even a few trips to a public bus cuts per-person exhaust and road dust."
        ),
        title_hi="निजी वाहन की जगह बस का इस्तेमाल करें",
        body_hi="सार्वजनिक बस अपनाने से प्रति व्यक्ति धुआँ और कार्बन उत्सर्जन कम होता है।",
    ),
    "carpool_commute": ActionTemplate(
        title_en="Share a carpool ride on work days",
        body_en="Splitting one car trip with neighbours or colleagues lowers corridor exhaust.",
        title_hi="आने-जाने के लिए कारपूल साझा करें",
        body_hi="पड़ोसियों या सहकर्मियों के साथ एक ही गाड़ी साझा करने से सड़क का धुआँ कम होता है।",
    ),
    "switch_cooking_lpg_induction": ActionTemplate(
        title_en="Cook with induction or LPG instead of biomass",
        body_en=(
            "Avoiding wood, dung, or coal indoors removes a steep daily spike "
            "in household fine particles."
        ),
        title_hi="लकड़ी या कोयले की जगह इंडक्शन या LPG पर पकाएँ",
        body_hi="घर के अंदर धुएँ वाले ईंधन से बचने पर परिवार के साँस लेने की हवा बहुत साफ रहती है।",
    ),
    "stop_engine_idling": ActionTemplate(
        title_en="Switch off your engine at long signals",
        body_en=(
            "Turning the ignition off at stops over twenty seconds "
            "saves fuel and reduces kerbside fumes."
        ),
        title_hi="लंबी लाल बत्ती पर गाड़ी का इंजन बंद करें",
        body_hi="बीस सेकंड से ज्यादा रुकने पर इंजन बंद करने से ईंधन बचता है और धुआँ घटता है।",
    ),
    "check_vehicle_puc": ActionTemplate(
        title_en="Keep your vehicle PUC and air filter current",
        body_en="Timely servicing and a valid pollution check prevent smoky exhaust on commutes.",
        title_hi="वाहन की PUC जांच और एयर फ़िल्टर समय पर करवाएँ",
        body_hi="नियमित सर्विसिंग और वैध PUC से गाड़ी कम धुआँ छोड़ती है।",
    ),
    "use_inverter_over_genset": ActionTemplate(
        title_en="Use battery inverter backup instead of diesel gensets",
        body_en=(
            "Avoid running small diesel generators near residential windows during power cuts."
        ),
        title_hi="बिजली जाने पर डीज़ल जनरेटर की जगह इन्वर्टर चलाएँ",
        body_hi=("घरों की खिड़कियों के पास डीज़ल जनरेटर का धुआँ न चलने देने से आसपास की हवा सुरक्षित रहती है।"),
    ),
    "community_stop_waste_burning": ActionTemplate(
        title_en="Stop leaf and garbage burning in your colony",
        body_en=(
            "Ask your RWA or school committee to compost garden leaves and report open waste fires."
        ),
        title_hi="कॉलोनी में पत्ते और कचरा जलाना बंद करवाएँ",
        body_hi=("RWA या स्कूल समूह से सूखे पत्ते खाद में डालने और खुले कचरे में आग न लगाने की अपील करें।"),
    ),
    "community_genset_dust_control": ActionTemplate(
        title_en="Sprinkle water before sweeping and maintain gensets",
        body_en=(
            "Ask building staff to dampen driveways before sweeping "
            "and keep backup gensets off or serviced."
        ),
        title_hi="झाड़ू से पहले पानी छिड़कें और जनरेटर नियंत्रित रखें",
        body_hi=("सोसाइटी स्टाफ़ से सफाई से पहले पानी छिड़कने और डीज़ल जनरेटर का उपयोग घटाने का अनुरोध करें।"),
    ),
    "community_shared_clean_room": ActionTemplate(
        title_en="Set up a shared clean room in common spaces",
        body_en=(
            "Suggest placing a shared HEPA purifier in the society hall "
            "or school infirmary on smoggy days."
        ),
        title_hi="सोसाइटी या स्कूल में साझा साफ कमरा बनाएँ",
        body_hi=("अधिक धुंध के दिनों में कॉमन रूम या स्कूल के एक कमरे में साझा एयर प्यूरीफायर रखने का सुझाव दें।"),
    ),
    "health_watch_symptoms": ActionTemplate(
        title_en="Watch for symptoms and talk to a doctor",
        body_en=(
            "If anyone has persistent coughing, wheezing, chest tightness, or breathlessness, "
            "speak with a doctor. This is not medical advice."
        ),
        title_hi="लक्षणों पर ध्यान दें और डॉक्टर से बात करें",
        body_hi=(
            "लगातार खाँसी, घरघराहट, सीने में जकड़न या साँस फूलने पर डॉक्टर से सलाह लें। यह चिकित्सीय सलाह नहीं है।"
        ),
    ),
}


def all_template_ids() -> set[str]:
    """Return all intervention IDs defined in templates."""
    return set(_ACTION_TEMPLATES.keys())


def format_hour_label(hour: int, lang: Language) -> str:
    """Format an hour (0-24) concisely in English or Hindi."""
    h = hour % 24
    if lang == Language.HI:
        display = 12 if h % 12 == 0 else h % 12
        if h < 12:
            period = "सुबह"
        elif h < 16:
            period = "दोपहर"
        elif h < 20:
            period = "शाम"
        else:
            period = "रात"
        return f"{period} {display} बजे"
    suffix = "am" if h < 12 else "pm"
    display = 12 if h % 12 == 0 else h % 12
    return f"{display} {suffix}"


def format_headline(headline: HeadlineSummary, lang: Language) -> str:
    """Build deterministic headline sentence from forecast slots."""
    cat = headline.current_category or AqiCategory.MODERATE
    en_cat, hi_cat = _CATEGORY_LABELS[cat]
    until = headline.elevated_until_hour
    b_start = headline.best_start_hour
    b_end = headline.best_end_hour

    if lang == Language.HI:
        first = (
            f"{format_hour_label(until, lang)} तक हवा {hi_cat} रह सकती है।"
            if until is not None
            else f"आज हवा {hi_cat} श्रेणी में है।"
        )
        second = (
            f" बाहर जाने का सबसे अच्छा समय: {format_hour_label(b_start, lang)} "
            f"से {format_hour_label(b_end, lang)}।"
            if b_start is not None and b_end is not None
            else ""
        )
        return f"{first}{second}".strip()

    first = (
        f"{en_cat} air until about {format_hour_label(until, lang)}."
        if until is not None
        else f"{en_cat} air expected today."
    )
    second = (
        f" Best time outside: {format_hour_label(b_start, lang)} "
        f"to {format_hour_label(b_end, lang)}."
        if b_start is not None and b_end is not None
        else ""
    )
    return f"{first}{second}".strip()


def format_impact_line(impact: ImpactResult | None, lang: Language) -> str:
    """Format calculated PM2.5, cigarette-equivalent, and CO2e impact statement."""
    if impact is None:
        return (
            "घर के अंदर और आसपास का प्रदूषण कम करने में मददगार।"
            if lang == Language.HI
            else "Helps cut indoor dust and neighbourhood smoke."
        )
    parts: list[str] = []
    if impact.delta_ugm3 > 0:
        if lang == Language.HI:
            parts.append(
                f"साँस की हवा में PM2.5 {impact.delta_ugm3} µg/m³ ({impact.delta_pct}%) कम करता है; "
                f"लगभग {impact.cigarette_equiv_before} से घटकर "
                f"{impact.cigarette_equiv_after} सिगरेट प्रतिदिन के बराबर।"
            )
        else:
            parts.append(
                f"Lowers what you breathe by {impact.delta_ugm3} µg/m³ ({impact.delta_pct}%), "
                f"roughly {impact.cigarette_equiv_before} to "
                f"{impact.cigarette_equiv_after} cigarettes a day."
            )
    if impact.co2e_kg_per_day_delta > 0:
        if lang == Language.HI:
            parts.append(f"रोज़ाना {impact.co2e_kg_per_day_delta} kg CO₂e बचत।")
        else:
            parts.append(f"Cuts {impact.co2e_kg_per_day_delta} kg CO₂e per day.")
    if not parts:
        return (
            "आपकी मौजूदा दिनचर्या के अनुरूप सुरक्षात्मक कदम।"
            if lang == Language.HI
            else "Supports cleaner daily air alongside your current setup."
        )
    return " ".join(parts)


def render_summary_template(
    aqi: int | None,
    category: AqiCategory | None,
    baseline_ugm3: float,
    lang: Language,
) -> str:
    """Render deterministic day summary fallback in English or Hindi."""
    if aqi is None or category is None:
        return (
            "मौजूदा AQI डेटा पूरा नहीं है, इसलिए सामान्य सावधानी के साथ कम धुंध वाले समय को चुनें।"
            if lang == Language.HI
            else (
                "Current AQI readings are incomplete; "
                "follow the hourly cleaner windows and indoor steps below."
            )
        )
    en_cat, hi_cat = _CATEGORY_LABELS[category]
    if lang == Language.HI:
        return (
            f"अनुमानित भारतीय AQI {aqi} ({hi_cat}) है। आपकी दिनचर्या से रोज़ाना साँस में करीब "
            f"{baseline_ugm3} µg/m³ PM2.5 जा रहा है।"
        )
    return (
        f"Estimated Indian AQI is {aqi} ({en_cat}). Your current routine averages about "
        f"{baseline_ugm3} µg/m³ PM2.5 breathed today."
    )


def render_action_template(item: RankedIntervention, lang: Language) -> tuple[str, str]:
    """Return (title, body) from deterministic bilingual templates for an intervention."""
    tpl = _ACTION_TEMPLATES[item.id]
    impact_line = format_impact_line(item.impact, lang)
    if lang == Language.HI:
        return tpl.title_hi, f"{tpl.body_hi} {impact_line}".strip()
    return tpl.title_en, f"{tpl.body_en} {impact_line}".strip()


def render_community_message(
    place_label: str,
    aqi: int | None,
    category: AqiCategory | None,
    lang: Language,
) -> str:
    """Generate a ready-to-copy message for housing society or school groups."""
    if lang == Language.HI:
        aqi_text = f" (अनुमानित AQI {aqi})" if aqi is not None else ""
        return (
            f"नमस्ते पड़ोसियों, आज {place_label} में हवा की गुणवत्ता खराब{aqi_text} है। "
            "कृपया आज सोसाइटी में सूखे पत्ते व कचरा न जलाएँ, झाड़ू लगाने से पहले हल्का पानी छिड़कवाएँ, "
            "और अनावश्यक डीज़ल जनरेटर न चलाएँ। बुज़ुर्गों और बच्चों के लिए कॉमन रूम की खिड़कियाँ बंद रखें।"
        )
    cat_label = _CATEGORY_LABELS[category][0] if category else "elevated"
    aqi_text = f" (estimated AQI {aqi}, {cat_label})" if aqi is not None else ""
    return (
        f"Hello neighbours, air quality in {place_label} is poor today{aqi_text}. "
        "Please help keep local air safer: avoid burning dry leaves or waste, "
        "sprinkle water before sweeping driveways, keep diesel gensets off unless essential, "
        "and consider keeping one common room closed and filtered for children and elders."
    )
