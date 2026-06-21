"""Build the deterministic, offline portion of the Libi OpenKB workspace.

This does not call an LLM. It extracts short PDFs, mirrors source Markdown,
normalizes the Tamil-247 workbook, and records every raw/reference file with a
SHA-256 digest. OpenKB can later compile richer summaries from the same `raw/`
zone without changing the project data contracts.
"""

from __future__ import annotations

import csv
import hashlib
import json
import mimetypes
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "raw"
REFERENCES = ROOT / "references"
WIKI_SOURCES = ROOT / "wiki" / "sources"
DATA_INVENTORY = ROOT / "data" / "inventory"

TEXT_EXTENSIONS = {".md", ".txt", ".py", ".json", ".csv", ".yml", ".yaml"}
OOXML_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def relative(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def iter_files(base: Path):
    for path in sorted(base.rglob("*")):
        if (
            not path.is_file()
            or ".git" in path.parts
            or "__pycache__" in path.parts
            or path.suffix.lower() in {".pyc", ".pyo"}
        ):
            continue
        if path == REFERENCES / "manifest.json":
            continue
        yield path


def build_file_manifest() -> list[dict]:
    records: list[dict] = []
    first_by_hash: dict[str, str] = {}
    for zone, base in (("raw", RAW), ("reference", REFERENCES)):
        for path in iter_files(base):
            digest = sha256(path)
            canonical = first_by_hash.setdefault(digest, relative(path))
            record = {
                "zone": zone,
                "path": relative(path),
                "bytes": path.stat().st_size,
                "sha256": digest,
                "media_type": mimetypes.guess_type(path.name)[0]
                or "application/octet-stream",
            }
            if canonical != record["path"]:
                record["duplicate_of"] = canonical
            records.append(record)
    return records


def extract_pdf(pdf_path: Path, pageindex_threshold: int = 20) -> dict:
    try:
        import fitz
    except ImportError as exc:  # pragma: no cover - environment diagnostic
        raise RuntimeError("PyMuPDF is required to extract PDFs") from exc

    image_dir = WIKI_SOURCES / "images" / pdf_path.stem
    image_dir.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(pdf_path)
    is_long = doc.page_count >= pageindex_threshold
    output = WIKI_SOURCES / f"{pdf_path.stem}{'.json' if is_long else '.md'}"
    parts = [
        "---",
        "type: Source",
        f"description: Local text and image extraction of {pdf_path.name}.",
        f"sources: [{relative(pdf_path)}]",
        "extraction: pymupdf",
        f"pages: {doc.page_count}",
        "---",
        "",
        f"# {pdf_path.name}",
        "",
    ]
    page_records: list[dict] = []
    image_count = 0
    for page_number, page in enumerate(doc, start=1):
        page_text = page.get_text("text").strip()
        image_paths: list[str] = []
        if not is_long:
            parts.extend([f"## Page {page_number}", "", page_text, ""])
        for image_number, info in enumerate(page.get_images(full=True), start=1):
            extracted = doc.extract_image(info[0])
            ext = extracted.get("ext", "bin")
            name = f"page-{page_number:03d}-image-{image_number:02d}.{ext}"
            (image_dir / name).write_bytes(extracted["image"])
            image_path = f"images/{pdf_path.stem}/{name}"
            image_paths.append(image_path)
            if not is_long:
                parts.extend(
                    [
                        f"![Page {page_number}, image {image_number}]({image_path})",
                        "",
                    ]
                )
            image_count += 1
        page_records.append({"page": page_number, "content": page_text, "images": image_paths})
    if is_long:
        output.write_text(
            json.dumps(page_records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    else:
        output.write_text("\n".join(parts).rstrip() + "\n", encoding="utf-8")
    return {
        "path": relative(output),
        "pages": doc.page_count,
        "images": image_count,
        "doc_type": "pageindex" if is_long else "short",
    }


def mirror_document_markdown(path: Path) -> str:
    output = WIKI_SOURCES / path.name
    source_text = path.read_text(encoding="utf-8-sig")
    frontmatter = (
        "---\n"
        "type: Source\n"
        f"description: Verbatim local mirror of {path.name}.\n"
        f"sources: [{relative(path)}]\n"
        "extraction: verbatim\n"
        "---\n\n"
    )
    output.write_text(frontmatter + source_text, encoding="utf-8")
    return relative(output)


def _column_number(reference: str) -> int:
    letters = re.match(r"[A-Z]+", reference).group(0)
    value = 0
    for char in letters:
        value = value * 26 + ord(char) - ord("A") + 1
    return value - 1


def read_xlsx(path: Path) -> dict[str, list[list[str]]]:
    ns = {"m": OOXML_NS, "r": REL_NS}
    with ZipFile(path) as archive:
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        relationships = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        relation_map = {item.attrib["Id"]: item.attrib["Target"] for item in relationships}
        shared: list[str] = []
        if "xl/sharedStrings.xml" in archive.namelist():
            root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            shared = [
                "".join(node.text or "" for node in item.iter(f"{{{OOXML_NS}}}t"))
                for item in root
            ]

        sheets: dict[str, list[list[str]]] = {}
        for sheet in workbook.find("m:sheets", ns):
            target = relation_map[sheet.attrib[f"{{{REL_NS}}}id"]].lstrip("/")
            sheet_path = target if target.startswith("xl/") else f"xl/{target}"
            root = ET.fromstring(archive.read(sheet_path))
            rows: list[list[str]] = []
            for row in root.findall(".//m:sheetData/m:row", ns):
                values: dict[int, str] = {}
                for cell in row.findall("m:c", ns):
                    index = _column_number(cell.attrib["r"])
                    value_node = cell.find("m:v", ns)
                    value = "" if value_node is None else (value_node.text or "")
                    if cell.attrib.get("t") == "s" and value:
                        value = shared[int(value)]
                    elif cell.attrib.get("t") == "inlineStr":
                        value = "".join(
                            node.text or "" for node in cell.iter(f"{{{OOXML_NS}}}t")
                        )
                    values[index] = value
                width = max(values, default=-1) + 1
                rows.append([values.get(index, "") for index in range(width)])
            sheets[sheet.attrib["name"]] = rows
    return sheets


def _slug(value: str) -> str:
    value = re.sub(r"[^a-z0-9]+", "_", value.strip().lower())
    return value.strip("_")


def extract_tamil_workbook(path: Path) -> dict:
    sheets = read_xlsx(path)
    sheet_dir = DATA_INVENTORY / "source_sheets"
    sheet_dir.mkdir(parents=True, exist_ok=True)
    for name, rows in sheets.items():
        with (sheet_dir / f"{_slug(name)}.csv").open(
            "w", encoding="utf-8-sig", newline=""
        ) as handle:
            csv.writer(handle).writerows(rows)

    all_rows = sheets["All_247"]
    headers = ["target_id", *[_slug(header) for header in all_rows[0]]]
    normalized_path = DATA_INVENTORY / "tamil_247.csv"
    with normalized_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        for index, raw_row in enumerate(all_rows[1:], start=1):
            source_headers = headers[1:]
            raw_row += [""] * (len(source_headers) - len(raw_row))
            record = dict(zip(source_headers, raw_row))
            record["target_id"] = f"ta247-{index:03d}"
            writer.writerow(record)

    return {
        "workbook": relative(path),
        "sheets": {name: len(rows) for name, rows in sheets.items()},
        "normalized_inventory": relative(normalized_path),
        "inventory_records": len(all_rows) - 1,
    }


def mirror_unique_bundle_text(manifest: list[dict]) -> dict:
    output_root = WIKI_SOURCES / "bundles"
    output_root.mkdir(parents=True, exist_ok=True)
    mirrored = 0
    duplicates = 0
    for record in manifest:
        if record["zone"] != "raw" or Path(record["path"]).suffix.lower() not in TEXT_EXTENSIONS:
            continue
        if "duplicate_of" in record:
            duplicates += 1
            continue
        source = ROOT / record["path"]
        if source.parent == RAW / "documents":
            continue
        destination = output_root / source.relative_to(RAW)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        mirrored += 1
    return {"unique_text_files": mirrored, "duplicate_text_files_skipped": duplicates}


def reference_pins() -> list[dict]:
    pins = []
    for repo in sorted(path for path in REFERENCES.iterdir() if (path / ".git").exists()):
        def git(*args: str) -> str:
            return subprocess.check_output(
                ["git", "-C", str(repo), *args], text=True, encoding="utf-8"
            ).strip()

        license_file = next(iter(sorted(repo.glob("LICENSE*"))), None)
        pins.append(
            {
                "name": repo.name,
                "remote": git("remote", "get-url", "origin"),
                "commit": git("rev-parse", "HEAD"),
                "license_file": relative(license_file) if license_file else None,
            }
        )
    return pins


def main() -> None:
    WIKI_SOURCES.mkdir(parents=True, exist_ok=True)
    DATA_INVENTORY.mkdir(parents=True, exist_ok=True)

    manifest = build_file_manifest()
    pdf_results = [extract_pdf(path) for path in sorted((RAW / "documents").glob("*.pdf"))]
    markdown_results = [
        mirror_document_markdown(path)
        for path in sorted((RAW / "documents").glob("*.md"))
    ]
    workbook = next(
        (RAW / "extracted").rglob("tamil_247_updated_transliteration_matrix.xlsx"),
        None,
    )
    workbook_result = (
        extract_tamil_workbook(workbook)
        if workbook is not None
        else {
            "status": "skipped",
            "reason": "private Tamil-247 workbook is not present",
            "normalized_inventory": relative(DATA_INVENTORY / "tamil_247.csv"),
        }
    )
    bundle_result = mirror_unique_bundle_text(manifest)
    pins = reference_pins()

    generated = datetime.now(timezone.utc).isoformat()
    (WIKI_SOURCES / "file-manifest.json").write_text(
        json.dumps({"generated_at": generated, "files": manifest}, ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf-8",
    )
    if pins:
        (REFERENCES / "manifest.json").write_text(
            json.dumps({"generated_at": generated, "repositories": pins}, indent=2)
            + "\n",
            encoding="utf-8",
        )
    report = {
        "generated_at": generated,
        "manifest_records": len(manifest),
        "unique_contents": len({record["sha256"] for record in manifest}),
        "pdfs": pdf_results,
        "markdown": markdown_results,
        "workbook": workbook_result,
        "bundle_text": bundle_result,
        "reference_repositories": len(pins),
    }
    (ROOT / "wiki" / "reports" / "local-extraction.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
