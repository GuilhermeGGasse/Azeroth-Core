
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path


class TTSProviderError(Exception):
    """Base exception for TTS provider failures."""


class TTSTemporaryError(TTSProviderError):
    """Failure that may succeed when retried."""


class TTSPermanentError(TTSProviderError):
    """Failure that should not be retried."""


@dataclass(frozen=True)
class TTSRequest:
    """Input required to generate a voice audio file."""

    text: str
    output_path: Path
    voice_id: str
    language: str
    model: str
    instructions: str | None = None


@dataclass(frozen=True)
class TTSResult:
    """Metadata returned after successful audio generation."""

    audio_path: Path
    audio_format: str
    sample_rate: int
    duration: float


class TTSProvider(ABC):
    """Abstract contract for text-to-speech providers."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Unique provider identifier."""
        raise NotImplementedError

    @abstractmethod
    def generate(self, request: TTSRequest) -> TTSResult:
        """
        Generate audio from text.

        Implementations must save the generated audio
        to request.output_path and return its metadata.
        """
        raise NotImplementedError
