"""Audio transcription using Faster-Whisper.

The generator is intentionally independent from the database and worker layers.
It returns plain dictionaries compatible with CaptionSegment:
    {"index": 0, "text": "...", "start": 0.0, "end": 1.25}
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from faster_whisper import WhisperModel

logger = logging.getLogger(__name__)


class CaptionGenerationError(Exception):
    """Raised when the audio cannot be transcribed."""


class CaptionGenerator:
    """Transcribe WAV audio and return timestamped caption segments.

    The model is loaded lazily and kept in memory for subsequent calls.
    Defaults are intended for initial CPU-based experimentation.
    """

    def __init__(
        self,
        model_size: str = "small",
        device: str = "cpu",
        compute_type: str = "int8",
        beam_size: int = 5,
        vad_filter: bool = True,
    ) -> None:
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.beam_size = beam_size
        self.vad_filter = vad_filter
        self._model: WhisperModel | None = None

    def _load_model(self) -> WhisperModel:
        """Load the Whisper model once, on the first transcription request."""
        if self._model is None:
            logger.info(
                "Loading Faster-Whisper model '%s' on %s (%s)",
                self.model_size,
                self.device,
                self.compute_type,
            )
            try:
                self._model = WhisperModel(
                    self.model_size,
                    device=self.device,
                    compute_type=self.compute_type,
                )
            except Exception as exc:
                logger.exception("Could not load Faster-Whisper model")
                raise CaptionGenerationError(
                    f"Could not load Whisper model '{self.model_size}'."
                ) from exc

        return self._model

    def generate(
        self,
        audio_path: str | Path,
        language: str | None = None,
    ) -> list[dict[str, Any]]:
        """Transcribe an audio file into timestamped caption segments.

        Args:
            audio_path: Path to the generated audio file (WAV or another
                format supported by PyAV/FFmpeg).
            language: Optional ISO language code, e.g. ``"en"`` or ``"pt"``.
                When omitted, Whisper detects the language automatically.

        Returns:
            A list of dictionaries compatible with CaptionSegment.

        Raises:
            FileNotFoundError: If the audio file does not exist.
            CaptionGenerationError: If model loading or transcription fails.
            ValueError: If the audio path points to a directory.
        """
        path = Path(audio_path)

        if not path.exists():
            raise FileNotFoundError(f"Audio file not found: {path}")

        if not path.is_file():
            raise ValueError(f"Audio path is not a file: {path}")

        model = self._load_model()

        try:
            segments, info = model.transcribe(
                str(path),
                language=language,
                beam_size=self.beam_size,
                vad_filter=self.vad_filter,
                word_timestamps=False,
            )

            # Faster-Whisper returns a generator. Iterating it performs the
            # actual decoding, so keep iteration inside this try block.
            result: list[dict[str, Any]] = []

            for segment in segments:
                text = segment.text.strip()
                start = round(float(segment.start), 3)
                end = round(float(segment.end), 3)

                if not text or end <= start:
                    continue

                result.append(
                    {
                        "index": len(result),
                        "text": text,
                        "start": start,
                        "end": end,
                    }
                )

            logger.info(
                "Transcription completed: %d segments, detected language=%s "
                "(probability=%.3f)",
                len(result),
                info.language,
                info.language_probability,
            )
            return result

        except CaptionGenerationError:
            raise
        except Exception as exc:
            logger.exception("Audio transcription failed: %s", path)
            raise CaptionGenerationError(
                f"Failed to transcribe audio file: {path.name}"
            ) from exc
