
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

import { researchService } from "@/services/research.service";
import type { Research, ResearchStatus } from "@/types/research";

interface ResearchSectionProps {
  projectId: number;
}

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

export default function ResearchSection({
  projectId,
}: ResearchSectionProps) {
  const [researches, setResearches] = useState<Research[]>([]);
  const [query, setQuery] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadResearches = useCallback(
    async (isActive: () => boolean = () => true) => {
      try {
        if (isActive()) {
          setError(null);
        }

        const data = await researchService.getByProject({
          project_id: projectId,
        });

        if (isActive()) {
          setResearches(data);
        }
      } catch {
        if (isActive()) {
          setError("Não foi possível carregar as pesquisas.");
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
        return loadResearches(() => active);
      }
    });

    return () => {
      active = false;
    };
  }, [loadResearches]);

  async function handleCreate(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const trimmedQuery = query.trim();

    if (!trimmedQuery) return;

    try {
      setIsSubmitting(true);
      setError(null);

      const createdResearch = await researchService.create({
        project_id: projectId,
        query: trimmedQuery,
      });

      setResearches((current) => [createdResearch, ...current]);
      setQuery("");
    } catch {
      setError("Não foi possível criar a pesquisa.");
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
      setError(null);

      await researchService.delete({
        research_id: researchId,
      });

      setResearches((current) =>
        current.filter((research) => research.id !== researchId)
      );
    } catch {
      setError("Não foi possível excluir a pesquisa.");
    } finally {
      setDeletingId(null);
    }
  }

  function toggleExpanded(researchId: number) {
    setExpandedId((current) =>
      current === researchId ? null : researchId
    );
  }

  return (
    <section className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-lg font-semibold text-white">
            Pesquisas
          </h2>
          <p className="mt-1 text-sm text-gray-400">
            Consulte informações e desenvolva sua base de conhecimento.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadResearches()}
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
        onSubmit={handleCreate}
        className="rounded-xl border border-white/10 bg-[#12151b] p-4"
      >
        <label
          htmlFor="research-query"
          className="mb-3 block text-sm font-medium text-gray-300"
        >
          Nova pesquisa
        </label>

        <div className="flex flex-col gap-3 sm:flex-row">
          <div className="relative flex-1">
            <Search
              size={17}
              className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500"
            />

            <input
              id="research-query"
              type="text"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="O que deseja pesquisar?"
              maxLength={500}
              className="w-full rounded-lg border border-white/10 bg-[#0c0e12] py-2.5 pl-10 pr-3 text-sm text-white outline-none transition placeholder:text-gray-600 focus:border-amber-400/50"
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
            Carregando pesquisas...
          </div>
        ) : researches.length === 0 ? (
          <div className="rounded-xl border border-dashed border-white/10 bg-[#12151b] px-4 py-12 text-center">
            <Search
              size={28}
              className="mx-auto mb-3 text-gray-600"
            />
            <p className="text-sm font-medium text-gray-300">
              Nenhuma pesquisa encontrada
            </p>
            <p className="mt-1 text-sm text-gray-500">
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
                className="overflow-hidden rounded-xl border border-white/10 bg-[#12151b]"
              >
                <div className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
                  <button
                    type="button"
                    onClick={() => toggleExpanded(research.id)}
                    className="min-w-0 flex-1 text-left"
                  >
                    <p className="font-medium text-gray-200">
                      {research.query}
                    </p>

                    <div className="mt-2 flex flex-wrap items-center gap-3 text-xs text-gray-500">
                      <span>
                        {new Date(research.created_at).toLocaleDateString(
                          "pt-BR"
                        )}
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
                        isExpanded ? "Recolher pesquisa" : "Expandir pesquisa"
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
                      onClick={() => handleDelete(research.id)}
                      disabled={deletingId === research.id}
                      aria-label="Excluir pesquisa"
                      className="rounded-lg p-2 text-gray-500 transition hover:bg-red-500/10 hover:text-red-400 disabled:opacity-50"
                    >
                      {deletingId === research.id ? (
                        <Loader2 size={17} className="animate-spin" />
                      ) : (
                        <Trash2 size={17} />
                      )}
                    </button>
                  </div>
                </div>

                {isExpanded && (
                  <div className="border-t border-white/10 bg-[#0e1116] p-4">
                    <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-gray-500">
                      Resultado
                    </h3>

                    {research.result ? (
                      <p className="whitespace-pre-wrap text-sm leading-7 text-gray-300">
                        {research.result}
                      </p>
                    ) : (
                      <p className="text-sm text-gray-500">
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
  );
}
