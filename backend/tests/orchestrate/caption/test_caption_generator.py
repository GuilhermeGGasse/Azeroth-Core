from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.orchestrate.caption.caption_generator import (
    CaptionGenerationError,
    CaptionGenerator,
)


@pytest.fixture
def audio_file(tmp_path: Path) -> Path:
    path = tmp_path / "sample.wav"
    path.write_bytes(b"fake audio content")
    return path


@pytest.fixture
def whisper_segments() -> list[SimpleNamespace]:
    return [
        SimpleNamespace(
            text=" Welcome to Azeroth. ",
            start=0.12345,
            end=1.87654,
        ),
        SimpleNamespace(
            text=" A world shaped by war. ",
            start=1.9,
            end=4.23456,
        ),
    ]


@pytest.fixture
def whisper_info() -> SimpleNamespace:
    return SimpleNamespace(
        language="en",
        language_probability=0.987,
    )


def test_generator_uses_default_configuration() -> None:
    generator = CaptionGenerator()

    assert generator.model_size == "small"
    assert generator.device == "cpu"
    assert generator.compute_type == "int8"
    assert generator.beam_size == 5
    assert generator.vad_filter is True
    assert generator._model is None


def test_model_is_loaded_lazily_and_cached(
    audio_file: Path,
    monkeypatch: pytest.MonkeyPatch,
    whisper_segments: list[SimpleNamespace],
    whisper_info: SimpleNamespace,
) -> None:
    fake_model = Mock()
    fake_model.transcribe.return_value = (iter(whisper_segments), whisper_info)
    model_class = Mock(return_value=fake_model)

    monkeypatch.setattr(
        "app.orchestrate.caption.caption_generator.WhisperModel",
        model_class,
    )

    generator = CaptionGenerator()

    model_class.assert_not_called()

    generator.generate(audio_file)
    generator.generate(audio_file)

    model_class.assert_called_once_with(
        "small",
        device="cpu",
        compute_type="int8",
    )
    assert generator._model is fake_model


def test_generate_returns_timestamped_segments(
    audio_file: Path,
    monkeypatch: pytest.MonkeyPatch,
    whisper_segments: list[SimpleNamespace],
    whisper_info: SimpleNamespace,
) -> None:
    fake_model = Mock()
    fake_model.transcribe.return_value = (iter(whisper_segments), whisper_info)

    monkeypatch.setattr(
        "app.orchestrate.caption.caption_generator.WhisperModel",
        Mock(return_value=fake_model),
    )

    generator = CaptionGenerator()

    result = generator.generate(audio_file)

    assert result == [
        {
            "index": 0,
            "text": "Welcome to Azeroth.",
            "start": 0.123,
            "end": 1.877,
        },
        {
            "index": 1,
            "text": "A world shaped by war.",
            "start": 1.9,
            "end": 4.235,
        },
    ]


def test_generate_passes_transcription_options(
    audio_file: Path,
    monkeypatch: pytest.MonkeyPatch,
    whisper_info: SimpleNamespace,
) -> None:
    fake_model = Mock()
    fake_model.transcribe.return_value = (iter([]), whisper_info)

    monkeypatch.setattr(
        "app.orchestrate.caption.caption_generator.WhisperModel",
        Mock(return_value=fake_model),
    )

    generator = CaptionGenerator(
        beam_size=3,
        vad_filter=False,
    )

    generator.generate(audio_file, language="pt")

    fake_model.transcribe.assert_called_once_with(
        str(audio_file),
        language="pt",
        beam_size=3,
        vad_filter=False,
        word_timestamps=False,
    )


def test_generate_uses_automatic_language_detection(
    audio_file: Path,
    monkeypatch: pytest.MonkeyPatch,
    whisper_info: SimpleNamespace,
) -> None:
    fake_model = Mock()
    fake_model.transcribe.return_value = (iter([]), whisper_info)

    monkeypatch.setattr(
        "app.orchestrate.caption.caption_generator.WhisperModel",
        Mock(return_value=fake_model),
    )

    CaptionGenerator().generate(audio_file)

    assert fake_model.transcribe.call_args.kwargs["language"] is None


def test_generate_returns_empty_list_when_no_segments(
    audio_file: Path,
    monkeypatch: pytest.MonkeyPatch,
    whisper_info: SimpleNamespace,
) -> None:
    fake_model = Mock()
    fake_model.transcribe.return_value = (iter([]), whisper_info)

    monkeypatch.setattr(
        "app.orchestrate.caption.caption_generator.WhisperModel",
        Mock(return_value=fake_model),
    )

    result = CaptionGenerator().generate(audio_file)

    assert result == []


def test_generate_skips_empty_or_invalid_segments(
    audio_file: Path,
    monkeypatch: pytest.MonkeyPatch,
    whisper_info: SimpleNamespace,
) -> None:
    segments = [
        SimpleNamespace(text="   ", start=0.0, end=1.0),
        SimpleNamespace(text="Invalid timing", start=2.0, end=2.0),
        SimpleNamespace(text="Valid segment", start=3.0, end=4.0),
    ]
    fake_model = Mock()
    fake_model.transcribe.return_value = (iter(segments), whisper_info)

    monkeypatch.setattr(
        "app.orchestrate.caption.caption_generator.WhisperModel",
        Mock(return_value=fake_model),
    )

    result = CaptionGenerator().generate(audio_file)

    assert result == [
        {
            "index": 0,
            "text": "Valid segment",
            "start": 3.0,
            "end": 4.0,
        }
    ]


def test_generate_raises_when_audio_file_does_not_exist(
    tmp_path: Path,
) -> None:
    generator = CaptionGenerator()
    missing_file = tmp_path / "missing.wav"

    with pytest.raises(FileNotFoundError, match="Audio file not found"):
        generator.generate(missing_file)


def test_generate_rejects_directory_as_audio_path(
    tmp_path: Path,
) -> None:
    generator = CaptionGenerator()

    with pytest.raises(ValueError, match="Audio path is not a file"):
        generator.generate(tmp_path)


def test_model_loading_error_is_wrapped(
    audio_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    model_class = Mock(side_effect=RuntimeError("model unavailable"))

    monkeypatch.setattr(
        "app.orchestrate.caption.caption_generator.WhisperModel",
        model_class,
    )

    with pytest.raises(
        CaptionGenerationError,
        match="Could not load Whisper model",
    ):
        CaptionGenerator().generate(audio_file)


def test_transcription_error_is_wrapped(
    audio_file: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_model = Mock()
    fake_model.transcribe.side_effect = RuntimeError("transcription failed")

    monkeypatch.setattr(
        "app.orchestrate.caption.caption_generator.WhisperModel",
        Mock(return_value=fake_model),
    )

    with pytest.raises(
        CaptionGenerationError,
        match="Failed to transcribe audio file",
    ):
        CaptionGenerator().generate(audio_file)


def test_error_while_iterating_segments_is_wrapped(
    audio_file: Path,
    monkeypatch: pytest.MonkeyPatch,
    whisper_info: SimpleNamespace,
) -> None:
    def broken_segments():
        raise RuntimeError("decoder failed")
        yield  # pragma: no cover

    fake_model = Mock()
    fake_model.transcribe.return_value = (broken_segments(), whisper_info)

    monkeypatch.setattr(
        "app.orchestrate.caption.caption_generator.WhisperModel",
        Mock(return_value=fake_model),
    )

    with pytest.raises(
        CaptionGenerationError,
        match="Failed to transcribe audio file",
    ):
        CaptionGenerator().generate(audio_file)
