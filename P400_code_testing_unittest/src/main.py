from pathlib import Path

import pandas as pd


def main():
    here = Path(__file__).resolve().parent
    root = next((p for p in [here, *here.parents] if (p / "tests").is_dir()), here)
    data = pd.read_csv(next(root.rglob("*daily_operations.csv")))

    totals = data.groupby("factory_id", as_index=False)["daily_units_produced"].sum()

    submission_dir = root / "submission"
    submission_dir.mkdir(exist_ok=True)
    totals.to_csv(submission_dir / "factory_totals.csv", index=False)


if __name__ == "__main__":
    main()