
"use client";

import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  Check,
  ChevronDown,
  ChevronUp,
  Clock,
  Lightbulb,
  Loader2,
  Plus,
  RefreshCw,
  Trash2,
  X,
} from "lucide-react";

import { ideaService } from "@/services/idea.service";
import { researchService } from "@/services/research.service";

import type {
  Idea,
  IdeaDurationMinutes,
  IdeaStatus,
} from "@/types/idea";
import type { Research } from "@/types/research";

interface IdeaSectionProps {
  projectId: number;
}

import { getApiErrorMessage } from "@/services/api";

const statusConfig: Record<
  IdeaStatus,
  { label: string; className: string }
> = {
  generated: {
    label: "Gerada",
    className: "bg-blue-400/10 text-blue-400",
  },
  saved: {
    label: "Salva",
    className: "bg-green-400/10 text-green-400",
  },
  discarded: {
    label: "Descartada",
    className: "bg-red-400/10 text-red-400",
  },
};

export default function IdeaSection({ projectId }: IdeaSectionProps) {
  const [ideas, setIdeas] = useState<Idea[]>([]);
  const [researches, setResearches] = useState<Research[]>([]);

  const [generationPrompt, setGenerationPrompt] = useState("");
  const [selectedResearchId, setSelectedResearchId] = useState("");

  const [isLoading, setIsLoading] = useState(true);
  const [isGenerating, setIsGenerating] = useState(false);
  const [updatingId, setUpdatingId] = useState<number | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [expandedId, setExpandedId] = useState<number | null>(null);

  const [error, setError] = useState<string | null>(null);



  const loadData = useCallback(
    async (isActive: () => boolean = () => true) => {
      setError(null);

      try {
        const [ideasResult, researchesResult] = await Promise.allSettled([
          ideaService.getByProject({ project_id: projectId }),
          researchService.getByProject({ project_id: projectId }),
        ]);

        if (!isActive()) return;

        const errors: string[] = [];

        if (ideasResult.status === "fulfilled") {
          setIdeas(ideasResult.value);
        } else {
          setIdeas([]);
          errors.push("Não foi possível carregar as ideias do projeto.");
        }

        if (researchesResult.status === "fulfilled") {
          setResearches(researchesResult.value);
        } else {
          setResearches([]);
          errors.push("Não foi possível carregar as pesquisas de referência.");
        }

        if (errors.length > 0) {
          setError(errors.join(" "));
        }
      } finally {
        if (isActive()) {
          setIsLoading(false);
        }
      }
    },
    [projectId]
  );


  useEffect(() => {
    let active = true;

    void Promise.resolve().then(() => {
      if (active) {
        return loadData(() => active);
      }
    });

    return () => {
      active = false;
    };
  }, [loadData]);

  async function handleGenerate(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();

    try {
      setIsGenerating(true);
      setError(null);

      const idea = await ideaService.generate({
        project_id: projectId,
        research_id: selectedResearchId
          ? Number(selectedResearchId)
          : null,
        generation_prompt: generationPrompt.trim() || null,
      });

      setIdeas((current) => [idea, ...current]);
      setGenerationPrompt("");
      setSelectedResearchId("");
    } catch (error) {
      setError(
        getApiErrorMessage(
          error,
          "Não foi possível gerar uma nova ideia."
        )
      );
    } finally {
      setIsGenerating(false);
    }
  }

  async function handleUpdateStatus(
    ideaId: number,
    status: IdeaStatus
  ) {
    try {
      setUpdatingId(ideaId);
      setError(null);

      const updatedIdea = await ideaService.update(
        { idea_id: ideaId },
        { status }
      );

      setIdeas((current) =>
        current.map((idea) =>
          idea.id === ideaId ? updatedIdea : idea
        )
      );
    } catch (error) {
      setError(
        getApiErrorMessage(
          error,
          "Não foi possível atualizar o status da ideia."
        )
      );
    } finally {
      setUpdatingId(null);
    }
  }

  async function handleDelete(ideaId: number) {
    const confirmed = window.confirm(
      "Deseja realmente excluir esta ideia?"
    );

    if (!confirmed) return;

    try {
      setDeletingId(ideaId);
      setError(null);

      await ideaService.delete({ idea_id: ideaId });

      setIdeas((current) =>
        current.filter((idea) => idea.id !== ideaId)
      );

      if (expandedId === ideaId) {
        setExpandedId(null);
      }
    } catch (error) {
      setError(
        getApiErrorMessage(
          error,
          "Não foi possível excluir a ideia."
        )
      );
    } finally {
      setDeletingId(null);
    }
  }

  async function handleUpdateDuration(
    idea: Idea,
    duration: IdeaDurationMinutes
  ) {
    try {
      setUpdatingId(idea.id);
      setError(null);

      const updatedIdea = await ideaService.update(
        { idea_id: idea.id },
        { duration_minutes: duration }
      );

      setIdeas((current) =>
        current.map((item) =>
          item.id === idea.id ? updatedIdea : item
        )
      );
    } catch (error) {
      setError(
        getApiErrorMessage(
          error,
          "Não foi possível atualizar a duração da ideia."
        )
      );
    } finally {
      setUpdatingId(null);
    }
  }

  function toggleExpanded(ideaId: number) {
    setExpandedId((current) =>
      current === ideaId ? null : ideaId
    );
  }

  return (
    <section className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-lg font-semibold text-white">Ideias</h2>
          <p className="mt-1 text-sm text-gray-400">
            Desenvolva conceitos e estruturas para novos conteúdos.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadData()}
          disabled={isLoading}
          className="inline-flex items-center justify-center gap-2 rounded-lg border border-white/10 px-3 py-2 text-sm text-gray-300 transition hover:bg-white/5 disabled:opacity-50"
        >
          <RefreshCw
            size={15}
            className={isLoading ? "animate-spin" : ""}
          />
          Atualizar
        </button>
      </div>

      <form
        onSubmit={handleGenerate}
        className="space-y-4 rounded-xl border border-white/10 bg-[#12151b] p-4"
      >
        <div>
          <label
            htmlFor="idea-prompt"
            className="mb-2 block text-sm font-medium text-gray-300"
          >
            Orientação para geração
          </label>

          <textarea
            id="idea-prompt"
            value={generationPrompt}
            onChange={(event) => setGenerationPrompt(event.target.value)}
            placeholder="Descreva o tipo de conteúdo ou abordagem que deseja explorar..."
            rows={3}
            className="w-full resize-y rounded-lg border border-white/10 bg-[#0c0e12] p-3 text-sm text-white outline-none transition placeholder:text-gray-600 focus:border-amber-400/50"
          />
        </div>

        <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <div className="min-w-0 flex-1">
            <label
              htmlFor="idea-research"
              className="mb-2 block text-sm font-medium text-gray-300"
            >
              Pesquisa de referência
            </label>

            <select
              id="idea-research"
              value={selectedResearchId}
              onChange={(event) =>
                setSelectedResearchId(event.target.value)
              }
              className="w-full rounded-lg border border-white/10 bg-[#0c0e12] px-3 py-2.5 text-sm text-gray-300 outline-none focus:border-amber-400/50"
            >
              <option value="">Basear no projeto</option>

              {researches.map((research) => (
                <option key={research.id} value={research.id}>
                  {research.query}
                </option>
              ))}
            </select>
          </div>

          <button
            type="submit"
            disabled={isGenerating}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-amber-500 px-4 py-2.5 text-sm font-medium text-black transition hover:bg-amber-400 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isGenerating ? (
              <Loader2 size={16} className="animate-spin" />
            ) : (
              <Plus size={16} />
            )}
            Gerar ideia
          </button>
        </div>
      </form>

      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-red-500/20 bg-red-500/5 p-3 text-sm text-red-400">
          <AlertCircle size={17} />
          {error}
        </div>
      )}

      <div className="space-y-3">
        {isLoading ? (
          <div className="flex items-center justify-center rounded-xl border border-white/10 bg-[#12151b] py-12 text-gray-400">
            <Loader2 size={20} className="mr-2 animate-spin" />
            Carregando ideias...
          </div>
        ) : ideas.length === 0 ? (
          <div className="rounded-xl border border-dashed border-white/10 bg-[#12151b] px-4 py-12 text-center">
            <Lightbulb
              size={28}
              className="mx-auto mb-3 text-gray-600"
            />
            <p className="text-sm font-medium text-gray-300">
              Nenhuma ideia encontrada
            </p>
            <p className="mt-1 text-sm text-gray-500">
              Gere uma ideia para começar a desenvolver conteúdos neste projeto.
            </p>
          </div>
        ) : (
          ideas.map((idea) => {
            const isExpanded = expandedId === idea.id;
            const isUpdating = updatingId === idea.id;

            return (
              <article
                key={idea.id}
                className="overflow-hidden rounded-xl border border-white/10 bg-[#12151b]"
              >
                <div className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
                  <button
                    type="button"
                    onClick={() => toggleExpanded(idea.id)}
                    className="min-w-0 flex-1 text-left"
                  >
                    <p className="font-medium text-gray-200">
                      {idea.title}
                    </p>

                    <div className="mt-2 flex flex-wrap items-center gap-3 text-xs text-gray-500">
                      <span className="inline-flex items-center gap-1">
                        <Clock size={13} />
                        {idea.duration_minutes} minutos
                      </span>

                      <span
                        className={`rounded-full px-2 py-1 ${statusConfig[idea.status].className}`}
                      >
                        {statusConfig[idea.status].label}
                      </span>

                      <span>
                        {idea.generation_source === "research_based"
                          ? "Baseada em pesquisa"
                          : "Baseada no projeto"}
                      </span>
                    </div>
                  </button>

                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => toggleExpanded(idea.id)}
                      aria-label={
                        isExpanded ? "Recolher ideia" : "Expandir ideia"
                      }
                      className="rounded-lg p-2 text-gray-400 transition hover:bg-white/5 hover:text-white"
                    >
                      {isExpanded ? (
                        <ChevronUp size={18} />
                      ) : (
                        <ChevronDown size={18} />
                      )}
                    </button>

                    <button
                      type="button"
                      onClick={() => void handleDelete(idea.id)}
                      disabled={deletingId === idea.id}
                      aria-label="Excluir ideia"
                      className="rounded-lg p-2 text-gray-500 transition hover:bg-red-500/10 hover:text-red-400 disabled:opacity-50"
                    >
                      {deletingId === idea.id ? (
                        <Loader2 size={17} className="animate-spin" />
                      ) : (
                        <Trash2 size={17} />
                      )}
                    </button>
                  </div>
                </div>

                {isExpanded && (
                  <div className="space-y-5 border-t border-white/10 bg-[#0e1116] p-4">
                    <div>
                      <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-gray-500">
                        Descrição
                      </h3>
                      <p className="whitespace-pre-wrap text-sm leading-7 text-gray-300">
                        {idea.description}
                      </p>
                    </div>

                    <div>
                      <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-gray-500">
                        Justificativa editorial
                      </h3>
                      <p className="whitespace-pre-wrap text-sm leading-7 text-gray-300">
                        {idea.editorial_rationale}
                      </p>
                    </div>

                    <div>
                      <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-gray-500">
                        Estrutura do conteúdo
                      </h3>

                      <div className="space-y-3">
                        {idea.sections.map((section, index) => (
                          <div
                            key={`${idea.id}-${index}`}
                            className="rounded-lg border border-white/5 bg-[#12151b] p-3"
                          >
                            <p className="text-sm font-medium text-gray-200">
                              {index + 1}. {section.title}
                            </p>
                            <p className="mt-1 text-sm leading-6 text-gray-400">
                              {section.summary}
                            </p>
                          </div>
                        ))}
                      </div>
                    </div>

                    <div className="flex flex-col gap-3 border-t border-white/10 pt-4 sm:flex-row sm:items-center sm:justify-between">
                      <div className="flex items-center gap-2">
                        <label
                          htmlFor={`duration-${idea.id}`}
                          className="text-xs text-gray-500"
                        >
                          Duração:
                        </label>

                        <select
                          id={`duration-${idea.id}`}
                          value={idea.duration_minutes}
                          disabled={isUpdating}
                          onChange={(event) =>
                            void handleUpdateDuration(
                              idea,
                              Number(event.target.value) as IdeaDurationMinutes
                            )
                          }
                          className="rounded-lg border border-white/10 bg-[#12151b] px-2 py-1.5 text-xs text-gray-300 outline-none focus:border-amber-400/50 disabled:opacity-50"
                        >
                          <option value={10}>10 minutos</option>
                          <option value={30}>30 minutos</option>
                        </select>
                      </div>

                      <div className="flex flex-wrap items-center gap-2">
                        {idea.status !== "saved" && (
                          <button
                            type="button"
                            onClick={() =>
                              void handleUpdateStatus(idea.id, "saved")
                            }
                            disabled={isUpdating}
                            className="inline-flex items-center gap-1.5 rounded-lg border border-green-500/20 px-3 py-2 text-xs text-green-400 transition hover:bg-green-500/10 disabled:opacity-50"
                          >
                            {isUpdating ? (
                              <Loader2 size={14} className="animate-spin" />
                            ) : (
                              <Check size={14} />
                            )}
                            Salvar ideia
                          </button>
                        )}

                        {idea.status !== "discarded" && (
                          <button
                            type="button"
                            onClick={() =>
                              void handleUpdateStatus(idea.id, "discarded")
                            }
                            disabled={isUpdating}
                            className="inline-flex items-center gap-1.5 rounded-lg border border-white/10 px-3 py-2 text-xs text-gray-400 transition hover:bg-white/5 disabled:opacity-50"
                          >
                            <X size={14} />
                            Descartar
                          </button>
                        )}
                      </div>
                    </div>
                  </div>
                )}
              </article>
            );
          })
        )}
      </div>
    </section>
  );
}
