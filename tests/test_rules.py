from datetime import datetime

import pandas as pd

from etl.domain.rules import (
    transform_categories,
    transform_clients,
    transform_produits,
    transform_ventes,
)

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


def test_transform_clients_dedup_normalization_and_rejects():
    df_raw = pd.DataFrame(
        [
            # Doublon ancien (doit etre ecrase)
            {
                "client_id": "1",
                "nom": "dupont",
                "prenom": "jean",
                "email": "JEAN@EXAMPLE.COM",
                "telephone": "",
                "adresse": "1 rue A",
                "ville": "Nice",
                "code_postal": "06000",
                "date_naissance": "1990-05-10",
                "updated_at": "2026-01-01 10:00:00",
            },
            # Doublon recent avec normalisation et CP commencant par 0
            {
                "client_id": "1",
                "nom": "  dupont ",
                "prenom": " jean-thomas ",
                "email": "JEAN@EXAMPLE.COM",
                "telephone": "",
                "adresse": "2 rue B",
                "ville": "Nice",
                "code_postal": "06000",
                "date_naissance": "1990-05-10",
                "updated_at": "2026-02-01 10:00:00",
            },
            # Rejet email invalide
            {
                "client_id": "2",
                "nom": "Martin",
                "prenom": "Luc",
                "email": "pas-un-email",
                "telephone": "0601020304",
                "adresse": "3 rue C",
                "ville": "Lyon",
                "code_postal": "69003",
                "date_naissance": "1985-01-01",
                "updated_at": "2026-02-01 10:00:00",
            },
            # Rejet code postal sur 4 chiffres
            {
                "client_id": "3",
                "nom": "Bernard",
                "prenom": "Paul",
                "email": "paul@example.com",
                "telephone": "",
                "adresse": "4 rue D",
                "ville": "Paris",
                "code_postal": "7501",
                "date_naissance": "1985-01-01",
                "updated_at": "2026-02-01 10:00:00",
            },
            # Rejet date de naissance future
            {
                "client_id": "4",
                "nom": "Petit",
                "prenom": "Leo",
                "email": "leo@example.com",
                "telephone": "",
                "adresse": "5 rue E",
                "ville": "Lille",
                "code_postal": "59000",
                "date_naissance": "2099-01-01",
                "updated_at": "2026-02-01 10:00:00",
            },
        ]
    )

    valid, rejected = transform_clients(df_raw, NOW)

    assert len(valid) == 1
    row = valid.iloc[0]
    assert row["client_id"] == 1
    assert row["nom"] == "DUPONT"
    assert row["prenom"] == "Jean-Thomas"
    assert row["email"] == "jean@example.com"
    assert row["telephone"] is None
    assert row["code_postal"] == "06000"
    assert row["adresse"] == "2 rue B"

    assert len(rejected) == 3
    assert list(rejected["motif_rejet"]) == [
        "email invalide",
        "code_postal invalide",
        "date_naissance invalide",
    ]


def test_transform_produits_dedup_fk_and_rejects():
    valid_categories = {1, 2}
    df_raw = pd.DataFrame(
        [
            # Version ancienne du produit 10 (doit etre ecrasee)
            {
                "produit_id": "10",
                "nom": "Clavier V1",
                "categorie_id": "1",
                "prix_unitaire": "49.90",
                "stock": "5",
                "updated_at": "2026-01-01 10:00:00",
            },
            # Version recente avec virgule decimale
            {
                "produit_id": "10",
                "nom": "  Clavier Mecanique  ",
                "categorie_id": "1",
                "prix_unitaire": "59,90",
                "stock": "12",
                "updated_at": "2026-02-01 10:00:00",
            },
            # Rejet 1 : categorie_id absente du referentiel
            {
                "produit_id": "11",
                "nom": "Ecran 4K",
                "categorie_id": "99",
                "prix_unitaire": "299.00",
                "stock": "3",
                "updated_at": "2026-02-01 10:00:00",
            },
            # Rejet 2 : prix nul ou negatif
            {
                "produit_id": "12",
                "nom": "Souris",
                "categorie_id": "2",
                "prix_unitaire": "0",
                "stock": "10",
                "updated_at": "2026-02-01 10:00:00",
            },
            # Rejet 3 : stock negatif
            {
                "produit_id": "13",
                "nom": "Casque",
                "categorie_id": "2",
                "prix_unitaire": "79.00",
                "stock": "-2",
                "updated_at": "2026-02-01 10:00:00",
            },
        ]
    )

    valid, rejected = transform_produits(df_raw, valid_categories, NOW)

    assert len(valid) == 1
    row = valid.iloc[0]
    assert row["produit_id"] == 10
    assert row["nom"] == "Clavier Mecanique"
    assert row["categorie_id"] == 1
    assert row["prix_unitaire"] == 59.90
    assert row["stock"] == 12
    assert row["date_traitement"] == NOW

    assert len(rejected) == 3
    assert list(rejected["motif_rejet"]) == [
        "categorie_id inconnue",
        "prix_unitaire invalide",
        "stock invalide",
    ]


