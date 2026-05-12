---
name: format-citations
description: Find publication metadata from a paper title, DOI, PDF file, BibTeX/RIS snippet, URL, or partial bibliographic details, then produce ready-to-use citations in common styles. Use when the user asks for reference formats, bibliography entries, citation strings, BibTeX/RIS export, GB/T 7714, APA, MLA, Chicago, IEEE, journal article references, conference paper references, or help citing downloaded academic literature.
---

# Format Citations

## Workflow

1. Identify the strongest identifier available:
   - DOI, PMID, arXiv ID, ISBN, or publisher URL if present.
   - Paper title from the user, document text/metadata, filename, BibTeX/RIS, or copied abstract page text.
   - Author/year/journal details only when no title or DOI exists.
2. Resolve metadata:
   - Run `scripts/citation_formatter.py` for DOI, title, PDF path, URL, BibTeX/RIS-like text, or a free-form query.
   - Prefer DOI results over fuzzy title search results.
   - If the script reports low confidence or missing metadata, verify with web search or ask the user for DOI/title only if required.
3. Output several citation formats by default:
   - APA 7
   - MLA 9
   - Chicago notes/bibliography style
   - IEEE
   - GB/T 7714 numeric
   - BibTeX
   - RIS
4. Surface uncertainty:
   - Mention when metadata came from a fuzzy title match.
   - Mention missing fields such as page range, issue, publisher, or DOI.
   - Do not invent authors, page ranges, journal issue numbers, or publication dates.

## Quick Commands

Use the bundled script from the skill directory:

```powershell
python scripts/citation_formatter.py --doi "10.1145/3368089.3409717"
python scripts/citation_formatter.py --title "Attention Is All You Need"
python scripts/citation_formatter.py --file "C:\path\paper.pdf"
python scripts/citation_formatter.py --file "C:\path\paper.docx"
python scripts/citation_formatter.py --file "C:\path\slides.pptx"
python scripts/citation_formatter.py "paper title, DOI, or copied reference text"
```

Useful options:

```powershell
python scripts/citation_formatter.py --title "..." --style apa,ieee,bibtex
python scripts/citation_formatter.py --file "paper.pdf" --no-online
python scripts/citation_formatter.py --text "copied BibTeX, RIS, DOI, URL, or reference"
```

Optional document parsing dependencies:

```powershell
python -m pip install -r requirements.txt
```

Without these packages, DOCX/PPTX/TXT still use standard-library extraction, while PDF support falls back to filename and any available PDF parser already installed in the environment.

## Formatting Rules

- Preserve the paper title exactly enough for identification, but use sentence case for APA and title case only when the source already provides it or the style expects it.
- Include DOI as `https://doi.org/...` in APA, MLA, and Chicago when available.
- In IEEE, use bracketed numbering and initials-first author names.
- In GB/T 7714, use uppercase family names when confidently separable; otherwise keep Crossref author order.
- For Chinese requests, provide Chinese labels and include GB/T 7714 first if the user specifically asks for thesis, journal submission, or Chinese standard references.
- For English requests, keep labels in English unless the user asks otherwise.

## Resources

- `scripts/citation_formatter.py`: resolves metadata and generates citation strings.
- `requirements.txt`: optional PDF parser dependencies (`pypdf`, `pdfplumber`, `PyMuPDF`).
- `references/style-notes.md`: concise reminders for supported citation styles. Read it when adjusting style output manually or explaining differences between formats.
