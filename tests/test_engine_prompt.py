"""Consumer-visible vocal identity in engine prompts."""

import json

import pytest

from songwriter import prompt_templates
from songwriter.ai.generation import SongGeneration
from songwriter.music.engine_prompt import EnginePromptBuilder, render_songbench


@pytest.mark.parametrize(
    ("vocal", "is_duet"),
    [("airy female vocal", False), ("male and female vocals", True)],
)
def test_songbench_distinguishes_female_solo_from_duet(vocal, is_duet):
    prompt = render_songbench("Electropop", vocal=vocal)
    assert ("duet" in prompt.casefold()) is is_duet


@pytest.mark.parametrize("use_model", [True, False])
@pytest.mark.parametrize(("genre", "subgenre", "meter", "instruments", "groove", "vocal", "avoid"), [
    ("Trance", "Progressive Trance", "4/4", ["evolving analog synth pads", "offbeat synth bass"],
     "four-on-the-floor kick", "sparse solo whispers", "choirs and metallic clangs"),
    ("Heavy Metal", "Progressive Metal", "7/8", ["downtuned guitars", "double kick drums"],
     "syncopated double-kick groove", "low guttural vocals", "synth pads and clean harmonies"),
])
def test_engine_prompts_use_the_same_production_metadata_for_any_genre(
    monkeypatch, use_model, genre, subgenre, meter, instruments, groove, vocal, avoid,
):
    monkeypatch.setattr(prompt_templates, "get_template", lambda key: prompt_templates._DEFAULTS[key][1])
    song = SongGeneration(
        genre=genre, subgenre=subgenre, bpm=136, time_signature=meter,
        duration_hint_sec=240, instruments=instruments, vocal=vocal,
        answers={"groove": groove, "arrangement": "Extended instrumental outro", "avoid": avoid},
        sections=[{"name": "Verse", "lines": ["I watched the signal fade"]}],
    )
    prompts = []

    def chat(messages, **_):
        prompts.append(messages[0]["content"])
        return json.dumps({
            "minimax": {
                "groove_foundation": "A heartbeat drum replaces the rhythmic foundation.",
                "embellishments": "Long echoes bridge the section changes.",
            },
            "yue2": ["wide stereo"],
            "vocal": "bright belted lead",
            "instruments": ["celesta"],
        })

    result = EnginePromptBuilder(chat).build(song, use_model=use_model)
    if use_model:
        assert f"genre: {genre} (authoritative" in prompts[0]
        assert f"meter: {meter}" in prompts[0]
        assert "target arrangement length: 240 seconds" in prompts[0]
        assert f"avoid: {avoid}" in prompts[0]
    caption = result.engine_prompts["minimax"]
    assert f"Meter: {meter}" in caption
    assert "Target duration: 240 seconds" in caption
    assert "Extended instrumental outro" in caption
    assert f"Vocal direction: {vocal}" in caption
    assert f"Avoid: {avoid}" in caption
    assert f"Groove & Foundation Progression: {groove}" in caption
    assert "heartbeat drum" not in caption
    tags = result.engine_prompts["yue2"].split(", ")
    for tag in (genre, subgenre, groove, vocal, *instruments):
        assert tag in tags
    assert "celesta" not in tags
    assert "bright belted lead" not in tags
    assert "I watched the signal fade" in result.lyrics


@pytest.mark.parametrize("genre", ["Trance", "Heavy Metal", "Jazz"])
def test_missing_arrangement_does_not_invent_genre_defaults(genre):
    song = SongGeneration(genre=genre, vocal="sparse wordless choir vocals")
    result = EnginePromptBuilder().build(song)
    caption = result.engine_prompts["minimax"]
    assert "sparse wordless choir vocals" in caption
    assert "Groove & Foundation Progression:" not in caption
    assert "Instrument Lifecycle Description" not in caption
    assert "sparse wordless choir vocals" in result.engine_prompts["yue2"]
