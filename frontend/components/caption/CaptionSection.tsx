
"use client";

import { useCallback, useEffect, useState } from "react";
import {
    AlertCircle,
    CheckCircle2,
    Clock3,
    Download,
    Loader2,
    RefreshCw,
    Subtitles,
} from "lucide-react";

import { getApiErrorMessage } from "@/services/api";
import { screenplayService } from "@/services/screenplay.service";
import { voiceService } from "@/services/voice.service";
import { captionService } from "@/services/caption.service";

import type { Screenplay } from "@/types/screenplay";
import type { VoiceGeneration } from "@/types/voice";
import type { CaptionGeneration } from "@/types/caption";

interface CaptionSectionProps {
    projectId: number;
}

function getLatestVoiceGeneration(
    generations: VoiceGeneration[],
    blockIndex: number
): VoiceGeneration | undefined {
    return generations
        .filter(
            (generation) =>
                generation.block_index === blockIndex &&
                generation.status === "completed"
        )
        .sort(
            (a, b) =>
                new Date(b.created_at).getTime() -
                new Date(a.created_at).getTime()
        )[0];
}

function getLatestCaptionGeneration(
    generations: CaptionGeneration[],
    voiceGenerationId: number
): CaptionGeneration | undefined {
    return generations
        .filter(
            (generation) =>
                generation.voice_generation_id === voiceGenerationId
        )
        .sort(
            (a, b) =>
                new Date(b.created_at).getTime() -
                new Date(a.created_at).getTime()
        )[0];
}

function getStatusLabel(status: CaptionGeneration["status"]) {
    const labels: Record<CaptionGeneration["status"], string> = {
        queued: "Na fila",
        processing: "Processando",
        completed: "Concluído",
        failed: "Falhou",
    };

    return labels[status];
}

function formatTimestamp(value: number): string {
    const minutes = Math.floor(value / 60);
    const seconds = (value % 60).toFixed(2);

    return `${String(minutes).padStart(2, "0")}:${String(
        Number(seconds).toFixed(2)
    ).padStart(5, "0")}`;
}

