import Link from "next/link";

export default function NotFound() {
  return (
    <div className="state-page">
      <h1>Ville introuvable</h1>
      <Link href="/#villes" className="primary-button">Consulter les villes suivies</Link>
    </div>
  );
}
