export interface Project {
  id: number;
  name: string;
  user_id: number;
  created_at: string;
  updated_at: string;
}

export interface CreateProjectRequest {
  name: string;
}

export interface GetProjectParams {
  project_id: number;
}
// PATCH /projects/{project_id}
export interface UpdateProjectRequest {
  name: string;
}

export interface UpdateProjectParams {
  project_id: number;
}
// DELETE /projects/{project_id}
export interface DeleteProjectParams {
  project_id: number;
}

export type UpdateProjectResponse = Project;
export type GetProjectResponse = Project;
export type CreateProjectResponse = Project;
export type GetProjectsResponse = Project[];