
"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";

import {
  AlertCircle,
  ArrowLeft,
  FolderKanban,
  Loader2,
  RefreshCw,
} from "lucide-react";

import MainLayout from "@/components/layouts/MainLayout";
import ProjectOverview from "@/components/projects/ProjectOverview";

import { projectService } from "@/services/project.service";
import type { Project } from "@/types/project";

import ResearchSection from "@/components/projects/ResearchSection";
import IdeaSection from "@/components/projects/IdeasSection";
import ScreenplaySection from "@/components/projects/ScreenplaysSection";

export default function ProjectDetailsContent() {
  const params = useParams<{ projectId: string }>();
  const router = useRouter();

  const [project, setProject] = useState<Project | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const projectId = Number(params.projectId);
  const isValidId = Number.isInteger(projectId) && projectId > 0;

  const loadProject = useCallback(
    async (isActive: () => boolean = () => true) => {
      if (!isActive()) {
        return;
      }

      if (!isValidId) {
        setError("O identificador do projeto é inválido.");
        setIsLoading(false);
        return;
      }

      setIsLoading(true);
      setError(null);

      try {
        const data = await projectService.getById({
          project_id: projectId,
        });

        if (isActive()) {
          setProject(data);
        }
      } catch {
        if (isActive()) {
          setError("Não foi possível carregar este projeto.");
          setProject(null);
        }
      } finally {
        if (isActive()) {
          setIsLoading(false);
        }
      }
    },
    [projectId, isValidId],
  );

  useEffect(() => {
    let active = true;

    void Promise.resolve().then(() => {
      if (active) {
        return loadProject(() => active);
      }
    });

    return () => {
      active = false;
    };
  }, [loadProject]);

  return (
    <MainLayout>
      <div className="mx-auto max-w-7xl space-y-7">
        <div>
          <Link
            href="/projects"
            className="inline-flex items-center gap-2 text-sm text-gray-500 transition-colors hover:text-amber-400"
          >
            <ArrowLeft size={16} />
            Voltar aos projetos
          </Link>
        </div>

        {isLoading ? (
          <div className="flex min-h-72 items-center justify-center rounded-xl border border-white/5 bg-[#111318]">
            <div className="flex items-center gap-3 text-sm text-gray-500">
              <Loader2
                size={21}
                className="animate-spin text-amber-400"
              />
              Carregando projeto...
            </div>
          </div>
        ) : error ? (
          <div className="flex min-h-72 flex-col items-center justify-center rounded-xl border border-white/5 bg-[#111318] px-6 text-center">
            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-red-500/10 text-red-400">
              <AlertCircle size={23} />
            </div>

            <h2 className="mt-4 text-base font-semibold text-white">
              Não foi possível acessar o projeto
            </h2>

            <p className="mt-2 max-w-md text-sm text-gray-500">
              {error}
            </p>

            <div className="mt-5 flex flex-wrap justify-center gap-3">
              <button
                type="button"
                onClick={() => void loadProject()}
                className="inline-flex items-center gap-2 rounded-lg border border-white/10 px-4 py-2.5 text-sm text-gray-300 transition-colors hover:bg-white/5"
              >
                <RefreshCw size={15} />
                Tentar novamente
              </button>

              <button
                type="button"
                onClick={() => router.push("/projects")}
                className="rounded-lg bg-amber-500 px-4 py-2.5 text-sm font-medium text-black transition-colors hover:bg-amber-400"
              >
                Voltar aos projetos
              </button>
            </div>
          </div>
        ) : project ? (
          <>
            <div>
              <div className="flex items-center gap-2">
                <FolderKanban size={19} className="text-amber-400" />

                <span className="text-xs font-medium uppercase tracking-wider text-gray-500">
                  Espaço de trabalho
                </span>
              </div>

              <h1 className="mt-2 text-2xl font-semibold text-white">
                {project.name}
              </h1>

              <p className="mt-2 text-sm text-gray-500">
                Gerencie o conhecimento e os conteúdos deste projeto.
              </p>
            </div>

            <ProjectOverview project={project} />

            <ResearchSection projectId={project.id} />

            <IdeaSection projectId={project.id} />

            <ScreenplaySection projectId={project.id} />
          </>
        ) : null}
      </div>
    </MainLayout>
  );
}
