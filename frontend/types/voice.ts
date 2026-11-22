
export type VoiceGenerationStatus =
  | "queued"
  | "processing"
  | "completed"
  | "failed"
  | "cancelled";

export const VOICE_PROVIDER = "qwen" as const;

export const VOICE_MODEL =
  "Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice" as const;

export const VOICE_DEFAULTS = {
  provider: VOICE_PROVIDER,
  model: VOICE_MODEL,
  voiceId: "Ryan",
  language: "English",
} as const;

export const VOICE_LANGUAGES = [
  { value: "English", label: "English" },
  { value: "Portuguese", label: "Português" },
] as const;

export type VoiceLanguage =
  (typeof VOICE_LANGUAGES)[number]["value"];

export interface VoiceGeneration {
  id: number;
  screenplay_id: number;
  block_index: number;
  provider: string;
  model: string;
  voice_id: string;
  language: string;
  source_text: string;
  status: VoiceGenerationStatus;
  audio_path: string | null;
  audio_format: string;
  sample_rate: number | null;
  duration: number | null;
  error_message: string | null;
  created_at: string;
  completed_at: string | null;
}

// Input utilizado pelo frontend.
export interface CreateVoiceGenerationRequest {
  screenplay_id: number;
  block_index: number;
  voice_id: string;
  language: VoiceLanguage;
}

// Payload efetivamente enviado ao backend.
export interface CreateVoiceGenerationPayload
  extends CreateVoiceGenerationRequest {
  provider: typeof VOICE_PROVIDER;
  model: typeof VOICE_MODEL;
}

export type CreateVoiceGenerationResponse = VoiceGeneration;

export interface GetVoiceGenerationsByScreenplayParams {
  screenplay_id: number;
}

export interface GetVoiceGenerationsByScreenplayResponse {
  generations: VoiceGeneration[];
}

export interface GetVoiceGenerationParams {
  generation_id: number;
}

export type GetVoiceGenerationResponse = VoiceGeneration;

export interface GetVoiceGenerationAudioParams {
  generation_id: number;
}
