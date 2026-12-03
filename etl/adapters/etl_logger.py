import csv
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

COLONNES = [
    "date_traitement",
    "pipeline",
    "etape",
    "fichier_entree",
    "cible",
    "heure_debut",
    "heure_fin",
    "duree_s",
    "lignes_traitees",
    "lignes_rejetees",
    "statut",
    "message",
]


@dataclass
class Etape:
    """Resultat d'une etape, complete par l'appelant pendant le traitement."""

    lignes_traitees: int = 0
    lignes_rejetees: int = 0
    statut: str = "ok"
    message: str = "chargement reussi"


def _ecrire_ligne(log_path: Path, ligne: dict) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    nouveau = not log_path.exists() or log_path.stat().st_size == 0
    with log_path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLONNES)
        if nouveau:
            writer.writeheader()
        writer.writerow(ligne)


@contextmanager
def journaliser(
    log_path: Path,
    pipeline: str,
    etape: str,
    fichier_entree: str,
    cible: str,
    date_traitement: datetime,
) -> Iterator[Etape]:
    """Ajoute une ligne a etl_log.csv a la fin de l'etape, y compris en cas d'erreur."""
    resultat = Etape()
    debut = datetime.now()
    try:
        yield resultat
    except Exception as exc:
        resultat.statut = "error"
        resultat.message = " ".join(f"{type(exc).__name__}: {exc}".split())
        raise
    finally:
        fin = datetime.now()
        _ecrire_ligne(
            log_path,
            {
                "date_traitement": date_traitement.isoformat(sep=" ", timespec="seconds"),
                "pipeline": pipeline,
                "etape": etape,
                "fichier_entree": fichier_entree,
                "cible": cible,
                "heure_debut": debut.isoformat(sep=" ", timespec="milliseconds"),
                "heure_fin": fin.isoformat(sep=" ", timespec="milliseconds"),
                "duree_s": f"{(fin - debut).total_seconds():.3f}",
                "lignes_traitees": resultat.lignes_traitees,
                "lignes_rejetees": resultat.lignes_rejetees,
                "statut": resultat.statut,
                "message": resultat.message,
            },
        )
