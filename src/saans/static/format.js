/**
 * Pure number-formatting helpers for Saans (no DOM access).
 * Uses Western digits in both English and Hindi for scannability.
 */

/** @param {number} n @param {"en" | "hi"=} lang @returns {string} */
export function formatUgm3(n, lang = "en") {
  const whole = Math.round(Number.isFinite(n) ? n : 0);
  return lang === "hi" ? `लगभग ${whole} µg/m³` : `about ${whole} µg/m³`;
}

/** @param {number} p @param {"en" | "hi"=} lang @returns {string} */
export function formatShare(p, lang = "en") {
  const val = Number.isFinite(p) ? p : 0;
  if (val >= 45 && val <= 55) {
    return lang === "hi" ? "लगभग आधा" : "about half";
  }
  if (val >= 29 && val <= 37) {
    return lang === "hi" ? "लगभग एक तिहाई" : "about a third";
  }
  if (val >= 22 && val <= 28) {
    return lang === "hi" ? "लगभग एक चौथाई" : "about a quarter";
  }
  const whole = Math.round(val);
  return lang === "hi" ? `लगभग ${whole}%` : `about ${whole}%`;
}

/** @param {number} n @param {"en" | "hi"=} lang @returns {string} */
export function formatCigs(n, lang = "en") {
  const val = Number.isFinite(n) ? Math.max(0, n) : 0;
  const formatted = val >= 2 ? String(Math.round(val)) : (Math.round(val * 10) / 10).toFixed(1);
  return lang === "hi" ? `लगभग ${formatted}` : `about ${formatted}`;
}
