"use client";

import { useState } from "react";
import { PublicNavbar } from "@/components/ui/PublicNavbar";
import { CheckCircle2, Mail, MapPin } from "lucide-react";

export default function ContactPage() {
  const [sent, setSent] = useState(false);

  return (
    <div className="flex min-h-screen flex-col">
      <PublicNavbar />
      <main id="main-content" tabIndex={-1} className="mx-auto max-w-4xl flex-1 px-4 py-12 sm:px-6">
        <div className="grid gap-6 md:grid-cols-12">
          <div className="glass-card p-6 md:col-span-5 space-y-4">
            <h1 className="text-2xl font-extrabold">Campus Support & Deployment</h1>
            <p className="text-sm text-[var(--text-muted)]">
              Reach out to your campus IT administrator for account provisioning, RFID card replacement,
              or ESP32 classroom node onboarding.
            </p>
            <div className="space-y-2 text-sm">
              <p className="flex items-center gap-2">
                <Mail className="h-4 w-4 text-[#8B5CF6]" aria-hidden="true" />
                campus-ops@scip.campus.edu
              </p>
              <p className="flex items-center gap-2">
                <MapPin className="h-4 w-4 text-[#8B5CF6]" aria-hidden="true" />
                Turing Innovation Center, Suite 100
              </p>
            </div>
          </div>

          <div className="glass-card p-6 md:col-span-7">
            {sent ? (
              <div role="status" className="flex flex-col items-center py-10 text-center space-y-3">
                <CheckCircle2 className="h-10 w-10 text-[#10B981]" aria-hidden="true" />
                <h2 className="text-lg font-bold">Inquiry Recorded</h2>
                <p className="text-sm text-[var(--text-muted)]">
                  Thank you. Please contact your institutional administrator directly for immediate account activation.
                </p>
                <button
                  type="button"
                  onClick={() => setSent(false)}
                  className="rounded-xl bg-[#8B5CF6] px-4 py-2 text-sm font-semibold text-white"
                >
                  Send Another Message
                </button>
              </div>
            ) : (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  setSent(true);
                }}
                className="space-y-4"
              >
                <h2 className="text-lg font-bold">Send a Campus Inquiry</h2>
                <div>
                  <label htmlFor="contact-name" className="mb-1 block text-sm font-semibold">
                    Full Name
                  </label>
                  <input id="contact-name" name="name" type="text" autoComplete="name" required className="scip-input" />
                </div>
                <div>
                  <label htmlFor="contact-email" className="mb-1 block text-sm font-semibold">
                    Email
                  </label>
                  <input id="contact-email" name="email" type="email" autoComplete="email" required className="scip-input" />
                </div>
                <div>
                  <label htmlFor="contact-msg" className="mb-1 block text-sm font-semibold">
                    Message
                  </label>
                  <textarea id="contact-msg" name="message" rows={4} required className="scip-input min-h-28" />
                </div>
                <button
                  type="submit"
                  className="min-h-11 rounded-xl bg-gradient-to-r from-[#8B5CF6] to-[#6D28D9] px-5 py-2.5 text-sm font-bold text-white"
                >
                  Submit Inquiry
                </button>
              </form>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}
