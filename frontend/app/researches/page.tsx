
"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Search,
  Plus,
  Trash2,
  RefreshCw,
  Loader2,
  ChevronDown,
  ChevronUp,
  AlertCircle,
  CheckCircle2,
  Clock,
  XCircle,
} from "lucide-react";

import MainLayout from "@/components/layouts/MainLayout";
import { projectService } from "@/services/project.service";
import { researchService } from "@/services/research.service";
import { getApiErrorMessage } from "@/services/api";

import type { Project } from "@/types/project";
import type { Research, ResearchStatus } from "@/types/research";

const statusConfig: Record<
  ResearchStatus,
  { label: string; className: string; icon: typeof Clock }
> = {
  pending: {
    label: "Pendente",
    className: "text-yellow-400 bg-yellow-400/10",
    icon: Clock,
  },
  processing: {
    label: "Processando",
    className: "text-blue-400 bg-blue-400/10",
    icon: Loader2,
  },
  completed: {
    label: "Concluída",
    className: "text-green-400 bg-green-400/10",
    icon: CheckCircle2,
  },
  failed: {
    label: "Falhou",
    className: "text-red-400 bg-red-400/10",
    icon: XCircle,
  },
};

export default function ResearchesPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState("");

  const [researches, setResearches] = useState<Research[]>([]);
  const [query, setQuery] = useState("");

  const [isLoadingProjects, setIsLoadingProjects] = useState(true);
  const [isLoadingResearches, setIsLoadingResearches] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [expandedId, setExpandedId] = useState<number | null>(null);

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

  const loadResearches = useCallback(
    async (isActive: () => boolean = () => true) => {
      if (!selectedProjectId) return;

      try {
        const data = await researchService.getByProject({
          project_id: Number(selectedProjectId),
        });

        if (isActive()) {
          setResearches(data);
        }
      } catch (error) {
        if (isActive()) {
          setError(
            getApiErrorMessage(
              error,
              "Não foi possível carregar as pesquisas."
            )
          );
          setResearches([]);
        }
      } finally {
        if (isActive()) {
          setIsLoadingResearches(false);
        }
      }
    },
    [selectedProjectId]
  );

  useEffect(() => {
    let active = true;

    if (!selectedProjectId) return;

    researchService
      .getByProject({
        project_id: Number(selectedProjectId),
      })
      .then((data) => {
        if (active) {
          setResearches(data);
        }
      })
      .catch((error) => {
        if (active) {
          setError(
            getApiErrorMessage(
              error,
              "Não foi possível carregar as pesquisas."
            )
          );
          setResearches([]);
        }
      })
      .finally(() => {
        if (active) {
          setIsLoadingResearches(false);
        }
      });

    return () => {
      active = false;
    };
  }, [selectedProjectId]);

  async function handleCreate(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const trimmedQuery = query.trim();

    if (!trimmedQuery || !selectedProjectId) return;

    try {
      setIsSubmitting(true);
      setError("");

      const createdResearch = await researchService.create({
        project_id: Number(selectedProjectId),
        query: trimmedQuery,
      });

      setResearches((current) => [createdResearch, ...current]);
      setQuery("");
    } catch (error) {
      setError(
        getApiErrorMessage(
          error,
          "Não foi possível criar a pesquisa."
        )
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleDelete(researchId: number) {
    const confirmed = window.confirm(
      "Deseja realmente excluir esta pesquisa?"
    );

    if (!confirmed) return;

    try {
      setDeletingId(researchId);
      setError("");

      await researchService.delete({
        research_id: researchId,
      });

      setResearches((current) =>
        current.filter((research) => research.id !== researchId)
      );

      if (expandedId === researchId) {
        setExpandedId(null);
      }
    } catch (error) {
      setError(
        getApiErrorMessage(
          error,
          "Não foi possível excluir a pesquisa."
        )
      );
    } finally {
      setDeletingId(null);
    }
  }

  function toggleExpanded(researchId: number) {
    setExpandedId((current) =>
      current === researchId ? null : researchId
    );
  }

  function formatDate(date: string) {
    return new Date(date).toLocaleDateString("pt-BR");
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
              onChange={(event) => {
                setSelectedProjectId(event.target.value);
                setResearches([]);
                setExpandedId(null);
                setIsLoadingResearches(true);
                setError("");
              }}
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
          <div className="flex items-center gap-2 rounded-lg border border-red-900/50 bg-red-950/30 p-4 text-sm text-red-400">
            <AlertCircle size={17} />
            {error}
          </div>
        )}

        {selectedProjectId && (
          <section className="space-y-5">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="text-lg font-semibold text-white">
                  Pesquisas
                </h2>
                <p className="mt-1 text-sm text-zinc-400">
                  Consulte informações e desenvolva sua base de conhecimento.
                </p>
              </div>

              <button
                type="button"
                onClick={() => {
                  setIsLoadingResearches(true);
                  void loadResearches();
                }}
                disabled={isLoadingResearches}
                className="inline-flex items-center justify-center gap-2 rounded-lg border border-zinc-800 px-3 py-2 text-sm text-zinc-300 transition hover:bg-white/5 disabled:opacity-50"
              >
                <RefreshCw
                  size={15}
                  className={isLoadingResearches ? "animate-spin" : ""}
                />
                Atualizar
              </button>
            </div>

            <form
              onSubmit={handleCreate}
              className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-5"
            >
              <label
                htmlFor="research-query"
                className="mb-3 block text-sm font-medium text-zinc-300"
              >
                Nova pesquisa
              </label>

              <div className="flex flex-col gap-3 sm:flex-row">
                <div className="relative flex-1">
                  <Search
                    size={17}
                    className="absolute left-3 top-1/2 -translate-y-1/2 text-zinc-500"
                  />

                  <input
                    id="research-query"
                    type="text"
                    value={query}
                    onChange={(event) => setQuery(event.target.value)}
                    placeholder="O que deseja pesquisar?"
                    maxLength={500}
                    className="w-full rounded-lg border border-zinc-800 bg-zinc-950 py-2.5 pl-10 pr-3 text-sm text-white outline-none transition placeholder:text-zinc-600 focus:border-amber-500"
                  />
                </div>

                <button
                  type="submit"
                  disabled={isSubmitting || !query.trim()}
                  className="inline-flex items-center justify-center gap-2 rounded-lg bg-amber-500 px-4 py-2.5 text-sm font-medium text-black transition hover:bg-amber-400 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {isSubmitting ? (
                    <Loader2 size={16} className="animate-spin" />
                  ) : (
                    <Plus size={16} />
                  )}
                  Criar pesquisa
                </button>
              </div>
            </form>

            <div className="flex items-center justify-between">
              {/*<h3 className="text-base font-medium text-white">
                Pesquisas cadastradas
              </h3> */}
              <span className="text-sm text-zinc-500">
                {researches.length} pesquisa(s)
              </span>
            </div>

            <div className="space-y-3">
              {isLoadingResearches ? (
                <div className="flex items-center justify-center rounded-xl border border-zinc-800 bg-zinc-900/50 py-12 text-sm text-zinc-400">
                  <Loader2 size={20} className="mr-2 animate-spin" />
                  Carregando pesquisas...
                </div>
              ) : researches.length === 0 ? (
                <div className="rounded-xl border border-dashed border-zinc-800 bg-zinc-900/30 px-4 py-12 text-center">
                  <Search
                    size={28}
                    className="mx-auto mb-3 text-zinc-600"
                  />
                  <p className="text-sm font-medium text-zinc-300">
                    Nenhuma pesquisa encontrada
                  </p>
                  <p className="mt-1 text-sm text-zinc-500">
                    Crie uma pesquisa para começar a reunir informações neste projeto.
                  </p>
                </div>
              ) : (
                researches.map((research) => {
                  const status = statusConfig[research.status];
                  const StatusIcon = status.icon;
                  const isExpanded = expandedId === research.id;

                  return (
                    <article
                      key={research.id}
                      className="overflow-hidden rounded-xl border border-zinc-800 bg-zinc-900/50"
                    >
                      <div className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
                        <button
                          type="button"
                          onClick={() => toggleExpanded(research.id)}
                          className="min-w-0 flex-1 text-left"
                        >
                          <p className="font-medium text-zinc-200">
                            {research.query}
                          </p>

                          <div className="mt-2 flex flex-wrap items-center gap-3 text-xs text-zinc-500">
                            <span>
                              {formatDate(research.created_at)}
                            </span>

                            <span
                              className={`inline-flex items-center gap-1.5 rounded-full px-2 py-1 ${status.className}`}
                            >
                              <StatusIcon
                                size={13}
                                className={
                                  research.status === "processing"
                                    ? "animate-spin"
                                    : ""
                                }
                              />
                              {status.label}
                            </span>
                          </div>
                        </button>

                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => toggleExpanded(research.id)}
                            aria-label={
                              isExpanded
                                ? "Recolher pesquisa"
                                : "Expandir pesquisa"
                            }
                            className="rounded-lg p-2 text-zinc-400 transition hover:bg-white/5 hover:text-white"
                          >
                            {isExpanded ? (
                              <ChevronUp size={18} />
                            ) : (
                              <ChevronDown size={18} />
                            )}
                          </button>

                          <button
                            type="button"
                            onClick={() => void handleDelete(research.id)}
                            disabled={deletingId === research.id}
                            aria-label="Excluir pesquisa"
                            className="rounded-lg p-2 text-zinc-500 transition hover:bg-red-500/10 hover:text-red-400 disabled:opacity-50"
                          >
                            {deletingId === research.id ? (
                              <Loader2
                                size={17}
                                className="animate-spin"
                              />
                            ) : (
                              <Trash2 size={17} />
                            )}
                          </button>
                        </div>
                      </div>

                      {isExpanded && (
                        <div className="border-t border-zinc-800 bg-zinc-950/50 p-4">
                          <h4 className="mb-3 text-xs font-semibold uppercase tracking-wider text-zinc-500">
                            Resultado
                          </h4>

                          {research.result ? (
                            <p className="whitespace-pre-wrap text-sm leading-7 text-zinc-300">
                              {research.result}
                            </p>
                          ) : (
                            <p className="text-sm text-zinc-500">
                              {research.status === "failed"
                                ? "A pesquisa não pôde ser concluída."
                                : "O resultado ainda não está disponível."}
                            </p>
                          )}
                        </div>
                      )}
                    </article>
                  );
                })
              )}
            </div>
          </section>
        )}
      </div>
    </MainLayout>
  );
}
