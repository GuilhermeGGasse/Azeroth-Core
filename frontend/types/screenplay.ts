
export type ScreenplayStatus =
  | "generated"
  | "saved"
  | "discarded";

export interface ScreenplayBlock {
  index: number;
  title: string;
  narration: string;
  visual_direction: string;
}

export interface ScreenplayContent {
  blocks: ScreenplayBlock[];
}

export interface Screenplay {
  id: number;
  project_id: number;
  idea_id: number;
  section_index: number;
  section_title: string;
  title: string;
  content: ScreenplayContent;
  status: ScreenplayStatus;
  created_at: string;
  updated_at: string;
}

// POST /screenplays/generate
export interface GenerateScreenplayRequest {
  project_id: number;
  idea_id: number;
  section_index: number;
}

export type GenerateScreenplayResponse = Screenplay;

// GET /screenplays/project/{project_id}
export interface GetScreenplaysByProjectParams {
  project_id: number;
}

export type GetScreenplaysByProjectResponse = Screenplay[];

// GET /screenplays/idea/{idea_id}
export interface GetScreenplaysByIdeaParams {
  idea_id: number;
}

export type GetScreenplaysByIdeaResponse = Screenplay[];

// GET /screenplays/{screenplay_id}
export interface GetScreenplayParams {
  screenplay_id: number;
}

export type GetScreenplayResponse = Screenplay;

// PATCH /screenplays/{screenplay_id}
export interface UpdateScreenplayParams {
  screenplay_id: number;
}

export interface UpdateScreenplayRequest {
  title?: string;
  content?: ScreenplayContent;
  status?: ScreenplayStatus;
}

export type UpdateScreenplayResponse = Screenplay;

// DELETE /screenplays/{screenplay_id}
export interface DeleteScreenplayParams {
  screenplay_id: number;
}
