
"use client";

import { useEffect, useState } from "react";

import MainLayout from "@/components/layouts/MainLayout";
import { projectService } from "@/services/project.service";
import { researchService } from "@/services/research.service";

import type { Project } from "@/types/project";
import type { Research } from "@/types/research";

export default function ResearchesPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState("");

  const [researches, setResearches] = useState<Research[]>([]);

  const [isLoadingProjects, setIsLoadingProjects] = useState(true);
  const [isLoadingResearches, setIsLoadingResearches] = useState(false);
  const [deletingId, setDeletingId] = useState<number | null>(null);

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

  useEffect(() => {
    let active = true;

    if (!selectedProjectId) {
      return () => {
        active = false;
      };
    }

    async function loadResearches() {
      setIsLoadingResearches(true);
      setError("");

      try {
        const data = await researchService.getByProject({
          project_id: Number(selectedProjectId),
        });

        if (active) {
          setResearches(data);
        }
      } catch {
        if (active) {
          setError("Não foi possível carregar as pesquisas.");
          setResearches([]);
        }
      } finally {
        if (active) {
          setIsLoadingResearches(false);
        }
      }
    }

    void Promise.resolve().then(() => {
      if (active) {
        return loadResearches();
      }
    });

    return () => {
      active = false;
    };
  }, [selectedProjectId]);

  async function handleDelete(researchId: number) {
    const confirmed = window.confirm(
      "Deseja realmente excluir esta pesquisa?",
    );

    if (!confirmed) return;

    setDeletingId(researchId);
    setError("");

    try {
      await researchService.delete({
        research_id: researchId,
      });

      setResearches((current) =>
        current.filter((research) => research.id !== researchId),
      );
    } catch {
      setError("Não foi possível excluir a pesquisa.");
    } finally {
      setDeletingId(null);
    }
  }

  function formatDate(date: string) {
    return new Date(date).toLocaleDateString("pt-BR");
  }

  function getStatusLabel(status: Research["status"]) {
    const labels = {
      pending: "Pendente",
      processing: "Em processamento",
      completed: "Concluída",
      failed: "Falhou",
    };

    return labels[status];
  }

  return (
    <MainLayout>
      <div className="mx-auto max-w-6xl space-y-8 p-6">
        <div>
          <h1 className="text-2xl font-semibold text-white">
            Pesquisas
          </h1>
          <p className="mt-2 text-sm text-zinc-400">
            Consulte e gerencie as pesquisas dos seus projetos.
          </p>
        </div>

        <section className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-5">
          <label
            htmlFor="project"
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
              id="project"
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

        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-medium text-white">
              Pesquisas do projeto
            </h2>

            <span className="text-sm text-zinc-500">
              {researches.length} pesquisa(s)
            </span>
          </div>

          {isLoadingResearches ? (
            <div className="rounded-xl border border-zinc-800 p-8 text-center text-sm text-zinc-400">
              Carregando pesquisas...
            </div>
          ) : researches.length === 0 ? (
            <div className="rounded-xl border border-dashed border-zinc-800 p-10 text-center">
              <p className="text-sm text-zinc-400">
                Nenhuma pesquisa encontrada neste projeto.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {researches.map((research) => (
                <article
                  key={research.id}
                  className="flex flex-col gap-4 rounded-xl border border-zinc-800 bg-zinc-900/50 p-5 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="min-w-0 flex-1 space-y-2">
                    <h3 className="font-medium text-white">
                      {research.query}
                    </h3>

                    <div className="flex flex-wrap items-center gap-3 text-xs text-zinc-500">
                      <span>
                        {formatDate(research.created_at)}
                      </span>

                      <span className="rounded-full border border-zinc-700 px-2 py-1">
                        {getStatusLabel(research.status)}
                      </span>
                    </div>
                  </div>

                  <button
                    type="button"
                    onClick={() => handleDelete(research.id)}
                    disabled={deletingId === research.id}
                    className="rounded-lg border border-red-900/50 px-4 py-2 text-sm text-red-400 transition hover:bg-red-950/40 disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    {deletingId === research.id
                      ? "Excluindo..."
                      : "Excluir"}
                  </button>
                </article>
              ))}
            </div>
          )}
        </section>
      </div>
    </MainLayout>
  );
}
