"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Cpu, Menu, X } from "lucide-react";
import { useState } from "react";
import { ThemeToggle } from "./ThemeToggle";

const NAV_LINKS = [
  { href: "/", label: "Overview" },
  { href: "/features", label: "Features" },
  { href: "/about", label: "Architecture & About" },
  { href: "/contact", label: "Contact" },
];

export function PublicNavbar() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);

  return (
    <header className="sticky top-0 z-40 px-4 pt-3 sm:px-6">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 rounded-2xl border border-[var(--border-glass)] bg-[var(--bg-glass)] px-4 py-3 backdrop-blur-xl shadow-sm">
        <Link href="/" className="flex items-center gap-2.5 font-bold tracking-tight">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#8B5CF6] to-[#312E81] text-white shadow-md">
            <Cpu className="h-5 w-5" aria-hidden="true" />
          </span>
          <span className="flex flex-col leading-tight">
            <span className="text-base font-extrabold text-[var(--text-main)]">SCIP</span>
            <span className="text-[11px] font-medium text-[var(--text-muted)]">
              Smart Campus Intelligence
            </span>
          </span>
        </Link>

        <nav aria-label="Primary" className="hidden items-center gap-2 md:flex">
          {NAV_LINKS.map((link) => {
            const active = pathname === link.href;
            return (
              <Link
                key={link.href}
                href={link.href}
                aria-current={active ? "page" : undefined}
                className={`rounded-xl px-3.5 py-2 text-sm font-medium transition ${
                  active
                    ? "bg-[var(--bg-lavender)] text-[#6D28D9] font-semibold"
                    : "text-[var(--text-muted)] hover:text-[var(--text-main)] hover:bg-[var(--bg-lavender)]/50"
                }`}
              >
                {link.label}
              </Link>
            );
          })}
        </nav>

        <div className="hidden items-center gap-2.5 md:flex">
          <ThemeToggle compact />
          <Link
            href="/login"
            className="inline-flex min-h-11 items-center rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] px-4 py-2 text-sm font-semibold text-white shadow-md transition hover:opacity-95"
          >
            Portal Sign In
          </Link>
        </div>

        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          aria-expanded={open}
          aria-label="Toggle navigation menu"
          className="inline-flex h-11 w-11 items-center justify-center rounded-xl border border-[var(--border-glass)] md:hidden"
        >
          {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>

      {open && (
        <nav
          aria-label="Mobile"
          className="mx-auto mt-2 flex max-w-7xl flex-col gap-2 rounded-2xl border border-[var(--border-glass)] bg-[var(--bg-glass)] p-4 backdrop-blur-xl md:hidden"
        >
          {NAV_LINKS.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              onClick={() => setOpen(false)}
              className="rounded-xl px-3 py-2.5 text-sm font-medium hover:bg-[var(--bg-lavender)]"
            >
              {link.label}
            </Link>
          ))}
          <div className="flex items-center justify-between pt-2 border-t border-[var(--border-glass)]">
            <ThemeToggle compact />
            <Link
              href="/login"
              onClick={() => setOpen(false)}
              className="rounded-xl bg-[#6D28D9] px-4 py-2.5 text-sm font-semibold text-white"
            >
              Portal Sign In
            </Link>
          </div>
        </nav>
      )}
    </header>
  );
}
