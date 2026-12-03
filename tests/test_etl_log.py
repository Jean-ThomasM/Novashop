import csv

import pytest

from etl import pipeline
from etl.adapters.etl_logger import COLONNES


@pytest.fixture
def env(tmp_path, monkeypatch):
    """Pipeline isole : sources, rejets et journaux temporaires, base simulee."""
    monkeypatch.setattr(pipeline.settings, "logs_dir", tmp_path / "logs")
    monkeypatch.setattr(pipeline.settings, "reject_dir", tmp_path / "rejects")
    monkeypatch.setattr(pipeline, "fetch_valid_ids", lambda *a: set(range(1, 1000)))
    for nom in ("categories", "clients", "produits", "ventes"):
        monkeypatch.setattr(pipeline, f"upsert_{nom}", lambda df, dsn: len(df))
    return tmp_path


def _lire(env):
    with (env / "logs" / "etl_log.csv").open(encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return reader.fieldnames, list(reader)


def test_lot1_trois_ok_et_ventes_skip(env):
    pipeline.run_etl_batch("lot1")

    colonnes, lignes = _lire(env)
    assert colonnes == COLONNES
    assert [ligne["statut"] for ligne in lignes] == ["ok", "ok", "ok", "skip"]
    assert lignes[1]["cible"] == "oltp.clients"
    assert lignes[1]["fichier_entree"] == "sources/lot1/clients.csv"
    assert lignes[1]["lignes_traitees"] == "500"


def test_erreur_journalisee_puis_relancee(env, monkeypatch):
    def panne(df, dsn):
        raise RuntimeError("base indisponible")

    monkeypatch.setattr(pipeline, "upsert_clients", panne)

    with pytest.raises(RuntimeError):
        pipeline.run_etl_batch("lot1")

    _, lignes = _lire(env)
    assert [ligne["statut"] for ligne in lignes] == ["ok", "error"]
    assert "base indisponible" in lignes[-1]["message"]


def test_lot_inexistant_en_erreur(env):
    with pytest.raises(FileNotFoundError):
        pipeline.run_etl_batch("lot_inconnu")

    _, lignes = _lire(env)
    assert [ligne["statut"] for ligne in lignes] == ["error"]
