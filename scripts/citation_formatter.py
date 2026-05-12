#!/usr/bin/env python3
"""Resolve paper metadata and render common citation formats.

The core resolver uses only the Python standard library. Optional document
parsers improve local extraction when they are installed:
- pypdf, pdfplumber, or PyMuPDF for PDF text/metadata.
- DOCX/PPTX text extraction is handled with the standard library because both
  formats are ZIP packages containing XML.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from xml.etree import ElementTree


CROSSREF_API = "https://api.crossref.org/works"
USER_AGENT = "format-citations-skill/1.0 (mailto:metadata@example.com)"


@dataclass
class Creator:
    given: str = ""
    family: str = ""
    literal: str = ""


@dataclass
class Work:
    title: str = ""
    subtitle: str = ""
    authors: list[Creator] = field(default_factory=list)
    year: str = ""
    container: str = ""
    volume: str = ""
    issue: str = ""
    pages: str = ""
    publisher: str = ""
    doi: str = ""
    url: str = ""
    type: str = "journal-article"
    confidence: str = "unknown"
    source: str = ""


def clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def strip_doi(value: str) -> str:
    value = value.strip().rstrip(".,;")
    value = re.sub(r"^https?://(dx\.)?doi\.org/", "", value, flags=re.I)
    value = re.sub(r"^doi:\s*", "", value, flags=re.I)
    return value


def extract_doi(text: str) -> str:
    match = re.search(r"\b10\.\d{4,9}/[-._;()/:A-Z0-9]+\b", text, flags=re.I)
    return strip_doi(match.group(0)) if match else ""


def request_json(url: str) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


def date_year(message: dict[str, Any]) -> str:
    for key in ("published-print", "published-online", "published", "issued"):
        parts = message.get(key, {}).get("date-parts", [])
        if parts and parts[0]:
            return str(parts[0][0])
    return ""


def first(values: list[str] | None) -> str:
    return clean_text(values[0]) if values else ""


def from_crossref_message(message: dict[str, Any], confidence: str, source: str) -> Work:
    authors = [
        Creator(
            given=clean_text(item.get("given", "")),
            family=clean_text(item.get("family", "")),
            literal=clean_text(item.get("name", "")),
        )
        for item in message.get("author", [])
    ]
    return Work(
        title=first(message.get("title")),
        subtitle=first(message.get("subtitle")),
        authors=authors,
        year=date_year(message),
        container=first(message.get("container-title")),
        volume=clean_text(message.get("volume", "")),
        issue=clean_text(message.get("issue", "")),
        pages=clean_text(message.get("page", "")),
        publisher=clean_text(message.get("publisher", "")),
        doi=strip_doi(clean_text(message.get("DOI", ""))),
        url=clean_text(message.get("URL", "")),
        type=clean_text(message.get("type", "journal-article")),
        confidence=confidence,
        source=source,
    )


def resolve_doi(doi: str) -> Work:
    url = f"{CROSSREF_API}/{urllib.parse.quote(strip_doi(doi), safe='')}"
    data = request_json(url)
    return from_crossref_message(data["message"], "high", "Crossref DOI lookup")


def resolve_title(title: str) -> Work:
    params = urllib.parse.urlencode({"query.title": title, "rows": 1})
    data = request_json(f"{CROSSREF_API}?{params}")
    items = data.get("message", {}).get("items", [])
    if not items:
        raise RuntimeError("No Crossref match found for title.")
    return from_crossref_message(items[0], "fuzzy", "Crossref title search")


def read_pdf_hint(path: Path) -> str:
    hints = [path.stem.replace("_", " ").replace("-", " ")]
    try:
        from pypdf import PdfReader  # type: ignore

        reader = PdfReader(str(path))
        metadata = reader.metadata or {}
        for key in ("/Title", "/Subject"):
            value = clean_text(str(metadata.get(key, "")))
            if value:
                hints.insert(0, value)
        for page in reader.pages[:3]:
            text = clean_text(page.extract_text() or "")
            if text:
                hints.append(text[:4000])
    except Exception:
        pass
    try:
        import pdfplumber  # type: ignore

        with pdfplumber.open(path) as pdf:
            for page in pdf.pages[:3]:
                text = clean_text(page.extract_text() or "")
                if text:
                    hints.append(text[:4000])
    except Exception:
        pass
    try:
        import fitz  # type: ignore

        with fitz.open(path) as doc:
            for page in doc[:3]:
                text = clean_text(page.get_text("text") or "")
                if text:
                    hints.append(text[:4000])
    except Exception:
        pass
    return clean_text(" ".join(hints))


def xml_text(value: bytes) -> str:
    try:
        root = ElementTree.fromstring(value)
    except ElementTree.ParseError:
        return ""
    return clean_text(" ".join(node.text or "" for node in root.iter()))


def read_ooxml_hint(path: Path, prefixes: tuple[str, ...]) -> str:
    hints = [path.stem.replace("_", " ").replace("-", " ")]
    try:
        with zipfile.ZipFile(path) as archive:
            for name in archive.namelist():
                if name.endswith(".xml") and name.startswith(prefixes):
                    text = xml_text(archive.read(name))
                    if text:
                        hints.append(text[:4000])
    except Exception:
        pass
    return clean_text(" ".join(hints))


def read_text_hint(path: Path) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            return clean_text(path.read_text(encoding=encoding)[:12000])
        except Exception:
            continue
    return path.stem.replace("_", " ").replace("-", " ")


def read_file_hint(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return read_pdf_hint(path)
    if suffix == ".docx":
        return read_ooxml_hint(path, ("word/", "docProps/"))
    if suffix == ".pptx":
        return read_ooxml_hint(path, ("ppt/slides/", "docProps/"))
    if suffix in {".txt", ".md", ".ris", ".bib"}:
        return read_text_hint(path)
    return path.stem.replace("_", " ").replace("-", " ")


def parse_bibtex(text: str) -> Work:
    fields = dict((k.lower(), clean_text(v)) for k, v in re.findall(r"(\w+)\s*=\s*[{\"]([^{}\"]+)[}\"]", text))
    authors = []
    for raw in re.split(r"\s+and\s+", fields.get("author", ""), flags=re.I):
        raw = clean_text(raw)
        if not raw:
            continue
        if "," in raw:
            family, given = [clean_text(x) for x in raw.split(",", 1)]
            authors.append(Creator(given=given, family=family))
        else:
            parts = raw.split()
            authors.append(Creator(given=" ".join(parts[:-1]), family=parts[-1] if parts else raw))
    return Work(
        title=fields.get("title", ""),
        authors=authors,
        year=fields.get("year", ""),
        container=fields.get("journal", fields.get("booktitle", "")),
        volume=fields.get("volume", ""),
        issue=fields.get("number", ""),
        pages=fields.get("pages", ""),
        publisher=fields.get("publisher", ""),
        doi=strip_doi(fields.get("doi", "")),
        url=fields.get("url", ""),
        type="proceedings-article" if "booktitle" in fields else "journal-article",
        confidence="parsed",
        source="BibTeX text",
    )


def parse_ris(text: str) -> Work:
    fields: dict[str, list[str]] = {}
    for code, value in re.findall(r"^([A-Z0-9]{2})\s+-\s+(.+)$", text, flags=re.M):
        fields.setdefault(code, []).append(clean_text(value))
    authors = []
    for raw in fields.get("AU", []):
        if "," in raw:
            family, given = [clean_text(x) for x in raw.split(",", 1)]
            authors.append(Creator(given=given, family=family))
        else:
            parts = raw.split()
            authors.append(Creator(given=" ".join(parts[:-1]), family=parts[-1] if parts else raw))
    return Work(
        title=first(fields.get("TI") or fields.get("T1")),
        authors=authors,
        year=(first(fields.get("PY")) or first(fields.get("Y1")))[:4],
        container=first(fields.get("JO") or fields.get("JF") or fields.get("T2")),
        volume=first(fields.get("VL")),
        issue=first(fields.get("IS")),
        pages="-".join([x for x in [first(fields.get("SP")), first(fields.get("EP"))] if x]) or first(fields.get("PG")),
        publisher=first(fields.get("PB")),
        doi=strip_doi(first(fields.get("DO"))),
        url=first(fields.get("UR")),
        type="journal-article",
        confidence="parsed",
        source="RIS text",
    )


def resolve_input(args: argparse.Namespace) -> Work:
    text = clean_text(" ".join([args.query or "", args.text or ""]))
    if args.file:
        path = Path(args.file)
        text = clean_text(f"{text} {read_file_hint(path)}")
    doi = strip_doi(args.doi or extract_doi(text))
    title = clean_text(args.title or "")

    if "@article" in text.lower() or "@inproceedings" in text.lower():
        work = parse_bibtex(text)
        if work.doi and not args.no_online:
            try:
                return resolve_doi(work.doi)
            except Exception:
                return work
        return work
    if re.search(r"^TY\s+-", text, flags=re.M):
        work = parse_ris(text)
        if work.doi and not args.no_online:
            try:
                return resolve_doi(work.doi)
            except Exception:
                return work
        return work
    if doi and not args.no_online:
        return resolve_doi(doi)
    if args.no_online:
        return Work(title=title or text, doi=doi, confidence="local", source="local input")
    return resolve_title(title or text)


def person_name(person: Creator, mode: str) -> str:
    literal = person.literal or clean_text(f"{person.given} {person.family}")
    if not person.family:
        return literal
    initials = " ".join([f"{part[0]}." for part in re.split(r"[\s-]+", person.given) if part])
    if mode == "apa":
        return f"{person.family}, {initials}".strip().rstrip(",")
    if mode == "ieee":
        return clean_text(f"{initials} {person.family}")
    if mode == "gbt":
        return clean_text(f"{person.family.upper()} {person.given}")
    return clean_text(f"{person.given} {person.family}")


def join_authors(authors: list[Creator], mode: str) -> str:
    if not authors:
        return ""
    names = [person_name(author, mode) for author in authors]
    if mode in {"ieee", "gbt"}:
        return ", ".join(names)
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} and {names[1]}" if mode in {"mla", "chicago"} else f"{names[0]}, & {names[1]}"
    if mode == "apa":
        return ", ".join(names[:-1]) + f", & {names[-1]}"
    return ", ".join(names[:-1]) + f", and {names[-1]}"


def title_full(work: Work) -> str:
    return clean_text(f"{work.title}: {work.subtitle}" if work.subtitle else work.title)


def doi_url(work: Work) -> str:
    return f"https://doi.org/{work.doi}" if work.doi else work.url


def journal_details(work: Work) -> str:
    bits = []
    if work.volume:
        bits.append(work.volume + (f"({work.issue})" if work.issue else ""))
    elif work.issue:
        bits.append(f"no. {work.issue}")
    if work.pages:
        bits.append(work.pages)
    return ", ".join(bits)


def bibtex_key(work: Work) -> str:
    family = work.authors[0].family if work.authors else "work"
    base = re.sub(r"[^A-Za-z0-9]+", "", family).lower()
    return f"{base}{work.year or 'nd'}"


def render(work: Work, style: str) -> str:
    title = title_full(work)
    authors_apa = join_authors(work.authors, "apa") or "Unknown author"
    authors_plain = join_authors(work.authors, "plain") or "Unknown author"
    authors_ieee = join_authors(work.authors, "ieee") or "Unknown author"
    authors_gbt = join_authors(work.authors, "gbt") or "UNKNOWN"
    year = work.year or "n.d."
    access = doi_url(work)

    if style == "apa":
        parts = [f"{authors_apa} ({year}). {title}."]
        if work.container:
            details = journal_details(work)
            parts.append(f"{work.container}{', ' + details if details else ''}.")
        if access:
            parts.append(access)
        return " ".join(parts)
    if style == "mla":
        parts = [f'{authors_plain}. "{title}."']
        if work.container:
            details = journal_details(work)
            parts.append(f"{work.container}, {details}, {year}.")
        else:
            parts.append(f"{year}.")
        if access:
            parts.append(access)
        return " ".join(parts)
    if style == "chicago":
        parts = [f'{authors_plain}. "{title}."']
        if work.container:
            details = journal_details(work)
            parts.append(f"{work.container} {details} ({year}).")
        else:
            parts.append(f"{year}.")
        if access:
            parts.append(access)
        return " ".join(parts)
    if style == "ieee":
        parts = [f'[1] {authors_ieee}, "{title},"']
        if work.container:
            details = journal_details(work)
            parts.append(f"{work.container}, {details}, {year}.")
        else:
            parts.append(f"{year}.")
        if access:
            parts.append(f"doi: {work.doi}." if work.doi else access)
        return " ".join(parts)
    if style == "gbt":
        marker = "C" if "proceedings" in work.type or "conference" in work.type else "J"
        details = []
        if work.volume:
            details.append(work.volume + (f"({work.issue})" if work.issue else ""))
        if work.pages:
            details.append(work.pages)
        tail = f"{work.container}, {year}"
        if details:
            tail += f", {': '.join(details)}"
        if work.doi:
            tail += f". DOI: {work.doi}"
        return f"[1] {authors_gbt}. {title}[{marker}]. {tail}."
    if style == "bibtex":
        kind = "inproceedings" if "proceedings" in work.type or "conference" in work.type else "article"
        author = " and ".join([clean_text(f"{a.family}, {a.given}") if a.family else a.literal for a in work.authors])
        fields = {
            "title": title,
            "author": author,
            "journal" if kind == "article" else "booktitle": work.container,
            "year": work.year,
            "volume": work.volume,
            "number": work.issue,
            "pages": work.pages,
            "doi": work.doi,
            "url": work.url,
            "publisher": work.publisher,
        }
        body = [f"  {key} = {{{value}}}" for key, value in fields.items() if value]
        return f"@{kind}{{{bibtex_key(work)},\n" + ",\n".join(body) + "\n}"
    if style == "ris":
        lines = ["TY  - JOUR" if "journal" in work.type else "TY  - CONF"]
        for author in work.authors:
            lines.append(f"AU  - {person_name(author, 'apa').replace(', ', ', ')}")
        for code, value in [
            ("TI", title),
            ("JO", work.container),
            ("PY", work.year),
            ("VL", work.volume),
            ("IS", work.issue),
            ("SP", work.pages.split("-")[0] if work.pages else ""),
            ("EP", work.pages.split("-")[-1] if "-" in work.pages else ""),
            ("DO", work.doi),
            ("UR", work.url or doi_url(work)),
        ]:
            if value:
                lines.append(f"{code}  - {value}")
        lines.append("ER  -")
        return "\n".join(lines)
    raise ValueError(f"Unsupported style: {style}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Resolve publication metadata and format citations.")
    parser.add_argument("query", nargs="?", help="Paper title, DOI, URL, or copied reference text.")
    parser.add_argument("--title", help="Paper title.")
    parser.add_argument("--doi", help="DOI.")
    parser.add_argument("--file", help="PDF, DOCX, PPTX, TXT/BibTeX/RIS path, or paper filename.")
    parser.add_argument("--text", help="Copied BibTeX, RIS, DOI, URL, or reference text.")
    parser.add_argument("--style", default="apa,mla,chicago,ieee,gbt,bibtex,ris", help="Comma-separated styles.")
    parser.add_argument("--json", action="store_true", help="Print resolved metadata as JSON.")
    parser.add_argument("--no-online", action="store_true", help="Do not query Crossref.")
    args = parser.parse_args()

    try:
        work = resolve_input(args)
    except (urllib.error.URLError, TimeoutError, RuntimeError, KeyError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(work, default=lambda o: o.__dict__, ensure_ascii=False, indent=2))
        return 0

    print(f"Metadata source: {work.source}; confidence: {work.confidence}")
    if work.confidence == "fuzzy":
        print("Note: title-only lookup is a fuzzy match. Verify the DOI/year/container before final use.")
    if not work.doi:
        print("Note: DOI was not found.")
    print()
    for style in [s.strip().lower() for s in args.style.split(",") if s.strip()]:
        print(f"## {style.upper()}")
        print(render(work, style))
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
