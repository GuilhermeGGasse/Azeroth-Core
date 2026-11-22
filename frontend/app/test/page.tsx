
"use client";

import { useEffect, useState } from "react";

import { authService } from "@/services/auth.service";
import { projectService } from "@/services/project.service";
import { researchService } from "@/services/research.service";
import { ideaService } from "@/services/idea.service";
import { screenplayService } from "@/services/screenplay.service";
import { voiceService } from "@/services/voice.service";
import type { VoiceLanguage } from "@/types/voice";

interface LogEntry {
  label: string;
  result: string;
  success: boolean;
}

export default function TestPage() {
  const [logs, setLogs] = useState<LogEntry[]>([]);
  const [loading, setLoading] = useState(false);

  // Authentication
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  // Project
  const [projectId, setProjectId] = useState("");
  const [projectName, setProjectName] = useState("");

  // Research
  const [researchId, setResearchId] = useState("");
  const [researchQuery, setResearchQuery] = useState("");

  // Idea
  const [ideaId, setIdeaId] = useState("");
  const [ideaPrompt, setIdeaPrompt] = useState("");

  // Screenplay
  const [screenplayId, setScreenplayId] = useState("128");
  const [sectionIndex, setSectionIndex] = useState("0");

  // Voice
  const [generationId, setGenerationId] = useState("");
  const [provider, setProvider] = useState("qwen");
  const [model, setModel] = useState("Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice");
  const [voiceId, setVoiceId] = useState("Ryan");
  const [language, setLanguage] = useState<VoiceLanguage>("English");
  const [blockIndex, setBlockIndex] = useState("0");
  const [audioUrl, setAudioUrl] = useState("");

  useEffect(() => {
    return () => {
      if (audioUrl) {
        URL.revokeObjectURL(audioUrl);
      }
    };
  }, [audioUrl]);

  async function execute<T>(
    label: string,
    action: () => Promise<T>
  ): Promise<T | undefined> {
    setLoading(true);

    try {
      const result = await action();

      const formattedResult =
        result instanceof Blob
          ? `Arquivo recebido: ${result.size} bytes (${result.type})`
          : JSON.stringify(result, null, 2);

      setLogs((previous) => [
        {
          label,
          result: formattedResult ?? String(result),
          success: true,
        },
        ...previous,
      ]);

      return result;
    } catch (error: unknown) {
      const message =
        error instanceof Error
          ? error.message
          : "Erro desconhecido.";

      setLogs((previous) => [
        {
          label,
          result: message,
          success: false,
        },
        ...previous,
      ]);

      return undefined;
    } finally {
      setLoading(false);
    }
  }

  function clearLogs() {
    setLogs([]);
  }

  function requireId(value: string, label: string): number {
    const parsed = Number(value);

    if (!Number.isInteger(parsed) || parsed <= 0) {
      throw new Error(`Informe um ${label} válido.`);
    }

    return parsed;
  }

  return (
    <main className="mx-auto max-w-5xl space-y-8 px-6 py-10">
      <header className="space-y-2">
        <h1 className="text-3xl font-semibold">
          Azeroth Core — Integration Tests
        </h1>

        <p className="text-sm text-gray-500">
          Painel temporário para testar a comunicação com o backend.
        </p>

        <p className="text-sm text-gray-500">
          API: {process.env.NEXT_PUBLIC_API_URL}
        </p>
      </header>

      {/* AUTHENTICATION */}
      <section className="space-y-4 rounded-lg border p-5">
        <h2 className="text-xl font-semibold">1. Autenticação</h2>

        <div className="grid gap-3 md:grid-cols-2">
          <Field label="Nome">
            <input
              value={name}
              onChange={(event) => setName(event.target.value)}
              className="input"
            />
          </Field>

          <Field label="E-mail">
            <input
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              className="input"
            />
          </Field>

          <Field label="Senha">
            <input
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              className="input"
            />
          </Field>
        </div>

        <div className="flex flex-wrap gap-2">
          <ActionButton
            disabled={loading}
            onClick={() =>
              execute("Registro", () =>
                authService.register({ name, email, password })
              )
            }
          >
            Registrar
          </ActionButton>

          <ActionButton
            disabled={loading}
            onClick={() =>
              execute("Login", () =>
                authService.login({ email, password })
              )
            }
          >
            Login
          </ActionButton>

          <ActionButton
            disabled={loading}
            variant="secondary"
            onClick={() => {
              authService.logout();
              setLogs((previous) => [
                {
                  label: "Logout",
                  result: "Token removido do localStorage.",
                  success: true,
                },
                ...previous,
              ]);
            }}
          >
            Logout
          </ActionButton>
        </div>
      </section>

      {/* PROJECTS */}
      <section className="space-y-4 rounded-lg border p-5">
        <h2 className="text-xl font-semibold">2. Projetos</h2>

        <Field label="Nome do projeto">
          <input
            value={projectName}
            onChange={(event) => setProjectName(event.target.value)}
            className="input"
          />
        </Field>

        <Field label="ID do projeto">
          <input
            type="number"
            value={projectId}
            onChange={(event) => setProjectId(event.target.value)}
            className="input"
          />
        </Field>

        <div className="flex flex-wrap gap-2">
          <ActionButton
            disabled={loading}
            onClick={async () => {
              const result = await execute("Criar projeto", () =>
                projectService.create({ name: projectName })
              );

              if (result) {
                setProjectId(String(result.id));
              }
            }}
          >
            Criar
          </ActionButton>

          <ActionButton
            disabled={loading}
            variant="secondary"
            onClick={() => execute("Listar projetos", () =>
              projectService.getAll()
            )}
          >
            Listar todos
          </ActionButton>

          <ActionButton
            disabled={loading}
            variant="secondary"
            onClick={() =>
              execute("Consultar projeto", () =>
                projectService.getById({
                  project_id: requireId(projectId, "ID de projeto"),
                })
              )
            }
          >
            Consultar por ID
          </ActionButton>
        </div>
      </section>

      {/* RESEARCH */}
      <section className="space-y-4 rounded-lg border p-5">
        <h2 className="text-xl font-semibold">3. Pesquisas</h2>

        <Field label="Consulta">
          <input
            value={researchQuery}
            onChange={(event) => setResearchQuery(event.target.value)}
            className="input"
          />
        </Field>

        <Field label="ID da pesquisa">
          <input
            type="number"
            value={researchId}
            onChange={(event) => setResearchId(event.target.value)}
            className="input"
          />
        </Field>

        <div className="flex flex-wrap gap-2">
          <ActionButton
            disabled={loading}
            onClick={async () => {
              const result = await execute("Criar pesquisa", () =>
                researchService.create({
                  project_id: requireId(projectId, "ID de projeto"),
                  query: researchQuery,
                })
              );

              if (result) {
                setResearchId(String(result.id));
              }
            }}
          >
            Criar pesquisa
          </ActionButton>

          <ActionButton
            disabled={loading}
            variant="secondary"
            onClick={() =>
              execute("Listar pesquisas do projeto", () =>
                researchService.getByProject({
                  project_id: requireId(projectId, "ID de projeto"),
                })
              )
            }
          >
            Listar do projeto
          </ActionButton>

          <ActionButton
            disabled={loading}
            variant="secondary"
            onClick={() =>
              execute("Consultar pesquisa", () =>
                researchService.getById({
                  research_id: requireId(researchId, "ID de pesquisa"),
                })
              )
            }
          >
            Consultar por ID
          </ActionButton>
        </div>
      </section>

      {/* IDEAS */}
      <section className="space-y-4 rounded-lg border p-5">
        <h2 className="text-xl font-semibold">4. Ideias</h2>
        <Field label="ID da pesquisa (opcional)">
          <input
            type="number"
            value={researchId}
            onChange={(event) => setResearchId(event.target.value)}
            className="input"
            placeholder="Deixe vazio para geração baseada no projeto"
          />
        </Field>

        <Field label="Instrução adicional para geração">
          <input
            value={ideaPrompt}
            onChange={(event) => setIdeaPrompt(event.target.value)}
            className="input"
          />
        </Field>

        <Field label="ID da ideia">
          <input
            type="number"
            value={ideaId}
            onChange={(event) => setIdeaId(event.target.value)}
            className="input"
          />
        </Field>

        <div className="flex flex-wrap gap-2">
          <ActionButton
            disabled={loading}
            onClick={async () => {
              const result = await execute("Gerar ideia", () =>
                ideaService.generate({
                  project_id: requireId(projectId, "ID de projeto"),
                  research_id: researchId
                    ? requireId(researchId, "ID de pesquisa")
                    : undefined,
                  generation_prompt: ideaPrompt || undefined,
                })
              );

              if (result) {
                setIdeaId(String(result.id));
              }
            }}
          >
            Gerar ideia
          </ActionButton>

          <ActionButton
            disabled={loading}
            variant="secondary"
            onClick={() =>
              execute("Listar ideias do projeto", () =>
                ideaService.getByProject({
                  project_id: requireId(projectId, "ID de projeto"),
                })
              )
            }
          >
            Listar do projeto
          </ActionButton>

          <ActionButton
            disabled={loading}
            variant="secondary"
            onClick={() =>
              execute("Consultar ideia", () =>
                ideaService.getById({
                  idea_id: requireId(ideaId, "ID de ideia"),
                })
              )
            }
          >
            Consultar por ID
          </ActionButton>
        </div>
      </section>

      {/* SCREENPLAYS */}
      <section className="space-y-4 rounded-lg border p-5">
        <h2 className="text-xl font-semibold">5. Roteiros</h2>

        <div className="grid gap-3 md:grid-cols-2">
          <Field label="Índice da seção">
            <input
              type="number"
              min="0"
              value={sectionIndex}
              onChange={(event) => setSectionIndex(event.target.value)}
              className="input"
            />
          </Field>

          <Field label="ID do roteiro">
            <input
              type="number"
              value={screenplayId}
              onChange={(event) => setScreenplayId(event.target.value)}
              className="input"
            />
          </Field>
        </div>

        <div className="flex flex-wrap gap-2">
          <ActionButton
            disabled={loading}
            onClick={async () => {
              const result = await execute("Gerar roteiro", () =>
                screenplayService.generate({
                  project_id: requireId(projectId, "ID de projeto"),
                  idea_id: requireId(ideaId, "ID de ideia"),
                  section_index: Number(sectionIndex),
                })
              );

              if (result) {
                setScreenplayId(String(result.id));
              }
            }}
          >
            Gerar roteiro
          </ActionButton>

          <ActionButton
            disabled={loading}
            variant="secondary"
            onClick={() =>
              execute("Listar roteiros da ideia", () =>
                screenplayService.getByIdea({
                  idea_id: requireId(ideaId, "ID de ideia"),
                })
              )
            }
          >
            Listar da ideia
          </ActionButton>

          <ActionButton
            disabled={loading}
            variant="secondary"
            onClick={() =>
              execute("Consultar roteiro", () =>
                screenplayService.getById({
                  screenplay_id: requireId(screenplayId, "ID de roteiro"),
                })
              )
            }
          >
            Consultar por ID
          </ActionButton>
        </div>
      </section>

      {/* VOICE */}
      <section className="space-y-4 rounded-lg border p-5">
        <h2 className="text-xl font-semibold">6. Voz</h2>

        <div className="grid gap-3 md:grid-cols-2">
          <Field label="Provider">
            <input
              value={provider}
              onChange={(event) => setProvider(event.target.value)}
              className="input"
            />
          </Field>

          <Field label="Model">
            <input
              value={model}
              onChange={(event) => setModel(event.target.value)}
              className="input"
            />
          </Field>

          <Field label="Voice ID">
            <input
              value={voiceId}
              onChange={(event) => setVoiceId(event.target.value)}
              className="input"
            />
          </Field>

          <Field label="Idioma">
            <input
              value={language}
              onChange={(event) =>
                setLanguage(event.target.value as VoiceLanguage)
              }
              className="input"
            />
          </Field>

          <Field label="ID do roteiro">
            <input
              type="number"
              value={screenplayId}
              onChange={(event) => setScreenplayId(event.target.value)}
              className="input"
              placeholder="ID do roteiro gerado"
            />
          </Field>

          <Field label="Índice do bloco">
            <input
              type="number"
              min="0"
              value={blockIndex}
              onChange={(event) => setBlockIndex(event.target.value)}
              className="input"
            />
          </Field>

          <Field label="ID da geração">
            <input
              type="number"
              value={generationId}
              onChange={(event) => setGenerationId(event.target.value)}
              className="input"
            />
          </Field>
        </div>

        <div className="flex flex-wrap gap-2">
          <ActionButton
            disabled={loading}
            onClick={async () => {
              const result = await execute("Gerar áudio", () =>
                voiceService.generate({
                  screenplay_id: requireId(screenplayId, "ID de roteiro"),
                  block_index: Number(blockIndex),
                  voice_id: voiceId,
                  language: language as VoiceLanguage,
                })
              );

              if (result) {
                setGenerationId(String(result.id));
              }
            }}
          >
            Solicitar geração
          </ActionButton>

          <ActionButton
            disabled={loading}
            variant="secondary"
            onClick={() =>
              execute("Listar gerações do roteiro", () =>
                voiceService.getByScreenplay({
                  screenplay_id: requireId(screenplayId, "ID de roteiro"),
                })
              )
            }
          >
            Listar gerações
          </ActionButton>

          <ActionButton
            disabled={loading}
            variant="secondary"
            onClick={() =>
              execute("Consultar geração", () =>
                voiceService.getById({
                  generation_id: requireId(generationId, "ID de geração"),
                })
              )
            }
          >
            Consultar geração
          </ActionButton>

          <ActionButton
            disabled={loading}
            variant="secondary"
            onClick={async () => {
              const blob = await execute("Recuperar áudio", () =>
                voiceService.getAudio({
                  generation_id: requireId(generationId, "ID de geração"),
                })
              );

              if (blob) {
                setAudioUrl((previous) => {
                  if (previous) URL.revokeObjectURL(previous);
                  return URL.createObjectURL(blob);
                });
              }
            }}
          >
            Recuperar áudio
          </ActionButton>
        </div>

        {audioUrl && (
          <div className="space-y-2">
            <p className="text-sm font-medium">Reprodução do áudio</p>
            <audio controls src={audioUrl} className="w-full" />
          </div>
        )}
      </section>

      {/* RESULTS */}
      <section className="space-y-4 rounded-lg border p-5">
        <div className="flex items-center justify-between gap-4">
          <h2 className="text-xl font-semibold">Resultados</h2>

          <ActionButton
            variant="secondary"
            onClick={clearLogs}
          >
            Limpar resultados
          </ActionButton>
        </div>

        {logs.length === 0 ? (
          <p className="text-sm text-gray-500">
            Nenhuma operação executada.
          </p>
        ) : (
          <div className="space-y-4">
            {logs.map((log, index) => (
              <div
                key={`${log.label}-${index}`}
                className="space-y-2 rounded-md bg-gray-100 p-4 dark:bg-gray-900"
              >
                <div className="flex items-center gap-2">
                  <span
                    className={
                      log.success
                        ? "text-sm font-semibold text-green-600"
                        : "text-sm font-semibold text-red-600"
                    }
                  >
                    {log.success ? "SUCESSO" : "ERRO"}
                  </span>

                  <span className="text-sm font-medium">
                    {log.label}
                  </span>
                </div>

                <pre className="overflow-x-auto whitespace-pre-wrap text-xs">
                  {log.result}
                </pre>
              </div>
            ))}
          </div>
        )}
      </section>
    </main>
  );
}

function Field({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <label className="block space-y-1">
      <span className="text-sm font-medium">{label}</span>
      {children}
    </label>
  );
}

function ActionButton({
  children,
  onClick,
  disabled = false,
  variant = "primary",
}: {
  children: React.ReactNode;
  onClick: () => void;
  disabled?: boolean;
  variant?: "primary" | "secondary";
}) {
  const base =
    "rounded-md px-4 py-2 text-sm font-medium transition disabled:cursor-not-allowed disabled:opacity-50";

  const styles =
    variant === "primary"
      ? "bg-blue-600 text-white hover:bg-blue-700"
      : "border border-gray-300 hover:bg-gray-100 dark:border-gray-700 dark:hover:bg-gray-800";

  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className={`${base} ${styles}`}
    >
      {children}
    </button>
  );
}
