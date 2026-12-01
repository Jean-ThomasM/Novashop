from pathlib import Path

import pandas as pd


def read_csv_raw(file_path: Path) -> pd.DataFrame:
    """Lit un fichier CSV brut sans inference de type ni conversion NaN."""
    if not file_path.exists():
        raise FileNotFoundError(f"Fichier source introuvable : {file_path}")

    return pd.read_csv(
        file_path,
        dtype=str,
        keep_default_na=False,
        encoding="utf-8",
    )


def write_rejects(df_rejected: pd.DataFrame, output_path: Path) -> int:
    """Ecrit les lignes rejetees dans un CSV si le DataFrame n'est pas vide."""
    if df_rejected.empty:
        return 0

    output_path.parent.mkdir(parents=True, exist_ok=True)
    df_rejected.to_csv(output_path, index=False, encoding="utf-8")
    return len(df_rejected)
