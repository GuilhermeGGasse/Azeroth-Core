
export type IdeaDurationMinutes = 10 | 30;

export type IdeaStatus =
  | "generated"
  | "saved"
  | "discarded";

export type IdeaGenerationSource =
  | "research_based"
  | "project_based";

export interface IdeaSection {
  title: string;
  summary: string;
}

export interface Idea {
  id: number;
  project_id: number;
  research_id: number | null;
  title: string;
  description: string;
  duration_minutes: IdeaDurationMinutes;
  editorial_rationale: string;
  sections: IdeaSection[];
  generation_source: IdeaGenerationSource;
  status: IdeaStatus;
  created_at: string;
  updated_at: string;
}

// POST /ideas/generate
export interface GenerateIdeaRequest {
  project_id: number;
  research_id?: number | null;
  generation_prompt?: string | null;
}

export type GenerateIdeaResponse = Idea;

// GET /ideas/{idea_id}
export interface GetIdeaParams {
  idea_id: number;
}

export type GetIdeaResponse = Idea;

// GET /projects/{project_id}/ideas
export interface GetIdeasByProjectParams {
  project_id: number;
}

export type GetIdeasByProjectResponse = Idea[];

// PATCH /ideas/{idea_id}
export interface UpdateIdeaParams {
  idea_id: number;
}

export interface UpdateIdeaRequest {
  title?: string;
  description?: string;
  duration_minutes?: IdeaDurationMinutes;
  editorial_rationale?: string;
  status?: IdeaStatus;
}

export type UpdateIdeaResponse = Idea;

// DELETE /ideas/{idea_id}
export interface DeleteIdeaParams {
  idea_id: number;
}
