"use client";

import { useEffect, useSyncExternalStore } from "react";
import { Monitor, Moon, Sun } from "lucide-react";

type ThemeMode = "light" | "dark" | "light dark";

function subscribeTheme(callback: () => void) {
  window.addEventListener("storage", callback);
  window.addEventListener("scip-theme-change", callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener("scip-theme-change", callback);
  };
}

function getThemeSnapshot(): ThemeMode {
  try {
    const stored = localStorage.getItem("color-scheme") as ThemeMode | null;
    return stored === "dark" || stored === "light dark" ? stored : "light";
  } catch {
    return "light";
  }
}

export function ThemeToggle({ compact = false }: { compact?: boolean }) {
  const mode = useSyncExternalStore<ThemeMode>(
    subscribeTheme,
    getThemeSnapshot,
    () => "light"
  );

  useEffect(() => {
    const meta = document.querySelector('meta[name="color-scheme"]');
    if (meta) meta.setAttribute("content", mode);
  }, [mode]);

  const applyMode = (next: ThemeMode) => {
    const meta = document.querySelector('meta[name="color-scheme"]');
    if (meta) meta.setAttribute("content", next);
    try {
      localStorage.setItem("color-scheme", next);
    } catch {
      // ignore storage errors
    }
    window.dispatchEvent(new Event("scip-theme-change"));
  };

  if (compact) {
    const isDark = mode === "dark";
    return (
      <button
        type="button"
        onClick={() => applyMode(isDark ? "light" : "dark")}
        className="inline-flex min-h-11 items-center gap-2 rounded-xl border border-[var(--border-glass)] bg-[var(--bg-glass)] px-3 py-2 text-sm font-medium transition hover:border-[#8B5CF6]"
        aria-label={isDark ? "Switch to light theme" : "Switch to dark theme"}
      >
        {isDark ? (
          <Sun className="h-4 w-4 text-[#F59E0B]" aria-hidden="true" />
        ) : (
          <Moon className="h-4 w-4 text-[#6D28D9]" aria-hidden="true" />
        )}
        <span>{isDark ? "Light" : "Dark"}</span>
      </button>
    );
  }

  return (
    <div
      role="group"
      aria-label="Color theme selection"
      className="inline-flex items-center gap-1 rounded-xl border border-[var(--border-glass)] bg-[var(--bg-glass)] p-1"
    >
      <button
        type="button"
        onClick={() => applyMode("light")}
        aria-pressed={mode === "light"}
        className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold transition ${
          mode === "light"
            ? "bg-[#8B5CF6] text-white shadow-sm"
            : "text-[var(--text-muted)] hover:text-[var(--text-main)]"
        }`}
      >
        <Sun className="h-3.5 w-3.5" aria-hidden="true" />
        Light
      </button>
      <button
        type="button"
        onClick={() => applyMode("dark")}
        aria-pressed={mode === "dark"}
        className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold transition ${
          mode === "dark"
            ? "bg-[#6D28D9] text-white shadow-sm"
            : "text-[var(--text-muted)] hover:text-[var(--text-main)]"
        }`}
      >
        <Moon className="h-3.5 w-3.5" aria-hidden="true" />
        Dark
      </button>
      <button
        type="button"
        onClick={() => applyMode("light dark")}
        aria-pressed={mode === "light dark"}
        className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold transition ${
          mode === "light dark"
            ? "bg-[#312E81] text-white shadow-sm"
            : "text-[var(--text-muted)] hover:text-[var(--text-main)]"
        }`}
      >
        <Monitor className="h-3.5 w-3.5" aria-hidden="true" />
        System
      </button>
    </div>
  );
}
