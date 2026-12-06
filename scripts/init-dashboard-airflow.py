"""Configure the local Next.js server with the generated Airflow viewer credential."""

import os
import re
import subprocess
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "frontend/.env.local"
VIEWER = "weather-dashboard"
DEFAULT_URL = "http://127.0.0.1:8082"
AIRFLOW_SETTINGS = re.compile(
    r"^[ \t]*(?:export[ \t]+)?(AIRFLOW_API_URL|AIRFLOW_UI_URL|AIRFLOW_READ_USER|AIRFLOW_READ_PASSWORD)[ \t]*=(.*)$",
    re.MULTILINE,
)
COMPOSE = [
    "docker", "compose", "--env-file", ".env", "--env-file", ".env.airflow",
    "-f", "airflow.compose.yml", "-f", "airflow.weather.compose.yml",
]


def compose_output(args: list[str]) -> str:
    result = subprocess.run([*COMPOSE, *args], cwd=ROOT, capture_output=True, text=True, check=False)
    if result.returncode:
        raise SystemExit("Airflow indisponible. Démarre d’abord le service airflow-api à jour.")
    return result.stdout.strip()


def configure() -> None:
    source = CONFIG.read_text(encoding="utf-8") if CONFIG.exists() else ""
    existing = {key: value.strip().strip("'\"") for key, value in AIRFLOW_SETTINGS.findall(source)}
    if existing.get("AIRFLOW_READ_USER") and existing.get("AIRFLOW_READ_PASSWORD"):
        print("Configuration Airflow déjà présente dans frontend/.env.local.")
        return
    if existing.get("AIRFLOW_READ_USER") not in (None, "", VIEWER) or existing.get("AIRFLOW_READ_PASSWORD"):
        raise SystemExit("Une configuration Airflow personnalisée est partielle. Complète ses identifiants.")

    address = compose_output(["port", "airflow-api", "8080"])
    if not re.fullmatch(r"127\.0\.0\.1:[0-9]+", address):
        raise SystemExit("L’API Airflow doit être disponible sur le port local du projet.")
    local_url = f"http://{address}"
    if existing.get("AIRFLOW_API_URL") not in (None, "", DEFAULT_URL, local_url):
        raise SystemExit("L’API Airflow personnalisée doit utiliser ses propres identifiants.")
    ui_url = existing.get("AIRFLOW_UI_URL") or local_url
    if ui_url == DEFAULT_URL:
        ui_url = local_url
    code = (
        "from airflow.api_fastapi.auth.managers.simple.simple_auth_manager import SimpleAuthManager; "
        f"print(SimpleAuthManager.get_passwords().get({VIEWER!r}, ''))"
    )
    password = compose_output(["exec", "-T", "airflow-api", "python", "-c", code])
    if not re.fullmatch(r"[a-zA-Z0-9]{16}", password):
        raise SystemExit("Mot de passe généré du compte de lecture Airflow indisponible.")

    source = AIRFLOW_SETTINGS.sub("", source).rstrip()
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=CONFIG.parent, delete=False) as output:
        output.write(f"{source}\n\n" if source else "")
        output.write(f"AIRFLOW_API_URL={local_url}\nAIRFLOW_UI_URL={ui_url}\n")
        output.write(f"AIRFLOW_READ_USER={VIEWER}\nAIRFLOW_READ_PASSWORD={password}\n")
        pending = Path(output.name)
    os.replace(pending, CONFIG)
    print("Compte Airflow en lecture configuré dans frontend/.env.local.")


if __name__ == "__main__":
    configure()
