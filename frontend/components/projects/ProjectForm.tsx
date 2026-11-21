
"use client";

import { useState, type FormEvent } from "react";
import { FolderKanban, Loader2, Save, X } from "lucide-react";

import type { Project } from "@/types/project";

interface ProjectFormProps {
  project?: Project | null;
  isSubmitting?: boolean;
  onSubmit: (name: string) => Promise<void>;
  onCancel: () => void;
}

export default function ProjectForm({
  project = null,
  isSubmitting = false,
  onSubmit,
  onCancel,
}: ProjectFormProps) {
  const [name, setName] = useState(project?.name ?? "");

  const isEditing = Boolean(project);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const trimmedName = name.trim();

    if (!trimmedName || isSubmitting) {
      return;
    }

    await onSubmit(trimmedName);
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      <div>
        <div className="mb-2 flex items-center gap-2">
          <FolderKanban size={16} className="text-amber-400" />
          <label
            htmlFor="project-name"
            className="text-sm font-medium text-gray-300"
          >
            Nome do projeto
          </label>
        </div>

        <input
          id="project-name"
          type="text"
          value={name}
          onChange={(event) => setName(event.target.value)}
          placeholder="Ex.: História de Azeroth"
          maxLength={150}
          required
          autoFocus
          disabled={isSubmitting}
          className="w-full rounded-lg border border-white/10 bg-[#0c0e12] px-4 py-3 text-sm text-white outline-none transition-colors placeholder:text-gray-600 focus:border-amber-500/50 disabled:opacity-50"
        />

        <p className="mt-2 text-xs text-gray-600">
          Utilize um nome que identifique claramente o objetivo do projeto.
        </p>
      </div>

      <div className="flex justify-end gap-3 border-t border-white/5 pt-4">
        <button
          type="button"
          onClick={onCancel}
          disabled={isSubmitting}
          className="inline-flex items-center gap-2 rounded-lg border border-white/10 px-4 py-2.5 text-sm text-gray-400 transition-colors hover:bg-white/5 hover:text-white disabled:opacity-50"
        >
          <X size={16} />
          Cancelar
        </button>

        <button
          type="submit"
          disabled={!name.trim() || isSubmitting}
          className="inline-flex items-center gap-2 rounded-lg bg-amber-500 px-4 py-2.5 text-sm font-medium text-black transition-colors hover:bg-amber-400 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {isSubmitting ? (
            <Loader2 size={16} className="animate-spin" />
          ) : (
            <Save size={16} />
          )}

          {isSubmitting
            ? "Salvando..."
            : isEditing
              ? "Salvar alterações"
              : "Criar projeto"}
        </button>
      </div>
    </form>
  );
}
