# Exposure, Emissions, and AQI Assumptions

All numerical coefficients live in `src/saans/data/assumptions.yaml`, `src/saans/data/aqi_breakpoints.yaml`, and `src/saans/data/grap.yaml` — never scattered as magic numbers in code.

## Core Mathematical Equations

1. **India CPCB National AQI (`domain/aqi.py`)**
   - Rolling 24 h mean (`pm2_5`, `pm10`, `no2`, `so2`, `nh3`) and rolling 8 h mean (`o3`, `co`), converting Open-Meteo CO from `µg/m³` to `mg/m³` (`÷ 1000`).
   - Linear sub-index interpolation:
     `I = (I_hi - I_lo) / (BP_hi - BP_lo) * (C - BP_lo) + I_lo`
   - Overall AQI = `max(sub_indices)`. Requires valid `pm2_5` or `pm10`; otherwise returns `None`.
   - Source: CPCB National Air Quality Index (`https://cpcb.nic.in/National-Air-Quality-Index/`), retrieved `2026-11-29`. Severe (`401–500`) uses documented operational upper ceilings so Stage III (`401–450`) and Stage IV (`>450`) remain distinguishable.

2. **Steady-State Daily Exposure (`domain/exposure.py`)**
   - `C_outdoor(h)` = hourly forecast PM2.5 (`µg/m³`).
   - `C_commute(h) = C_outdoor(h) * commute_mode_factor * (1 - mask_efficiency)`
   - `C_indoor(h) = C_outdoor(h) * infiltration(ventilation, cooling) * (1 - purifier_efficiency * purifier_hours / 24) + indoor_source_increment`
   - `average_breathed = Σ(C * inhalation_multiplier * hours) / Σ(inhalation_multiplier * hours)`

3. **Cigarette Equivalent (`domain/impact.py`)**
   - `cigarettes_per_day = average_breathed_ugm3 / 22.0` (Berkeley Earth rule of thumb).
   - **Important caveat:** This ratio compares long-term mortality risk statistics, not chemical composition or acute toxicity. Always labelled approximate (`confidence: low`).

4. **Commute Carbon Savings (`domain/impact.py`)**
   - `distance_km = (commute_minutes / 60) * speed(baseline_mode)`
   - `co2e_kg_per_day_delta = distance_km * (emission_factor(baseline_mode) - emission_factor(new_mode))`

## Coefficient Table (`data/assumptions.yaml`, v0.1.0)

| Key | Value | Range | Unit | Confidence | Source / Note |
|---|---|---|---|---|---|
| `infiltration_windows_open` | 0.9 | 0.8–1.0 | ratio | low | Estimate: windows open |
| `infiltration_windows_closed_no_ac` | 0.6 | 0.45–0.75 | ratio | low | Estimate: windows closed, no AC |
| `infiltration_windows_closed_ac` | 0.5 | 0.35–0.65 | ratio | low | Estimate: windows closed with AC |
| `purifier_efficiency_hepa` | 0.6 | 0.5–0.9 | fraction | low | Estimate: sized room HEPA unit |
| `purifier_efficiency_diy_box` | 0.5 | 0.4–0.7 | fraction | low | Estimate: DIY box-fan filter |
| `mask_efficiency_cloth` | 0.2 | 0.05–0.35 | fraction | low | Estimate: cloth/surgical leakage |
| `mask_efficiency_n95` | 0.5 | 0.4–0.8 | fraction | low | Estimate: real-world N95 fit |
| `commute_factor_walk_cycle` | 1.0 | 0.9–1.2 | ratio | low | Estimate: ambient walk/cycle |
| `commute_factor_two_wheeler` | 1.1 | 1.0–1.4 | ratio | low | Estimate: near-traffic roadway |
| `commute_factor_car` | 0.65 | 0.45–0.85 | ratio | low | Estimate: closed cabin |
| `commute_factor_bus` | 0.85 | 0.7–1.0 | ratio | low | Estimate: urban bus |
| `commute_factor_metro` | 0.55 | 0.4–0.75 | ratio | low | Estimate: enclosed metro transit |
| `indoor_increment_cooking_biomass` | 80.0 | 40–180 | µg/m³ | low | Estimate: unvented solid biomass |
| `indoor_increment_cooking_lpg` | 5.0 | 2–12 | µg/m³ | low | Estimate: LPG cooking |
| `indoor_increment_cooking_induction` | 1.0 | 0–3 | µg/m³ | low | Estimate: electric induction |
| `indoor_increment_smoke` | 35.0 | 15–80 | µg/m³ | low | Estimate: incense, coils, smoking |
| `inhalation_rest / walk / run_or_sport` | 1.0 / 1.8 / 3.0 | — | ratio | low | Estimate: breathing rate scaling |
| `other_outdoor_hours_per_day` | 1.0 | 0–2 | hours/day | low | Estimate: errands/waiting |
| `cigarette_equiv_ugm3_per_day` | 22.0 | 18–26 | µg/m³ per cig | low | Berkeley Earth mortality-risk heuristic |
| `speed_*` (walk..metro) | 10 / 24 / 20 / 16 / 32 | — | km/h | low | Estimate: urban speed |
| `emission_two_wheeler` | 0.04 | 0.033–0.041 | kg CO₂e/km | medium | [India GHG / WRI PDF](https://shaktifoundation.in/wp-content/uploads/2017/06/WRI-2015-India-Specific-Road-Transport-Emission-Factors.pdf) |
| `emission_car` | 0.17 | 0.103–0.182 | kg CO₂e/km | medium | [India GHG / WRI PDF](https://shaktifoundation.in/wp-content/uploads/2017/06/WRI-2015-India-Specific-Road-Transport-Emission-Factors.pdf) |
| `emission_bus` | 0.015 | 0.012–0.05 | kg CO₂e/km | medium | [India GHG / WRI PDF](https://shaktifoundation.in/wp-content/uploads/2017/06/WRI-2015-India-Specific-Road-Transport-Emission-Factors.pdf) |
| `emission_metro` | 0.03 | 0.01–0.04 | kg CO₂e/km | low | Estimate: grid-weighted metro pax-km |

## Model Limits

- **Steady-state approximation:** Indoor concentrations respond instantaneously to outdoor changes with no room air-exchange lag.
- **Modelled spatial resolution:** Open-Meteo CAMS ensemble forecasts have roughly 45 km grid resolution and miss hyperlocal kerbside traffic, construction dust, or kitchen smoke plumes.
- **No medical advice:** Recommendations are general preventive hygiene measures and never replace advice from a qualified clinician.
