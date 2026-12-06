"use client";

import { RefreshCw } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useTransition } from "react";

export function Refresh({ automatic = true }: { automatic?: boolean }) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();

  useEffect(() => {
    if (!automatic) return;
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") router.refresh();
    }, 5 * 60 * 1000);
    return () => window.clearInterval(timer);
  }, [automatic, router]);

  return (
    <button
      type="button"
      className="icon-button refresh-button"
      onClick={() => startTransition(() => router.refresh())}
      disabled={pending}
      aria-label="Actualiser les données"
      title="Actualiser les données"
    >
      <RefreshCw size={18} className={pending ? "spinning" : ""} aria-hidden />
    </button>
  );
}
