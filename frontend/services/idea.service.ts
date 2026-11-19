
import { api } from "./api";

import type {
  Idea,
  GenerateIdeaRequest,
  GenerateIdeaResponse,
  GetIdeaParams,
  GetIdeaResponse,
  GetIdeasByProjectParams,
  GetIdeasByProjectResponse,
  UpdateIdeaParams,
  UpdateIdeaRequest,
  UpdateIdeaResponse,
  DeleteIdeaParams,
} from "@/types/idea";

export const ideaService = {
  async generate(data: GenerateIdeaRequest): Promise<GenerateIdeaResponse> {
    const response = await api.post<Idea>("/ideas/generate", data);

    return response.data;
  },

  async getById(params: GetIdeaParams): Promise<GetIdeaResponse> {
    const response = await api.get<Idea>(
      `/ideas/${params.idea_id}`
    );

    return response.data;
  },

  async getByProject(
    params: GetIdeasByProjectParams
  ): Promise<GetIdeasByProjectResponse> {
    const response = await api.get<Idea[]>(
      `/projects/${params.project_id}/ideas`
    );

    return response.data;
  },

  async update(
    params: UpdateIdeaParams,
    data: UpdateIdeaRequest
  ): Promise<UpdateIdeaResponse> {
    const response = await api.patch<Idea>(
      `/ideas/${params.idea_id}`,
      data
    );

    return response.data;
  },

  async delete(params: DeleteIdeaParams): Promise<void> {
    await api.delete(`/ideas/${params.idea_id}`);
  },
};
