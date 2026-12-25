import type { Metadata } from "next";
import "@fontsource-variable/dm-sans";
import "@fontsource-variable/manrope";
import "maplibre-gl/dist/maplibre-gl.css";
import "./globals.css";
import { Header } from "../components/header";

export const metadata: Metadata = {
  title: { default: "Météo Intelligence · France", template: "%s · Météo Intelligence" },
  description: "Conditions, prévisions et qualité de l’air des villes suivies en France métropolitaine.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="fr" suppressHydrationWarning>
      <body>
        <a className="skip-link" href="#contenu">Aller au contenu</a>
        <Header />
        <main id="contenu" className="container" tabIndex={-1}>{children}</main>
        <footer className="container footer">
          <span>Météo Intelligence · France</span>
          <span>Version <code data-testid="deployed-version">{process.env.WEATHER_VERSION ?? "dev"}</code></span>
          <span>Données <a href="https://open-meteo.com/en/docs">Open-Meteo</a> · ERA5 · CAMS Europe</span>
        </footer>
      </body>
    </html>
  );
}
