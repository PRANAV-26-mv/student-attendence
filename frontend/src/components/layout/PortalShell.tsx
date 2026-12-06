"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  Cpu,
  LogOut,
  Menu,
  Radio,
  ShieldCheck,
  X,
} from "lucide-react";
import { apiFetch, CurrentUser, WS_BASE } from "@/lib/api";
import { ThemeToggle } from "@/components/ui/ThemeToggle";

export interface NavTab {
  id: string;
  label: string;
  icon: React.ReactNode;
}

interface PortalShellProps {
  portalTitle: string;
  portalSubtitle: string;
  user: CurrentUser;
  tabs: NavTab[];
  activeTab: string;
  onTabChange: (id: string) => void;
  liveFeed?: string[];
  onRealtimeEvent?: (ev: { type: string; data: Record<string, unknown> }) => void;
  children: React.ReactNode;
}

export function PortalShell({
  portalTitle,
  portalSubtitle,
  user,
  tabs,
  activeTab,
  onTabChange,
  onRealtimeEvent,
  children,
}: PortalShellProps) {
  const router = useRouter();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [wsConnected, setWsConnected] = useState(false);
  const [emergencyBanner, setEmergencyBanner] = useState<string | null>(null);

  useEffect(() => {
    let ws: WebSocket | null = null;
    try {
      ws = new WebSocket(WS_BASE);
      ws.onopen = () => setWsConnected(true);
      ws.onclose = () => setWsConnected(false);
      ws.onmessage = (msg) => {
        try {
          const parsed = JSON.parse(msg.data);
          if (parsed.type === "emergency.alert") {
            setEmergencyBanner(
              `${parsed.data.title} (${parsed.data.location})`
            );
          }
          onRealtimeEvent?.(parsed);
        } catch {
          // ignore
        }
      };
    } catch {
      // WebSocket connection unavailable; fallback to polling
    }
    return () => ws?.close();
  }, [onRealtimeEvent]);

  const handleLogout = async () => {
    try {
      await apiFetch("/api/auth/logout", { method: "POST" });
    } catch {
      // ignore
    }
    router.push("/login");
  };

  return (
    <div className="min-h-screen flex flex-col lg:flex-row gap-4 p-3 sm:p-5">
      {/* Mobile Header */}
      <header className="glass-card flex items-center justify-between px-4 py-3 lg:hidden">
        <div className="flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-[#8B5CF6] to-[#312E81] text-white">
            <Cpu className="h-4 w-4" aria-hidden="true" />
          </span>
          <div>
            <p className="text-sm font-bold">{portalTitle}</p>
            <p className="text-xs text-[var(--text-muted)]">{user.full_name}</p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setDrawerOpen((v) => !v)}
          aria-expanded={drawerOpen}
          aria-label="Toggle portal menu"
          className="inline-flex h-11 w-11 items-center justify-center rounded-xl border border-[var(--border-glass)]"
        >
          {drawerOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </header>

      {/* Floating Glassmorphism Sidebar */}
      <aside
        className={`${
          drawerOpen ? "flex" : "hidden"
        } lg:flex lg:w-72 lg:shrink-0 flex-col justify-between glass-card p-4 lg:sticky lg:top-5 lg:max-h-[calc(100vh-2.5rem)] overflow-y-auto`}
      >
        <div>
          <div className="mb-5 flex items-center gap-3 px-2 pt-1">
            <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-[#8B5CF6] to-[#312E81] text-white shadow-md">
              <Cpu className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <p className="text-sm font-extrabold tracking-tight">{portalTitle}</p>
              <p className="text-xs text-[var(--text-muted)]">{portalSubtitle}</p>
            </div>
          </div>

          <div className="mb-4 rounded-2xl bg-[var(--bg-lavender)]/75 p-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-[#6D28D9]">
                {user.role}
              </span>
              <span className="inline-flex items-center gap-1 text-[11px] font-medium">
                <Radio
                  className={`h-3 w-3 ${
                    wsConnected ? "text-[#10B981]" : "text-[#F59E0B]"
                  }`}
                  aria-hidden="true"
                />
                {wsConnected ? "Live WS" : "Polling"}
              </span>
            </div>
            <p className="mt-1 truncate text-sm font-bold">{user.full_name}</p>
            <p className="truncate text-xs text-[var(--text-muted)]">{user.email}</p>
          </div>

          <nav aria-label="Portal sections" className="flex flex-col gap-1">
            {tabs.map((tab) => {
              const active = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => {
                    onTabChange(tab.id);
                    setDrawerOpen(false);
                  }}
                  aria-current={active ? "page" : undefined}
                  className={`flex min-h-11 w-full items-center gap-3 rounded-xl px-3.5 py-2.5 text-left text-sm font-medium transition ${
                    active
                      ? "bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] text-white shadow-md"
                      : "text-[var(--text-main)] hover:bg-[var(--bg-lavender)]/70"
                  }`}
                >
                  {tab.icon}
                  <span>{tab.label}</span>
                </button>
              );
            })}
          </nav>
        </div>

        <div className="mt-6 space-y-3 border-t border-[var(--border-glass)] pt-4">
          <div className="flex justify-center">
            <ThemeToggle />
          </div>
          {user.is_demo_data && (
            <div className="flex items-center gap-2 rounded-xl bg-[#F59E0B]/15 px-3 py-2 text-xs text-[#B45309] dark:text-[#FCD34D]">
              <ShieldCheck className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Demonstration dataset active</span>
            </div>
          )}
          <button
            type="button"
            onClick={handleLogout}
            className="flex min-h-11 w-full items-center justify-center gap-2 rounded-xl border border-[var(--border-glass)] px-3 py-2 text-sm font-semibold text-[#EF4444] transition hover:bg-[#EF4444]/10"
          >
            <LogOut className="h-4 w-4" aria-hidden="true" />
            Sign Out
          </button>
          <p className="text-center text-[11px] font-medium text-[var(--text-muted)]">
            Developed by <span className="font-bold text-[#6D28D9] dark:text-[#C4B5FD]">GVN Company</span>
          </p>
        </div>
      </aside>

      {/* Main Content */}
      <main id="main-content" tabIndex={-1} className="flex-1 min-w-0 space-y-5">
        {emergencyBanner && (
          <div
            role="alert"
            className="flex items-center justify-between gap-3 rounded-2xl border border-[#EF4444]/40 bg-[#EF4444]/15 px-4 py-3 text-sm font-semibold text-[#B91C1C] dark:text-[#FCA5A5]"
          >
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-5 w-5 shrink-0" aria-hidden="true" />
              <span>CAMPUS ALERT: {emergencyBanner}</span>
            </div>
            <button
              type="button"
              onClick={() => setEmergencyBanner(null)}
              className="rounded-lg px-2 py-1 text-xs underline"
            >
              Dismiss
            </button>
          </div>
        )}
        {children}
      </main>
    </div>
  );
}
