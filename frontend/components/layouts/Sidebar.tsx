
"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  FolderKanban,
  Search,
  Lightbulb,
  FileText,
  Mic,
  BookOpen,
  X,
  Captions,
} from "lucide-react";

interface SidebarProps {
  isOpen?: boolean;
  onClose?: () => void;
}

const navigationItems = [
  {
    label: "Dashboard",
    href: "/dashboard",
    icon: LayoutDashboard,
  },
  {
    label: "Projects",
    href: "/projects",
    icon: FolderKanban,
  },
  {
    label: "Researches",
    href: "/researches",
    icon: Search,
  },
  {
    label: "Ideas",
    href: "/ideas",
    icon: Lightbulb,
  },
  {
    label: "Screenplays",
    href: "/screenplays",
    icon: FileText,
  },
  {
    label: "Voice",
    href: "/voice",
    icon: Mic,
  },
  {
    label: "Captions",
    href: "/caption",
    icon: Captions,
  },
];

export default function Sidebar({
  isOpen = false,
  onClose,
}: SidebarProps) {
  const pathname = usePathname();

  return (
    <>
      {isOpen && (
        <button
          type="button"
          aria-label="Fechar menu"
          onClick={onClose}
          className="fixed inset-0 z-40 bg-black/60 lg:hidden"
        />
      )}

      <aside
        className={`
          fixed inset-y-0 left-0 z-50
          flex w-64 flex-col
          border-r border-white/10
          bg-[#111318] text-gray-300
          transition-transform duration-200
          lg:translate-x-0
          ${isOpen ? "translate-x-0" : "-translate-x-full"}
        `}
      >
        {/* BRAND */}
        <div className="flex h-20 items-center justify-between border-b border-white/10 px-6">
          <Link
            href="/dashboard"
            onClick={onClose}
            className="flex items-center gap-3"
          >
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-amber-500/10 text-amber-400">
              <BookOpen size={21} />
            </div>

            <div>
              <h1 className="text-lg font-semibold tracking-wide text-white">
                Azeroth Core
              </h1>
              <p className="text-xs text-gray-500">
                Knowledge Workspace
              </p>
            </div>
          </Link>

          <button
            type="button"
            aria-label="Fechar menu"
            onClick={onClose}
            className="rounded-md p-2 text-gray-400 hover:bg-white/5 lg:hidden"
          >
            <X size={20} />
          </button>
        </div>

        {/* NAVIGATION */}
        <nav className="flex-1 space-y-1 px-3 py-6">
          <p className="mb-3 px-3 text-xs font-semibold uppercase tracking-wider text-gray-500">
            Workspace
          </p>

          {navigationItems.map((item) => {
            const Icon = item.icon;

            const isActive =
              pathname === item.href ||
              pathname.startsWith(`${item.href}/`);

            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={onClose}
                className={`
                  flex items-center gap-3 rounded-lg px-3 py-2.5
                  text-sm font-medium transition-colors
                  ${isActive
                    ? "bg-amber-500/10 text-amber-400"
                    : "text-gray-400 hover:bg-white/5 hover:text-white"
                  }
                `}
              >
                <Icon size={19} strokeWidth={1.8} />
                <span>{item.label}</span>

                {isActive && (
                  <span className="ml-auto h-1.5 w-1.5 rounded-full bg-amber-400" />
                )}
              </Link>
            );
          })}
        </nav>

        {/* FOOTER */}
        <div className="border-t border-white/10 px-6 py-4">
          <p className="text-xs text-gray-500">
            Azeroth Core
          </p>
          <p className="mt-1 text-xs text-gray-600">
            Knowledge & Research Platform
          </p>
        </div>
      </aside>
    </>
  );
}
