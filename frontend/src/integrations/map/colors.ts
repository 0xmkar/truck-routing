export const RISK_COLORS = {
  low: "#0F766E",
  moderate: "#A16207",
  high: "#C2410C",
  severe: "#B91C1C",
  "no-travel": "#3B0764",
  unknown: "#64748B",
} as const;

export const RISK_LEGEND = [
  { id: "low", label: "Low", color: RISK_COLORS.low },
  { id: "moderate", label: "Moderate", color: RISK_COLORS.moderate },
  { id: "high", label: "High", color: RISK_COLORS.high },
  { id: "severe", label: "Severe", color: RISK_COLORS.severe },
  { id: "no-travel", label: "No travel", color: RISK_COLORS["no-travel"] },
  { id: "unknown", label: "Unknown", color: RISK_COLORS.unknown },
] as const;

export const RECOMMENDED_CASING = "#2563EB";
export const SELECTED_LINE = "#0F172A";
export const QUIET_LINE = "#94A3B8";
