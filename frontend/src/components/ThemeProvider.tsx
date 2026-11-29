"use client";

import { purgeLegacyOfflineData } from "@/lib/offlineVault";
import React, { createContext, useContext, useEffect, useState } from "react";
import { Moon, Sun } from "lucide-react";

type Theme = "light" | "dark";

interface ThemeContextValue {
  theme: Theme;
  toggleTheme: () => void;
}

const ThemeContext = createContext<ThemeContextValue>({
  theme: "light",
  toggleTheme: () => {},
});

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [theme, setTheme] = useState<Theme>("light");

  useEffect(() => {
    let active = true;
    Promise.resolve().then(() => {
      if (!active) return;
      try {
        purgeLegacyOfflineData();
        const saved = window.localStorage.getItem("medras-theme");
        if (saved === "dark" || saved === "light") {
          setTheme(saved);
          document.documentElement.setAttribute("data-theme", saved);
        }
      } catch {
        // ignore storage failure
      }
      if ("serviceWorker" in navigator && process.env.NODE_ENV === "production") {
        navigator.serviceWorker.register("/sw.js").catch(() => undefined);
      }
    });
    return () => {
      active = false;
    };
  }, []);

  const toggleTheme = () => {
    setTheme((prev) => {
      const next: Theme = prev === "light" ? "dark" : "light";
      document.documentElement.setAttribute("data-theme", next);
      try {
        window.localStorage.setItem("medras-theme", next);
      } catch {
        // ignore
      }
      return next;
    });
  };

  return <ThemeContext.Provider value={{ theme, toggleTheme }}>{children}</ThemeContext.Provider>;
}

export function useTheme() {
  return useContext(ThemeContext);
}

export function ThemeToggle() {
  const { theme, toggleTheme } = useTheme();
  return (
    <button
      type="button"
      onClick={toggleTheme}
      aria-label={`Switch to ${theme === "light" ? "dark" : "light"} theme`}
      className="medras-btn inline-flex items-center gap-1.5 bg-surface px-3 py-1.5 text-xs font-bold text-ink"
    >
      {theme === "light" ? (
        <>
          <Moon className="h-3.5 w-3.5" aria-hidden="true" /> Dark
        </>
      ) : (
        <>
          <Sun className="h-3.5 w-3.5 text-peach" aria-hidden="true" /> Light
        </>
      )}
    </button>
  );
}
