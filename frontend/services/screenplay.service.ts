
import { api } from "./api";

import type {
  Screenplay,
  GenerateScreenplayRequest,
  GenerateScreenplayResponse,
  GetScreenplaysByProjectParams,
  GetScreenplaysByProjectResponse,
  GetScreenplaysByIdeaParams,
  GetScreenplaysByIdeaResponse,
  GetScreenplayParams,
  GetScreenplayResponse,
  UpdateScreenplayParams,
  UpdateScreenplayRequest,
  UpdateScreenplayResponse,
  DeleteScreenplayParams,
} from "@/types/screenplay";

export const screenplayService = {
  async generate(
    data: GenerateScreenplayRequest
  ): Promise<GenerateScreenplayResponse> {
    const response = await api.post<Screenplay>(
      "/screenplays/generate",
      data
    );

    return response.data;
  },

  async getByProject(
    params: GetScreenplaysByProjectParams
  ): Promise<GetScreenplaysByProjectResponse> {
    const response = await api.get<Screenplay[]>(
      `/screenplays/project/${params.project_id}`
    );

    return response.data;
  },

  async getByIdea(
    params: GetScreenplaysByIdeaParams
  ): Promise<GetScreenplaysByIdeaResponse> {
    const response = await api.get<Screenplay[]>(
      `/screenplays/idea/${params.idea_id}`
    );

    return response.data;
  },

  async getById(
    params: GetScreenplayParams
  ): Promise<GetScreenplayResponse> {
    const response = await api.get<Screenplay>(
      `/screenplays/${params.screenplay_id}`
    );

    return response.data;
  },

  async update(
    params: UpdateScreenplayParams,
    data: UpdateScreenplayRequest
  ): Promise<UpdateScreenplayResponse> {
    const response = await api.patch<Screenplay>(
      `/screenplays/${params.screenplay_id}`,
      data
    );

    return response.data;
  },

  async delete(params: DeleteScreenplayParams): Promise<void> {
    await api.delete(`/screenplays/${params.screenplay_id}`);
  },
};
