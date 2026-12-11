import { useEffect, useState } from "react";

export function ThemeToggle() {
  const [dark, setDark] = useState(false);

  useEffect(() => {
    setDark(document.documentElement.classList.contains("dark"));
  }, []);

  const toggle = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    try {
      window.localStorage.setItem("theme", next ? "dark" : "light");
    } catch {
      // Storage can be unavailable (private mode); the choice then lasts for this visit only.
    }
  };

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={dark ? "Switch to light mode" : "Switch to dark mode"}
      className="shrink-0 cursor-pointer rounded-sm text-[13px] font-medium whitespace-nowrap text-primary underline decoration-border underline-offset-4 transition-colors hover:decoration-primary"
    >
      {dark ? "Light mode" : "Dark mode"}
    </button>
  );
}
