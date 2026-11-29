# 90-Second Demo Script — Saans

**Target runtime:** ~90 seconds. Open the Hugging Face Space (or local server) once beforehand so free-tier cold start has warmed up.

---

### 1. Problem & Who It Helps (0:00 – 0:15)
> "Every winter across Delhi-NCR and North India, families with young children, elders, and asthma patients face severe smog—but an AQI number alone does not tell you when to open windows, whether a mask changes your day, or how your commute affects emissions. **Saans** turns public air-quality forecasts into a calm, practical plan for today, in English and Hindi."

### 2. Enter a Delhi Location & Household Profile (0:15 – 0:30)
- Type **Delhi** in the location search box and click **Find place**.
- Show the simple household & home fields (e.g., 1 child under 5, windows usually open, two-wheeler commute, no purifier yet).
- Click **Get today's plan**.

### 3. Read the Headline & 24-Hour Day Ribbon (0:30 – 0:45)
- Read the engine-generated headline sentence aloud (e.g., *"Very Poor air until about 12 pm. Best time outside: 2 pm to 4 pm."*), noting that estimated Indian AQI and the non-authoritative Delhi-NCR GRAP note sit right underneath.
- Arrow-key across the 24-hour day ribbon (showing non-colour category markers + best window border) and toggle **View as table** briefly to show the screen-reader-friendly data table.

### 4. Toggle "What changes if…" & Read Impact (0:45 – 1:00)
- Check **Wear an N95 mask outdoors** and **Take the metro instead** in the right-hand **What changes if…** panel.
- Read the deterministic impact line updating live: *before/after µg/m³ breathed*, *approximate cigarette-equivalent drop*, and *daily kg CO₂e saved*.

### 5. Switch to Hindi (1:00 – 1:12)
- Click **हिन्दी** in the top header.
- Show the entire interface, headline, actions, community building notice, and what-if numbers re-render cleanly in Hindi (with focus preserved on the language button). Switch back to **English** if desired.

### 6. Show the Print Sheet (1:12 – 1:20)
- Click **Print today's plan** to display the clean one-page black-and-white A4 fridge sheet (interactive controls hidden). Close the print preview.

### 7. Show the Repository: Tests, CI & Traceability (1:20 – 1:30)
- Switch briefly to GitHub / terminal:
  - Point out the green CI badge (`ruff`, `mypy --strict`, `pytest` 95%+ coverage, `pip-audit`, `docker build`).
  - Scroll past the **Requirement Traceability Table** in `README.md` showing every phrase of the problem statement mapped to code and passing tests.
