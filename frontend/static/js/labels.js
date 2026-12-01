/** Shared human-readable terminology, badge mapping, and text formatting utilities. */

export const STATUS_LABELS = {
  PASS: "Pass",
  FAIL: "Fail",
  REVIEW_REQUIRED: "Review Required",
  INSUFFICIENT_DATA: "Insufficient Data",
  NOT_APPLICABLE: "Not Applicable",
  NOT_STARTED: "Not Checked",
  DRAFT: "Draft",
  APPROVED: "Approved",
  DISABLED: "Disabled",
};

export const SOURCE_LABELS = {
  NBC_2026: "SP 7 2026",
  LOCAL_RULES: "Local Rules",
  FIRM_STANDARD: "Firm Standard",
  CONSULTANT_INPUT: "Consultant Input",
};

export function formatStatus(raw) {
  return STATUS_LABELS[String(raw || "").toUpperCase()] || String(raw || "");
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
