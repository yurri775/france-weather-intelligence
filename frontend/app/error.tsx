"use client";

export default function ErrorPage({ reset }: { reset: () => void }) {
  return (
    <div className="state-page">
      <h1>Le tableau de bord est indisponible</h1>
      <button className="primary-button" type="button" onClick={reset}>Réessayer</button>
    </div>
  );
}
