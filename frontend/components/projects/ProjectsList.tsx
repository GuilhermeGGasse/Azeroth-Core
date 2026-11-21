
"use client";

import {
  FolderKanban,
  Pencil,
  Trash2,
  ArrowRight,
  CalendarDays,
} from "lucide-react";

import type { Project } from "@/types/project";

interface ProjectsListProps {
  projects: Project[];
  onEdit: (project: Project) => void;
  onDelete: (project: Project) => void;
  onAccess: (project: Project) => void;
}

function formatDate(date: string): string {
  return new Date(date).toLocaleDateString("pt-BR", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

export default function ProjectsList({
  projects,
  onEdit,
  onDelete,
  onAccess,
}: ProjectsListProps) {
  if (projects.length === 0) {
    return (
      <div className="flex min-h-64 flex-col items-center justify-center rounded-xl border border-dashed border-white/10 bg-[#111318] px-6 text-center">
        <div className="flex h-14 w-14 items-center justify-center rounded-xl bg-white/5 text-gray-500">
          <FolderKanban size={27} />
        </div>

        <h3 className="mt-5 text-base font-semibold text-white">
          Nenhum projeto encontrado
        </h3>

        <p className="mt-2 max-w-sm text-sm text-gray-500">
          Não existem projetos correspondentes à sua busca.
        </p>
      </div>
    );
  }

  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
      {projects.map((project) => (
        <article
          key={project.id}
          className="group rounded-xl border border-white/10 bg-[#14171d] p-5 transition-all hover:border-amber-500/30 hover:bg-[#191d25]"
        >
          {/* CARD HEADER */}
          <div className="flex items-start justify-between">
            <div className="flex h-11 w-11 items-center justify-center rounded-lg bg-amber-500/10 text-amber-400">
              <FolderKanban size={22} />
            </div>

            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => onEdit(project)}
                aria-label={`Editar ${project.name}`}
                className="rounded-md p-2 text-gray-500 transition-colors hover:bg-white/5 hover:text-amber-400"
              >
                <Pencil size={17} />
              </button>

              <button
                type="button"
                onClick={() => onDelete(project)}
                aria-label={`Excluir ${project.name}`}
                className="rounded-md p-2 text-gray-500 transition-colors hover:bg-red-500/10 hover:text-red-400"
              >
                <Trash2 size={17} />
              </button>
            </div>
          </div>

          {/* PROJECT INFORMATION */}
          <h3 className="mt-5 truncate text-base font-semibold text-white">
            {project.name}
          </h3>

          <div className="mt-3 flex items-center gap-2 text-xs text-gray-500">
            <CalendarDays size={14} />
            <span>Criado em {formatDate(project.created_at)}</span>
          </div>

          {/* CARD FOOTER */}
          <div className="mt-5 flex items-center justify-between border-t border-white/5 pt-4">
            <span className="text-xs text-gray-600">
              Projeto #{project.id}
            </span>

            <button
              type="button"
              onClick={() => onAccess(project)}
              className="inline-flex items-center gap-2 text-xs font-medium text-amber-400 transition-colors hover:text-amber-300"
            >
              Acessar
              <ArrowRight
                size={14}
                className="transition-transform group-hover:translate-x-1"
              />
            </button>
          </div>
        </article>
      ))}
    </div>
  );
}
