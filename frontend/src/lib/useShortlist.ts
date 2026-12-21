import { useState } from "react";

const SHORTLIST_KEY = "tenderlens_demo_shortlist";

export function useShortlist() {
  const [shortlistedIds, setShortlistedIds] = useState<string[]>(() => {
    try {
      const raw = localStorage.getItem(SHORTLIST_KEY);
      return raw ? (JSON.parse(raw) as string[]) : ["demo-gem-2026-001"];
    } catch {
      return ["demo-gem-2026-001"];
    }
  });

  const toggleShortlist = (id: string) => {
    setShortlistedIds((prev) => {
      const next = prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id];
      localStorage.setItem(SHORTLIST_KEY, JSON.stringify(next));
      return next;
    });
  };

  return { shortlistedIds, toggleShortlist };
}
