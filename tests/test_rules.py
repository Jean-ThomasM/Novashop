from datetime import datetime

import pandas as pd

from etl.domain.rules import transform_categories

NOW = datetime(2026, 11, 30, 12, 0, 0)


def test_transform_categories_nominal_dedup_and_rejects():
    df_raw = pd.DataFrame(
        [
            # Version ancienne de la categorie 1 (doit etre ecrasee)
            {
                "categorie_id": "1",
                "libelle": "Ancien nom",
                "updated_at": "2026-01-01 10:00:00",
            },
            # Version recente de la categorie 1 avec espaces autour
            {
                "categorie_id": " 1 ",
                "libelle": "  Informatique  ",
                "updated_at": "2026-02-01 10:00:00",
            },
            # Rejet 1 : ID invalide
            {
                "categorie_id": "abc",
                "libelle": "Audio",
                "updated_at": "2026-02-01 10:00:00",
            },
            # Rejet 2 : libelle vide apres strip
            {
                "categorie_id": "2",
                "libelle": "   ",
                "updated_at": "2026-02-01 10:00:00",
            },
        ]
    )

    valid, rejected = transform_categories(df_raw, NOW)

    assert len(valid) == 1
    assert valid.iloc[0]["categorie_id"] == 1
    assert valid.iloc[0]["libelle"] == "Informatique"
    assert valid.iloc[0]["date_traitement"] == NOW

    assert len(rejected) == 2
    assert list(rejected["motif_rejet"]) == ["categorie_id invalide", "libelle vide"]


def test_transform_categories_handles_nan_and_none():
    df_raw = pd.DataFrame(
        [
            {"categorie_id": "1", "libelle": None, "updated_at": "2026-02-01 10:00:00"},
            {"categorie_id": "2", "libelle": float("nan"), "updated_at": "2026-02-01 10:00:00"},
        ]
    )

    valid, rejected = transform_categories(df_raw, NOW)

    assert valid.empty
    assert len(rejected) == 2
    assert list(rejected["motif_rejet"]) == ["libelle vide", "libelle vide"]
