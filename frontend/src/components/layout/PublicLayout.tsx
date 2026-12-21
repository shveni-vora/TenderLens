import React from "react";
import { Link } from "react-router-dom";
import { FileSearch, Moon, Sun } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useTheme } from "@/context/ThemeContext";

export function PublicLayout({ children }: { children: React.ReactNode }) {
  const { theme, toggleTheme } = useTheme();

  return (
    <div className="flex min-h-screen flex-col bg-white text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <header className="border-b border-slate-200 bg-white/95 backdrop-blur dark:border-slate-800 dark:bg-slate-950/95">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <Link to="/" className="flex items-center gap-2">
            <FileSearch className="h-6 w-6 text-teal-600" />
            <span className="text-lg font-bold tracking-tight text-slate-900 dark:text-white">
              TenderLens
            </span>
          </Link>

          <nav className="hidden items-center gap-6 text-sm font-medium text-slate-600 md:flex dark:text-slate-300">
            <Link to="/features" className="hover:text-teal-700 dark:hover:text-teal-400">
              Features
            </Link>
            <Link to="/about" className="hover:text-teal-700 dark:hover:text-teal-400">
              About
            </Link>
          </nav>

          <div className="flex items-center gap-2">
            <Button type="button" variant="ghost" size="sm" onClick={toggleTheme} aria-label="Toggle theme">
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </Button>
            <Link to="/login">
              <Button variant="outline" size="sm">
                Sign in
              </Button>
            </Link>
            <Link to="/register">
              <Button size="sm" className="bg-teal-600 text-white hover:bg-teal-700">
                Get Started
              </Button>
            </Link>
          </div>
        </div>
      </header>

      <main className="flex-1">{children}</main>

      <footer className="border-t border-slate-200 bg-slate-50 py-8 text-sm text-slate-500 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-400">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 px-6 sm:flex-row">
          <p>© {new Date().getFullYear()} TenderLens — Indian Government Tender Intelligence.</p>
          <div className="flex gap-4">
            <Link to="/about" className="hover:underline">About</Link>
            <Link to="/features" className="hover:underline">Features</Link>
            <Link to="/login" className="hover:underline">Sign in</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
