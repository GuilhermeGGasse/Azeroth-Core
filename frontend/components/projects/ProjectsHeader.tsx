
"use client";

import { FolderKanban, Plus, Search } from "lucide-react";

interface ProjectsHeaderProps {
  searchQuery: string;
  onSearchChange: (value: string) => void;
  onCreate: () => void;
}

export default function ProjectsHeader({
  searchQuery,
  onSearchChange,
  onCreate,
}: ProjectsHeaderProps) {
  return (
    <section className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <div className="flex items-center gap-2">
            <FolderKanban size={21} className="text-amber-400" />

            <h1 className="text-2xl font-semibold tracking-tight text-white">
              Projetos
            </h1>
          </div>

          <p className="mt-2 text-sm text-gray-500">
            Organize suas pesquisas, ideias e roteiros em espaços de trabalho.
          </p>
        </div>

        <button
          type="button"
          onClick={onCreate}
          className="inline-flex items-center justify-center gap-2 rounded-lg bg-amber-500 px-4 py-2.5 text-sm font-medium text-black transition-colors hover:bg-amber-400"
        >
          <Plus size={17} />
          Novo projeto
        </button>
      </div>

      <div className="relative max-w-md">
        <Search
          size={17}
          className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-500"
        />

        <input
          type="search"
          value={searchQuery}
          onChange={(event) => onSearchChange(event.target.value)}
          placeholder="Pesquisar projetos..."
          aria-label="Pesquisar projetos"
          className="w-full rounded-lg border border-white/10 bg-[#14171d] py-3 pl-10 pr-4 text-sm text-white outline-none transition-colors placeholder:text-gray-600 focus:border-amber-500/50"
        />
      </div>
    </section>
  );
}
