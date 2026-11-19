
import { api } from "./api";

import type {
  Project,
  GetProjectsResponse,
  CreateProjectRequest,
  CreateProjectResponse,
  GetProjectParams,
  GetProjectResponse,
  UpdateProjectParams,
  UpdateProjectRequest,
  UpdateProjectResponse,
  DeleteProjectParams,
} from "@/types/project";

export const projectService = {
  async getAll(): Promise<GetProjectsResponse> {
    const response = await api.get<Project[]>("/projects");

    return response.data;
  },

  async create(data: CreateProjectRequest): Promise<CreateProjectResponse> {
    const response = await api.post<Project>("/projects", data);

    return response.data;
  },

  async getById(params: GetProjectParams): Promise<GetProjectResponse> {
    const response = await api.get<Project>(
      `/projects/${params.project_id}`
    );

    return response.data;
  },

  async update(
    params: UpdateProjectParams,
    data: UpdateProjectRequest
  ): Promise<UpdateProjectResponse> {
    const response = await api.patch<Project>(
      `/projects/${params.project_id}`,
      data
    );

    return response.data;
  },

  async delete(params: DeleteProjectParams): Promise<void> {
    await api.delete(`/projects/${params.project_id}`);
  },
};
