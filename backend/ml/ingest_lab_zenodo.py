"""ingest_lab_zenodo.py - Build cleaned experimental biochar yield CSV from peer-reviewed open data.

Primary source:
  Zenodo Record 13645157 (DOI: 10.5281/zenodo.13645157)
  "Machine Learning-Driven Insights to Capture Hidden Feedstock Effects..."
  Files: SI_Data.xlsx (1,674 laboratory pyrolysis records across 139 literature sources),
         SI_Data_References.xlsx (bibliographic DOIs & authors).

Strict Scientific Integrity Rules:
  - Preserves exact published experimental rows; never synthesizes or extrapolates yields.
  - Coerces numeric columns cleanly; drops rows without valid experimental Biochar Yield (%)
    or pyrolysis temperature.
  - Records canonical feedstock aliases alongside original feedstock labels so downstream
    GroupKFold splits and /api/predict-biochar OneHotEncoder align without lookup mismatch.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LAB_DIR = ROOT / "data" / "lab"
CSV_OUT = LAB_DIR / "biochar_experiments.csv"
SOURCES_MD = LAB_DIR / "SOURCES.md"

FEEDSTOCK_CANONICAL_MAP = {
    "wheat straw": "wheat_straw",
    "rice husk": "rice_husk",
    "rice straw": "rice_straw",
    "corncob": "maize_stover",
    "corn cob": "maize_stover",
    "corn stover": "maize_stover",
    "sugarcane bagasse": "sugarcane_trash",
    "sugarcane trash": "sugarcane_trash",
}


def canonicalize_feedstock(raw: str) -> str:
    clean = " ".join(str(raw).strip().lower().split())
    if clean in FEEDSTOCK_CANONICAL_MAP:
        return FEEDSTOCK_CANONICAL_MAP[clean]
    return clean.replace(" ", "_").replace("-", "_").replace(".", "").replace("(", "").replace(")", "")


def ingest_zenodo_excel(si_data_path: Path, si_refs_path: Path | None = None) -> pd.DataFrame:
    df = pd.read_excel(si_data_path)
    refs_df = pd.read_excel(si_refs_path) if si_refs_path and si_refs_path.exists() else None

    out = pd.DataFrame()
    out["raw_feedstock_type"] = df["Feed Stock Type"].astype(str).str.strip()
    out["feedstock_type"] = out["raw_feedstock_type"].map(canonicalize_feedstock)

    # Convert Raw Material Supply (g) -> dry_mass_kg; keep NaN if absent so imputer handles honestly
    supply_g = pd.to_numeric(df["Raw Material Supply (g)"], errors="coerce")
    out["dry_mass_kg"] = (supply_g / 1000.0).round(6)
    out["moisture_pct"] = pd.to_numeric(df["Moisture (%)"], errors="coerce")
    out["ash_pct"] = pd.to_numeric(df["Ash"], errors="coerce")
    out["volatile_matter_pct"] = pd.to_numeric(df["VM"], errors="coerce")
    out["fixed_carbon_pct"] = pd.to_numeric(df["FC"], errors="coerce")
    out["carbon_pct"] = pd.to_numeric(df["Carbon"], errors="coerce")
    out["hydrogen_pct"] = pd.to_numeric(df["Hydrogen"], errors="coerce")
    out["nitrogen_pct"] = pd.to_numeric(df["Nitrogen"], errors="coerce")
    out["oxygen_pct"] = pd.to_numeric(df["Oxygen"], errors="coerce")
    out["temperature_c"] = pd.to_numeric(df["Temperature (C )"], errors="coerce")
    out["residence_time_min"] = pd.to_numeric(df["Residence Time (min)"], errors="coerce")
    out["heating_rate_c_min"] = pd.to_numeric(df["Heating Rate (C/min)"], errors="coerce")
    out["biochar_yield_pct"] = pd.to_numeric(df["Biochar Yield (%)"], errors="coerce")
    out["reference_id"] = pd.to_numeric(df["References 1"], errors="coerce").astype("Int64")

    # Keep only valid published experimental yield & pyrolysis temperature records
    valid = (
        out["biochar_yield_pct"].between(0.5, 95.0, inclusive="both")
        & out["temperature_c"].between(150.0, 1300.0, inclusive="both")
        & out["feedstock_type"].ne("")
        & out["feedstock_type"].ne("nan")
    )
    cleaned = out.loc[valid].reset_index(drop=True)

    LAB_DIR.mkdir(parents=True, exist_ok=True)
    cleaned.to_csv(CSV_OUT, index=False)

    crop_keys = {"wheat_straw", "rice_husk", "rice_straw", "maize_stover", "sugarcane_trash", "cotton_stalk", "rapeseed_stalk", "oat_straw", "sunflower_bagasse"}
    crop_n = int(cleaned["feedstock_type"].isin(crop_keys).sum())
    top_counts = cleaned["feedstock_type"].value_counts().head(12)

    lines = [
        "# Experimental Laboratory Biochar Dataset Sources",
        "",
        "- **Primary compilation DOI:** `10.5281/zenodo.13645157` (`SI_Data.xlsx`, `SI_Data_References.xlsx`)",
        f"- **Cleaned experimental records:** {len(cleaned)} valid slow/fast pyrolysis measurements (out of {len(df)} source rows)",
        f"- **Agricultural residue / stalk / husk subset:** {crop_n} records across wheat straw, rice husk, maize/corncob, sugarcane bagasse, cotton stalk, rapeseed stalk, sunflower bagasse, oat straw",
        f"- **Distinct feedstock groups:** {cleaned['feedstock_type'].nunique()}",
        "",
        "## Top Feedstock Groups in Cleaned CSV",
        "",
        "| Canonical Feedstock | Count |",
        "|---|---:|",
    ]
    for k, v in top_counts.items():
        lines.append(f"| `{k}` | {int(v)} |")

    if refs_df is not None and not refs_df.empty:
        lines += ["", "## Sample Included Peer-Reviewed Literature Sources (from SI_Data_References.xlsx)", ""]
        for _, row in refs_df.head(15).iterrows():
            idx = row.get("#", "")
            title = str(row.get("Title", "")).strip().replace("\n", " ")
            link = str(row.get("Web Page Link", "")).strip()
            lines.append(f"- **[{idx}]** {title} — {link}")

    SOURCES_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return cleaned


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--si-data",
        type=Path,
        default=Path(r"C:\Users\kanav\.gemini\antigravity\brain\bcdbf276-8930-455b-8bc1-437209162ef5\scratch\SI_Data.xlsx"),
    )
    parser.add_argument(
        "--si-refs",
        type=Path,
        default=Path(r"C:\Users\kanav\.gemini\antigravity\brain\bcdbf276-8930-455b-8bc1-437209162ef5\scratch\SI_Data_References.xlsx"),
    )
    args = parser.parse_args()
    cleaned_df = ingest_zenodo_excel(args.si_data, args.si_refs)
    print(f"Wrote {len(cleaned_df)} real experimental rows to {CSV_OUT}")