def test_transform_ventes_dedup_fks_and_rejects():
    valid_clients = {100}
    valid_products = {10}
    df_raw = pd.DataFrame(
        [
            # Version ancienne de la vente 1 (doit etre ecrasee)
            {
                "vente_id": "1",
                "client_id": "100",
                "produit_id": "10",
                "date_vente": "2026-02-01 09:00:00",
                "quantite": "1",
                "montant_total": "59.90",
                "updated_at": "2026-02-01 09:00:00",
            },
            # Version recente avec virgule decimale
            {
                "vente_id": "1",
                "client_id": "100",
                "produit_id": "10",
                "date_vente": "2026-02-01 09:00:00",
                "quantite": "2",
                "montant_total": "119,80",
                "updated_at": "2026-02-01 09:15:00",
            },
            # Rejet 1 : client_id inconnu
            {
                "vente_id": "2",
                "client_id": "999",
                "produit_id": "10",
                "date_vente": "2026-02-01 10:00:00",
                "quantite": "1",
                "montant_total": "59.90",
                "updated_at": "2026-02-01 10:00:00",
            },
            # Rejet 2 : produit_id inconnu
            {
                "vente_id": "3",
                "client_id": "100",
                "produit_id": "888",
                "date_vente": "2026-02-01 10:00:00",
                "quantite": "1",
                "montant_total": "59.90",
                "updated_at": "2026-02-01 10:00:00",
            },
            # Rejet 3 : quantite nulle
            {
                "vente_id": "4",
                "client_id": "100",
                "produit_id": "10",
                "date_vente": "2026-02-01 10:00:00",
                "quantite": "0",
                "montant_total": "59.90",
                "updated_at": "2026-02-01 10:00:00",
            },
            # Rejet 4 : montant negatif
            {
                "vente_id": "5",
                "client_id": "100",
                "produit_id": "10",
                "date_vente": "2026-02-01 10:00:00",
                "quantite": "1",
                "montant_total": "-10.00",
                "updated_at": "2026-02-01 10:00:00",
            },
            # Rejet 5 : date_vente dans le futur
            {
                "vente_id": "6",
                "client_id": "100",
                "produit_id": "10",
                "date_vente": "2099-01-01 10:00:00",
                "quantite": "1",
                "montant_total": "59.90",
                "updated_at": "2026-02-01 10:00:00",
            },
        ]
    )

    valid, rejected = transform_ventes(df_raw, valid_clients, valid_products, NOW)

    assert len(valid) == 1
    row = valid.iloc[0]
    assert row["vente_id"] == 1
    assert row["client_id"] == 100
    assert row["produit_id"] == 10
    assert row["quantite"] == 2
    assert row["montant_total"] == 119.80
    assert row["date_traitement"] == NOW

    assert len(rejected) == 5
    assert list(rejected["motif_rejet"]) == [
        "client_id inconnu",
        "produit_id inconnu",
        "quantite invalide",
        "montant_total invalide",
        "date_vente invalide",
    ]
