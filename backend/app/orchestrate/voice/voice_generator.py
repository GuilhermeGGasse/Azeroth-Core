
from app.orchestrate.voice.providers.base import (
    TTSProvider,
    TTSRequest,
    TTSResult,
)


class VoiceGenerator:
    """Orchestrates text-to-speech generation through registered providers."""

    DEFAULT_PROVIDER = "qwen"

    def __init__(
        self,
        providers: dict[str, TTSProvider] | None = None,
    ) -> None:
        self._providers: dict[str, TTSProvider] = {}

        if providers:
            for provider in providers.values():
                self.register_provider(provider)

    def register_provider(self, provider: TTSProvider) -> None:
        """Register a TTS provider."""

        name = provider.provider_name

        if not name or not name.strip():
            raise ValueError("Provider name cannot be empty.")

        self._providers[name] = provider

    def _get_provider(self, provider_name: str) -> TTSProvider:
        """Resolve a registered provider or lazily initialize Qwen."""

        provider = self._providers.get(provider_name)

        if provider is not None:
            return provider

        if provider_name == self.DEFAULT_PROVIDER:
            from app.orchestrate.voice.providers.qwen_provider import (
                QwenTTSProvider,
            )

            provider = QwenTTSProvider()
            self.register_provider(provider)
            return provider

        raise ValueError(
            f"Unsupported TTS provider: '{provider_name}'."
        )

    def generate(
        self,
        request: TTSRequest,
        provider_name: str = DEFAULT_PROVIDER,
    ) -> TTSResult:
        """Generate audio using the selected TTS provider."""

        if not provider_name or not provider_name.strip():
            raise ValueError("Provider name cannot be empty.")

        provider = self._get_provider(provider_name)

        return provider.generate(request)
