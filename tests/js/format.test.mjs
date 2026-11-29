import test from "node:test";
import assert from "node:assert/strict";
import { formatUgm3, formatShare, formatCigs } from "../../src/saans/static/format.js";

test("formatUgm3 rounds to whole number with about prefix in EN and HI", () => {
  assert.equal(formatUgm3(31.2), "about 31 µg/m³");
  assert.equal(formatUgm3(31.6), "about 32 µg/m³");
  assert.equal(formatUgm3(144.4, "hi"), "लगभग 144 µg/m³");
  assert.match(formatUgm3(95, "hi"), /\d+/);
});

test("formatShare maps half, third, quarter, and general percentages", () => {
  assert.equal(formatShare(51.2), "about half");
  assert.equal(formatShare(45), "about half");
  assert.equal(formatShare(33.3), "about a third");
  assert.equal(formatShare(25), "about a quarter");
  assert.equal(formatShare(12.4), "about 12%");
  assert.equal(formatShare(50, "hi"), "लगभग आधा");
  assert.equal(formatShare(33, "hi"), "लगभग एक तिहाई");
  assert.equal(formatShare(25, "hi"), "लगभग एक चौथाई");
  assert.equal(formatShare(15.7, "hi"), "लगभग 16%");
});

test("formatCigs uses whole when >= 2 and one decimal below 2", () => {
  assert.equal(formatCigs(2.77), "about 3");
  assert.equal(formatCigs(2.0), "about 2");
  assert.equal(formatCigs(1.35), "about 1.4");
  assert.equal(formatCigs(0.0), "about 0.0");
  assert.equal(formatCigs(2.77, "hi"), "लगभग 3");
  assert.equal(formatCigs(1.35, "hi"), "लगभग 1.4");
});
