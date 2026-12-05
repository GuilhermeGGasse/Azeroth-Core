
import { api } from "./api";

import type {
  CaptionGeneration,
  CreateCaptionGenerationRequest,
  CreateCaptionGenerationResponse,
  GetCaptionGenerationsByVoiceParams,
  GetCaptionGenerationsByVoiceResponse,
  GetCaptionGenerationParams,
  GetCaptionGenerationResponse,
} from "@/types/caption";

export const captionService = {
  async generate(
    data: CreateCaptionGenerationRequest
  ): Promise<CreateCaptionGenerationResponse> {
    const response = await api.post<CaptionGeneration>(
      "/caption/generate",
      data
    );

    return response.data;
  },

  async getByVoiceGeneration(
    params: GetCaptionGenerationsByVoiceParams
  ): Promise<GetCaptionGenerationsByVoiceResponse> {
    const response = await api.get<GetCaptionGenerationsByVoiceResponse>(
      `/caption/voice/${params.voice_generation_id}`
    );

    return response.data;
  },

  async getById(
    params: GetCaptionGenerationParams
  ): Promise<GetCaptionGenerationResponse> {
    const response = await api.get<CaptionGeneration>(
      `/caption/${params.generation_id}`
    );

    return response.data;
  },

  async exportByScreenplay(screenplayId: number): Promise<Blob> {
    const response = await api.get<Blob>(
      `/caption/screenplay/${screenplayId}/export`,
      { responseType: "blob" }
    );

    return response.data;
  },
};
