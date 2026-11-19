
from pathlib import Path

import numpy as np
import soundfile as sf
import torch

from app.orchestrate.voice.providers.base import (
    TTSProvider,
    TTSRequest,
    TTSResult,
    TTSPermanentError,
    TTSTemporaryError,
    TTSProviderError,
)


class QwenTTSProvider(TTSProvider):
    """Qwen3-TTS implementation of the TTS provider contract."""

    DEFAULT_MODEL = "Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice"

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL,
        device: str = "cpu",
        model=None,
    ) -> None:
        self.model_name = model_name
        self.device = device
        self._model = model

    @property
    def provider_name(self) -> str:
        return "qwen"

    @staticmethod
    def _raise_classified_error(
        message: str,
        error: Exception,
    ) -> None:
        """Convert provider exceptions into retry-aware errors."""

        if isinstance(error, TTSProviderError):
            raise error

        if isinstance(
            error,
            (TimeoutError, ConnectionError, RuntimeError),
        ):
            raise TTSTemporaryError(message) from error

        raise TTSPermanentError(message) from error

    def _load_model(self) -> None:
        """Load the Qwen model lazily."""

        if self._model is not None:
            return

        try:
            from qwen_tts import Qwen3TTSModel

            self._model = Qwen3TTSModel.from_pretrained(
                self.model_name,
                dtype=torch.float32,
            )

            if self.device != "cpu":
                self._model.model.to(self.device)

        except Exception as exc:
            self._raise_classified_error(
                f"Failed to load Qwen TTS model '{self.model_name}'.",
                exc,
            )

    def _validate_request(self, request: TTSRequest) -> None:
        """Validate the synthesis request."""

        if not request.text or not request.text.strip():
            raise TTSPermanentError("TTS text cannot be empty.")

        if not request.voice_id or not request.voice_id.strip():
            raise TTSPermanentError("Voice ID cannot be empty.")

        if request.model != self.model_name:
            raise TTSPermanentError(
                f"Requested model '{request.model}' does not match "
                f"configured model '{self.model_name}'."
            )

    def generate(self, request: TTSRequest) -> TTSResult:
        """Generate and save audio using Qwen CustomVoice."""

        self._validate_request(request)
        self._load_model()

        try:
            wavs, sample_rate = self._model.generate_custom_voice(
                text=request.text,
                speaker=request.voice_id,
                language=request.language,
            )

            if not wavs:
                raise RuntimeError("Qwen returned an empty audio result.")

            audio = np.asarray(wavs[0])

            if audio.size == 0:
                raise RuntimeError("Generated audio is empty.")

            if sample_rate <= 0:
                raise ValueError("Invalid audio sample rate.")

            output_path = Path(request.output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)

            sf.write(
                str(output_path),
                audio,
                sample_rate,
                format="WAV",
            )

            duration = audio.shape[0] / sample_rate

            return TTSResult(
                audio_path=output_path,
                audio_format="wav",
                sample_rate=sample_rate,
                duration=duration,
            )

        except Exception as exc:
            self._raise_classified_error(
                f"Qwen audio generation failed: {exc}",
                exc,
            )
