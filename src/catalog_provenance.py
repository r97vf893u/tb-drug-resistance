"""Compares the catalog rendering carried by the CRyPTIC tables against the
published WHO workbook.

Two artifacts in this project are both referred to as the WHO 2023 catalog. The
EFFECTS and PREDICTIONS tables carry a rendering identified as
WHO-UCN-GTB-PCI-2023.5, while who_catalog.py reads the published workbook
WHO-UCN-TB-2023.7-eng.xlsx. This script establishes which identifiers are
actually present, joins the two on the WHO HGVS variant string that the tables
embed in their EVIDENCE column, and reports whether the two renderings assign the
same confidence grading to the variants that occur in the cohort.

The result is a provenance record and not a test. The summary is written to
eda/catalog_provenance.json.
"""

import ast
import json
import warnings
from pathlib import Path

import pandas as pd

from who_catalog import CATALOG_PATTERN, catalog_file

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "Datasets"

# The master sheet carries two header rows above the column names.
HEADER_ROW = 2

GRADING_COLUMN = "FINAL CONFIDENCE GRADING"
HGVS_KEY = "WHO HGVS"

REPORT = ROOT / "eda" / "catalog_provenance.json"


def drug_names(data_dir=DATA):
    """Three letter code to upper case drug name, as the workbook spells it."""
    codes = pd.read_csv(data_dir / "DRUG_CODES.csv")
    return dict(zip(codes["DRUG_3_LETTER_CODE"], codes["DRUG_NAME"].str.upper(),
                    strict=True))


def catalog_identifiers(path, columns):
    """Every catalog name and version present in a table, with row counts.

    Releases before 3.1 shipped two renderings in the same table, so the count is
    reported rather than assumed to be one.
    """
    frame = pd.read_parquet(path, columns=columns).reset_index()
    present = frame.groupby(columns, observed=True).size()
    return {" ".join(map(str, key)): int(n) for key, n in present.items()}


def evidence_fields(blob):
    """The WHO HGVS string and confidence grading a table row carries, if any.

    Rows produced by a reporting rule rather than by a catalog entry carry
    neither, so they are excluded from the comparison rather than counted as
    disagreements.
    """
    try:
        record = ast.literal_eval(blob) if isinstance(blob, str) else blob
        return record.get(HGVS_KEY), record.get(GRADING_COLUMN)
    except (ValueError, SyntaxError, AttributeError):
        return None, None


def table_gradings(data_dir=DATA):
    """One row per drug and variant graded by the rendering the tables carry."""
    effects = pd.read_parquet(
        data_dir / "EFFECTS.parquet",
        columns=["DRUG", "GENE", "MUTATION", "PREDICTION", "EVIDENCE"],
    ).reset_index()

    variants = effects.drop_duplicates(["DRUG", "GENE", "MUTATION"]).copy()
    variants[["hgvs", "grading_tables"]] = variants["EVIDENCE"].apply(
        lambda blob: pd.Series(evidence_fields(blob))
    )
    variants["drug_name"] = variants["DRUG"].astype(str).map(drug_names(data_dir))

    graded = variants.dropna(subset=["hgvs", "grading_tables"])
    return variants, graded


def workbook_gradings(path):
    """One row per drug and variant graded by the published workbook."""
    # openpyxl warns about a conditional formatting extension nothing here reads.
    # Scoped, so every other warning still surfaces.
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Conditional Formatting extension")
        book = pd.read_excel(path, sheet_name=0, header=HEADER_ROW)

    book = book[["drug", "variant", GRADING_COLUMN]].copy()
    book["drug_name"] = book["drug"].astype(str).str.upper()
    book = book.rename(columns={"variant": "hgvs", GRADING_COLUMN: "grading_workbook"})
    return book.drop_duplicates(["drug_name", "hgvs"])


def compare(data_dir=DATA):
    """Join the two renderings and report where they agree."""
    path = catalog_file(data_dir)
    if path is None:
        raise SystemExit(
            f"No workbook matching {CATALOG_PATTERN} in {data_dir}. "
            "The comparison needs the published catalog present."
        )

    variants, graded = table_gradings(data_dir)
    book = workbook_gradings(path)

    merged = graded.merge(
        book[["drug_name", "hgvs", "grading_workbook"]],
        on=["drug_name", "hgvs"],
        how="left",
    )
    matched = merged.dropna(subset=["grading_workbook"]).copy()
    matched["agrees"] = (
        matched["grading_tables"].astype(str).str.strip()
        == matched["grading_workbook"].astype(str).str.strip()
    )

    disagreements = matched.loc[
        ~matched["agrees"],
        ["drug_name", "GENE", "MUTATION", "hgvs", "grading_tables", "grading_workbook"],
    ]

    return provenance_record(path, data_dir, variants, graded, merged, matched), disagreements


def provenance_record(path, data_dir, variants, graded, merged, matched):
    """Counts behind the comparison, with the identifiers each table carries."""
    return {
        "workbook": path.name,
        "identifiers_in_effects": catalog_identifiers(
            data_dir / "EFFECTS.parquet", ["CATALOGUE_NAME", "CATALOGUE_VERSION"]
        ),
        "identifiers_in_predictions": catalog_identifiers(
            data_dir / "PREDICTIONS.parquet", ["CATALOGUE_NAME", "CATALOGUE_VERSION"]
        ),
        "variant_drug_pairs_in_tables": int(len(variants)),
        "carrying_a_catalog_grading": int(len(graded)),
        "matched_in_workbook": int(len(matched)),
        "unmatched_in_workbook": int(merged["grading_workbook"].isna().sum()),
        "agreement": round(float(matched["agrees"].mean()), 4) if len(matched) else None,
        "disagreements": int((~matched["agrees"]).sum()),
    }


def disagreement_report(summary, disagreements):
    """Write the disagreeing rows, or state that the two renderings agree."""
    if not summary["disagreements"]:
        print("\nThe two renderings assign the same grading to every variant that "
              "occurs in the cohort, and the choice of rendering therefore has no "
              "observable effect on these tables. It remains a provenance question "
              "rather than a modeling one.")
        return

    out = ROOT / "eda" / "catalog_disagreements.csv"
    disagreements.to_csv(out, index=False)
    print(f"\nwritten to {out.relative_to(ROOT)}")
    print(disagreements.head(20).to_string(index=False))


def main():
    summary, disagreements = compare()

    print(f"workbook read: {summary['workbook']}")
    print(f"EFFECTS carries: {summary['identifiers_in_effects']}")
    print(f"PREDICTIONS carries: {summary['identifiers_in_predictions']}")
    print()
    print(f"drug and variant pairs in EFFECTS: {summary['variant_drug_pairs_in_tables']}")
    print(f"  carrying a catalog grading:    {summary['carrying_a_catalog_grading']}")
    print(f"  matched in the workbook:         {summary['matched_in_workbook']}")
    print(f"  not found in the workbook:       {summary['unmatched_in_workbook']}")
    print()
    print(f"grading agreement: {summary['agreement']}")
    print(f"disagreements:     {summary['disagreements']}")

    disagreement_report(summary, disagreements)

    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(json.dumps(summary, indent=2) + "\n")
    print(f"summary written to {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
