export function clock(seconds: number): string {
  const s = Math.max(0, Math.round(seconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

export function minutes(seconds?: number): string {
  if (!seconds) return "";
  const m = Math.round(seconds / 60);
  return m < 1 ? "under a minute" : `${m} min`;
}

export function ago(unixSeconds: number): string {
  const diff = Date.now() / 1000 - unixSeconds;
  if (diff < 60) return "just now";
  if (diff < 3600) return `${Math.floor(diff / 60)} min ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)} h ago`;
  return new Date(unixSeconds * 1000).toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

/** True if the text is mostly Devanagari, so it can be set in the Hindi typeface. */
export function isHindi(text?: string): boolean {
  if (!text) return false;
  const deva = text.match(/[ऀ-ॿ]/g)?.length ?? 0;
  return deva > text.replace(/\s/g, "").length * 0.3;
}
