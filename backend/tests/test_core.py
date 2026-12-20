import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from andaaz import media, pipeline  # noqa: E402
from andaaz.frames import FrameStore  # noqa: E402
from andaaz.transcript import format_segments, parse_transcribe  # noqa: E402
from andaaz.workspace import LocalWorkspace, get_json  # noqa: E402


def word(content, s, e):
    return {"type": "pronunciation", "start_time": str(s), "end_time": str(e),
            "alternatives": [{"content": content}]}


def punct(content):
    return {"type": "punctuation", "alternatives": [{"content": content}]}


def test_parse_transcribe_splits_on_sentence_end_and_pause():
    doc = {"results": {"transcripts": [{"transcript": "x"}], "items": [
        word("ghee", 1.0, 1.4), word("daalo", 1.5, 1.9), punct("।"),
        word("thoda", 2.0, 2.3), word("sa", 2.3, 2.5),
        word("phir", 6.0, 6.3), word("chalao", 6.4, 6.9),   # >1.5 s pause -> new segment
    ]}}
    segs = parse_transcribe(doc)["segments"]
    assert [s["text"] for s in segs] == ["ghee daalo।", "thoda sa", "phir chalao"]
    assert segs[1]["start"] == 2.0 and segs[1]["end"] == 2.5


def test_format_segments_window():
    segs = [{"start": 0, "end": 4, "text": "a"}, {"start": 70, "end": 75, "text": "b"},
            {"start": 200, "end": 210, "text": "c"}]
    assert format_segments(segs, 60, 100) == "[01:10-01:15] b"


def test_frame_store_nearest_and_between(tmp_path):
    manifest = {"duration": 20.0, "frames": [{"i": i, "t": i * 2.0, "file": f"f_{i:05d}.jpg"} for i in range(10)]}
    fs = FrameStore(LocalWorkspace(tmp_path), manifest)
    assert fs.nearest(5.1)["t"] == 6.0
    assert fs.nearest(100)["t"] == 18.0
    picked = fs.between(0, 18, 4)
    assert len(picked) == 4 and picked[0]["t"] == 0 and picked[-1]["t"] == 18
    assert len(fs.between(500, 600, 3)) == 1  # out of range still returns the closest frame


@pytest.fixture(scope="module")
def synthetic_video(tmp_path_factory):
    path = tmp_path_factory.mktemp("vid") / "test.mp4"
    media._run(["-y", "-f", "lavfi", "-i", "testsrc=duration=9:size=640x360:rate=25",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=9",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)])
    return path


def test_prepare_extracts_audio_and_frames(tmp_path, synthetic_video):
    ws = LocalWorkspace(tmp_path / "ws")
    meta = pipeline.prepare(ws, str(synthetic_video))
    assert 8.5 < meta["duration"] < 9.5
    assert meta["frame_count"] in (9, 10)
    manifest = get_json(ws, "frames.json")
    assert manifest["frames"][1]["t"] == 1.0
    assert ws.exists("audio.flac") and ws.exists("frames/" + manifest["frames"][0]["file"])


def test_frame_at_returns_jpeg(synthetic_video):
    data = media.frame_at(str(synthetic_video), 3.3, 320)
    assert data[:2] == b"\xff\xd8"


def test_gemini_transcribe_cleans_segments(monkeypatch):
    from andaaz import gemini

    class Files:
        def upload(self, file, config):
            return type("F", (), {"name": "files/x", "state": "ACTIVE"})()

        def delete(self, name):
            pass

    monkeypatch.setattr(gemini, "_client", type("C", (), {"files": Files()})())
    monkeypatch.setattr(gemini, "_generate", lambda *a, **k: {"segments": [
        {"start": 12.0, "end": 15.5, "text": " ghee daal do thoda sa "},
        {"start": -1, "end": 3, "text": "namaste"},
        {"start": 20, "end": 18, "text": "  "},
        {"start": 30, "end": 29, "text": "bas"},
    ]})
    out = gemini.transcribe(b"audio", "audio/flac", "hi-IN")
    assert [s["text"] for s in out["segments"]] == ["namaste", "ghee daal do thoda sa", "bas"]
    assert out["segments"][0]["start"] == 0.0
    assert out["segments"][2]["end"] == 30


def test_structure_reads_ready_transcript(tmp_path, monkeypatch):
    from andaaz import pipeline, structurer
    from andaaz.workspace import LocalWorkspace, get_json, put_json

    ws = LocalWorkspace(tmp_path)
    put_json(ws, "transcript.json", {"text": "x", "segments": [{"start": 0, "end": 2, "text": "x"}]})
    put_json(ws, "frames.json", {"duration": 10, "interval": 1, "frames": []})
    monkeypatch.setattr(structurer, "structure_recipe", lambda segs, dur: {"steps": [], "cues": [], "n": len(segs)})
    assert pipeline.structure(ws)["n"] == 1
    assert get_json(ws, "structure.json")["n"] == 1


def test_gemini_moves_to_next_model_when_daily_quota_is_used(monkeypatch):
    from andaaz import config, gemini

    monkeypatch.setattr(config, "GEMINI_MODELS", ["a", "b"])
    monkeypatch.setattr(gemini, "_exhausted", set())
    calls = []

    def fake(model, contents, **kw):
        calls.append(model)
        if model == "a":
            raise RuntimeError("429 RESOURCE_EXHAUSTED quotaId GenerateRequestsPerDayPerProjectPerModel-FreeTier")
        return {"ok": model}

    monkeypatch.setattr(gemini, "_generate_with", fake)
    assert gemini.generate_json(system="s", user="u", schema={}) == {"ok": "b"}
    assert gemini.generate_json(system="s", user="u", schema={}) == {"ok": "b"}
    assert calls == ["a", "b", "b"]
