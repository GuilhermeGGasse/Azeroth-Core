
import { api } from "./api";

import type {
  Research,
  CreateResearchRequest,
  CreateResearchResponse,
  GetResearchesByProjectParams,
  GetResearchesByProjectResponse,
  GetResearchParams,
  GetResearchResponse,
  UpdateResearchParams,
  UpdateResearchRequest,
  UpdateResearchResponse,
  DeleteResearchParams,
} from "@/types/research";

export const researchService = {
  async create(data: CreateResearchRequest): Promise<CreateResearchResponse> {
    const response = await api.post<Research>("/researches", data);

    return response.data;
  },

  async getByProject(
    params: GetResearchesByProjectParams
  ): Promise<GetResearchesByProjectResponse> {
    const response = await api.get<Research[]>(
      `/researches/project/${params.project_id}`
    );

    return response.data;
  },

  async getById(params: GetResearchParams): Promise<GetResearchResponse> {
    const response = await api.get<Research>(
      `/researches/${params.research_id}`
    );

    return response.data;
  },

  async update(
    params: UpdateResearchParams,
    data: UpdateResearchRequest
  ): Promise<UpdateResearchResponse> {
    const response = await api.patch<Research>(
      `/researches/${params.research_id}`,
      data
    );

    return response.data;
  },

  async delete(params: DeleteResearchParams): Promise<void> {
    await api.delete(`/researches/${params.research_id}`);
  },
};
