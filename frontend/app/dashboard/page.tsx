
"use client";

import Link from "next/link";
import {
  FolderKanban,
  Search,
  Lightbulb,
  FileText,
  Mic,
  Captions,
  ArrowRight,
  Plus,
  BookOpen,
} from "lucide-react";

import MainLayout from "@/components/layouts/MainLayout";
import { useAuth } from "@/contexts/AuthContext";

const shortcuts = [
  {
    title: "Projetos",
    description: "Organize seus espaços de trabalho.",
    href: "/projects",
    icon: FolderKanban,
  },
  {
    title: "Pesquisas",
    description: "Explore a lore e consulte informações.",
    href: "/researches",
    icon: Search,
  },
  {
    title: "Ideias",
    description: "Desenvolva novas ideias de conteúdo.",
    href: "/ideas",
    icon: Lightbulb,
  },
  {
    title: "Roteiros",
    description: "Transforme ideias em narrativas.",
    href: "/screenplays",
    icon: FileText,
  },
  {
    title: "Voz",
    description: "Gere narrações para seus roteiros.",
    href: "/voice",
    icon: Mic,
  },
  {
    title: "Legendas",
    description: "Gere legendas para suas narrações.",
    href: "/caption",
    icon: Captions,
  },
];

export default function DashboardPage() {
  const { user } = useAuth();

  const firstName = user?.name?.trim().split(/\s+/)[0] || "Usuário";

  return (
    <MainLayout>
      <div className="mx-auto max-w-7xl space-y-8">

        {/* WELCOME */}
        <section className="space-y-2">
          <p className="text-sm font-medium text-amber-400">
            WORKSPACE
          </p>

          <h1 className="text-3xl font-semibold tracking-tight text-white">
            Bem-vindo, {firstName}
          </h1>

          <p className="max-w-2xl text-sm leading-6 text-gray-400">
            Seu espaço de pesquisa, organização e desenvolvimento
            de conteúdo sobre o universo de Warcraft.
          </p>
        </section>

        {/* PROJECTS HIGHLIGHT */}
        <section className="overflow-hidden rounded-xl border border-white/10 bg-gradient-to-br from-[#1b202a] to-[#111318] p-6 sm:p-8">
          <div className="flex flex-col justify-between gap-6 sm:flex-row sm:items-center">
            <div className="max-w-xl space-y-3">
              <div className="flex h-11 w-11 items-center justify-center rounded-lg bg-amber-500/10 text-amber-400">
                <FolderKanban size={23} />
              </div>

              <h2 className="text-xl font-semibold text-white">
                Seus projetos começam aqui
              </h2>

              <p className="text-sm leading-6 text-gray-400">
                Crie projetos para centralizar pesquisas, ideias,
                roteiros e materiais relacionados ao universo de Warcraft.
              </p>
            </div>

            <Link
              href="/projects"
              className="inline-flex shrink-0 items-center justify-center gap-2 rounded-lg bg-amber-500 px-5 py-3 text-sm font-semibold text-[#171717] transition-colors hover:bg-amber-400"
            >
              <Plus size={17} />
              Acessar projetos
              <ArrowRight size={16} />
            </Link>
          </div>
        </section>

        {/* QUICK ACCESS */}
        <section className="space-y-4">
          <div>
            <h2 className="text-lg font-semibold text-white">
              Acesso rápido
            </h2>
            <p className="mt-1 text-sm text-gray-500">
              Acesse diretamente as ferramentas do workspace.
            </p>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {shortcuts.map((item) => {
              const Icon = item.icon;

              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className="group rounded-xl border border-white/10 bg-[#14171d] p-5 transition-all hover:border-amber-500/30 hover:bg-[#191d25]"
                >
                  <div className="flex items-start justify-between">
                    <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-white/5 text-amber-400 transition-colors group-hover:bg-amber-500/10">
                      <Icon size={21} />
                    </div>

                    <ArrowRight
                      size={17}
                      className="text-gray-600 transition-all group-hover:translate-x-1 group-hover:text-amber-400"
                    />
                  </div>

                  <h3 className="mt-4 text-base font-semibold text-white">
                    {item.title}
                  </h3>

                  <p className="mt-1 text-sm leading-5 text-gray-500">
                    {item.description}
                  </p>
                </Link>
              );
            })}
          </div>
        </section>

        {/* FOOTER INFORMATION */}
        <section className="flex items-center gap-3 border-t border-white/10 pt-6">
          <BookOpen size={18} className="text-gray-500" />
          <p className="text-xs text-gray-500">
            Azeroth Core — Warcraft Knowledge Workspace
          </p>
        </section>

      </div>
    </MainLayout>
  );
}
