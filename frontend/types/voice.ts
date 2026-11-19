
export type VoiceGenerationStatus =
  | "queued"
  | "processing"
  | "completed"
  | "failed"
  | "cancelled";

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

export interface CreateVoiceGenerationRequest {
  screenplay_id: number;
  block_index: number;
  provider: string;
  model: string;
  voice_id: string;
  language: string;
}

export type CreateVoiceGenerationResponse = VoiceGeneration;

// GET /voice/screenplay/{screenplay_id}
export interface GetVoiceGenerationsByScreenplayParams {
  screenplay_id: number;
}

export interface GetVoiceGenerationsByScreenplayResponse {
  generations: VoiceGeneration[];
}

// GET /voice/{generation_id}
export interface GetVoiceGenerationParams {
  generation_id: number;
}

export type GetVoiceGenerationResponse = VoiceGeneration;

// GET /voice/{generation_id}/audio
export interface GetVoiceGenerationAudioParams {
  generation_id: number;
}
