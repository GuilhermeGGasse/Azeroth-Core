
"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import {
  Menu,
  LogOut,
  UserRound,
  ChevronDown,
} from "lucide-react";

import { useAuth } from "@/contexts/AuthContext";

interface HeaderProps {
  onMenuClick?: () => void;
}

export default function Header({ onMenuClick }: HeaderProps) {
  const { user, logout } = useAuth();
  const router = useRouter();

  const [isProfileOpen, setIsProfileOpen] = useState(false);

  function handleLogout() {
    logout();
    router.push("/login");
  }

  const displayName = user?.name || user?.email || "Usuário";

  const initials = displayName
    .split(/[\s@.]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join("");

  return (
    <header className="flex h-20 items-center justify-between border-b border-white/10 bg-[#111318] px-4 sm:px-6 lg:px-8">
      {/* LEFT SIDE */}
      <div className="flex items-center gap-3">
        <button
          type="button"
          aria-label="Abrir menu"
          onClick={onMenuClick}
          className="rounded-lg p-2 text-gray-400 transition-colors hover:bg-white/5 hover:text-white lg:hidden"
        >
          <Menu size={22} />
        </button>

        <div>
          <p className="text-sm font-medium text-white">
            Workspace
          </p>
          <p className="hidden text-xs text-gray-500 sm:block">
            Knowledge & Research
          </p>
        </div>
      </div>

      {/* RIGHT SIDE */}
      <div className="relative">
        <button
          type="button"
          onClick={() => setIsProfileOpen((previous) => !previous)}
          aria-expanded={isProfileOpen}
          aria-label="Menu do usuário"
          className="flex items-center gap-3 rounded-lg px-2 py-2 transition-colors hover:bg-white/5"
        >
          <div className="flex h-9 w-9 items-center justify-center rounded-full border border-amber-500/20 bg-amber-500/10 text-sm font-semibold text-amber-400">
            {initials || <UserRound size={18} />}
          </div>

          <div className="hidden text-left sm:block">
            <p className="max-w-40 truncate text-sm font-medium text-white">
              {displayName}
            </p>
            <p className="text-xs text-gray-500">
              Conta pessoal
            </p>
          </div>

          <ChevronDown
            size={16}
            className={`hidden text-gray-500 transition-transform sm:block ${
              isProfileOpen ? "rotate-180" : ""
            }`}
          />
        </button>

        {/* PROFILE MENU */}
        {isProfileOpen && (
          <>
            <button
              type="button"
              aria-label="Fechar menu de perfil"
              className="fixed inset-0 z-40 cursor-default"
              onClick={() => setIsProfileOpen(false)}
            />

            <div className="absolute right-0 top-full z-50 mt-2 w-56 rounded-lg border border-white/10 bg-[#191c23] p-2 shadow-xl">
              <div className="border-b border-white/10 px-3 py-3">
                <p className="truncate text-sm font-medium text-white">
                  {displayName}
                </p>
                <p className="truncate text-xs text-gray-500">
                  {user?.email}
                </p>
              </div>

              <button
                type="button"
                onClick={handleLogout}
                className="mt-2 flex w-full items-center gap-3 rounded-md px-3 py-2.5 text-sm text-gray-400 transition-colors hover:bg-red-500/10 hover:text-red-400"
              >
                <LogOut size={17} />
                Encerrar sessão
              </button>
            </div>
          </>
        )}
      </div>
    </header>
  );
}
