
"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import axios from "axios";

import {
    AlertCircle,
    AudioLines,
    CheckCircle2,
    Clock,
    Download,
    Loader2,
    Play,
    RefreshCw,
    Volume2,
} from "lucide-react";

import { getApiErrorMessage } from "@/services/api";
import { screenplayService } from "@/services/screenplay.service";
import { voiceService } from "@/services/voice.service";

import type { Screenplay } from "@/types/screenplay";
import {
    VOICE_DEFAULTS,
    VOICE_LANGUAGES,
} from "@/types/voice";
import type {
    VoiceGeneration,
    VoiceGenerationStatus,
    VoiceLanguage,
} from "@/types/voice";

interface VoiceSectionProps {
    projectId: number;
}

const statusConfig: Record<
    VoiceGenerationStatus,
    { label: string; className: string }
> = {
    queued: {
        label: "Na fila",
        className: "bg-yellow-400/10 text-yellow-400",
    },
    processing: {
        label: "Processando",
        className: "bg-blue-400/10 text-blue-400",
    },
    completed: {
        label: "Concluído",
        className: "bg-green-400/10 text-green-400",
    },
    failed: {
        label: "Falhou",
        className: "bg-red-400/10 text-red-400",
    },
    cancelled: {
        label: "Cancelado",
        className: "bg-gray-400/10 text-gray-400",
    },
};

