#!/usr/bin/env python3
"""Read one official PLACSP open-data archive (ZIP of ATOM files) and keep the fields the integrity indicators need.

Two Parquet files per archive: `folders` (one row per tender file and version) and `awards` (one row per lot
result and winner). Only the newest version of each entry inside the archive is kept; the indicator build
repeats that across archives. Nothing is inferred here: values are the ones published in the XML.

  python etl/integridad_es/placsp_extract.py --zip main_2024.zip --family main --period 2024 --out-dir parts/
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import multiprocessing as mp
import re
import sys
import time
import zipfile
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from lxml import etree

ATOM = "{http://www.w3.org/2005/Atom}"
FOLDER_FIELDS = [
    "entry_id", "updated", "status", "folder_id", "link", "title", "buyer", "buyer_nif", "buyer_dir3", "buyer_platform_id",
    "buyer_profile", "buyer_type", "buyer_activity", "buyer_city", "buyer_postal", "buyer_parents", "contract_type", "subtype",
    "cpv", "nuts", "place", "estimated_eur", "budget_eur", "budget_tax_eur", "duration", "duration_unit", "procedure", "urgency",
    "system", "over_threshold", "submission_method", "deadline", "funding", "appeals", "n_lots", "n_results",
    "cn_date", "cd_date", "can_date", "form_date", "mod_date", "withdrawn_date", "n_mods", "mods",
]
AWARD_FIELDS = [
    "entry_id", "updated", "folder_id", "result_n", "lot_id", "result_code", "award_date", "contract_id", "contract_date",
    "offers", "sme_offers", "lowest_eur", "highest_eur", "abnormal", "sme_awarded", "winner_country", "n_winners",
    "winner", "winner_nif", "winner_id_type", "winner_nuts", "winner_city", "amount_eur", "amount_tax_eur",
    "lot_budget_eur", "description",
]
SPACES = re.compile(r"\s+")


def ln(el) -> str:
    tag = el.tag
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def txt(el) -> str | None:
    if el is None or el.text is None:
        return None
    value = SPACES.sub(" ", el.text).strip()
    return value or None


def num(el) -> float | None:
    value = txt(el)
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def kids(el, name):
    return [c for c in el if ln(c) == name] if el is not None else []


def kid(el, *path):
    for name in path:
        if el is None:
            return None
        el = next((c for c in el if ln(c) == name), None)
    return el


def date10(value: str | None) -> str | None:
    return value[:10] if value and len(value) >= 10 else None


def budget(project):
    amounts = kid(project, "BudgetAmount")
    return num(kid(amounts, "EstimatedOverallContractAmount")), num(kid(amounts, "TaxExclusiveAmount")), num(kid(amounts, "TotalAmount"))


def party_ids(party) -> dict[str, str]:
    out: dict[str, str] = {}
    for ident in kids(party, "PartyIdentification"):
        id_el = kid(ident, "ID")
        value = txt(id_el)
        if value:
            out.setdefault(id_el.get("schemeName") or "", value)
    return out


def parse_entry(entry) -> tuple[dict, list[dict]] | None:
    folder = next((c for c in entry if ln(c) == "ContractFolderStatus"), None)
    if folder is None:
        return None
    raw_id = txt(kid(entry, "id")) or ""
    row: dict = dict.fromkeys(FOLDER_FIELDS)
    row["entry_id"] = raw_id.rsplit("/", 1)[-1]
    row["updated"] = txt(kid(entry, "updated"))
    link = kid(entry, "link")
    row["link"] = link.get("href") if link is not None else None
    lots: dict[str, float | None] = {}
    results = []
    mods = []
    notices: dict[str, list[str]] = {}
    for child in folder:
        name = ln(child)
        if name == "ContractFolderID":
            row["folder_id"] = txt(child)
        elif name == "ContractFolderStatusCode":
            row["status"] = txt(child)
        elif name == "LocatedContractingParty":
            row["buyer_type"] = txt(kid(child, "ContractingPartyTypeCode"))
            row["buyer_activity"] = txt(kid(child, "ActivityCode"))
            row["buyer_profile"] = txt(kid(child, "BuyerProfileURIID"))
            party = kid(child, "Party")
            ids = party_ids(party) if party is not None else {}
            row["buyer_nif"], row["buyer_dir3"], row["buyer_platform_id"] = ids.get("NIF"), ids.get("DIR3"), ids.get("ID_PLATAFORMA")
            row["buyer"] = txt(kid(party, "PartyName", "Name"))
            row["buyer_city"] = txt(kid(party, "PostalAddress", "CityName"))
            row["buyer_postal"] = txt(kid(party, "PostalAddress", "PostalZone"))
            parents, node = [], kid(child, "ParentLocatedParty")
            while node is not None:
                parents.append(txt(kid(node, "PartyName", "Name")) or "")
                node = kid(node, "ParentLocatedParty")
            row["buyer_parents"] = " > ".join(parents) or None
        elif name == "ProcurementProject":
            title = txt(kid(child, "Name"))
            row["title"] = title[:400] if title else None
            row["contract_type"], row["subtype"] = txt(kid(child, "TypeCode")), txt(kid(child, "SubTypeCode"))
            row["estimated_eur"], row["budget_eur"], row["budget_tax_eur"] = budget(child)
            row["cpv"] = ",".join(v for v in (txt(kid(c, "ItemClassificationCode")) for c in kids(child, "RequiredCommodityClassification")) if v) or None
            place = kid(child, "RealizedLocation")
            row["nuts"], row["place"] = txt(kid(place, "CountrySubentityCode")), txt(kid(place, "CountrySubentity"))
            dur = kid(child, "PlannedPeriod", "DurationMeasure")
            row["duration"], row["duration_unit"] = num(dur), dur.get("unitCode") if dur is not None else None
        elif name == "ProcurementProjectLot":
            lots[txt(kid(child, "ID")) or str(len(lots) + 1)] = budget(kid(child, "ProcurementProject"))[1]
        elif name == "TenderResult":
            results.append(child)
        elif name == "TenderingTerms":
            row["funding"] = ",".join(v for v in (txt(c) for c in kids(child, "FundingProgramCode")) if v) or None
            row["appeals"] = num(kid(child, "ReceivedAppealQuantity"))
        elif name == "TenderingProcess":
            row["procedure"], row["urgency"] = txt(kid(child, "ProcedureCode")), txt(kid(child, "UrgencyCode"))
            row["system"], row["over_threshold"] = txt(kid(child, "ContractingSystemCode")), txt(kid(child, "OverThresholdIndicator"))
            row["submission_method"] = txt(kid(child, "SubmissionMethodCode"))
            row["deadline"] = date10(txt(kid(child, "TenderSubmissionDeadlinePeriod", "EndDate")))
        elif name == "ValidNoticeInfo":
            code = txt(kid(child, "NoticeTypeCode")) or ""
            for status in kids(child, "AdditionalPublicationStatus"):
                for ref in kids(status, "AdditionalPublicationDocumentReference"):
                    issued = date10(txt(kid(ref, "IssueDate")))
                    if issued:
                        notices.setdefault(code, []).append(issued)
        elif name == "ContractModification":
            mods.append([
                txt(kid(child, "ContractID")),
                num(kid(child, "ContractModificationLegalMonetaryTotal", "TaxExclusiveAmount")),
                num(kid(child, "FinalLegalMonetaryTotal", "TaxExclusiveAmount")),
            ])
    for field, codes in (("cn_date", ("DOC_CN",)), ("cd_date", ("DOC_CD",)), ("can_date", ("DOC_CAN_ADJ",)), ("form_date", ("DOC_FORM",)),
                         ("mod_date", ("DOC_MOD",)), ("withdrawn_date", ("RENUNCIA", "DESISTIMIENTO", "ANUL_CN"))):
        dates = [d for code in codes for d in notices.get(code, [])]
        row[field] = min(dates) if dates else None
    row["n_lots"], row["n_results"], row["n_mods"] = len(lots), len(results), len(mods)
    row["mods"] = json.dumps(mods, ensure_ascii=False) if mods else None

    awards = []
    for n, result in enumerate(results, 1):
        award: dict = dict.fromkeys(AWARD_FIELDS)
        award.update(entry_id=row["entry_id"], updated=row["updated"], folder_id=row["folder_id"], result_n=n)
        award["result_code"], award["award_date"] = txt(kid(result, "ResultCode")), date10(txt(kid(result, "AwardDate")))
        award["contract_id"], award["contract_date"] = txt(kid(result, "Contract", "ID")), date10(txt(kid(result, "Contract", "IssueDate")))
        award["offers"], award["sme_offers"] = num(kid(result, "ReceivedTenderQuantity")), num(kid(result, "SMEsReceivedTenderQuantity"))
        award["lowest_eur"], award["highest_eur"] = num(kid(result, "LowerTenderAmount")), num(kid(result, "HigherTenderAmount"))
        award["abnormal"], award["sme_awarded"] = txt(kid(result, "AbnormallyLowTendersIndicator")), txt(kid(result, "SMEAwardedIndicator"))
        award["winner_country"] = txt(kid(result, "AwardedOwnerNationalityCode"))
        winners = kids(result, "WinningParty")
        award["n_winners"] = len(winners)
        names, nifs, kinds = [], [], []
        for party in winners:
            ids = party_ids(party)
            kind = next(iter(ids), None)
            names.append(txt(kid(party, "PartyName", "Name")) or "")
            nifs.append(ids.get("NIF") or (ids.get(kind) if kind is not None else "") or "")
            kinds.append("NIF" if "NIF" in ids else (kind or ""))
        award["winner"], award["winner_nif"], award["winner_id_type"] = (" | ".join(v) or None for v in (names, nifs, kinds))
        if winners:
            place = kid(winners[0], "PhysicalLocation")
            award["winner_nuts"], award["winner_city"] = txt(kid(place, "CountrySubentityCode")), txt(kid(place, "Address", "CityName"))
        project = kid(result, "AwardedTenderedProject")
        award["lot_id"] = txt(kid(project, "ProcurementProjectLotID"))
        award["amount_eur"], award["amount_tax_eur"] = num(kid(project, "LegalMonetaryTotal", "TaxExclusiveAmount")), num(kid(project, "LegalMonetaryTotal", "PayableAmount"))
        award["lot_budget_eur"] = lots.get(award["lot_id"]) if award["lot_id"] else (row["budget_eur"] if len(lots) == 0 else None)
        desc = txt(kid(result, "Description"))
        award["description"] = desc[:200] if desc else None
        awards.append(award)
    return row, awards


FOLDER_SCHEMA = pa.schema([
    (f, pa.float64() if f in {"estimated_eur", "budget_eur", "budget_tax_eur", "duration", "appeals"} else pa.int32() if f in {"n_lots", "n_results", "n_mods"} else pa.string())
    for f in FOLDER_FIELDS
])
AWARD_SCHEMA = pa.schema([
    (f, pa.float64() if f in {"offers", "sme_offers", "lowest_eur", "highest_eur", "amount_eur", "amount_tax_eur", "lot_budget_eur"} else pa.int32() if f in {"result_n", "n_winners"} else pa.string())
    for f in AWARD_FIELDS
])


def work(task):
    zip_path, members, part_dir, n = task
    folders: dict[str, dict] = {}
    awards: dict[str, list[dict]] = {}
    seen = deleted = 0
    with zipfile.ZipFile(zip_path) as archive:
        for member in members:
            data = archive.read(member)
            for _, el in etree.iterparse(io.BytesIO(data), tag=(f"{ATOM}entry", "{http://purl.org/atompub/tombstones/1.0}deleted-entry"), huge_tree=True, recover=True):
                if ln(el) == "deleted-entry":
                    deleted += 1
                else:
                    parsed = parse_entry(el)
                    if parsed:
                        seen += 1
                        row, rows = parsed
                        old = folders.get(row["entry_id"])
                        if old is None or (row["updated"] or "") >= (old["updated"] or ""):
                            folders[row["entry_id"]], awards[row["entry_id"]] = row, rows
                el.clear()
                while el.getprevious() is not None:
                    del el.getparent()[0]
    fpath, apath = Path(part_dir) / f"f{n:04d}.parquet", Path(part_dir) / f"a{n:04d}.parquet"
    pq.write_table(pa.Table.from_pylist(list(folders.values()), schema=FOLDER_SCHEMA), fpath, compression="zstd")
    pq.write_table(pa.Table.from_pylist([a for rows in awards.values() for a in rows], schema=AWARD_SCHEMA), apath, compression="zstd")
    return seen, deleted, str(fpath), str(apath)


def extract(zip_path: Path, out_dir: Path, family: str, period: str, workers: int, url: str = "") -> dict:
    import duckdb
    import tempfile

    started = time.time()
    with zipfile.ZipFile(zip_path) as archive:
        members = [m for m in archive.namelist() if m.endswith(".atom")]
        raw_bytes = sum(i.file_size for i in archive.infolist())
    chunk = max(1, min(8, len(members) // (workers * 4) or 1))
    out_dir.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    with zip_path.open("rb") as fh:
        while block := fh.read(1 << 20):
            digest.update(block)
    with tempfile.TemporaryDirectory(dir=out_dir) as tmp:
        tasks = [(str(zip_path), members[i:i + chunk], tmp, i) for i in range(0, len(members), chunk)]
        with mp.get_context("spawn" if sys.platform == "darwin" else "fork").Pool(workers) as pool:
            done = list(pool.imap_unordered(work, tasks))
        con = duckdb.connect()
        con.execute("SET preserve_insertion_order=false")
        stem = f"{family}_{period}"
        con.execute(f"CREATE TABLE keep AS SELECT entry_id, max(updated) AS updated FROM read_parquet('{tmp}/f*.parquet') GROUP BY 1")
        for kind, key in (("folders", "entry_id"), ("awards", "entry_id, result_n")):
            con.execute(
                f"COPY (SELECT t.*, '{family}' AS family, '{period}' AS period FROM read_parquet('{tmp}/{kind[0]}*.parquet') t JOIN keep USING (entry_id, updated) "
                f"QUALIFY row_number() OVER (PARTITION BY {key} ORDER BY t.updated DESC) = 1 ORDER BY entry_id) "
                f"TO '{out_dir}/{stem}_{kind}.parquet' (FORMAT parquet, COMPRESSION zstd, COMPRESSION_LEVEL 12)")
        folders, awards = (con.execute(f"SELECT count(*) FROM read_parquet('{out_dir}/{stem}_{k}.parquet')").fetchone()[0] for k in ("folders", "awards"))
    receipt = {
        "family": family, "period": period, "source_url": url, "zip_bytes": zip_path.stat().st_size, "zip_sha256": digest.hexdigest(),
        "members": len(members), "xml_bytes": raw_bytes, "entry_versions": sum(d[0] for d in done), "deleted_entries": sum(d[1] for d in done),
        "folders": folders, "awards": awards, "seconds": round(time.time() - started, 1),
        "retrieved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(zip_path.stat().st_mtime)),
    }
    (out_dir / f"{family}_{period}_receipt.json").write_text(json.dumps(receipt, indent=1) + "\n")
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--zip", required=True, type=Path)
    parser.add_argument("--family", required=True, choices=("main", "minor", "aggregated"))
    parser.add_argument("--period", required=True)
    parser.add_argument("--url", default="")
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--workers", type=int, default=max(1, mp.cpu_count() - 1))
    args = parser.parse_args()
    print(json.dumps(extract(args.zip, args.out_dir, args.family, args.period, args.workers, args.url)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
