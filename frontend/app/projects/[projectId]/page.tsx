import { Suspense } from "react";
import { Loader2 } from "lucide-react";

import ProjectDetailsContent from "./ProjectDetailsContent";

export default function ProjectDetailsPage() {
  return (
    <Suspense
      fallback={
        <main className="flex min-h-screen items-center justify-center bg-[#0c0e12]">
          <Loader2
            size={26}
            className="animate-spin text-amber-400"
          />
        </main>
      }
    >
      <ProjectDetailsContent />
    </Suspense>
  );
}