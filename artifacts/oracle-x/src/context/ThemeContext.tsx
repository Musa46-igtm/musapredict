import React, { createContext, useContext, useEffect, useState } from "react";

type Theme = "cream" | "mono";

interface ThemeContextType {
  theme: Theme;
  toggle: () => void;
}

const ThemeContext = createContext<ThemeContextType | undefined>(undefined);

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [theme, setTheme] = useState<Theme>("cream");

  useEffect(() => {
    const stored = localStorage.getItem("musa-theme") as Theme;
    if (stored === "cream" || stored === "mono") {
      setTheme(stored);
      document.documentElement.setAttribute("data-theme", stored);
    } else {
      document.documentElement.setAttribute("data-theme", "cream");
    }
  }, []);

  const toggle = () => {
    setTheme((prev) => {
      const nextTheme = prev === "cream" ? "mono" : "cream";
      localStorage.setItem("musa-theme", nextTheme);
      document.documentElement.setAttribute("data-theme", nextTheme);
      return nextTheme;
    });
  };

  return (
    <ThemeContext.Provider value={{ theme, toggle }}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error("useTheme must be used within a ThemeProvider");
  }
  return context;
}
