
"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Document, HeadingLevel, Packer, Paragraph, TextRun } from "docx";
import {
  AlertCircle,
  Check,
  ChevronDown,
  ChevronUp,
  Clapperboard,
  FileDown,
  Loader2,
  Plus,
  RefreshCw,
  Trash2,
  X,
} from "lucide-react";

import { ideaService } from "@/services/idea.service";
import { screenplayService } from "@/services/screenplay.service";

import type { Idea } from "@/types/idea";
import type {
  Screenplay,
  ScreenplayStatus,
} from "@/types/screenplay";

interface ScreenplaySectionProps {
  projectId: number;
}

const statusConfig: Record<
  ScreenplayStatus,
  { label: string; className: string }
> = {
  generated: {
    label: "Gerado",
    className: "bg-blue-400/10 text-blue-400",
  },
  saved: {
    label: "Salvo",
    className: "bg-green-400/10 text-green-400",
  },
  discarded: {
    label: "Descartado",
    className: "bg-red-400/10 text-red-400",
  },
};

export default function ScreenplaySection({
  projectId,
}: ScreenplaySectionProps) {
  const [ideas, setIdeas] = useState<Idea[]>([]);
  const [screenplays, setScreenplays] = useState<Screenplay[]>([]);

  const [selectedIdeaId, setSelectedIdeaId] = useState("");
  const [selectedSectionIndex, setSelectedSectionIndex] = useState("");

  const [isLoading, setIsLoading] = useState(true);
  const [isGenerating, setIsGenerating] = useState(false);
  const [updatingId, setUpdatingId] = useState<number | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [exportingIdeaId, setExportingIdeaId] = useState<number | null>(null);
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [sortMode, setSortMode] = useState<"recent" | "original">("recent");

  const [error, setError] = useState<string | null>(null);

  const sortedScreenplays = useMemo(() => {
    if (sortMode === "recent") {
      return screenplays;
    }

    // Mantém a ordem dos grupos de ideias conforme a ocorrência mais recente,
    // mas organiza as seções de cada ideia pela numeração original.
    const ideaOrder = new Map<number, number>();

    screenplays.forEach((screenplay) => {
      if (!ideaOrder.has(screenplay.idea_id)) {
        ideaOrder.set(screenplay.idea_id, ideaOrder.size);
      }
    });

    return [...screenplays].sort((a, b) => {
      const ideaDifference =
        (ideaOrder.get(a.idea_id) ?? 0) - (ideaOrder.get(b.idea_id) ?? 0);

      if (ideaDifference !== 0) {
        return ideaDifference;
      }

      const sectionDifference = a.section_index - b.section_index;

      if (sectionDifference !== 0) {
        return sectionDifference;
      }

      return (
        new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
      );
    });
  }, [screenplays, sortMode]);

  const selectedIdea = ideas.find(
    (idea) => idea.id === Number(selectedIdeaId)
  );

  const loadData = useCallback(
    async (isActive: () => boolean = () => true) => {
      try {
        if (isActive()) {
          setError(null);
        }

        const [ideasData, screenplaysData] = await Promise.all([
          ideaService.getByProject({ project_id: projectId }),
          screenplayService.getByProject({ project_id: projectId }),
        ]);

        if (isActive()) {
          setIdeas(ideasData);
          setScreenplays(screenplaysData);
        }
      } catch {
        if (isActive()) {
          setError("Não foi possível carregar os roteiros do projeto.");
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

    if (!selectedIdeaId || selectedSectionIndex === "") {
      setError("Selecione uma ideia e uma seção.");
      return;
    }

    try {
      setIsGenerating(true);
      setError(null);

      const screenplay = await screenplayService.generate({
        project_id: projectId,
        idea_id: Number(selectedIdeaId),
        section_index: Number(selectedSectionIndex),
      });

      setScreenplays((current) => [screenplay, ...current]);
      setExpandedId(screenplay.id);
    } catch {
      setError("Não foi possível gerar o roteiro.");
    } finally {
      setIsGenerating(false);
    }
  }

  async function handleUpdateStatus(
    screenplayId: number,
    status: ScreenplayStatus
  ) {
    try {
      setUpdatingId(screenplayId);
      setError(null);

      const updatedScreenplay = await screenplayService.update(
        { screenplay_id: screenplayId },
        { status }
      );

      setScreenplays((current) =>
        current.map((screenplay) =>
          screenplay.id === screenplayId
            ? updatedScreenplay
            : screenplay
        )
      );
    } catch {
      setError("Não foi possível atualizar o status do roteiro.");
    } finally {
      setUpdatingId(null);
    }
  }

  async function handleExportIdea(ideaId: number) {
    const idea = ideas.find((item) => item.id === ideaId);

    if (!idea) {
      setError("Não foi possível localizar a ideia deste roteiro.");
      return;
    }

    try {
      setExportingIdeaId(ideaId);
      setError(null);

      // Mantém somente a versão mais recente de cada capítulo.
      const latestBySection = new Map<number, Screenplay>();
      const ideaScreenplays = screenplays
        .filter((item) => item.idea_id === ideaId)
        .sort((a, b) => {
          const dateDifference =
            new Date(b.created_at).getTime() - new Date(a.created_at).getTime();

          return dateDifference !== 0 ? dateDifference : b.id - a.id;
        });

      for (const item of ideaScreenplays) {
        if (!latestBySection.has(item.section_index)) {
          latestBySection.set(item.section_index, item);
        }
      }

      const chapters = [...latestBySection.values()].sort(
        (a, b) => a.section_index - b.section_index
      );

      if (chapters.length === 0) {
        setError("Não há capítulos disponíveis para exportação.");
        return;
      }

      const children: Paragraph[] = [
        new Paragraph({
          text: idea.title,
          heading: HeadingLevel.TITLE,
          spacing: { after: 360 },
        }),
      ];

      for (const chapter of chapters) {
        children.push(
          new Paragraph({
            text: `Capítulo ${chapter.section_index + 1} — ${chapter.section_title}`,
            heading: HeadingLevel.HEADING_1,
            spacing: { before: 360, after: 200 },
          })
        );

        const blocks = [...(chapter.content?.blocks ?? [])].sort(
          (a, b) => a.index - b.index
        );

        for (const block of blocks) {
          children.push(
            new Paragraph({
              text: block.title,
              heading: HeadingLevel.HEADING_2,
              spacing: { before: 240, after: 120 },
            })
          );

          const narrationLines = (block.narration ?? "").split(/\r?\n/);
          const narrationRuns: TextRun[] = [];

          narrationLines.forEach((line, index) => {
            if (index > 0) {
              narrationRuns.push(new TextRun({ break: 1 }));
            }
            if (line) {
              narrationRuns.push(new TextRun({ text: line }));
            }
          });

          children.push(
            new Paragraph({
              children: narrationRuns,
              spacing: { after: 240 },
            })
          );
        }
      }

      const document = new Document({
        sections: [{ children }],
      });
      const blob = await Packer.toBlob(document);
      const url = URL.createObjectURL(blob);
      const link = window.document.createElement("a");
      const safeFileName = idea.title
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .replace(/[^a-zA-Z0-9-_ ]/g, "")
        .trim()
        .replace(/\s+/g, "-") || "roteiro";

      link.href = url;
      link.download = `${safeFileName}.docx`;
      window.document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch {
      setError("Não foi possível exportar o roteiro.");
    } finally {
      setExportingIdeaId(null);
    }
  }

  async function handleDelete(screenplayId: number) {
    const confirmed = window.confirm(
      "Deseja realmente excluir este roteiro?"
    );

    if (!confirmed) return;

    try {
      setDeletingId(screenplayId);
      setError(null);

      await screenplayService.delete({
        screenplay_id: screenplayId,
      });

      setScreenplays((current) =>
        current.filter((screenplay) => screenplay.id !== screenplayId)
      );

      if (expandedId === screenplayId) {
        setExpandedId(null);
      }
    } catch {
      setError("Não foi possível excluir o roteiro.");
    } finally {
      setDeletingId(null);
    }
  }

  function toggleExpanded(screenplayId: number) {
    setExpandedId((current) =>
      current === screenplayId ? null : screenplayId
    );
  }

  return (
    <section className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-lg font-semibold text-white">Roteiros</h2>
          <p className="mt-1 text-sm text-gray-400">
            Transforme as seções das ideias em roteiros estruturados.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-lg border border-white/10 p-1">
            <button
              type="button"
              onClick={() => setSortMode("recent")}
              aria-pressed={sortMode === "recent"}
              className={`rounded-md px-3 py-1.5 text-xs transition ${
                sortMode === "recent"
                  ? "bg-amber-500/15 text-amber-400"
                  : "text-gray-400 hover:bg-white/5 hover:text-gray-200"
              }`}
            >
              Mais recentes
            </button>
            <button
              type="button"
              onClick={() => setSortMode("original")}
              aria-pressed={sortMode === "original"}
              className={`rounded-md px-3 py-1.5 text-xs transition ${
                sortMode === "original"
                  ? "bg-amber-500/15 text-amber-400"
                  : "text-gray-400 hover:bg-white/5 hover:text-gray-200"
              }`}
            >
              Ordem do roteiro
            </button>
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
      </div>

      <form
        onSubmit={handleGenerate}
        className="space-y-4 rounded-xl border border-white/10 bg-[#12151b] p-4"
      >
        <div>
          <label
            htmlFor="screenplay-idea"
            className="mb-2 block text-sm font-medium text-gray-300"
          >
            Ideia
          </label>

          <select
            id="screenplay-idea"
            value={selectedIdeaId}
            onChange={(event) => {
              setSelectedIdeaId(event.target.value);
              setSelectedSectionIndex("");
            }}
            disabled={isLoading || ideas.length === 0}
            className="w-full rounded-lg border border-white/10 bg-[#0c0e12] px-3 py-2.5 text-sm text-gray-300 outline-none focus:border-amber-400/50 disabled:opacity-50"
          >
            <option value="">Selecione uma ideia</option>

            {ideas.map((idea) => (
              <option key={idea.id} value={idea.id}>
                {idea.title}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label
            htmlFor="screenplay-section"
            className="mb-2 block text-sm font-medium text-gray-300"
          >
            Seção
          </label>

          <select
            id="screenplay-section"
            value={selectedSectionIndex}
            onChange={(event) =>
              setSelectedSectionIndex(event.target.value)
            }
            disabled={!selectedIdea}
            className="w-full rounded-lg border border-white/10 bg-[#0c0e12] px-3 py-2.5 text-sm text-gray-300 outline-none focus:border-amber-400/50 disabled:opacity-50"
          >
            <option value="">Selecione uma seção</option>

            {selectedIdea?.sections.map((section, index) => (
              <option key={index} value={index}>
                {index + 1}. {section.title}
              </option>
            ))}
          </select>

          {selectedIdea &&
            selectedSectionIndex !== "" && (
              <p className="mt-2 text-xs leading-5 text-gray-500">
                {
                  selectedIdea.sections[Number(selectedSectionIndex)]
                    ?.summary
                }
              </p>
            )}
        </div>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={
              isGenerating ||
              !selectedIdeaId ||
              selectedSectionIndex === ""
            }
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-amber-500 px-4 py-2.5 text-sm font-medium text-black transition hover:bg-amber-400 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isGenerating ? (
              <Loader2 size={16} className="animate-spin" />
            ) : (
              <Plus size={16} />
            )}
            Gerar roteiro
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
            Carregando roteiros...
          </div>
        ) : screenplays.length === 0 ? (
          <div className="rounded-xl border border-dashed border-white/10 bg-[#12151b] px-4 py-12 text-center">
            <Clapperboard
              size={28}
              className="mx-auto mb-3 text-gray-600"
            />
            <p className="text-sm font-medium text-gray-300">
              Nenhum roteiro encontrado
            </p>
            <p className="mt-1 text-sm text-gray-500">
              Selecione uma ideia e uma seção para gerar seu primeiro roteiro.
            </p>
          </div>
        ) : (
          sortedScreenplays.map((screenplay, screenplayPosition) => {
            const isFirstScreenplayForIdea =
              sortedScreenplays.findIndex(
                (item) => item.idea_id === screenplay.idea_id
              ) === screenplayPosition;
            const isExpanded = expandedId === screenplay.id;
            const isUpdating = updatingId === screenplay.id;
            const status = statusConfig[screenplay.status];

            return (
              <article
                key={screenplay.id}
                className="overflow-hidden rounded-xl border border-white/10 bg-[#12151b]"
              >
                <div className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
                  <button
                    type="button"
                    onClick={() => toggleExpanded(screenplay.id)}
                    className="min-w-0 flex-1 text-left"
                  >
                    <p className="font-medium text-gray-200">
                      {screenplay.title}
                    </p>

                    <p className="mt-1 text-xs text-gray-500">
                      {screenplay.section_title}
                    </p>

                    <div className="mt-2 flex flex-wrap items-center gap-3 text-xs text-gray-500">
                      <span className="inline-flex items-center gap-1">
                        <Clapperboard size={13} />
                        {screenplay.content.blocks.length} blocos
                      </span>

                      <span
                        className={`rounded-full px-2 py-1 ${status.className}`}
                      >
                        {status.label}
                      </span>

                      <span>
                        {new Date(screenplay.created_at).toLocaleDateString(
                          "pt-BR"
                        )}
                      </span>
                    </div>
                  </button>

                  <div className="flex items-center gap-2">
                    {isFirstScreenplayForIdea && (
                      <button
                        type="button"
                        onClick={() => void handleExportIdea(screenplay.idea_id)}
                        disabled={exportingIdeaId === screenplay.idea_id}
                        aria-label="Exportar roteiro completo em DOCX"
                        title="Exportar roteiro completo em DOCX"
                        className="inline-flex items-center gap-1.5 rounded-lg border border-white/10 px-2.5 py-2 text-xs text-gray-300 transition hover:bg-white/5 hover:text-white disabled:opacity-50"
                      >
                        {exportingIdeaId === screenplay.idea_id ? (
                          <Loader2 size={15} className="animate-spin" />
                        ) : (
                          <FileDown size={15} />
                        )}
                        <span className="hidden sm:inline">Exportar DOCX</span>
                      </button>
                    )}

                    <button
                      type="button"
                      onClick={() => toggleExpanded(screenplay.id)}
                      aria-label={
                        isExpanded ? "Recolher roteiro" : "Expandir roteiro"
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
                      onClick={() => void handleDelete(screenplay.id)}
                      disabled={deletingId === screenplay.id}
                      aria-label="Excluir roteiro"
                      className="rounded-lg p-2 text-gray-500 transition hover:bg-red-500/10 hover:text-red-400 disabled:opacity-50"
                    >
                      {deletingId === screenplay.id ? (
                        <Loader2 size={17} className="animate-spin" />
                      ) : (
                        <Trash2 size={17} />
                      )}
                    </button>
                  </div>
                </div>

                {isExpanded && (
                  <div className="space-y-5 border-t border-white/10 bg-[#0e1116] p-4">
                    <div className="flex items-center justify-between">
                      <h3 className="text-xs font-semibold uppercase tracking-wider text-gray-500">
                        Conteúdo do roteiro
                      </h3>

                      <span className="text-xs text-gray-500">
                        {screenplay.content.blocks.length} blocos
                      </span>
                    </div>

                    {screenplay.content.blocks.map((block) => (
                      <div
                        key={block.index}
                        className="space-y-3 rounded-lg border border-white/5 bg-[#12151b] p-4"
                      >
                        <div className="flex items-center gap-2">
                          <span className="flex h-6 w-6 items-center justify-center rounded-md bg-amber-400/10 text-xs font-semibold text-amber-400">
                            {block.index + 1}
                          </span>

                          <h4 className="text-sm font-medium text-gray-200">
                            {block.title}
                          </h4>
                        </div>

                        <div>
                          <p className="mb-1 text-xs font-medium uppercase tracking-wider text-gray-500">
                            Narração
                          </p>
                          <p className="whitespace-pre-wrap text-sm leading-7 text-gray-300">
                            {block.narration}
                          </p>
                        </div>

                        <div>
                          <p className="mb-1 text-xs font-medium uppercase tracking-wider text-gray-500">
                            Direção visual
                          </p>
                          <p className="whitespace-pre-wrap text-sm leading-7 text-gray-400">
                            {block.visual_direction}
                          </p>
                        </div>
                      </div>
                    ))}

                    <div className="flex flex-wrap items-center justify-end gap-2 border-t border-white/10 pt-4">
                      {screenplay.status !== "saved" && (
                        <button
                          type="button"
                          onClick={() =>
                            void handleUpdateStatus(screenplay.id, "saved")
                          }
                          disabled={isUpdating}
                          className="inline-flex items-center gap-1.5 rounded-lg border border-green-500/20 px-3 py-2 text-xs text-green-400 transition hover:bg-green-500/10 disabled:opacity-50"
                        >
                          {isUpdating ? (
                            <Loader2 size={14} className="animate-spin" />
                          ) : (
                            <Check size={14} />
                          )}
                          Salvar roteiro
                        </button>
                      )}

                      {screenplay.status !== "discarded" && (
                        <button
                          type="button"
                          onClick={() =>
                            void handleUpdateStatus(
                              screenplay.id,
                              "discarded"
                            )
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
                )}
              </article>
            );
          })
        )}
      </div>
    </section>
  );
}
