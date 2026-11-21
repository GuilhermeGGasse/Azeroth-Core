
"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { AlertCircle, FolderKanban, Loader2, Plus, X } from "lucide-react";

import MainLayout from "@/components/layouts/MainLayout";
import ProjectsHeader from "@/components/projects/ProjectsHeader";
import ProjectsList from "@/components/projects/ProjectsList";
import ProjectForm from "@/components/projects/ProjectForm";

import { projectService } from "@/services/project.service";
import type { Project } from "@/types/project";

type FormMode = "create" | "edit" | null;

export default function ProjectsPage() {
  const router = useRouter();

  const [projects, setProjects] = useState<Project[]>([]);
  const [searchQuery, setSearchQuery] = useState("");

  const [formMode, setFormMode] = useState<FormMode>(null);
  const [selectedProject, setSelectedProject] = useState<Project | null>(null);

  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadProjects = useCallback(
    async (isActive: () => boolean = () => true) => {
      if (!isActive()) return;

      setIsLoading(true);
      setError(null);

      try {
        const data = await projectService.getAll();

        if (isActive()) {
          setProjects(data);
        }
      } catch {
        if (isActive()) {
          setError("Não foi possível carregar seus projetos.");
        }
      } finally {
        if (isActive()) {
          setIsLoading(false);
        }
      }
    },
    [],
  );

  useEffect(() => {
    let active = true;

    void Promise.resolve().then(() => {
      if (active) {
        return loadProjects(() => active);
      }
    });

    return () => {
      active = false;
    };
  }, [loadProjects]);

  const filteredProjects = useMemo(() => {
    const normalizedQuery = searchQuery.trim().toLowerCase();

    if (!normalizedQuery) {
      return projects;
    }

    return projects.filter((project) =>
      project.name.toLowerCase().includes(normalizedQuery),
    );
  }, [projects, searchQuery]);

  function handleCreate() {
    setSelectedProject(null);
    setFormMode("create");
    setError(null);
  }

  function handleEdit(project: Project) {
    setSelectedProject(project);
    setFormMode("edit");
    setError(null);
  }

  function handleCloseForm() {
    if (isSubmitting) return;

    setFormMode(null);
    setSelectedProject(null);
  }

  async function handleSubmit(name: string) {
    setIsSubmitting(true);
    setError(null);

    try {
      if (formMode === "edit" && selectedProject) {
        await projectService.update(
          { project_id: selectedProject.id },
          { name },
        );
      } else {
        await projectService.create({ name });
      }

      setFormMode(null);
      setSelectedProject(null);

      await loadProjects();
    } catch {
      setError(
        formMode === "edit"
          ? "Não foi possível atualizar o projeto."
          : "Não foi possível criar o projeto.",
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleDelete(project: Project) {
    const confirmed = window.confirm(
      `Deseja realmente excluir o projeto "${project.name}"?`,
    );

    if (!confirmed) return;

    setError(null);

    try {
      await projectService.delete({ project_id: project.id });

      setProjects((currentProjects) =>
        currentProjects.filter((item) => item.id !== project.id),
      );
    } catch {
      setError("Não foi possível excluir o projeto.");
    }
  }

  function handleAccess(project: Project) {
    router.push(`/projects/${project.id}`);
  }

  return (
    <MainLayout>
      <div className="mx-auto max-w-7xl space-y-8">
        <ProjectsHeader
          searchQuery={searchQuery}
          onSearchChange={setSearchQuery}
          onCreate={handleCreate}
        />

        {error && (
          <div
            role="alert"
            className="flex items-center gap-3 rounded-lg border border-red-500/20 bg-red-500/5 px-4 py-3 text-sm text-red-400"
          >
            <AlertCircle size={18} />
            <span>{error}</span>
          </div>
        )}

        <section>
          <div className="mb-5 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-gray-200">
                Seus projetos
              </h2>

              <p className="mt-1 text-xs text-gray-500">
                {projects.length}{" "}
                {projects.length === 1
                  ? "projeto cadastrado"
                  : "projetos cadastrados"}
              </p>
            </div>
          </div>

          {isLoading ? (
            <div className="flex min-h-64 items-center justify-center rounded-xl border border-white/5 bg-[#111318]">
              <div className="flex items-center gap-3 text-sm text-gray-500">
                <Loader2 size={20} className="animate-spin text-amber-400" />
                Carregando projetos...
              </div>
            </div>
          ) : projects.length === 0 ? (
            <div className="flex min-h-72 flex-col items-center justify-center rounded-xl border border-dashed border-white/10 bg-[#111318] px-6 text-center">
              <div className="flex h-14 w-14 items-center justify-center rounded-xl bg-white/5 text-gray-500">
                <FolderKanban size={27} />
              </div>

              <h3 className="mt-5 text-base font-semibold text-white">
                Nenhum projeto criado
              </h3>

              <p className="mt-2 max-w-sm text-sm text-gray-500">
                Crie seu primeiro projeto para organizar pesquisas, ideias e
                roteiros.
              </p>

              <button
                type="button"
                onClick={handleCreate}
                className="mt-5 inline-flex items-center gap-2 rounded-lg bg-amber-500 px-4 py-2.5 text-sm font-medium text-black transition-colors hover:bg-amber-400"
              >
                <Plus size={16} />
                Criar primeiro projeto
              </button>
            </div>
          ) : (
            <ProjectsList
              projects={filteredProjects}
              onEdit={handleEdit}
              onDelete={handleDelete}
              onAccess={handleAccess}
            />
          )}

          {!isLoading &&
            projects.length > 0 &&
            filteredProjects.length === 0 && (
              <div className="mt-4 rounded-lg border border-white/5 bg-[#111318] px-5 py-8 text-center">
                <p className="text-sm text-gray-400">
                  Nenhum projeto corresponde à sua pesquisa.
                </p>
              </div>
            )}
        </section>
      </div>

      {formMode && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) {
              handleCloseForm();
            }
          }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="project-form-title"
            className="w-full max-w-lg rounded-xl border border-white/10 bg-[#14171d] p-6 shadow-2xl"
          >
            <div className="mb-6 flex items-center justify-between">
              <div>
                <h2
                  id="project-form-title"
                  className="text-lg font-semibold text-white"
                >
                  {formMode === "edit" ? "Editar projeto" : "Novo projeto"}
                </h2>

                <p className="mt-1 text-sm text-gray-500">
                  {formMode === "edit"
                    ? "Atualize as informações do projeto."
                    : "Defina um nome para seu novo espaço de trabalho."}
                </p>
              </div>

              <button
                type="button"
                onClick={handleCloseForm}
                disabled={isSubmitting}
                aria-label="Fechar formulário"
                className="rounded-lg p-2 text-gray-500 transition-colors hover:bg-white/5 hover:text-white disabled:opacity-50"
              >
                <X size={19} />
              </button>
            </div>

            <ProjectForm
              key={selectedProject?.id ?? "new"}
              project={selectedProject}
              isSubmitting={isSubmitting}
              onSubmit={handleSubmit}
              onCancel={handleCloseForm}
            />
          </div>
        </div>
      )}
    </MainLayout>
  );
}
