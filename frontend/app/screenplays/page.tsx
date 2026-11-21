
"use client";

import { useEffect, useState } from "react";
import MainLayout from "@/components/layouts/MainLayout";
import ScreenplaySection from "@/components/projects/ScreenplaysSection";
import { getApiErrorMessage } from "@/services/api";
import { projectService } from "@/services/project.service";
import type { Project } from "@/types/project";

export default function ScreenplaysPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState("");
  const [isLoadingProjects, setIsLoadingProjects] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;

    async function loadProjects() {
      try {
        const data = await projectService.getAll();

        if (!active) return;

        setProjects(data);

        if (data.length > 0) {
          setSelectedProjectId(String(data[0].id));
        }
      } catch (error) {
        if (active) {
          setError(
            getApiErrorMessage(
              error,
              "Não foi possível carregar os projetos."
            )
          );
        }
      } finally {
        if (active) {
          setIsLoadingProjects(false);
        }
      }
    }

    void loadProjects();

    return () => {
      active = false;
    };
  }, []);

  return (
    <MainLayout>
      <div className="mx-auto max-w-7xl space-y-6 p-6">
        <div>
          <h1 className="text-2xl font-bold text-white">Roteiros</h1>
          <p className="mt-1 text-sm text-gray-400">
            Gere e gerencie roteiros a partir das ideias dos seus projetos.
          </p>
        </div>

        <div className="rounded-lg border border-gray-700 bg-gray-900 p-5">
          <label
            htmlFor="project-select"
            className="mb-2 block text-sm font-medium text-gray-300"
          >
            Projeto
          </label>

          {isLoadingProjects ? (
            <p className="text-sm text-gray-400">
              Carregando projetos...
            </p>
          ) : projects.length === 0 ? (
            <p className="text-sm text-gray-400">
              Nenhum projeto disponível. Crie um projeto para começar.
            </p>
          ) : (
            <select
              id="project-select"
              value={selectedProjectId}
              onChange={(event) => {
                setSelectedProjectId(event.target.value);
                setError("");
              }}
              className="w-full rounded-md border border-gray-700 bg-gray-800 px-3 py-2 text-sm text-white outline-none focus:border-blue-500"
            >
              {projects.map((project) => (
                <option key={project.id} value={String(project.id)}>
                  {project.name}
                </option>
              ))}
            </select>
          )}
        </div>

        {error && (
          <div className="rounded-lg border border-red-800 bg-red-950/40 p-4 text-sm text-red-300">
            {error}
          </div>
        )}

        {!isLoadingProjects && selectedProjectId && (
          <ScreenplaySection
            key={selectedProjectId}
            projectId={Number(selectedProjectId)}
          />
        )}
      </div>
    </MainLayout>
  );
}
