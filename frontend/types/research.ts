
export type ResearchStatus =
  | "pending"
  | "processing"
  | "completed"
  | "failed";

export interface Research {
  id: number;
  project_id: number;
  query: string;
  result: string | null;
  status: ResearchStatus;
  created_at: string;
  updated_at: string;
}

// POST /researches
export interface CreateResearchRequest {
  project_id: number;
  query: string;
}

export type CreateResearchResponse = Research;

// GET /researches/project/{project_id}
export interface GetResearchesByProjectParams {
  project_id: number;
}

export type GetResearchesByProjectResponse = Research[];

// GET /researches/{research_id}
export interface GetResearchParams {
  research_id: number;
}

export type GetResearchResponse = Research;

// PATCH /researches/{research_id}
export interface UpdateResearchParams {
  research_id: number;
}

export interface UpdateResearchRequest {
  result?: string | null;
  status?: ResearchStatus | null;
}

export type UpdateResearchResponse = Research;

// DELETE /researches/{research_id}
export interface DeleteResearchParams {
  research_id: number;
}
