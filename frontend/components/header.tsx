"use client";

import { Activity, CloudRain, CloudSun, LayoutDashboard, MapPin, Map, Moon, Search, Sun, Wind } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect } from "react";

const themeKey = "meteo-intelligence-theme";

export function Header() {
  const pathname = usePathname();
  const home = pathname === "/";

  useEffect(() => {
    try {
      document.documentElement.dataset.theme = localStorage.getItem(themeKey) === "light" ? "light" : "dark";
    } catch {
      document.documentElement.dataset.theme = "dark";
    }
  }, []);

  function toggleTheme() {
    const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
    document.documentElement.dataset.theme = next;
    try {
      localStorage.setItem(themeKey, next);
    } catch {
      // The visible theme still changes when storage is disabled.
    }
  }

  return (
    <header className="site-header">
      <div className="container header-content">
        <Link href="/" className="brand" aria-label="Météo Intelligence France, accueil">
          <span className="brand-icon"><CloudSun size={21} aria-hidden /></span>
          <span className="brand-lines"><strong>Météo Intelligence</strong><small>FRANCE</small></span>
        </Link>
        <nav className="top-nav" aria-label="Navigation principale">
          <Link href="/" aria-current={home ? "page" : undefined}>
            <LayoutDashboard size={17} aria-hidden /> Vue d’ensemble
          </Link>
          <Link href="/carte" aria-current={pathname === "/carte" ? "page" : undefined}>
            <Map size={17} aria-hidden /> Live Map
          </Link>
          <Link href="/previsions" aria-current={pathname === "/previsions" ? "page" : undefined}>
            <CloudRain size={17} aria-hidden /> Prévisions
          </Link>
          <Link href="/air" aria-current={pathname === "/air" ? "page" : undefined}>
            <Wind size={17} aria-hidden /> Air
          </Link>
          <Link href="/analyses" aria-current={pathname === "/analyses" ? "page" : undefined}>
            <Activity size={17} aria-hidden /> Analyses
          </Link>
          <Link href="/#villes" className={pathname.startsWith("/villes") ? "active" : ""}>
            <MapPin size={17} aria-hidden /> Villes
          </Link>
        </nav>
        <div className="header-actions">
          <Link href="/#recherche" className="icon-button" aria-label="Rechercher une ville">
            <Search size={19} aria-hidden />
          </Link>
          <button type="button" className="icon-button theme-toggle" onClick={toggleTheme} aria-label="Basculer le thème">
            <Sun size={19} className="show-dark" aria-hidden />
            <Moon size={19} className="show-light" aria-hidden />
          </button>
        </div>
      </div>
    </header>
  );
}
