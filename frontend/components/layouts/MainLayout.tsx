
"use client";

import { useState, type ReactNode } from "react";

import Sidebar from "./Sidebar";
import Header from "./Header";
import AuthGuard from "@/components/auth/AuthGuard";

interface MainLayoutProps {
  children: ReactNode;
}

export default function MainLayout({ children }: MainLayoutProps) {
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);

  function handleCloseSidebar() {
    setIsSidebarOpen(false);
  }

  return (
    <AuthGuard>
      <div className="min-h-screen bg-[#0c0e12] text-gray-200">
        <Sidebar
          isOpen={isSidebarOpen}
          onClose={handleCloseSidebar}
        />

        <div className="min-h-screen lg:pl-64">
          <Header
            onMenuClick={() => setIsSidebarOpen(true)}
          />

          <main className="min-h-[calc(100vh-5rem)] p-4 sm:p-6 lg:p-8">
            {children}
          </main>
        </div>
      </div>
    </AuthGuard>
  );
}
