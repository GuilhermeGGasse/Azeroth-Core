
import { api } from "./api";

import {
  VOICE_PROVIDER,
  VOICE_MODEL,
} from "@/types/voice";

import type {
  VoiceGeneration,
  CreateVoiceGenerationRequest,
  CreateVoiceGenerationPayload,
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
    const payload: CreateVoiceGenerationPayload = {
      ...data,
      provider: VOICE_PROVIDER,
      model: VOICE_MODEL,
    };

    const response = await api.post<VoiceGeneration>(
      "/voice/generate",
      payload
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

  async exportByScreenplay(
    params: GetVoiceGenerationsByScreenplayParams
  ): Promise<Blob> {
    const response = await api.get<Blob>(
      `/voice/screenplay/${params.screenplay_id}/export`,
      {
        responseType: "blob",
      }
    );

    return response.data;
  },
};
