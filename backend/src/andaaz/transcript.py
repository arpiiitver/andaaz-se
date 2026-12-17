"""Turn Amazon Transcribe's JSON into timestamped segments the models can read."""

from __future__ import annotations

SENTENCE_END = {".", "?", "!", "।", "|"}
MAX_SEGMENT_S = 15.0
PAUSE_BREAK_S = 1.5


def _fmt(t: float) -> str:
    t = max(0, int(round(t)))
    return f"{t // 60:02d}:{t % 60:02d}"


def parse_transcribe(doc: dict) -> dict:
    """Returns {"text", "segments": [{"start", "end", "text"}]}.

    Segments are built from word items so every segment has trustworthy times: split on sentence
    punctuation, a pause, or a maximum length.
    """
    results = doc.get("results", {})
    text = " ".join(t.get("transcript", "") for t in results.get("transcripts", []))
    segments: list[dict] = []
    cur: list[str] = []
    start = end = None

    def flush():
        nonlocal cur, start, end
        if cur:
            segments.append({"start": round(start, 2), "end": round(end, 2), "text": " ".join(cur).strip()})
        cur, start, end = [], None, None

    for item in results.get("items", []):
        content = item["alternatives"][0]["content"]
        if item["type"] == "punctuation":
            if cur:
                cur[-1] += content
            if content in SENTENCE_END:
                flush()
            continue
        s, e = float(item["start_time"]), float(item["end_time"])
        if cur and (s - end > PAUSE_BREAK_S or e - start > MAX_SEGMENT_S):
            flush()
        if start is None:
            start = s
        end = e
        cur.append(content)
    flush()
    return {"text": text, "segments": segments}


def format_segments(segments: list[dict], start: float | None = None, end: float | None = None) -> str:
    """Lines like "[03:12-03:18] ghee daal do thoda sa", optionally only those overlapping [start, end]."""
    lines = []
    for seg in segments:
        if start is not None and seg["end"] < start:
            continue
        if end is not None and seg["start"] > end:
            continue
        lines.append(f"[{_fmt(seg['start'])}-{_fmt(seg['end'])}] {seg['text']}")
    return "\n".join(lines)


def fmt_time(t: float) -> str:
    return _fmt(t)
