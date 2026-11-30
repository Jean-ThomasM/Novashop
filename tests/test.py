from pathlib import Path

import pandas as pd

categ_csv_path = Path("./lots_1_et_2/lot1/categories.csv")

file = pd.read_csv(categ_csv_path)

print(file)
