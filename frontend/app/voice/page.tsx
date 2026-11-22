"use client";

import { useEffect, useState } from "react";

import MainLayout from "@/components/layouts/MainLayout";
import VoiceSection from "@/components/voice/VoiceSection";
import { projectService } from "@/services/project.service";

import type { Project } from "@/types/project";

export default function VoicePage() {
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
      } catch {
        if (active) {
          setError("Não foi possível carregar os projetos.");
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
      <div className="mx-auto max-w-6xl space-y-8 p-6">
        <div>
          <h1 className="text-2xl font-semibold text-white">
            Voice
          </h1>
          <p className="mt-2 text-sm text-zinc-400">
            Gere e gerencie as narrações em áudio dos seus roteiros.
          </p>
        </div>

        <section className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-5">
          <label
            htmlFor="voice-project"
            className="mb-2 block text-sm font-medium text-zinc-300"
          >
            Projeto selecionado
          </label>

          {isLoadingProjects ? (
            <p className="text-sm text-zinc-400">
              Carregando projetos...
            </p>
          ) : projects.length === 0 ? (
            <p className="text-sm text-zinc-400">
              Nenhum projeto encontrado.
            </p>
          ) : (
            <select
              id="voice-project"
              value={selectedProjectId}
              onChange={(event) =>
                setSelectedProjectId(event.target.value)
              }
              className="w-full max-w-md rounded-lg border border-zinc-700 bg-zinc-950 px-4 py-3 text-sm text-white outline-none transition focus:border-amber-500"
            >
              {projects.map((project) => (
                <option key={project.id} value={project.id}>
                  {project.name}
                </option>
              ))}
            </select>
          )}
        </section>

        {error && (
          <div className="rounded-lg border border-red-900/50 bg-red-950/30 p-4 text-sm text-red-400">
            {error}
          </div>
        )}

        {!isLoadingProjects && selectedProjectId && (
          <VoiceSection projectId={Number(selectedProjectId)} />
        )}
      </div>
    </MainLayout>
  );
}
