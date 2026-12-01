/** Shared human-readable terminology, badge mapping, and text formatting utilities. */

export const STATUS_LABELS = {
  PASS: "Meets rule",
  FAIL: "Does not meet rule",
  REVIEW_REQUIRED: "Check manually",
  INSUFFICIENT_DATA: "Missing: needs your input",
  NOT_APPLICABLE: "Not applicable",
  NOT_STARTED: "Not checked",
  DRAFT: "Draft",
  APPROVED: "Approved",
  DISABLED: "Disabled",
};

export const MISSING_REASON_LABELS = {
  NOT_EXPECTED_ON_SHEET: "Not expected on this sheet",
  NOT_DRAWN: "Missing: not drawn here",
  NEEDS_INPUT: "Missing: needs your input",
  COULD_NOT_READ: "Missing: could not read",
  NEEDS_MEASURING: "Missing: needs measuring",
};

export const SOURCE_LABELS = {
  NBC_2026: "SP 7 2026",
  LOCAL_RULES: "Local rule",
  FIRM_STANDARD: "Firm standard",
  CONSULTANT_INPUT: "Consultant input",
};

export function formatStatus(raw, missingReason = null) {
  const key = String(raw || "").toUpperCase();
  if (key === "INSUFFICIENT_DATA" && missingReason) {
    const mr = String(missingReason).toUpperCase();
    if (MISSING_REASON_LABELS[mr]) return MISSING_REASON_LABELS[mr];
  }
  return STATUS_LABELS[key] || String(raw || "");
}

export function formatSource(raw) {
  return SOURCE_LABELS[String(raw || "").toUpperCase()] || String(raw || "");
}

export function statusBadgeClass(raw) {
  const key = String(raw || "").toUpperCase();
  if (key === "PASS" || key === "APPROVED") return "badge-pass";
  if (key === "FAIL") return "badge-fail";
  if (key === "REVIEW_REQUIRED" || key === "DRAFT") return "badge-warn";
  if (key === "INSUFFICIENT_DATA") return "badge-info";
  return "badge-neutral";
}

export function sourceBadgeClass(raw) {
  const key = String(raw || "").toUpperCase();
  if (key === "NBC_2026") return "badge-pass";
  if (key === "LOCAL_RULES") return "badge-warn";
  if (key === "CONSULTANT_INPUT") return "badge-info";
  return "badge-neutral";
}

export function truncateWords(text, maxChars = 165) {
  const clean = String(text || "").replace(/\s+/g, " ").trim();
  if (clean.length <= maxChars) return clean;
  const sliced = clean.slice(0, maxChars);
  const lastSpace = sliced.lastIndexOf(" ");
  const boundary = lastSpace > Math.floor(maxChars * 0.55) ? sliced.slice(0, lastSpace) : sliced;
  return `${boundary.replace(/[.,;:\-\s]+$/, "")}...`;
}
