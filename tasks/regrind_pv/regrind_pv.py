"""Add the missing production versions of the regrind alt BOM (one-time request 2026-12-07).

    python tasks\\regrind_pv\\regrind_pv.py tasks\\regrind_pv\\regrind_input.xlsx [--run] [--slow]

See README.md in this folder.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))   # use the routing package

import pandas as pd

from routing.core.clean import clean_string, to_sap_matnr
from routing.core.config import PLANT
from routing.core.db import query_in_batches, snowflake_session
from routing.core.excel import read_input
from routing.model.entities import (VERSION_TEXT_LIMIT, ProductionVersion, Routing, RoutingKey,
                                    next_version_number)

DB = "MLX_DATALAKE.MLX_SAP_ECC"
REGRIND = "REGRIND"
OUTPUT_SHEET = "Regrind PV"

SQL_ALT_BOMS = f"""
SELECT DISTINCT LTRIM(m.MATNR,'0') MATERIAL, LTRIM(m.STLAL,'0') ALT_BOM, TRIM(s.STKTX) BOM_TEXT
FROM {DB}.MAST m
JOIN {DB}.STKO s ON m.STLNR = s.STLNR AND m.STLAL = s.STLAL AND s.DW_SOFT_DELETE_FLAG = 0
WHERE m.STLAN = '1' AND m.WERKS = %s AND s.STLST = '01' AND m.DW_SOFT_DELETE_FLAG = 0
  AND m.MATNR IN ({{placeholders}})
"""

SQL_ROUTINGS = f"""
SELECT DISTINCT LTRIM(ma.MATNR,'0') MATERIAL, ma.PLNNR GRP, LTRIM(ma.PLNAL,'0') GC, pk.KTEXT, pk.STATU
FROM {DB}.MAPL ma
JOIN {DB}.PLKO pk ON pk.MANDT = ma.MANDT AND pk.PLNTY = ma.PLNTY AND pk.PLNNR = ma.PLNNR
  AND pk.PLNAL = ma.PLNAL AND pk.DW_SOFT_DELETE_FLAG = 0
WHERE ma.PLNTY = 'N' AND ma.WERKS = %s AND ma.LOEKZ = ' ' AND ma.DW_SOFT_DELETE_FLAG = 0
  AND pk.LOEKZ = ' ' AND pk.DELKZ = ' ' AND ma.MATNR IN ({{placeholders}})
"""

SQL_VERSIONS = f"""
SELECT LTRIM(MATNR,'0') MATERIAL, PLNNR GRP, LTRIM(ALNAL,'0') GC, LTRIM(STLAL,'0') ALT_BOM,
       VERID, TRIM(TEXT1) TEXT1