export default function CaptionSection({
    projectId,
}: CaptionSectionProps) {
    const [screenplays, setScreenplays] = useState<Screenplay[]>([]);
    const [selectedScreenplayId, setSelectedScreenplayId] = useState("");

    const [voiceGenerations, setVoiceGenerations] = useState<
        VoiceGeneration[]
    >([]);

    const [captionGenerations, setCaptionGenerations] = useState<
        CaptionGeneration[]
    >([]);

    const [isLoadingScreenplays, setIsLoadingScreenplays] = useState(true);
    const [isLoadingGenerations, setIsLoadingGenerations] = useState(false);
    const [isExporting, setIsExporting] = useState(false);

    const [generatingVoiceId, setGeneratingVoiceId] = useState<number | null>(
        null
    );

    const [expandedVoiceId, setExpandedVoiceId] = useState<number | null>(
        null
    );

    const [error, setError] = useState("");

    const selectedScreenplay = screenplays.find(
        (screenplay) => screenplay.id === Number(selectedScreenplayId)
    );

    const loadGenerations = useCallback(async () => {
        if (!selectedScreenplayId) {
            setVoiceGenerations([]);
            setCaptionGenerations([]);
            return;
        }

        setIsLoadingGenerations(true);
        setError("");

        try {
            const voiceResponse = await voiceService.getByScreenplay({
                screenplay_id: Number(selectedScreenplayId),
            });

            setVoiceGenerations(voiceResponse.generations);

            const completedVoices = selectedScreenplay?.content.blocks
                .map((block) =>
                    getLatestVoiceGeneration(
                        voiceResponse.generations,
                        block.index
                    )
                )
                .filter(
                    (generation): generation is VoiceGeneration =>
                        generation !== undefined
                ) ?? [];

            const captionResponses = await Promise.allSettled(
                completedVoices.map((generation) =>
                    captionService.getByVoiceGeneration({
                        voice_generation_id: generation.id,
                    })
                )
            );

            const allCaptions = captionResponses.flatMap((result) =>
                result.status === "fulfilled"
                    ? result.value.generations
                    : []
            );

            setCaptionGenerations(allCaptions);
        } catch (err) {
            setError(
                getApiErrorMessage(err, "Não foi possível carregar as gerações.")
            );
        } finally {
            setIsLoadingGenerations(false);
        }
    }, [selectedScreenplayId, selectedScreenplay]);

    useEffect(() => {
        let active = true;

        Promise.resolve()
            .then(() => screenplayService.getByProject({ project_id: projectId }))
            .then((data) => {
                if (!active) return;

                setScreenplays(data);
                setSelectedScreenplayId((current) => {
                    if (data.some((screenplay) => String(screenplay.id) === current)) {
                        return current;
                    }

                    return data.length > 0 ? String(data[0].id) : "";
                });
            })
            .catch((err) => {
                if (active) {
                    setError(
                        getApiErrorMessage(err, "Não foi possível carregar os roteiros.")
                    );
                }
            })
            .finally(() => {
                if (active) setIsLoadingScreenplays(false);
            });

        return () => {
            active = false;
        };
    }, [projectId]);

    useEffect(() => {
        let active = true;

        if (!selectedScreenplayId || !selectedScreenplay) {
            return;
        }

        Promise.resolve()
            .then(async () => {
                if (!active) return;

                setIsLoadingGenerations(true);

                const voiceResponse = await voiceService.getByScreenplay({
                    screenplay_id: Number(selectedScreenplayId),
                });

                const completedVoices = selectedScreenplay.content.blocks
                    .map((block) =>
                        getLatestVoiceGeneration(
                            voiceResponse.generations,
                            block.index
                        )
                    )
                    .filter(
                        (generation): generation is VoiceGeneration =>
                            generation !== undefined
                    );

                const captionResponses = await Promise.allSettled(
                    completedVoices.map((generation) =>
                        captionService.getByVoiceGeneration({
                            voice_generation_id: generation.id,
                        })
                    )
                );

                if (!active) return;

                setVoiceGenerations(voiceResponse.generations);

                setCaptionGenerations(
                    captionResponses.flatMap((result) =>
                        result.status === "fulfilled"
                            ? result.value.generations
                            : []
                    )
                );
            })
            .catch((err) => {
                if (active) {
                    setError(
                        getApiErrorMessage(
                            err,
                            "Não foi possível carregar as gerações."
                        )
                    );
                }
            })
            .finally(() => {
                if (active) setIsLoadingGenerations(false);
            });

        return () => {
            active = false;
        };
    }, [selectedScreenplayId, selectedScreenplay]);

    const handleGenerate = async (voiceGenerationId: number) => {
        setGeneratingVoiceId(voiceGenerationId);
        setError("");

        try {
            const generation = await captionService.generate({
                voice_generation_id: voiceGenerationId,
            });

            setCaptionGenerations((current) => [
                ...current.filter((item) => item.id !== generation.id),
                generation,
            ]);
        } catch (err) {
            setError(
                getApiErrorMessage(err, "Não foi possível gerar as legendas.")
            );
        } finally {
            setGeneratingVoiceId(null);
        }
    };

    const handleRefresh = async () => {
        await loadGenerations();
    };

    const handleExport = async () => {
        if (!selectedScreenplay || isExporting) return;

        try {
            setIsExporting(true);
            setError("");

            const blob = await captionService.exportByScreenplay(
                selectedScreenplay.id
            );
            const url = window.URL.createObjectURL(blob);
            const link = document.createElement("a");

            link.href = url;
            link.download = `screenplay-${selectedScreenplay.id}-captions.zip`;
            document.body.appendChild(link);
            link.click();
            link.remove();

            window.setTimeout(() => window.URL.revokeObjectURL(url), 1000);
        } catch (err) {
            const status =
                typeof err === "object" && err !== null && "response" in err
                    ? (err as { response?: { status?: number } }).response?.status
                    : undefined;

            if (status === 409) {
                setError("Não existem captions concluídas para exportar neste roteiro.");
            } else if (status === 404) {
                setError("O roteiro não foi encontrado ou não está acessível.");
            } else {
                setError(
                    getApiErrorMessage(err, "Não foi possível exportar as captions.")
                );
            }
        } finally {
            setIsExporting(false);
        }
    };

    if (isLoadingScreenplays) {
        return (
            <div className="flex items-center gap-2 text-sm text-zinc-400">
                <Loader2 className="h-4 w-4 animate-spin" />
                Carregando roteiros...
            </div>
        );
    }

    return (
        <div className="space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-4">
                <div>
                    <h2 className="text-lg font-semibold text-white">
                        Geração de legendas
                    </h2>
                    <p className="mt-1 text-sm text-zinc-400">
                        Gere e gerencie legendas a partir das narrações dos seus roteiros.
                    </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                    <button
                        type="button"
                        onClick={handleExport}
                        disabled={
                            isExporting ||
                            isLoadingGenerations ||
                            !selectedScreenplayId
                        }
                        className="flex items-center gap-2 rounded-lg border border-zinc-700 px-3 py-2 text-sm text-zinc-300 transition hover:bg-zinc-800 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                        {isExporting ? (
                            <Loader2 className="h-4 w-4 animate-spin" />
                        ) : (
                            <Download className="h-4 w-4" />
                        )}
                        {isExporting ? "Exportando..." : "Exportar captions"}
                    </button>

                    <button
                        type="button"
                        onClick={handleRefresh}
                        disabled={isLoadingGenerations || isExporting || !selectedScreenplayId}
                        className="flex items-center gap-2 rounded-lg border border-zinc-700 px-3 py-2 text-sm text-zinc-300 transition hover:bg-zinc-800 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                        <RefreshCw
                            className={`h-4 w-4 ${isLoadingGenerations ? "animate-spin" : ""
                                }`}
                        />
                        Atualizar
                    </button>
                </div>
            </div>

            <section className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-5">
                <label
                    htmlFor="caption-screenplay"
                    className="mb-2 block text-sm font-medium text-zinc-300"
                >
                    Roteiro selecionado
                </label>

                {screenplays.length === 0 ? (
                    <p className="text-sm text-zinc-400">
                        Nenhum roteiro encontrado neste projeto.
                    </p>
                ) : (
                    <select
                        id="caption-screenplay"
                        value={selectedScreenplayId}
                        disabled={isExporting}
                        onChange={(event) => {
                            setSelectedScreenplayId(event.target.value);
                            setExpandedVoiceId(null);
                            setError("");
                        }}
                        className="w-full max-w-md rounded-lg border border-zinc-700 bg-zinc-950 px-4 py-3 text-sm text-white outline-none transition focus:border-amber-500 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                        {screenplays.map((screenplay) => (
                            <option key={screenplay.id} value={screenplay.id}>
                                {screenplay.title}
                            </option>
                        ))}
                    </select>
                )}
            </section>

            {error && (
                <div className="flex items-start gap-2 rounded-lg border border-red-900/50 bg-red-950/30 p-4 text-sm text-red-400">
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                    {error}
                </div>
            )}

            {selectedScreenplay && (
                <section className="space-y-4">
                    <div>
                        <h3 className="text-base font-semibold text-white">
                            {selectedScreenplay.title}
                        </h3>
                        <p className="mt-1 text-sm text-zinc-400">
                            Blocos de narração e suas respectivas legendas.
                        </p>
                    </div>

                    {isLoadingGenerations ? (
                        <div className="flex items-center gap-2 text-sm text-zinc-400">
                            <Loader2 className="h-4 w-4 animate-spin" />
                            Carregando gerações...
                        </div>
                    ) : selectedScreenplay.content.blocks.length === 0 ? (
                        <p className="text-sm text-zinc-400">
                            Este roteiro não possui blocos de narração.
                        </p>
                    ) : (
                        <div className="space-y-4">
                            {selectedScreenplay.content.blocks.map((block) => {
                                const voiceGeneration = getLatestVoiceGeneration(
                                    voiceGenerations,
                                    block.index
                                );

                                if (!voiceGeneration) {
                                    return (
                                        <div
                                            key={block.index}
                                            className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-5"
                                        >
                                            <h4 className="font-medium text-white">
                                                Bloco {block.index + 1}: {block.title}
                                            </h4>
                                            <p className="mt-2 text-sm text-zinc-400">
                                                É necessário concluir a geração de áudio deste bloco
                                                antes de gerar legendas.
                                            </p>
                                        </div>
                                    );
                                }

                                const captionGeneration = getLatestCaptionGeneration(
                                    captionGenerations,
                                    voiceGeneration.id
                                );

                                const isExpanded =
                                    expandedVoiceId === voiceGeneration.id;

                                const isGenerating =
                                    generatingVoiceId === voiceGeneration.id;

                                return (
                                    <article
                                        key={block.index}
                                        className="overflow-hidden rounded-xl border border-zinc-800 bg-zinc-900/40"
                                    >
                                        <div className="space-y-4 p-5">
                                            <div className="flex flex-wrap items-start justify-between gap-3">
                                                <div>
                                                    <h4 className="font-medium text-white">
                                                        Bloco {block.index + 1}: {block.title}
                                                    </h4>
                                                    <p className="mt-2 line-clamp-3 text-sm text-zinc-400">
                                                        {block.narration}
                                                    </p>
                                                </div>

                                                {captionGeneration && (
                                                    <span
                                                        className={`flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs ${captionGeneration.status === "completed"
                                                            ? "bg-green-950/40 text-green-400"
                                                            : captionGeneration.status === "failed"
                                                                ? "bg-red-950/40 text-red-400"
                                                                : "bg-amber-950/40 text-amber-400"
                                                            }`}
                                                    >
                                                        {captionGeneration.status === "completed" ? (
                                                            <CheckCircle2 className="h-3.5 w-3.5" />
                                                        ) : (
                                                            <Clock3 className="h-3.5 w-3.5" />
                                                        )}
                                                        {getStatusLabel(captionGeneration.status)}
                                                    </span>
                                                )}
                                            </div>

                                            <div className="flex flex-wrap items-center gap-3">
                                                <button
                                                    type="button"
                                                    onClick={() => handleGenerate(voiceGeneration.id)}
                                                    disabled={isGenerating}
                                                    className="flex items-center gap-2 rounded-lg bg-amber-500 px-4 py-2 text-sm font-medium text-black transition hover:bg-amber-400 disabled:cursor-not-allowed disabled:opacity-50"
                                                >
                                                    {isGenerating ? (
                                                        <Loader2 className="h-4 w-4 animate-spin" />
                                                    ) : (
                                                        <Subtitles className="h-4 w-4" />
                                                    )}
                                                    {captionGeneration ? "Gerar novamente" : "Gerar legendas"}
                                                </button>

                                                {captionGeneration?.status === "completed" && (
                                                    <button
                                                        type="button"
                                                        onClick={() =>
                                                            setExpandedVoiceId(
                                                                isExpanded ? null : voiceGeneration.id
                                                            )
                                                        }
                                                        className="rounded-lg border border-zinc-700 px-4 py-2 text-sm text-zinc-300 transition hover:bg-zinc-800"
                                                    >
                                                        {isExpanded ? "Ocultar legendas" : "Visualizar legendas"}
                                                    </button>
                                                )}
                                            </div>

                                            {captionGeneration?.error_message && (
                                                <p className="text-sm text-red-400">
                                                    {captionGeneration.error_message}
                                                </p>
                                            )}
                                        </div>

                                        {isExpanded &&
                                            captionGeneration?.status === "completed" && (
                                                <div className="border-t border-zinc-800 p-5">
                                                    <h5 className="mb-4 text-sm font-medium text-zinc-300">
                                                        Segmentos de legenda
                                                    </h5>

                                                    {captionGeneration.segments.length === 0 ? (
                                                        <p className="text-sm text-zinc-400">
                                                            Nenhum segmento foi retornado.
                                                        </p>
                                                    ) : (
                                                        <div className="space-y-3">
                                                            {captionGeneration.segments.map((segment) => (
                                                                <div
                                                                    key={segment.index}
                                                                    className="flex gap-4 rounded-lg bg-zinc-950/70 p-3"
                                                                >
                                                                    <span className="shrink-0 font-mono text-xs text-amber-400">
                                                                        {formatTimestamp(segment.start)} –{" "}
                                                                        {formatTimestamp(segment.end)}
                                                                    </span>

                                                                    <p className="text-sm text-zinc-200">
                                                                        {segment.text}
                                                                    </p>
                                                                </div>
                                                            ))}
                                                        </div>
                                                    )}
                                                </div>
                                            )}
                                    </article>
                                );
                            })}
                        </div>
                    )}
                </section>
            )}
        </div>
    );
}
