
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock

import pytest

from app.orchestrate.voice.providers.base import (
    TTSProvider,
    TTSRequest,
    TTSResult,
)
from app.orchestrate.voice.voice_generator import VoiceGenerator



class FakeTTSProvider(TTSProvider):
    """Mock provider for VoiceGenerator tests."""

    def __init__(self, name: str = "fake") -> None:
        self.name = name
        self.generate_calls = []

    @property
    def provider_name(self) -> str:
        return self.name

    def generate(self, request: TTSRequest) -> TTSResult:
        self.generate_calls.append(request)

        return TTSResult(
            audio_path=Path("tests/temp/fake.wav"),
            audio_format="wav",
            sample_rate=24000,
            duration=5.0,
        )


@pytest.fixture
def tts_request() -> TTSRequest:
    return TTSRequest(
        text="Theramore foi uma cidade importante de Kalimdor.",
        output_path=Path("tests/temp/theramore.wav"),
        voice_id="Ryan",
        language="Portuguese",
        model="fake-model",
    )


def test_generate_uses_registered_provider(
    tts_request: TTSRequest,
) -> None:
    provider = FakeTTSProvider()
    generator = VoiceGenerator(providers={"fake": provider})

    result = generator.generate(
        request=tts_request,
        provider_name="fake",
    )

    assert provider.generate_calls == [tts_request]
    assert result.audio_path == Path("tests/temp/fake.wav")
    assert result.audio_format == "wav"
    assert result.sample_rate == 24000
    assert result.duration == 5.0


def test_register_provider() -> None:
    generator = VoiceGenerator()
    provider = FakeTTSProvider()

    generator.register_provider(provider)

    assert generator._get_provider("fake") is provider


def test_register_provider_replaces_existing_provider() -> None:
    generator = VoiceGenerator()

    first_provider = FakeTTSProvider()
    second_provider = FakeTTSProvider()

    generator.register_provider(first_provider)
    generator.register_provider(second_provider)

    assert generator._get_provider("fake") is second_provider


def test_register_provider_rejects_empty_name() -> None:
    generator = VoiceGenerator()
    provider = FakeTTSProvider(name="")

    with pytest.raises(
        ValueError,
        match="Provider name cannot be empty",
    ):
        generator.register_provider(provider)


def test_generate_rejects_unknown_provider(
    tts_request: TTSRequest,
) -> None:
    generator = VoiceGenerator()

    with pytest.raises(
        ValueError,
        match="Unsupported TTS provider",
    ):
        generator.generate(
            request=tts_request,
            provider_name="unknown",
        )


@pytest.mark.parametrize("provider_name", ["", "   "])
def test_generate_rejects_empty_provider_name(
    tts_request: TTSRequest,
    provider_name: str,
) -> None:
    generator = VoiceGenerator()

    with pytest.raises(
        ValueError,
        match="Provider name cannot be empty",
    ):
        generator.generate(
            request=tts_request,
            provider_name=provider_name,
        )


def test_qwen_provider_is_initialized_lazily(
    tts_request: TTSRequest,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_module = ModuleType(
        "app.orchestrate.voice.providers.qwen_provider"
    )

    fake_provider = FakeTTSProvider(name="qwen")

    fake_module.QwenTTSProvider = Mock(
        return_value=fake_provider
    )

    monkeypatch.setitem(
        __import__("sys").modules,
        "app.orchestrate.voice.providers.qwen_provider",
        fake_module,
    )

    generator = VoiceGenerator()

    assert "qwen" not in generator._providers

    result = generator.generate(
        request=tts_request,
        provider_name="qwen",
    )

    fake_module.QwenTTSProvider.assert_called_once_with()
    assert fake_provider.generate_calls == [tts_request]

    assert generator._providers["qwen"] is fake_provider
    assert result.duration == 5.0
