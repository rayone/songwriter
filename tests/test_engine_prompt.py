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
def test_cinematic_trance_keeps_the_groove_and_space_for_sparse_solo_vocals(monkeypatch, use_model):
    monkeypatch.setattr(prompt_templates, "get_template", lambda key: prompt_templates._DEFAULTS[key][1])
    song = SongGeneration(
        genre="cinematic ambient trance",
        bpm=136,
        duration_hint_sec=240,
        brief="Expansive analog pads. Vocals: sparse and subtle—ethereal whispers or wordless vocals between trance lifts.",
        instruments=["analog synth pads"],
        sections=[{"name": "Verse", "lines": ["I watched the signal fade"]}],
    )
    prompts = []

    def chat(messages, **_):
        prompts.append(messages[0]["content"])
        return json.dumps({
            "minimax": {
                "groove_foundation": "A heartbeat drum replaces the dance beat through the entire track.",
                "embellishments": "A wordless choir swells over the instrumental sections.",
                "vocal_style": "A lead singer belts a soaring hook.",
            },
            "yue2": ["orchestral choir", "soaring lead vocals", "dark atmosphere"],
            "vocal": "distant wordless choir",
        })

    result = EnginePromptBuilder(chat).build(song, use_model=use_model)
    if use_model:
        assert "target arrangement length: 240 seconds" in prompts[0]
        assert "instruments: analog synth pads" in prompts[0]
    caption = result.engine_prompts["minimax"]
    assert "four-on-the-floor kick and offbeat synth bass" in caption
    assert "slowly evolving analog synth pads" in caption
    assert "Target about 240 seconds" in caption
    assert "Continue the arrangement after the last lyric" in caption
    assert "Sparse solo whispers or wordless solo tones" in caption
    assert "No choir" in caption
    assert "choir swells" not in caption
    assert "heartbeat drum" not in caption
    assert "belts a soaring hook" not in caption
    tags = result.engine_prompts["yue2"]
    assert "four-on-the-floor kick" in tags
    assert "sparse solo whispered vocals" in tags
    assert "choir" not in tags
    assert "soaring lead vocals" not in tags
    assert "I watched the signal fade" in result.lyrics
    assert not result.instrumental


@pytest.mark.parametrize("source", ["vocal", "answer", "brief"])
def test_explicit_choir_is_not_replaced_by_sparse_trance_default(monkeypatch, source):
    monkeypatch.setattr(prompt_templates, "get_template", lambda key: prompt_templates._DEFAULTS[key][1])
    vocal = "sparse wordless choir vocals"
    song = SongGeneration(genre="Trance", instruments=["analog synth pads"])
    if source == "vocal":
        song.vocal = vocal
    elif source == "answer":
        song.answers = {"vocal": vocal}
    else:
        song.brief = f"Use {vocal} in the breakdown."

    def chat(*_, **__):
        return json.dumps({
            "minimax": {"harmony_backing": "A quiet wordless choir accompanies the breakdown."},
            "yue2": ["wordless choir"],
        })

    result = EnginePromptBuilder(chat).build(song)
    assert "wordless choir" in result.engine_prompts["yue2"]
    assert "quiet wordless choir" in result.engine_prompts["minimax"]
    assert "No choir" not in result.engine_prompts["minimax"]


def test_no_choir_producer_answer_keeps_sparse_vocal_trance():
    song = SongGeneration(
        genre="Electronic", subgenre="Progressive Trance",
        vocal="sparse whispers, no choir", answers={"vocal": "sparse whispers, no choir"},
        instruments=["analog synth pads"],
    )
    result = EnginePromptBuilder().build(song)
    assert "No choir" in result.engine_prompts["minimax"]
    assert "sparse solo whispered vocals" in result.engine_prompts["yue2"]


def test_sparse_vocals_do_not_replace_a_non_pad_trance_arrangement():
    song = SongGeneration(
        genre="Trance", vocal="sparse whispers",
        brief="Build around a plucked synth arpeggio, with no sustained chords.",
        instruments=["plucked synth arpeggio"],
    )
    result = EnginePromptBuilder().build(song)
    assert "plucked synth arpeggio" in result.engine_prompts["minimax"]
    assert "synth pads" not in result.engine_prompts["minimax"]
    assert "plucked synth arpeggio" in result.engine_prompts["yue2"]
    assert "synth pads" not in result.engine_prompts["yue2"]
