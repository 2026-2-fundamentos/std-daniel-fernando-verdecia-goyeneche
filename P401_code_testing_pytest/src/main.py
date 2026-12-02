from pathlib import Path

import pandas as pd


def main():
    here = Path(__file__).resolve().parent
    root = next((p for p in [here, *here.parents] if (p / "tests").is_dir()), here)
    drivers = pd.read_csv(next(root.rglob("*drivers.csv")))
    timesheet = pd.read_csv(next(root.rglob("*timesheet.csv")))

    certified = drivers.loc[drivers["certified"] == "Y", ["driverId", "name"]]
    totals = (
        certified.merge(timesheet, on="driverId")
        .groupby(["driverId", "name"], as_index=False)[["hours-logged", "miles-logged"]]
        .sum()
    )

    submission_dir = root / "submission"
    submission_dir.mkdir(exist_ok=True)
    totals.to_csv(submission_dir / "certified_driver_totals.csv", index=False)


if __name__ == "__main__":
    main()