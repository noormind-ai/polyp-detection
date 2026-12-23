"use client";

/** /labeling — progress and crop checks for the offline model runs used to
 *  label recorded procedures. Sign-in required; the API also limits it to
 *  POLYP_LABELING_USERS (default: fati). */

import { useEffect } from "react";
import LabelingBatches from "@/components/LabelingBatches";
import { useAuth } from "@/lib/auth";
import { useLanguage } from "@/lib/i18n";

export default function LabelingPage() {
  const { user, loading } = useAuth();
  const { t } = useLanguage();

  useEffect(() => {
    if (!loading && !user) window.location.replace("/login?next=/labeling");
  }, [loading, user]);

  return (
    <main className="min-h-screen bg-gray-950 text-white">
      <div className="max-w-5xl mx-auto p-4 sm:p-8">
        <div className="flex items-start justify-between gap-4 mb-6">
          <h1 className="text-xl sm:text-2xl font-semibold">{t("Labeling")}</h1>
          <a href="/" className="text-sm px-3 py-1.5 rounded-lg border border-gray-800 text-gray-400
                                 hover:text-white hover:border-gray-600 whitespace-nowrap">
            {t("Back")}
          </a>
        </div>
        {!user
          ? <p className="text-center text-gray-600 py-10">…</p>
          : <LabelingBatches />}
      </div>
    </main>
  );
}
