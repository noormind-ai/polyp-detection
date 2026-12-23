"use client";

/** /labeling/label?b=<batch>&r=<recording_id>&c=<case_id> — label one recorded
 *  procedure (components/LabelingWorkspace.tsx). Sign-in required; the API
 *  also limits it to POLYP_LABELING_USERS (default: fati). */

import { Suspense, useEffect } from "react";
import { useSearchParams } from "next/navigation";
import LabelingWorkspace from "@/components/LabelingWorkspace";
import { useAuth } from "@/lib/auth";
import { useLanguage } from "@/lib/i18n";

function Inner() {
  const { user, loading } = useAuth();
  const { t } = useLanguage();
  const q = useSearchParams();
  const b = q.get("b") || "", r = q.get("r") || "", c = q.get("c") || "";

  useEffect(() => {
    if (!loading && !user) {
      window.location.replace(`/login?next=${encodeURIComponent(`/labeling/label?b=${b}&r=${r}&c=${c}`)}`);
    }
  }, [loading, user, b, r, c]);

  return (
    <main className="min-h-screen bg-gray-950 text-white">
      <div className="max-w-[2200px] mx-auto p-3 sm:p-4">
        <div className="flex items-center justify-between gap-4 mb-3">
          <h1 className="text-lg font-semibold">
            {t("Labeling")} <span className="text-gray-500 font-mono text-sm">{b} · {c} · {r}</span>
          </h1>
          <a href="/labeling" className="text-sm px-3 py-1.5 rounded-lg border border-gray-800 text-gray-400
                                         hover:text-white hover:border-gray-600 whitespace-nowrap">
            {t("Back")}
          </a>
        </div>
        {!user || !b || !r || !c
          ? <p className="text-center text-gray-600 py-10">…</p>
          : <LabelingWorkspace batch={b} rec={r} caseId={c} />}
      </div>
    </main>
  );
}

export default function LabelPage() {
  return <Suspense fallback={null}><Inner /></Suspense>;
}