FROM {DB}.MKAL
WHERE WERKS = %s AND PLNTY = 'N' AND DW_SOFT_DELETE_FLAG = 0 AND MATNR IN ({{placeholders}})
"""

COLUMNS = ["Material", "Regrind Alt BOM", "BOM Text", "group", "group counter", "Routing Description",
           "New Version Text", "RESULT"]


def version_text(routing, alt_bom, b1_texts):
    """Same text as the routing's alt BOM 1 version with B1 -> B<alt>, so the pair stays aligned;
    else the standard '<routing description> B<alt>'. ValueError when longer than 40.
    b1_texts = texts of the versions on alt BOM 1 only (a version on another alt BOM may still say
    B1 by mistake, e.g. 559172220 MD55917/18 0008)."""
    for text in b1_texts:
        if re.search(r"\bB1$", text):
            candidate = re.sub(r"\bB1$", f"B{alt_bom}", text)
            if len(candidate) <= VERSION_TEXT_LIMIT:
                return candidate
    return ProductionVersion.text_for(routing, alt_bom)


def find_gaps(materials, conn=None):
    sap_numbers = [to_sap_matnr(m) for m in materials]
    with snowflake_session(conn) as c:
        boms = query_in_batches(c, SQL_ALT_BOMS, sap_numbers, params_before=(PLANT,))
        routings = query_in_batches(c, SQL_ROUTINGS, sap_numbers, params_before=(PLANT,))
        versions = query_in_batches(c, SQL_VERSIONS, sap_numbers, params_before=(PLANT,))

    rows = []
    for material in materials:
        own = boms[boms.MATERIAL == material]
        regrind = own[own.BOM_TEXT.str.upper().str.contains(REGRIND, na=False)]
        others = own[own.ALT_BOM != "1"].drop_duplicates("ALT_BOM")
        if regrind.empty and len(others) == 1:     # BOM text left blank: the only alt BOM besides 1
            text = clean_string(others.BOM_TEXT.iloc[0])
            regrind = others.assign(BOM_TEXT=f"(blank, assumed regrind) {text}".strip())
        if regrind.empty:
            rows.append({"Material": material, "RESULT": "no active regrind alt BOM"})
            continue
        for bom in regrind.itertuples():
            alt_bom = int(bom.ALT_BOM)
            for r in routings[routings.MATERIAL == material].sort_values(["GRP", "GC"]).itertuples():
                routing = Routing(RoutingKey(material, r.GRP, r.GC), clean_string(r.KTEXT), clean_string(r.STATU))
                on_routing = versions[(versions.MATERIAL == material) & (versions.GRP == r.GRP) & (versions.GC == r.GC)]
                if routing.is_trial or (on_routing.ALT_BOM == str(alt_bom)).any():
                    continue
                row = {"Material": material, "Regrind Alt BOM": alt_bom, "BOM Text": bom.BOM_TEXT,
                       "group": r.GRP, "group counter": r.GC, "Routing Description": routing.description}
                if routing.status != "4":
                    row["RESULT"] = f"skipped: routing status {routing.status}"
                else:
                    try:
                        b1_texts = list(on_routing[on_routing.ALT_BOM == "1"].TEXT1.map(clean_string))
                        row["New Version Text"] = version_text(routing, alt_bom, b1_texts)
                    except ValueError as error:
                        row["RESULT"] = f"skipped: {error}"
                rows.append(row)
    return pd.DataFrame(rows, columns=COLUMNS).astype({"RESULT": object})


def add_versions(gaps, slow=False):
    """One MM02 session per material; RESULT per gap row. A text already in the MM02 list is not
    created again (Snowflake can be behind SAP, e.g. a rerun right after a run)."""
    from routing.sap.screens import mm02
    from routing.sap.session import SapSession
    sap = SapSession.connect(slow=slow)
    todo = gaps[gaps["RESULT"].isna() & gaps["New Version Text"].notna()]
    for material, group in todo.groupby("Material", sort=False):
        try:
            mm02.open_versions(sap, material)
            on_screen = mm02.read_version_texts(sap)
            numbers = list(on_screen)
            by_text = {t.strip().upper(): v for v, t in on_screen.items() if t}
            results, created = {}, 0
            for index, gap in group.iterrows():
                text = gap["New Version Text"]
                if text.strip().upper() in by_text:
                    results[index] = f"already in SAP: {by_text[text.strip().upper()]}"
                    continue
                version = next_version_number(numbers)
                key = RoutingKey(material, gap["group"], gap["group counter"])
                warning = mm02.add_version(sap, version, text, key, int(gap["Regrind Alt BOM"]))
                numbers.append(version)
                created += 1
                results[index] = f"created {version}" + (f" (warning: {warning})" if warning else "")
            message = mm02.close_and_save(sap, f"production versions of {material}")
            for index, result in results.items():      # only after the save went through
                gaps.at[index, "RESULT"] = result
            print(f"{material}: {created} version(s). {message}")
        except Exception as error:
            for index in group.index:
                gaps.at[index, "RESULT"] = f"failed, not saved: {error}"
            print(f"{material}: failed - {error}")
            try:
                sap.reset()                         # /n + close popups: leave the material without saving
            except Exception as reset_error:
                print(f"SAP reset failed ({reset_error}) - stopped, check SAP before running again")
                break
    return gaps


def _key(material, group, counter):
    return clean_string(material).lstrip("0"), clean_string(group), clean_string(counter).lstrip("0")


def run(path, do_run=False, slow=False):
    """FILE with only 'Material' -> every gap of the material. FILE with 'group' / 'group counter'
    (e.g. an edited *_regrind_pv.xlsx) -> only those rows; rows with RESULT 'created ...' or
    'already in SAP ...' are skipped."""
    source = read_input(path, dtype=str)
    materials = list(dict.fromkeys(clean_string(m).lstrip("0") for m in source["Material"] if clean_string(m)))
    gaps = find_gaps(materials)
    if {"group", "group counter"} <= set(source.columns):
        result = source["RESULT"] if "RESULT" in source else pd.Series("", index=source.index)
        done = result.fillna("").str.startswith(("created", "already in SAP"))
        wanted = {_key(*r) for r in source.loc[~done, ["Material", "group", "group counter"]].itertuples(index=False)}
        gaps = gaps[[_key(m, g, c) in wanted for m, g, c in
                     zip(gaps["Material"], gaps["group"].fillna(""), gaps["group counter"].fillna(""))]].copy()
    if do_run:
        gaps = add_versions(gaps, slow=slow)
    else:
        gaps.loc[gaps["RESULT"].isna(), "RESULT"] = "planned (dry run)"
    if gaps.empty:
        gaps = pd.DataFrame([{"RESULT": "no missing regrind version"}], columns=COLUMNS)
    print(gaps.to_string(index=False))
    try:
        with pd.ExcelWriter(path, engine="openpyxl", mode="a", if_sheet_exists="replace") as writer:
            gaps.to_excel(writer, sheet_name=OUTPUT_SHEET, index=False)
    except PermissionError:                     # Excel open: keep the result, SAP work may be done already
        path = Path(path).with_name(Path(path).stem + "_regrind_pv.csv")
        gaps.to_csv(path, index=False, encoding="utf-8-sig")
        print(f"Excel file is open - result written to {path} instead")
        return path
    print(f"Written to: {path} (sheet '{OUTPUT_SHEET}')")
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", help="Excel, first sheet with a 'Material' column")
    parser.add_argument("--run", action="store_true", help="create in SAP (default: plan only)")
    parser.add_argument("--slow", action="store_true", help="wait after every SAP action (watch / debug)")
    args = parser.parse_args()
    run(args.file, do_run=args.run, slow=args.slow)
