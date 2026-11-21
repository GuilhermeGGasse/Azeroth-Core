
import {
  FolderKanban,
  CalendarDays,
  Clock3,
} from "lucide-react";

import type { Project } from "@/types/project";

interface ProjectOverviewProps {
  project: Project;
}

function formatDate(date: string): string {
  return new Date(date).toLocaleDateString("pt-BR", {
    day: "2-digit",
    month: "long",
    year: "numeric",
  });
}

export default function ProjectOverview({
  project,
}: ProjectOverviewProps) {
  return (
    <section className="rounded-xl border border-white/10 bg-[#14171d] p-6">
      <div className="flex flex-col gap-5 sm:flex-row sm:items-start">
        <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-xl border border-amber-500/20 bg-amber-500/10 text-amber-400">
          <FolderKanban size={27} />
        </div>

        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="text-xl font-semibold text-white">
              {project.name}
            </h2>

            <span className="rounded-md border border-white/10 bg-white/5 px-2.5 py-1 text-xs text-gray-500">
              Projeto #{project.id}
            </span>
          </div>

          <p className="mt-2 text-sm text-gray-500">
            Espaço de trabalho para organizar e desenvolver seu conhecimento.
          </p>
        </div>
      </div>

      <div className="mt-6 grid gap-4 border-t border-white/5 pt-5 sm:grid-cols-2">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-white/5 text-gray-400">
            <CalendarDays size={17} />
          </div>

          <div>
            <p className="text-xs text-gray-500">Criado em</p>
            <p className="mt-1 text-sm text-gray-300">
              {formatDate(project.created_at)}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-white/5 text-gray-400">
            <Clock3 size={17} />
          </div>

          <div>
            <p className="text-xs text-gray-500">Última atualização</p>
            <p className="mt-1 text-sm text-gray-300">
              {formatDate(project.updated_at)}
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
