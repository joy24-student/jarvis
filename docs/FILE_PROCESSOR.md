# Universal File Processor

JARVIS routes uploaded files through the `file_processor` tool. Every generated file is written next to the source unless `output_path` is supplied. Analysis/report operations create Markdown, responsive HTML, JSON, and printable PDF companions; set `word_report: true` for an additional Word report and `open_report: true` to open HTML.

## PDF

Supported: `.pdf`

- Analysis: `summarize`, `analyze`, `deep_analyze`, `research`
- OCR: `ocr`, `extract_scanned_text`; use `pages: "1-5,8"` and `ocr_language: "eng"`
- Extraction: `extract_text` with `output_format: txt | markdown | json | html`
- Operations: `to_word`, `compare`, `ask`, `info`, `merge_pdf`

Text extraction uses pdfplumber, PyMuPDF, PyPDF2, and page-level OCR fallbacks. Analysis uses the configured AI provider's File API for multimodal PDF understanding and returns page citations, equations in LaTeX, Markdown tables, and Mermaid diagrams when appropriate.

```json
{"file_paths":["old.pdf","new.pdf"],"action":"compare","semantic":true}
```

## Images and photo utilities

- `image_to_pdf` / `to_pdf` accepts one or multiple image paths.
- `passport_size` and the alias `pasport_size` default to 35 x 45 mm at 300 DPI.
- Existing image commands include `describe`, `analyze`, `ocr`, `resize`, `compress`, `convert`, and `info`.

## Word

Supported: `.docx`; legacy `.doc` is converted with Microsoft Office or LibreOffice when available.

- Analysis: `summarize`, `analyze`, `deep_analyze`
- Extraction/metrics: `extract_text`, `word_count`
- Formatting: `reformat`, `normalize`
- Language/writing: `translate`, `proofread`, `rewrite`, `improve`
- Versions: `compare`

Translation accepts `target_language`, `translation_mode`, `glossary`, `bilingual`, and optional heading names in `sections`. Formatting and writing operations save a new document rather than altering the input.

## PowerPoint

Supported: `.pptx`; legacy `.ppt` is converted with Microsoft Office or LibreOffice when available.

- Analysis: `summarize`, `analyze`, `deep_analyze`
- Extraction: `extract_text`, `to_text`, `to_markdown`, `to_html`
- Authoring help: `generate_notes`, `improve`, `restructure`
- Conversion: `to_pdf`, `to_images`

Set `apply_changes: true` to create a cleaned presentation copy. `slide_order` can provide an explicit complete ordering.

## Text, Markdown, RST, and logs

Supported: `.txt`, `.md`, `.rst`, `.log`

- `summarize`, `analyze`
- `clean`, `reformat`, `normalize`
- `analyze_logs`, `find_errors`
- `word_count`, `render`

Rendered HTML includes an automatic table of contents, syntax highlighting, Mermaid, LaTeX, light/dark themes, responsive tables, and print styles.

## Spreadsheets and structured data

Supported: `.csv`, `.tsv`, `.xlsx`, `.xls`, `.xlsm`, `.ods`, `.json`, `.xml`, `.yaml`, `.yml`

- Analysis and quality: `analyze`, `stats`, `profile`, `info`
- Selection: `filter`, `sort`, `query`, `ask_data`
- Cleanup: `clean`, `deduplicate`, `fill_missing`
- Formulas: `inspect_formulas`, `audit`
- Charts: `visualize`
- Conversion: `convert` and `to_*` aliases
- JSON/XML/YAML: `validate`, `format`, `flatten`, `extract`

Filters accept `column`, `condition`, `value`, and `end_value`. Cleaning accepts fill strategies, date columns, case normalization, renames, type conversion, split/merge columns, and delimiters. Visualization types include bar, line, pie, histogram, scatter, box, correlation heatmap, time series, and KPI cards.

## External applications

Tesseract is needed for local scanned-page OCR. Microsoft Office or LibreOffice is needed to read legacy `.doc`/`.ppt` files and render PowerPoint slides to PDF/images. When local OCR cannot read a scanned PDF, JARVIS can fall back to the configured AI File API.
