
import { api } from "./api";

import type {
  VoiceGeneration,
  CreateVoiceGenerationRequest,
  CreateVoiceGenerationResponse,
  GetVoiceGenerationsByScreenplayParams,
  GetVoiceGenerationsByScreenplayResponse,
  GetVoiceGenerationParams,
  GetVoiceGenerationResponse,
  GetVoiceGenerationAudioParams,
} from "@/types/voice";

export const voiceService = {
  async generate(
    data: CreateVoiceGenerationRequest
  ): Promise<CreateVoiceGenerationResponse> {
    const response = await api.post<VoiceGeneration>(
      "/voice/generate",
      data
    );

    return response.data;
  },

  async getByScreenplay(
    params: GetVoiceGenerationsByScreenplayParams
  ): Promise<GetVoiceGenerationsByScreenplayResponse> {
    const response = await api.get<GetVoiceGenerationsByScreenplayResponse>(
      `/voice/screenplay/${params.screenplay_id}`
    );

    return response.data;
  },

  async getById(
    params: GetVoiceGenerationParams
  ): Promise<GetVoiceGenerationResponse> {
    const response = await api.get<VoiceGeneration>(
      `/voice/${params.generation_id}`
    );

    return response.data;
  },

  async getAudio(
    params: GetVoiceGenerationAudioParams
  ): Promise<Blob> {
    const response = await api.get<Blob>(
      `/voice/${params.generation_id}/audio`,
      {
        responseType: "blob",
      }
    );

    return response.data;
  },
};
