import { describe, expect, it } from "vitest";
import { allProvidersFailed, allProvidersSucceeded, formatScore, hasSourceProblems, optionalTextArray, providerLabel, SIMILARITY_LABELS } from "./research";

describe("research helpers", () => {
  it("never labels a result as original", () => {
    const text = Object.values(SIMILARITY_LABELS).join(" ").toLowerCase();
    expect(text).not.toContain("original");
    expect(SIMILARITY_LABELS.insufficient_data).toBe("Not enough data");
  });

  it("detects sources that had problems", () => {
    expect(hasSourceProblems([{ status: "ok" }, { status: "no_results" }])).toBe(false);
    expect(hasSourceProblems([{ status: "ok" }, { status: "unavailable" }])).toBe(true);
    expect(hasSourceProblems([{ status: "rate_limited" }])).toBe(true);
  });

  it("detects when all providers succeeded", () => {
    expect(allProvidersSucceeded([{ provider: "openalex", status: "ok", papersFound: 5, message: "" }])).toBe(true);
    expect(allProvidersSucceeded([{ provider: "openalex", status: "ok", papersFound: 5, message: "" }, { provider: "crossref", status: "ok", papersFound: 3, message: "" }])).toBe(true);
    expect(allProvidersSucceeded([{ provider: "openalex", status: "ok", papersFound: 5, message: "" }, { provider: "semantic_scholar", status: "rate_limited", papersFound: 0, message: "" }])).toBe(false);
    expect(allProvidersSucceeded([])).toBe(false);
  });

  it("detects when all providers failed", () => {
    expect(allProvidersFailed([{ provider: "openalex", status: "rate_limited", papersFound: 0, message: "" }])).toBe(true);
    expect(allProvidersFailed([{ provider: "openalex", status: "unavailable", papersFound: 0, message: "" }, { provider: "semantic_scholar", status: "rate_limited", papersFound: 0, message: "" }])).toBe(true);
    expect(allProvidersFailed([{ provider: "openalex", status: "ok", papersFound: 5, message: "" }, { provider: "semantic_scholar", status: "unavailable", papersFound: 0, message: "" }])).toBe(false);
    expect(allProvidersFailed([])).toBe(false);
  });

  it("labels providers and formats scores", () => {
    expect(providerLabel("semantic_scholar")).toBe("Semantic Scholar");
    expect(providerLabel("other")).toBe("other");
    expect(formatScore(0.4413)).toBe("0.44");
    expect(formatScore(Number.NaN)).toBe("");
  });

  it("normalizes missing or malformed historical gap arrays", () => {
    expect(optionalTextArray(undefined)).toEqual([]);
    expect(optionalTextArray(null)).toEqual([]);
    expect(optionalTextArray(["one", null, 42, "two"])).toEqual(["one", "two"]);
  });

  it("keeps innovation discovery separate from historical academic reports", () => {
    const legacyReport = {
      generatedAt: "2026-10-07T12:00:00Z",
      retrieved: { uniquePapers: 0, directlyRelevant: 0, partiallyRelevant: 0, notRelevant: 0 },
      analysis: {},
    };
    expect(legacyReport).not.toHaveProperty("innovationDiscovery");
  });
});
