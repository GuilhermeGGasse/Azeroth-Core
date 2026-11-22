
export type CaptionGenerationStatus =
  | "queued"
  | "processing"
  | "completed"
  | "failed";

export interface CaptionSegment {
  index: number;
  text: string;
  start: number;
  end: number;
}

export interface CaptionGeneration {
  id: number;
  voice_generation_id: number;
  segments: CaptionSegment[];
  status: CaptionGenerationStatus;
  attempts: number;
  started_at: string | null;
  error_message: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface CreateCaptionGenerationRequest {
  voice_generation_id: number;
}

export type CreateCaptionGenerationResponse = CaptionGeneration;

export interface GetCaptionGenerationsByVoiceParams {
  voice_generation_id: number;
}

export interface GetCaptionGenerationsByVoiceResponse {
  generations: CaptionGeneration[];
}

export interface GetCaptionGenerationParams {
  generation_id: number;
}

export type GetCaptionGenerationResponse = CaptionGeneration;
