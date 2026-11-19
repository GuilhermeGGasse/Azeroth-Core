
import os
from pathlib import Path

import pytest
import soundfile as sf

from app.orchestrate.voice.providers.base import TTSRequest
from app.orchestrate.voice.providers.qwen_provider import QwenTTSProvider

from unittest.mock import MagicMock

from app.orchestrate.voice.providers.base import (
    TTSRequest,
    TTSPermanentError,
    TTSTemporaryError,
)


@pytest.mark.skipif(
    os.getenv("RUN_VOICE_INTEGRATION") != "1",
    reason="Real voice generation disabled during routine test runs.",
)
def test_qwen_provider_generates_audio():
    output_path = Path("tests/temp/qwen_test.wav")

    provider = QwenTTSProvider(
        model_name="Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice",
        device="cpu",
    )

    request = TTSRequest(
        text=(
            "Theramore foi uma cidade importante de Kalimdor, "
            "fundada por Jaina Proudmoore após a Terceira Guerra."
        ),
        output_path=output_path,
        voice_id="Ryan",
        language="Portuguese",
        model="Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice",
    )

    result = provider.generate(request)

    assert result.audio_path.exists()
    assert result.audio_format == "wav"
    assert result.sample_rate > 0
    assert result.duration > 0

    audio, sample_rate = sf.read(result.audio_path)

    assert len(audio) > 0
    assert sample_rate == result.sample_rate

    print("\nQwen TTS generation successful.")
    print(f"Audio: {result.audio_path}")
    print(f"Sample rate: {result.sample_rate}")
    print(f"Duration: {result.duration:.2f} seconds")


if __name__ == "__main__":
    test_qwen_provider_generates_audio()

def create_request(tmp_path: Path) -> TTSRequest:
    return TTSRequest(
        text="Texto para teste.",
        output_path=tmp_path / "test.wav",
        voice_id="Ryan",
        language="Portuguese",
        model="Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice",
    )


def test_qwen_provider_rejects_empty_text(tmp_path):
    provider = QwenTTSProvider()
    request = create_request(tmp_path)
    request = TTSRequest(
        text="   ",
        output_path=request.output_path,
        voice_id=request.voice_id,
        language=request.language,
        model=request.model,
    )

    with pytest.raises(TTSPermanentError):
        provider.generate(request)


def test_qwen_provider_rejects_empty_voice_id(tmp_path):
    provider = QwenTTSProvider()
    request = create_request(tmp_path)
    request = TTSRequest(
        text=request.text,
        output_path=request.output_path,
        voice_id=" ",
        language=request.language,
        model=request.model,
    )

    with pytest.raises(TTSPermanentError):
        provider.generate(request)


def test_qwen_provider_rejects_model_mismatch(tmp_path):
    provider = QwenTTSProvider()
    request = create_request(tmp_path)
    request = TTSRequest(
        text=request.text,
        output_path=request.output_path,
        voice_id=request.voice_id,
        language=request.language,
        model="invalid-model",
    )

    with pytest.raises(TTSPermanentError):
        provider.generate(request)


def test_qwen_provider_classifies_connection_error_as_temporary(tmp_path):
    model = MagicMock()
    model.generate_custom_voice.side_effect = ConnectionError(
        "Connection interrupted."
    )

    provider = QwenTTSProvider(model=model)
    request = create_request(tmp_path)

    with pytest.raises(TTSTemporaryError):
        provider.generate(request)


def test_qwen_provider_classifies_timeout_as_temporary(tmp_path):
    model = MagicMock()
    model.generate_custom_voice.side_effect = TimeoutError(
        "Generation timed out."
    )

    provider = QwenTTSProvider(model=model)
    request = create_request(tmp_path)

    with pytest.raises(TTSTemporaryError):
        provider.generate(request)


def test_qwen_provider_classifies_runtime_error_as_temporary(tmp_path):
    model = MagicMock()
    model.generate_custom_voice.side_effect = RuntimeError(
        "Temporary inference failure."
    )

    provider = QwenTTSProvider(model=model)
    request = create_request(tmp_path)

    with pytest.raises(TTSTemporaryError):
        provider.generate(request)


def test_qwen_provider_classifies_unexpected_error_as_permanent(tmp_path):
    model = MagicMock()
    model.generate_custom_voice.side_effect = TypeError(
        "Unexpected argument."
    )

    provider = QwenTTSProvider(model=model)
    request = create_request(tmp_path)

    with pytest.raises(TTSPermanentError):
        provider.generate(request)


def test_qwen_provider_preserves_existing_provider_errors(tmp_path):
    model = MagicMock()
    model.generate_custom_voice.side_effect = TTSTemporaryError(
        "Provider temporary error."
    )

    provider = QwenTTSProvider(model=model)
    request = create_request(tmp_path)

    with pytest.raises(TTSTemporaryError, match="Provider temporary error."):
        provider.generate(request)