export default function VoiceSection({ projectId }: VoiceSectionProps) {
    const [screenplays, setScreenplays] = useState<Screenplay[]>([]);
    const [selectedScreenplayId, setSelectedScreenplayId] = useState("");

    const [generations, setGenerations] = useState<VoiceGeneration[]>([]);

    const [voiceId, setVoiceId] = useState<string>(VOICE_DEFAULTS.voiceId);
    const [language, setLanguage] = useState<VoiceLanguage>(
        VOICE_DEFAULTS.language
    );

    const [isLoadingScreenplays, setIsLoadingScreenplays] = useState(true);
    const [isLoadingGenerations, setIsLoadingGenerations] = useState(false);
    const [generatingBlockIndex, setGeneratingBlockIndex] = useState<
        number | null
    >(null);

    const [error, setError] = useState<string | null>(null);

    const audioUrlsRef = useRef<Record<number, string>>({});
    const [audioUrls, setAudioUrls] = useState<Record<number, string>>({});
    const [loadingAudioId, setLoadingAudioId] = useState<number | null>(null);

    const [isExporting, setIsExporting] = useState(false);

    const selectedScreenplay = screenplays.find(
        (screenplay) => screenplay.id === Number(selectedScreenplayId)
    );

    const loadScreenplays = useCallback(
        async (isActive: () => boolean = () => true) => {
            try {
                setError(null);

                const data = await screenplayService.getByProject({
                    project_id: projectId,
                });

                if (isActive()) {
                    setScreenplays(data);

                    setSelectedScreenplayId((current) => {
                        if (data.some((screenplay) => String(screenplay.id) === current)) {
                            return current;
                        }

                        return data.length > 0 ? String(data[0].id) : "";
                    });
                }
            } catch (error) {
                if (isActive()) {
                    setError(
                        getApiErrorMessage(
                            error,
                            "Não foi possível carregar os roteiros do projeto."
                        )
                    );
                }
            } finally {
                if (isActive()) {
                    setIsLoadingScreenplays(false);
                }
            }
        },
        [projectId]
    );

    const loadGenerations = useCallback(
        async (isActive: () => boolean = () => true) => {
            if (!selectedScreenplayId) {
                if (isActive()) {
                    setGenerations([]);
                    setIsLoadingGenerations(false);
                }
                return;
            }

            try {
                if (isActive()) {
                    setIsLoadingGenerations(true);
                    setError(null);
                }

                const data = await voiceService.getByScreenplay({
                    screenplay_id: Number(selectedScreenplayId),
                });

                if (isActive()) {
                    setGenerations(data.generations);
                }
            } catch (error) {
                if (isActive()) {
                    setError(
                        getApiErrorMessage(
                            error,
                            "Não foi possível carregar as gerações de áudio."
                        )
                    );
                }
            } finally {
                if (isActive()) {
                    setIsLoadingGenerations(false);
                }
            }
        },
        [selectedScreenplayId]
    );

    useEffect(() => {
        let active = true;

        void Promise.resolve().then(() => {
            if (active) {
                return loadScreenplays(() => active);
            }
        });

        return () => {
            active = false;
        };
    }, [loadScreenplays]);

    useEffect(() => {
        let active = true;

        void Promise.resolve().then(() => {
            if (active) {
                return loadGenerations(() => active);
            }
        });

        return () => {
            active = false;
        };
    }, [loadGenerations]);

    useEffect(() => {
        const audioUrls = audioUrlsRef.current;

        return () => {
            Object.values(audioUrls).forEach((url) => {
                URL.revokeObjectURL(url);
            });
        };
    }, []);

    async function handleExport() {
        if (!selectedScreenplay || isExporting) return;

        try {
            setIsExporting(true);
            setError(null);

            const blob = await voiceService.exportByScreenplay({
                screenplay_id: selectedScreenplay.id,
            });

            const url = URL.createObjectURL(blob);
            const link = document.createElement("a");

            link.href = url;
            link.download = `screenplay-${selectedScreenplay.id}-voice.zip`;

            document.body.appendChild(link);
            link.click();
            link.remove();

            window.setTimeout(() => {
                URL.revokeObjectURL(url);
            }, 1000);
        } catch (error) {
            if (axios.isAxiosError(error)) {
                const status = error.response?.status;

                if (status === 409) {
                    setError(
                        "Não existem áudios concluídos para exportar neste roteiro."
                    );
                    return;
                }

                if (status === 404) {
                    setError(
                        "Um ou mais arquivos de áudio não foram encontrados. Verifique as gerações concluídas."
                    );
                    return;
                }
            }

            setError(
                getApiErrorMessage(
                    error,
                    "Não foi possível exportar as narrações."
                )
            );
        } finally {
            setIsExporting(false);
        }
    }

    async function handleGenerate(blockIndex: number) {
        if (!selectedScreenplay) return;

        if (!voiceId.trim()) {
            setError("Informe o identificador da voz.");
            return;
        }

        try {
            setGeneratingBlockIndex(blockIndex);
            setError(null);

            const generation = await voiceService.generate({
                screenplay_id: selectedScreenplay.id,
                block_index: blockIndex,
                voice_id: voiceId.trim(),
                language,
            });

            setGenerations((current) => [
                generation,
                ...current.filter((item) => item.id !== generation.id),
            ]);
        } catch (error) {
            setError(
                getApiErrorMessage(error, "Não foi possível gerar o áudio.")
            );
        } finally {
            setGeneratingBlockIndex(null);
        }
    }

    async function handleLoadAudio(generationId: number) {
        try {
            setLoadingAudioId(generationId);
            setError(null);

            const blob = await voiceService.getAudio({
                generation_id: generationId,
            });

            const previousUrl = audioUrlsRef.current[generationId];

            if (previousUrl) {
                URL.revokeObjectURL(previousUrl);
            }

            const url = URL.createObjectURL(blob);

            audioUrlsRef.current[generationId] = url;

            setAudioUrls((current) => ({
                ...current,
                [generationId]: url,
            }));
        } catch (error) {
            setError(
                getApiErrorMessage(error, "Não foi possível carregar o áudio.")
            );
        } finally {
            setLoadingAudioId(null);
        }
    }

    function getLatestGeneration(blockIndex: number) {
        return generations
            .filter((generation) => generation.block_index === blockIndex)
            .sort(
                (a, b) =>
                    new Date(b.created_at).getTime() -
                    new Date(a.created_at).getTime()
            )[0];
    }

    const completedCount = selectedScreenplay
        ? selectedScreenplay.content.blocks.filter(
            (block) => getLatestGeneration(block.index)?.status === "completed"
        ).length
        : 0;

    return (
        <section className="space-y-5">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <div>
                    <h2 className="text-lg font-semibold text-white">Voice</h2>
                    <p className="mt-1 text-sm text-gray-400">
                        Transforme as narrações dos seus roteiros em áudio.
                    </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                    <button
                        type="button"
                        onClick={() => void handleExport()}
                        disabled={
                            isExporting ||
                            !selectedScreenplay ||
                            isLoadingGenerations
                        }
                        className="inline-flex items-center justify-center gap-2 rounded-lg border border-amber-500/20 bg-amber-500/10 px-3 py-2 text-sm text-amber-400 transition hover:bg-amber-500/20 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                        {isExporting ? (
                            <Loader2 size={15} className="animate-spin" />
                        ) : (
                            <Download size={15} />
                        )}

                        {isExporting ? "Exportando..." : "Exportar narrações"}
                    </button>

                    <button
                        type="button"
                        onClick={() => {
                            void loadScreenplays();
                            void loadGenerations();
                        }}
                        disabled={isLoadingScreenplays || isLoadingGenerations}
                        className="inline-flex items-center justify-center gap-2 rounded-lg border border-white/10 px-3 py-2 text-sm text-gray-300 transition hover:bg-white/5 disabled:opacity-50"
                    >
                        <RefreshCw
                            size={15}
                            className={
                                isLoadingScreenplays || isLoadingGenerations
                                    ? "animate-spin"
                                    : ""
                            }
                        />
                        Atualizar
                    </button>
                </div>
            </div>

            <div className="rounded-xl border border-white/10 bg-[#12151b] p-4">
                <label
                    htmlFor="voice-screenplay"
                    className="mb-2 block text-sm font-medium text-gray-300"
                >
                    Roteiro
                </label>

                {isLoadingScreenplays ? (
                    <p className="text-sm text-gray-400">Carregando roteiros...</p>
                ) : screenplays.length === 0 ? (
                    <p className="text-sm text-gray-400">
                        Nenhum roteiro disponível neste projeto.
                    </p>
                ) : (
                    <select
                        id="voice-screenplay"
                        value={selectedScreenplayId}
                        disabled={isExporting}
                        onChange={(event) => {
                            setSelectedScreenplayId(event.target.value);
                            setGenerations([]);
                            setError(null);
                        }}
                        className="w-full rounded-lg border border-white/10 bg-[#0c0e12] px-3 py-2 text-sm text-white outline-none focus:border-blue-500 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                        {screenplays.map((screenplay) => (
                            <option key={screenplay.id} value={String(screenplay.id)}>
                                {screenplay.title} — {screenplay.section_title}
                            </option>
                        ))}
                    </select>
                )}
            </div>

            {selectedScreenplay && (
                <>
                    <div className="rounded-xl border border-white/10 bg-[#12151b] p-4">
                        <div className="mb-4">
                            <h3 className="font-semibold text-gray-200">
                                Configuração de voz
                            </h3>
                            <p className="mt-1 text-xs text-gray-500">
                                Os mesmos parâmetros serão utilizados em todos os blocos.
                            </p>
                        </div>

                        <div className="grid gap-4 sm:grid-cols-2">
                            <div>
                                <label
                                    htmlFor="voice-provider"
                                    className="mb-2 block text-sm text-gray-300"
                                >
                                    Provedor
                                </label>
                                <input
                                    id="voice-provider"
                                    value={VOICE_DEFAULTS.provider}
                                    disabled
                                    className="w-full cursor-not-allowed rounded-lg border border-white/10 bg-[#0c0e12] px-3 py-2 text-sm text-gray-500"
                                />
                            </div>

                            <div>
                                <label
                                    htmlFor="voice-model"
                                    className="mb-2 block text-sm text-gray-300"
                                >
                                    Modelo
                                </label>
                                <input
                                    id="voice-model"
                                    value={VOICE_DEFAULTS.model}
                                    disabled
                                    className="w-full cursor-not-allowed rounded-lg border border-white/10 bg-[#0c0e12] px-3 py-2 text-sm text-gray-500"
                                />
                            </div>

                            <div>
                                <label
                                    htmlFor="voice-id"
                                    className="mb-2 block text-sm text-gray-300"
                                >
                                    Identificador da voz
                                </label>
                                <input
                                    id="voice-id"
                                    value={voiceId}
                                    onChange={(event) => setVoiceId(event.target.value)}
                                    placeholder="Ex.: Ryan"
                                    className="w-full rounded-lg border border-white/10 bg-[#0c0e12] px-3 py-2 text-sm text-white outline-none focus:border-blue-500"
                                />
                                <p className="mt-1 text-xs text-gray-500">
                                    Voz predefinida compatível com o modelo selecionado.
                                </p>
                            </div>

                            <div>
                                <label
                                    htmlFor="voice-language"
                                    className="mb-2 block text-sm text-gray-300"
                                >
                                    Idioma
                                </label>
                                <select
                                    id="voice-language"
                                    value={language}
                                    onChange={(event) =>
                                        setLanguage(event.target.value as VoiceLanguage)
                                    }
                                    className="w-full rounded-lg border border-white/10 bg-[#0c0e12] px-3 py-2 text-sm text-white outline-none focus:border-blue-500"
                                >
                                    {VOICE_LANGUAGES.map((option) => (
                                        <option key={option.value} value={option.value}>
                                            {option.label}
                                        </option>
                                    ))}
                                </select>
                            </div>
                        </div>
                    </div>

                    <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                        <div>
                            <h3 className="font-semibold text-white">Blocos de narração</h3>
                            <p className="mt-1 text-xs text-gray-500">
                                {completedCount} de {selectedScreenplay.content.blocks.length}{" "}
                                áudios concluídos
                            </p>
                        </div>

                        <div className="flex items-center gap-2 text-xs text-gray-500">
                            <AudioLines size={15} />
                            {selectedScreenplay.content.blocks.length} blocos
                        </div>
                    </div>

                    {selectedScreenplay.content.blocks.map((block) => {
                        const generation = getLatestGeneration(block.index);
                        const status = generation
                            ? statusConfig[generation.status]
                            : null;
                        const audioUrl = generation
                            ? audioUrls[generation.id]
                            : null;

                        const isGenerating = generatingBlockIndex === block.index;

                        return (
                            <article
                                key={block.index}
                                className="space-y-4 rounded-xl border border-white/10 bg-[#12151b] p-4"
                            >
                                <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                                    <div className="flex items-center gap-3">
                                        <span className="flex h-7 w-7 items-center justify-center rounded-md bg-amber-400/10 text-xs font-semibold text-amber-400">
                                            {block.index + 1}
                                        </span>

                                        <h4 className="text-sm font-medium text-gray-200">
                                            {block.title}
                                        </h4>
                                    </div>

                                    {status ? (
                                        <span
                                            className={`w-fit rounded-full px-2 py-1 text-xs ${status.className}`}
                                        >
                                            {status.label}
                                        </span>
                                    ) : (
                                        <span className="w-fit rounded-full bg-gray-400/10 px-2 py-1 text-xs text-gray-400">
                                            Não gerado
                                        </span>
                                    )}
                                </div>

                                <div>
                                    <p className="mb-1 text-xs font-medium uppercase tracking-wider text-gray-500">
                                        Narração
                                    </p>
                                    <p className="whitespace-pre-wrap text-sm leading-7 text-gray-300">
                                        {block.narration}
                                    </p>
                                </div>

                                {generation?.status === "failed" &&
                                    generation.error_message && (
                                        <div className="flex items-start gap-2 rounded-lg border border-red-500/20 bg-red-500/5 p-3 text-xs text-red-400">
                                            <AlertCircle size={15} className="mt-0.5 shrink-0" />
                                            {generation.error_message}
                                        </div>
                                    )}

                                {generation?.status === "completed" && (
                                    <div className="space-y-3 rounded-lg border border-white/5 bg-[#0c0e12] p-3">
                                        <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-gray-400">
                                            <span className="inline-flex items-center gap-1.5">
                                                <Volume2 size={14} />
                                                Áudio gerado
                                            </span>

                                            {generation.duration !== null && (
                                                <span>
                                                    {generation.duration.toFixed(1)} segundos
                                                </span>
                                            )}
                                        </div>

                                        {audioUrl ? (
                                            <audio
                                                controls
                                                src={audioUrl}
                                                className="w-full"
                                            >
                                                Seu navegador não suporta reprodução de áudio.
                                            </audio>
                                        ) : (
                                            <button
                                                type="button"
                                                onClick={() => void handleLoadAudio(generation.id)}
                                                disabled={loadingAudioId === generation.id}
                                                className="inline-flex items-center gap-2 rounded-lg border border-white/10 px-3 py-2 text-xs text-gray-300 transition hover:bg-white/5 disabled:opacity-50"
                                            >
                                                {loadingAudioId === generation.id ? (
                                                    <Loader2 size={14} className="animate-spin" />
                                                ) : (
                                                    <Play size={14} />
                                                )}
                                                Carregar áudio
                                            </button>
                                        )}

                                        {generation.audio_path && (
                                            <p className="text-xs text-gray-600">
                                                Formato: {generation.audio_format}
                                            </p>
                                        )}
                                    </div>
                                )}

                                <div className="flex flex-wrap items-center justify-between gap-3 border-t border-white/5 pt-3">
                                    <div className="text-xs text-gray-500">
                                        {generation?.status === "processing" && (
                                            <span className="inline-flex items-center gap-1.5">
                                                <Loader2 size={13} className="animate-spin" />
                                                Processando geração...
                                            </span>
                                        )}

                                        {generation?.status === "queued" && (
                                            <span className="inline-flex items-center gap-1.5">
                                                <Clock size={13} />
                                                Aguardando processamento
                                            </span>
                                        )}

                                        {generation?.status === "completed" && (
                                            <span className="inline-flex items-center gap-1.5 text-green-400">
                                                <CheckCircle2 size={13} />
                                                Geração concluída
                                            </span>
                                        )}
                                    </div>

                                    <button
                                        type="button"
                                        onClick={() => void handleGenerate(block.index)}
                                        disabled={
                                            isGenerating ||
                                            generatingBlockIndex !== null ||
                                            generation?.status === "queued" ||
                                            generation?.status === "processing"
                                        }
                                        className="inline-flex items-center justify-center gap-2 rounded-lg border border-blue-500/20 bg-blue-500/10 px-3 py-2 text-xs font-medium text-blue-400 transition hover:bg-blue-500/20 disabled:cursor-not-allowed disabled:opacity-50"
                                    >
                                        {isGenerating ? (
                                            <Loader2 size={14} className="animate-spin" />
                                        ) : (
                                            <RefreshCw size={14} />
                                        )}
                                        {generation?.status === "completed"
                                            ? "Regenerar áudio"
                                            : "Gerar áudio"}
                                    </button>
                                </div>
                            </article>
                        );
                    })}

                    {isLoadingGenerations && (
                        <div className="flex items-center justify-center gap-2 py-3 text-sm text-gray-400">
                            <Loader2 size={16} className="animate-spin" />
                            Carregando gerações...
                        </div>
                    )}
                </>
            )}

            {error && (
                <div className="flex items-start gap-2 rounded-lg border border-red-500/20 bg-red-500/5 p-3 text-sm text-red-400">
                    <AlertCircle size={17} className="mt-0.5 shrink-0" />
                    {error}
                </div>
            )}
        </section>
    );
}
