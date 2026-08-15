"""Structured-data processing for CSV, spreadsheets, JSON, XML, and YAML."""

from __future__ import annotations

import csv
import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from actions.processing_common import ai_text, markdown_to_html, output_path, paths_summary, save_report_bundle


def _pandas():
    try:
        import pandas as pd
        return pd
    except ImportError as exc:
        raise RuntimeError("This command requires pandas and the matching spreadsheet engine. Install requirements.txt.") from exc


def _load_frames(path: Path) -> dict[str, Any]:
    pd = _pandas()
    extension = path.suffix.lower()
    if extension in (".csv", ".tsv"):
        separator = "\t" if extension == ".tsv" else ","
        return {path.stem: pd.read_csv(path, sep=separator, encoding="utf-8", encoding_errors="replace")}
    if extension in (".xlsx", ".xls", ".ods"):
        return {str(name): frame for name, frame in pd.read_excel(path, sheet_name=None).items()}
    if extension == ".json":
        data, _ = _load_json(path)
        if isinstance(data, list):
            return {path.stem: pd.json_normalize(data)}
        if isinstance(data, dict) and data and all(isinstance(value, list) for value in data.values()):
            try:
                return {str(name): pd.json_normalize(value) for name, value in data.items()}
            except Exception:
                pass
        return {path.stem: pd.json_normalize(data)}
    if extension in (".yaml", ".yml"):
        data, _ = _load_yaml(path)
        return {path.stem: pd.json_normalize(data if isinstance(data, list) else [data])}
    if extension == ".xml":
        root = ET.parse(path).getroot()
        rows = [_xml_element_to_dict(child) for child in root]
        if not rows:
            rows = [_xml_element_to_dict(root)]
        return {path.stem: pd.json_normalize(rows)}
    raise ValueError(f"Unsupported structured-data format: {extension}")


def _json_scalar(value: Any) -> Any:
    try:
        if hasattr(value, "item"):
            return value.item()
    except Exception:
        pass
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def _records(frame) -> list[dict[str, Any]]:
    clean = frame.where(frame.notna(), None)
    return [{str(key): _json_scalar(value) for key, value in row.items()} for row in clean.to_dict(orient="records")]


def _profile_frame(name: str, frame) -> dict[str, Any]:
    pd = _pandas()
    row_count, column_count = frame.shape
    missing = {str(column): int(value) for column, value in frame.isna().sum().items()}
    missing_pct = {column: round(count / max(1, row_count) * 100, 2) for column, count in missing.items()}
    duplicate_count = int(frame.duplicated().sum())
    unique = {str(column): int(frame[column].nunique(dropna=True)) for column in frame.columns}
    types = {str(column): str(dtype) for column, dtype in frame.dtypes.items()}
    empty_columns = [str(column) for column in frame.columns if frame[column].isna().all()]
    identifier_columns = [
        str(column) for column in frame.columns
        if row_count and frame[column].notna().all() and frame[column].nunique(dropna=True) == row_count
    ]
    numerical = {}
    outliers = {}
    numeric_frame = frame.select_dtypes(include="number")
    for column in numeric_frame.columns:
        series = numeric_frame[column].dropna()
        if series.empty:
            continue
        modes = series.mode().tolist()
        q1, q3 = series.quantile(0.25), series.quantile(0.75)
        iqr = q3 - q1
        mask = (series < q1 - 1.5 * iqr) | (series > q3 + 1.5 * iqr) if iqr else series != series.median()
        numerical[str(column)] = {
            "minimum": _json_scalar(series.min()), "maximum": _json_scalar(series.max()),
            "mean": _json_scalar(series.mean()), "median": _json_scalar(series.median()),
            "mode": [_json_scalar(value) for value in modes[:5]], "standard_deviation": _json_scalar(series.std()),
        }
        outliers[str(column)] = {"count": int(mask.sum()), "row_indices": [str(index) for index in series[mask].index[:100]]}
    correlation = {}
    if len(numeric_frame.columns) > 1:
        correlation = {
            str(row): {str(column): _json_scalar(value) for column, value in values.items()}
            for row, values in numeric_frame.corr(numeric_only=True).to_dict(orient="index").items()
        }
    categorical = {}
    for column in frame.select_dtypes(exclude="number").columns:
        counts = frame[column].astype("string").value_counts(dropna=True).head(20)
        categorical[str(column)] = {str(key): int(value) for key, value in counts.items()}
    invalid_emails = {}
    invalid_dates = {}
    mixed_types = {}
    invalid_row_indices: set[str] = set()
    email_re = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    for column in frame.columns:
        series = frame[column].dropna()
        value_types = Counter(type(value).__name__ for value in series)
        if len(value_types) > 1:
            mixed_types[str(column)] = dict(value_types)
        column_name = str(column).casefold()
        if "email" in column_name:
            invalid_mask = series.map(lambda value: not bool(email_re.match(str(value).strip())))
            invalid_emails[str(column)] = int(invalid_mask.sum())
            invalid_row_indices.update(str(index) for index in series[invalid_mask].index)
        if any(token in column_name for token in ("date", "time", "created", "updated")) and not series.empty:
            parsed = pd.to_datetime(series, errors="coerce")
            invalid_dates[str(column)] = int(parsed.isna().sum())
            invalid_row_indices.update(str(index) for index in parsed[parsed.isna()].index)
    date_ranges = {}
    for column in frame.columns:
        name_folded = str(column).casefold()
        if any(token in name_folded for token in ("date", "time", "created", "updated")):
            parsed = pd.to_datetime(frame[column], errors="coerce").dropna()
            if not parsed.empty:
                date_ranges[str(column)] = {"minimum": parsed.min().isoformat(), "maximum": parsed.max().isoformat()}
    missing_total = sum(missing.values())
    cell_count = max(1, row_count * max(1, column_count))
    invalid_total = sum(invalid_emails.values()) + sum(invalid_dates.values())
    outlier_total = sum(item["count"] for item in outliers.values())
    score = 100
    score -= min(35, missing_total / cell_count * 100)
    score -= min(20, duplicate_count / max(1, row_count) * 100)
    score -= min(15, invalid_total / max(1, row_count) * 100)
    score -= min(10, outlier_total / max(1, row_count) * 10)
    score -= min(20, len(empty_columns) * 5 + len(mixed_types) * 2)
    recommendations = []
    if missing_total: recommendations.append("Review or fill missing values.")
    if duplicate_count: recommendations.append("Remove or reconcile duplicate records.")
    if invalid_total: recommendations.append("Correct invalid email/date values.")
    if empty_columns: recommendations.append("Remove empty columns.")
    if mixed_types: recommendations.append("Normalize columns with mixed value types.")
    if outlier_total: recommendations.append("Review statistical outliers before modeling or reporting.")
    return {
        "sheet": name, "rows": row_count, "columns": column_count, "column_names": [str(column) for column in frame.columns],
        "data_types": types, "missing_values": missing, "missing_percent": missing_pct,
        "duplicate_records": duplicate_count, "unique_values": unique, "numerical_distributions": numerical,
        "outliers": outliers, "correlations": correlation, "categorical_distributions": categorical,
        "invalid_emails": invalid_emails, "invalid_dates": invalid_dates, "date_ranges": date_ranges,
        "empty_columns": empty_columns, "identifier_columns": identifier_columns,
        "type_inconsistencies": mixed_types, "invalid_records": sorted(invalid_row_indices),
        "invalid_record_count": len(invalid_row_indices), "data_quality_score": round(max(0, score), 1),
        "recommended_cleanup_actions": recommendations,
    }


def _profiles_markdown(path: Path, profiles: list[dict[str, Any]]) -> str:
    lines = [f"# Data Quality Report: {path.name}", ""]
    for profile in profiles:
        lines.extend([
            f"## Sheet: {profile['sheet']}", "",
            f"- **Rows**: {profile['rows']}", f"- **Columns**: {profile['columns']}",
            f"- **Data-quality score**: {profile['data_quality_score']}/100",
            f"- **Duplicate records**: {profile['duplicate_records']}",
            f"- **Possible identifiers**: {', '.join(profile['identifier_columns']) or 'None'}",
            f"- **Empty columns**: {', '.join(profile['empty_columns']) or 'None'}", "",
            "### Column Summary", "", "| Column | Type | Missing | Unique |", "|---|---:|---:|---:|",
        ])
        for column in profile["column_names"]:
            lines.append(f"| {column} | {profile['data_types'][column]} | {profile['missing_values'][column]} ({profile['missing_percent'][column]}%) | {profile['unique_values'][column]} |")
        lines.extend(["", "### Numerical Statistics", "", "```json", json.dumps(profile["numerical_distributions"], indent=2, ensure_ascii=False), "```"])
        lines.extend(["", "### Cleanup Recommendations", ""])
        lines.extend(f"- {item}" for item in profile["recommended_cleanup_actions"] or ["No immediate cleanup action detected."])
    return "\n".join(lines)


def _write_frames(source: Path, frames: dict[str, Any], params: dict, target: str, suffix: str) -> list[Path]:
    pd = _pandas()
    target = target.lower().lstrip(".")
    if target == "excel": target = "xlsx"
    if target == "yaml": target = "yml"
    outputs = []
    if target in ("xlsx", "xls"):
        out = output_path(source, params, suffix, ".xlsx")
        with pd.ExcelWriter(out, engine="openpyxl") as writer:
            for name, frame in frames.items():
                frame.to_excel(writer, sheet_name=re.sub(r"[\\/*?:\[\]]", "_", name)[:31] or "Sheet1", index=False)
        return [out]
    if target == "csv" and len(frames) > 1:
        requested = str(params.get("output_path") or "").strip()
        folder = Path(requested).expanduser() if requested else source.parent / f"{source.stem}_{suffix}_csv"
        if not folder.is_absolute(): folder = source.parent / folder
        folder.mkdir(parents=True, exist_ok=True)
        for name, frame in frames.items():
            out = folder / f"{re.sub(r'[^\w.-]+', '_', name)}.csv"
            frame.to_csv(out, index=False, encoding="utf-8")
            outputs.append(out.resolve())
        return outputs
    frame = next(iter(frames.values())) if len(frames) == 1 else pd.concat(frames, names=["sheet", "row"]).reset_index(level=0)
    extension = {"csv": ".csv", "tsv": ".tsv", "json": ".json", "yml": ".yml", "xml": ".xml"}.get(target)
    if not extension:
        raise ValueError(f"Unsupported conversion target: {target}")
    out = output_path(source, params, suffix, extension)
    if target == "csv": frame.to_csv(out, index=False, encoding="utf-8")
    elif target == "tsv": frame.to_csv(out, sep="\t", index=False, encoding="utf-8")
    elif target == "json": out.write_text(json.dumps(_records(frame), indent=2, ensure_ascii=False), encoding="utf-8")
    elif target == "yml":
        import yaml
        out.write_text(yaml.safe_dump(_records(frame), allow_unicode=True, sort_keys=False), encoding="utf-8")
    elif target == "xml":
        root = ET.Element("records")
        for row in _records(frame):
            item = ET.SubElement(root, "record")
            for key, value in row.items():
                child = ET.SubElement(item, re.sub(r"[^\w.-]", "_", key) or "field")
                child.text = "" if value is None else str(value)
        ET.indent(root)
        ET.ElementTree(root).write(out, encoding="utf-8", xml_declaration=True)
    return [out]


def _coerce_filter_value(series, value):
    pd = _pandas()
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(value)
    if pd.api.types.is_datetime64_any_dtype(series):
        return pd.to_datetime(value)
    return str(value)


def _filter_frame(frame, params: dict):
    pd = _pandas()
    column = str(params.get("column") or "")
    if column not in frame.columns:
        raise ValueError(f"Column '{column}' not found. Available: {', '.join(map(str, frame.columns))}")
    condition = str(params.get("condition") or "equals").lower()
    value = params.get("value")
    series = frame[column]
    if condition == "contains": mask = series.astype("string").str.contains(str(value), case=False, na=False, regex=False)
    elif condition in ("equals", "eq", "="): mask = series == _coerce_filter_value(series, value)
    elif condition in ("not_equals", "ne", "!="): mask = series != _coerce_filter_value(series, value)
    elif condition in ("gt", ">"): mask = pd.to_numeric(series, errors="coerce") > float(value)
    elif condition in ("gte", ">="): mask = pd.to_numeric(series, errors="coerce") >= float(value)
    elif condition in ("lt", "<"): mask = pd.to_numeric(series, errors="coerce") < float(value)
    elif condition in ("lte", "<="): mask = pd.to_numeric(series, errors="coerce") <= float(value)
    elif condition == "between":
        end = params.get("end_value")
        numeric = pd.to_numeric(series, errors="coerce")
        try: mask = numeric.between(float(value), float(end), inclusive="both")
        except (TypeError, ValueError): mask = pd.to_datetime(series, errors="coerce").between(pd.to_datetime(value), pd.to_datetime(end), inclusive="both")
    else: raise ValueError(f"Unsupported filter condition: {condition}")
    return frame[mask]


def _natural_query(frame, query: str) -> tuple[Any, str]:
    pd = _pandas()
    folded = query.casefold()
    columns = {str(column).casefold(): column for column in frame.columns}
    sort_match = re.search(r"(?:sort\s+)?([\w .-]+?)\s+(ascending|descending)\s*$", folded)
    if sort_match:
        requested, direction = sort_match.groups()
        column = next((original for name, original in columns.items() if name == requested.strip()), None)
        if column is not None:
            return frame.sort_values(column, ascending=direction == "ascending"), f"Sorted by {column} {direction}"
    between_match = re.search(r"(?:filter\s+)?([\w .-]+?)\s+between\s+([^\s]+)\s+(?:and|to)\s+([^\s]+)", folded)
    if between_match:
        requested, start, end = between_match.groups()
        column = next((original for name, original in columns.items() if name == requested.strip()), None)
        if column is not None:
            numeric = pd.to_numeric(frame[column], errors="coerce")
            if numeric.notna().sum() >= frame[column].notna().sum() * 0.8:
                result = frame[numeric.between(float(start), float(end), inclusive="both")]
            else:
                dates = pd.to_datetime(frame[column], errors="coerce")
                result = frame[dates.between(pd.to_datetime(start), pd.to_datetime(end), inclusive="both")]
            return result, f"Filtered {column} between {start} and {end}"
    if "missing" in folded:
        threshold_match = re.search(r"(\d+(?:\.\d+)?)\s*%", folded)
        threshold = float(threshold_match.group(1)) if threshold_match else 20.0
        percentages = frame.isna().mean().mul(100)
        result = percentages[percentages > threshold].rename("missing_percent").reset_index(names="column")
        return result, f"Columns with more than {threshold:g}% missing data"
    if any(word in folded for word in ("highest", "maximum", "largest", "top")):
        numeric_column = next((original for name, original in columns.items() if name in folded and pd.api.types.is_numeric_dtype(frame[original])), None)
        if numeric_column is None:
            numeric_column = next(iter(frame.select_dtypes(include="number").columns), None)
        if numeric_column is not None and not frame[numeric_column].dropna().empty:
            return frame.loc[[frame[numeric_column].idxmax()]], f"Row with highest {numeric_column}"
    summary_match = re.search(r"summary\s+by\s+([\w -]+)", folded)
    if summary_match:
        phrase = summary_match.group(1).strip()
        group = next((original for name, original in columns.items() if name == phrase or name in phrase), None)
        if group is not None:
            numeric = list(frame.select_dtypes(include="number").columns)
            return frame.groupby(group, dropna=False)[numeric].sum().reset_index() if numeric else frame.groupby(group, dropna=False).size().reset_index(name="count"), f"Summary by {group}"
    balance_column = next((original for name, original in columns.items() if "balance" in name), None)
    if "unpaid" in folded and balance_column is not None:
        return frame[pd.to_numeric(frame[balance_column], errors="coerce") > 0], f"Rows with unpaid {balance_column}"
    if "monthly" in folded and "growth" in folded:
        date_column = next((original for name, original in columns.items() if "date" in name or "time" in name), None)
        value_column = next((original for name, original in columns.items() if name in folded and pd.api.types.is_numeric_dtype(frame[original])), None)
        if date_column is not None and value_column is not None:
            working = frame[[date_column, value_column]].copy()
            working[date_column] = pd.to_datetime(working[date_column], errors="coerce")
            working = working.dropna(subset=[date_column]).set_index(date_column)
            monthly = working[value_column].resample("MS").sum().rename(value_column).to_frame()
            monthly["growth_percent"] = monthly[value_column].pct_change().mul(100)
            return monthly.reset_index(), f"Monthly {value_column} growth"
    expression = re.fullmatch(r"\s*(?:filter\s+)?([\w .-]+?)\s*(>=|<=|!=|=|>|<)\s*[\"']?(.+?)[\"']?\s*", query, flags=re.I)
    if expression:
        requested, operator, value = expression.groups()
        column = next((original for name, original in columns.items() if name == requested.casefold().strip()), None)
        if column is None: raise ValueError(f"Column '{requested}' not found.")
        return _filter_frame(frame, {"column": column, "condition": operator, "value": value}), f"Filter {column} {operator} {value}"
    raise ValueError("The local query parser could not map that request to columns.")


def _clean_frame(frame, action: str, params: dict):
    pd = _pandas()
    result = frame.copy()
    if action in ("clean", "deduplicate") or params.get("deduplicate"):
        result = result.drop_duplicates()
    if action == "clean":
        result = result.dropna(how="all")
        result = result.dropna(axis=1, how="all")
        for column in result.select_dtypes(include=["object", "string"]).columns:
            result[column] = result[column].map(lambda value: value.strip() if isinstance(value, str) else value)
            case = str(params.get("text_case") or "").lower()
            if case == "lower": result[column] = result[column].str.lower()
            elif case == "upper": result[column] = result[column].str.upper()
            elif case == "title": result[column] = result[column].str.title()
        for column in params.get("date_columns") or []:
            if column in result.columns: result[column] = pd.to_datetime(result[column], errors="coerce")
        rename = params.get("rename_columns") or {}
        if isinstance(rename, dict): result = result.rename(columns=rename)
        column_types = params.get("column_types") or {}
        if isinstance(column_types, dict):
            for column, dtype in column_types.items():
                if column not in result.columns: continue
                if str(dtype).lower() in ("date", "datetime"):
                    result[column] = pd.to_datetime(result[column], errors="coerce")
                elif str(dtype).lower() in ("number", "numeric", "float", "int", "integer"):
                    result[column] = pd.to_numeric(result[column], errors="coerce")
                    if str(dtype).lower() in ("int", "integer"): result[column] = result[column].astype("Int64")
                elif str(dtype).lower() in ("string", "text"):
                    result[column] = result[column].astype("string")
        split_column = params.get("split_column")
        if split_column in result.columns:
            separator = str(params.get("delimiter") or " ")
            split = result[split_column].astype("string").str.split(separator, expand=True)
            split.columns = [f"{split_column}_{index + 1}" for index in range(split.shape[1])]
            result = pd.concat([result, split], axis=1)
        merge_columns = params.get("merge_columns") or []
        if merge_columns:
            target = str(params.get("merged_column") or "merged")
            separator = str(params.get("delimiter") or " ")
            result[target] = result[merge_columns].fillna("").astype(str).agg(separator.join, axis=1).str.strip()
    if action in ("clean", "fill_missing") and (action == "fill_missing" or params.get("fill_missing")):
        strategy = str(params.get("fill_strategy") or "mode").lower()
        for column in result.columns:
            if not result[column].isna().any(): continue
            if strategy == "mean" and pd.api.types.is_numeric_dtype(result[column]): fill = result[column].mean()
            elif strategy == "median" and pd.api.types.is_numeric_dtype(result[column]): fill = result[column].median()
            elif strategy == "value": fill = params.get("fill_value")
            else:
                modes = result[column].mode(dropna=True)
                fill = modes.iloc[0] if not modes.empty else params.get("fill_value", "")
            result[column] = result[column].fillna(fill)
    return result


def _audit_workbook(path: Path) -> tuple[str, dict[str, Any]]:
    from openpyxl import load_workbook

    workbook = load_workbook(path, data_only=False)
    values_workbook = load_workbook(path, data_only=True)
    payload = {"sheets": {}, "hidden_sheets": [sheet.title for sheet in workbook.worksheets if sheet.sheet_state != "visible"]}
    for sheet in workbook.worksheets:
        formula_cells, errors, hardcoded, missing_formulas, inconsistent = [], [], [], [], []
        formulas_by_column: dict[int, list[tuple[int, str]]] = {}
        for row in sheet.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and cell.value.startswith("="):
                    formula_cells.append({"cell": cell.coordinate, "formula": cell.value})
                    formulas_by_column.setdefault(cell.column, []).append((cell.row, cell.value))
                    calculated = values_workbook[sheet.title][cell.coordinate].value
                    if isinstance(calculated, str) and calculated.startswith("#"):
                        errors.append({"cell": cell.coordinate, "value": calculated})
        for column, entries in formulas_by_column.items():
            patterns = Counter(re.sub(r"\d+", "#", formula) for _, formula in entries)
            common = patterns.most_common(1)[0][0]
            for row, formula in entries:
                if re.sub(r"\d+", "#", formula) != common:
                    inconsistent.append({"cell": sheet.cell(row, column).coordinate, "formula": formula})
            rows = sorted(row for row, _ in entries)
            for row in range(rows[0], rows[-1] + 1):
                value = sheet.cell(row, column).value
                if value is None: missing_formulas.append(sheet.cell(row, column).coordinate)
                elif not (isinstance(value, str) and value.startswith("=")) and isinstance(value, (int, float)):
                    hardcoded.append({"cell": sheet.cell(row, column).coordinate, "value": value})
        graph = {}
        formula_set = {item["cell"] for item in formula_cells}
        for item in formula_cells:
            refs = set(re.findall(r"(?<![A-Z0-9_])\$?([A-Z]{1,3})\$?(\d+)", item["formula"].upper()))
            graph[item["cell"]] = {f"{column}{row}" for column, row in refs if f"{column}{row}" in formula_set}
        circular = []
        def visit(node, trail):
            if node in trail:
                circular.append(trail[trail.index(node):] + [node]); return
            for dependency in graph.get(node, set()): visit(dependency, trail + [node])
        for node in graph: visit(node, [])
        payload["sheets"][sheet.title] = {
            "formula_count": len(formula_cells), "formula_errors": errors, "circular_references": circular,
            "inconsistent_formulas": inconsistent, "hardcoded_values_in_formula_columns": hardcoded,
            "missing_formulas": missing_formulas,
            "hidden_rows": [index for index, dimension in sheet.row_dimensions.items() if dimension.hidden],
            "hidden_columns": [index for index, dimension in sheet.column_dimensions.items() if dimension.hidden],
        }
    lines = ["# Spreadsheet Formula Audit", "", f"- **Hidden sheets**: {payload['hidden_sheets'] or 'None'}"]
    for name, audit in payload["sheets"].items():
        lines.extend(["", f"## {name}", ""])
        for key, value in audit.items(): lines.append(f"- **{key.replace('_', ' ').title()}**: {value}")
    return "\n".join(lines), payload


def _visualize(source: Path, frame, params: dict) -> Path:
    chart = str(params.get("chart_type") or params.get("format") or "auto").lower()
    x = params.get("x") or params.get("column")
    y = params.get("y") or params.get("value_column")
    numeric = list(frame.select_dtypes(include="number").columns)
    categorical = [column for column in frame.columns if column not in numeric]
    if chart == "auto": chart = "line" if x and "date" in str(x).casefold() else "bar"
    if chart in ("kpi", "kpi_cards"):
        cards = []
        for column in numeric[:8]:
            value = frame[column].sum() if str(params.get("aggregation") or "sum") == "sum" else frame[column].mean()
            cards.append(f'<section><span>{column}</span><strong>{value:,.2f}</strong></section>')
        out = output_path(source, params, "dashboard", ".html")
        out.write_text(
            "<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width'>"
            "<style>body{font-family:system-ui;background:#eef3f9;margin:0;padding:32px}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:18px}"
            "section{background:white;padding:24px;border-radius:16px;box-shadow:0 8px 30px #2342}span{display:block;color:#64748b}strong{font-size:2rem;color:#0f172a}</style>"
            f"</head><body><h1>{params.get('title') or source.stem}</h1><main>{''.join(cards)}</main></body></html>", encoding="utf-8"
        )
        return out
    try:
        import plotly.express as px
        if chart == "histogram": figure = px.histogram(frame, x=x or (numeric[0] if numeric else frame.columns[0]))
        elif chart == "scatter": figure = px.scatter(frame, x=x or numeric[0], y=y or numeric[1])
        elif chart == "box": figure = px.box(frame, x=x, y=y or numeric[0])
        elif chart in ("heatmap", "correlation_heatmap"):
            figure = px.imshow(frame[numeric].corr(), text_auto=True, aspect="auto")
        elif chart == "pie": figure = px.pie(frame, names=x or categorical[0], values=y or (numeric[0] if numeric else None))
        elif chart in ("line", "time_series"): figure = px.line(frame, x=x or frame.columns[0], y=y or numeric[0])
        else: figure = px.bar(frame, x=x or (categorical[0] if categorical else frame.index), y=y or (numeric[0] if numeric else None))
        out = output_path(source, params, "dashboard", ".html")
        figure.update_layout(template="plotly_white", title=params.get("title") or source.stem)
        figure.write_html(out, include_plotlyjs="cdn", full_html=True)
        return out
    except ImportError as exc:
        raise RuntimeError("Interactive visualization requires plotly.") from exc


def _ask_data(frame, question: str) -> str:
    try:
        result, description = _natural_query(frame, question)
        return f"{description}:\n\n{result.to_markdown(index=False)}"
    except Exception as local_error:
        profile = _profile_frame("data", frame)
        preview = frame.head(100).to_csv(index=False)
        try:
            return ai_text(
                "Answer this data question using only the supplied profile and rows. State calculations and column names. "
                "If the data is insufficient, say so.\n\n"
                f"Question: {question}\nProfile: {json.dumps(profile, ensure_ascii=False)}\nRows:\n{preview[:100000]}"
            )
        except Exception as ai_error:
            raise RuntimeError(f"Local query failed ({local_error}); AI query failed ({ai_error})") from ai_error


def process_tabular(path: Path, action: str, params: dict, speak=None) -> str:
    action = action or "analyze"
    try:
        if action in ("inspect_formulas", "audit"):
            if path.suffix.lower() not in (".xlsx", ".xlsm"):
                return "Formula auditing requires an .xlsx or .xlsm workbook."
            report, payload = _audit_workbook(path)
            paths = save_report_bundle(path, params, "formula_audit", report, payload)
            return f"Formula audit complete.\n{paths_summary(paths)}"
        frames = _load_frames(path)
        if action == "info":
            return "\n".join(f"{name}: {len(frame)} rows x {len(frame.columns)} columns" for name, frame in frames.items())
        if action in ("stats", "profile"):
            profiles = [_profile_frame(name, frame) for name, frame in frames.items()]
            report = _profiles_markdown(path, profiles)
            paths = save_report_bundle(path, params, "data_quality", report, {"profiles": profiles})
            return f"Data profiling complete.\n{paths_summary(paths)}"
        if action == "analyze":
            profiles = [_profile_frame(name, frame) for name, frame in frames.items()]
            preview = "\n\n".join(f"[{name}]\n{frame.head(50).to_csv(index=False)}" for name, frame in frames.items())
            analysis = ai_text(
                "Analyze this dataset. Cover quality, distributions, relationships, trends, outliers, invalid records, risks, and cleanup recommendations. "
                "Do not claim access to rows not shown.\n\n"
                f"Profiles: {json.dumps(profiles, ensure_ascii=False)}\n\nPreview:\n{preview[:120000]}"
            )
            report = _profiles_markdown(path, profiles) + "\n\n## AI Findings\n\n" + analysis
            paths = save_report_bundle(path, params, "analysis", report, {"profiles": profiles, "analysis": analysis})
            return f"{analysis[:500]}{'...' if len(analysis) > 500 else ''}\n\n{paths_summary(paths)}"
        if action in ("filter", "sort", "query"):
            name, frame = next(iter(frames.items()))
            if action == "filter": result, description = _filter_frame(frame, params), "Filtered rows"
            elif action == "sort":
                columns = params.get("columns") or [params.get("column") or frame.columns[0]]
                result, description = frame.sort_values(columns, ascending=bool(params.get("ascending", True))), f"Sorted by {columns}"
            else:
                result, description = _natural_query(frame, str(params.get("query") or params.get("instruction") or ""))
            outputs = _write_frames(path, {name: result}, params, str(params.get("output_format") or "csv"), action)
            return f"{description}; {len(result)} row(s). Saved: {', '.join(map(str, outputs))}"
        if action in ("clean", "deduplicate", "fill_missing"):
            cleaned = {name: _clean_frame(frame, action, params) for name, frame in frames.items()}
            target = str(params.get("output_format") or ("xlsx" if path.suffix.lower() in (".xlsx", ".xls", ".ods") else path.suffix.lstrip(".")))
            outputs = _write_frames(path, cleaned, params, target, action)
            return f"Data {action} complete. Saved: {', '.join(map(str, outputs))}"
        if action == "visualize":
            frame = next(iter(frames.values()))
            out = _visualize(path, frame, params)
            return f"Interactive {params.get('chart_type') or 'automatic'} dashboard created. Saved: {out}"
        if action == "convert" or action.startswith("to_"):
            target = str(params.get("format") or params.get("output_format") or action.removeprefix("to_") or "csv")
            # Multiple CSV inputs become workbook sheets.
            if target.lower().lstrip(".") in ("xlsx", "excel") and len(params.get("input_paths") or []) > 1:
                frames = {}
                for candidate in params["input_paths"]:
                    frames.update(_load_frames(candidate))
            outputs = _write_frames(path, frames, params, target, "converted")
            return f"Converted to {target.upper()}. Saved: {', '.join(map(str, outputs))}"
        if action == "ask_data":
            frame = next(iter(frames.values()))
            question = str(params.get("question") or params.get("query") or params.get("instruction") or "")
            if not question: return "Please provide a data question."
            return _ask_data(frame, question)
        return (
            f"Unknown data action: '{action}'. Try: analyze, stats, profile, filter, sort, query, clean, "
            "deduplicate, fill_missing, inspect_formulas, audit, visualize, convert, ask_data."
        )
    except Exception as exc:
        return f"Data {action} failed: {exc}"


def _load_json(path: Path) -> tuple[Any, list[str]]:
    duplicates = []
    def pairs_hook(pairs):
        output = {}
        for key, value in pairs:
            if key in output: duplicates.append(str(key))
            output[key] = value
        return output
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle, object_pairs_hook=pairs_hook), duplicates


def _stream_validate_json(path: Path) -> dict[str, int]:
    """Validate large JSON incrementally without materializing the document."""
    import ijson

    events = Counter()
    with path.open("rb") as handle:
        for _, event, _ in ijson.parse(handle):
            events[event] += 1
    return dict(events)


def _load_yaml(path: Path) -> tuple[Any, list[str]]:
    import yaml
    duplicates = []
    class DuplicateLoader(yaml.SafeLoader):
        pass
    def construct_mapping(loader, node, deep=False):
        mapping = {}
        for key_node, value_node in node.value:
            key = loader.construct_object(key_node, deep=deep)
            if key in mapping: duplicates.append(str(key))
            mapping[key] = loader.construct_object(value_node, deep=deep)
        return mapping
    DuplicateLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, construct_mapping)
    return yaml.load(path.read_text(encoding="utf-8"), Loader=DuplicateLoader), duplicates


def _xml_element_to_dict(element) -> dict[str, Any]:
    result: dict[str, Any] = {f"@{key}": value for key, value in element.attrib.items()}
    children = list(element)
    if children:
        for child in children:
            value = _xml_element_to_dict(child)
            if child.tag in result:
                if not isinstance(result[child.tag], list): result[child.tag] = [result[child.tag]]
                result[child.tag].append(value)
            else: result[child.tag] = value
    text = (element.text or "").strip()
    if text: result["#text"] = text
    return result


def _dict_to_xml(value: Any, root_name: str = "root"):
    root = ET.Element(re.sub(r"[^\w.-]", "_", root_name) or "root")
    def fill(element, item):
        if isinstance(item, dict):
            for key, child_value in item.items():
                if str(key).startswith("@"): element.set(str(key)[1:], str(child_value))
                elif key == "#text": element.text = str(child_value)
                elif isinstance(child_value, list):
                    for list_item in child_value: fill(ET.SubElement(element, re.sub(r"[^\w.-]", "_", str(key))), list_item)
                else: fill(ET.SubElement(element, re.sub(r"[^\w.-]", "_", str(key))), child_value)
        elif isinstance(item, list):
            for list_item in item: fill(ET.SubElement(element, "item"), list_item)
        elif item is not None: element.text = str(item)
    fill(root, value)
    return root


def _flatten(value: Any, prefix: str = "", separator: str = ".") -> dict[str, Any]:
    output = {}
    if isinstance(value, dict):
        for key, child in value.items():
            output.update(_flatten(child, f"{prefix}{separator if prefix else ''}{key}", separator))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            output.update(_flatten(child, f"{prefix}{separator if prefix else ''}{index}", separator))
    else: output[prefix or "value"] = value
    return output


def _extract_path(data: Any, expression: str) -> Any:
    if expression.startswith("$") and any(token in expression for token in ("*", "..", "[?")):
        try:
            from jsonpath_ng.ext import parse
            return [match.value for match in parse(expression).find(data)]
        except ImportError:
            pass
    expression = expression.strip().removeprefix("$").lstrip(".")
    current = data
    for key, index in re.findall(r"(?:^|\.)([^.\[]+)|\[(\d+)\]", expression):
        if key: current = current[key]
        else: current = current[int(index)]
    return current


def process_structured(path: Path, action: str, params: dict, speak=None) -> str:
    action = action or "validate"
    extension = path.suffix.lower()
    try:
        stream_threshold = int(params.get("stream_threshold_bytes") or 20 * 1024 * 1024)
        if extension == ".json" and action == "validate" and path.stat().st_size >= stream_threshold and not params.get("schema"):
            events = _stream_validate_json(path)
            return f"Valid JSON (streaming validation). Size: {path.stat().st_size} bytes. Parser events: {events}."
        duplicates = []
        if extension == ".json": data, duplicates = _load_json(path)
        elif extension in (".yaml", ".yml"): data, duplicates = _load_yaml(path)
        elif extension == ".xml":
            root = ET.parse(path).getroot()
            data = {root.tag: _xml_element_to_dict(root)}
        else: raise ValueError(f"Unsupported structured format: {extension}")
        if action == "validate":
            schema = params.get("schema")
            schema_result = "not requested"
            if schema:
                if extension == ".xml":
                    from lxml import etree
                    schema_doc = etree.parse(str(Path(schema)))
                    schema_result = bool(etree.XMLSchema(schema_doc).validate(etree.parse(str(path))))
                else:
                    import jsonschema
                    schema_value = json.loads(Path(schema).read_text(encoding="utf-8")) if isinstance(schema, str) and Path(schema).exists() else schema
                    jsonschema.validate(data, schema_value)
                    schema_result = "valid"
            return f"Valid {extension.lstrip('.').upper()}. Root type: {type(data).__name__}. Duplicate-key warnings: {sorted(set(duplicates)) or 'None'}. Schema: {schema_result}."
        if action == "format":
            if extension == ".json": content, ext = json.dumps(data, indent=2, ensure_ascii=False), ".json"
            elif extension in (".yaml", ".yml"):
                import yaml
                content, ext = yaml.safe_dump(data, allow_unicode=True, sort_keys=False), extension
            else:
                tree = ET.parse(path); ET.indent(tree); out = output_path(path, params, "formatted", ".xml"); tree.write(out, encoding="utf-8", xml_declaration=True); return f"Formatted XML saved: {out}"
            out = output_path(path, params, "formatted", ext); out.write_text(content, encoding="utf-8")
            return f"Formatted {extension.lstrip('.').upper()} saved: {out}. Duplicate-key warnings: {sorted(set(duplicates)) or 'None'}"
        if action == "flatten":
            flattened = [_flatten(item) for item in data] if isinstance(data, list) else _flatten(data)
            out = output_path(path, params, "flattened", ".json")
            out.write_text(json.dumps(flattened, indent=2, ensure_ascii=False), encoding="utf-8")
            return f"Flattened data saved: {out}"
        if action == "extract":
            expression = str(params.get("key") or params.get("query") or params.get("instruction") or "")
            if extension == ".xml" and expression.startswith(("/", ".")):
                root = ET.parse(path).getroot(); values = [ET.tostring(node, encoding="unicode") for node in root.findall(expression)]
            else: values = _extract_path(data, expression)
            out = output_path(path, params, "extracted", ".json")
            out.write_text(json.dumps(values, indent=2, ensure_ascii=False), encoding="utf-8")
            return f"Extracted '{expression}'. Saved: {out}"
        if action == "convert" or action.startswith("to_"):
            target = str(params.get("format") or action.removeprefix("to_") or "json").lower().lstrip(".")
            if target in ("csv", "xlsx", "excel", "tsv"):
                return process_tabular(path, "convert", {**params, "format": target}, speak)
            if target == "json":
                out = output_path(path, params, "converted", ".json"); out.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            elif target in ("yaml", "yml"):
                import yaml
                yaml_extension = ".yaml" if target == "yaml" else ".yml"
                out = output_path(path, params, "converted", yaml_extension); out.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
            elif target == "xml":
                root = _dict_to_xml(data); ET.indent(root); out = output_path(path, params, "converted", ".xml"); ET.ElementTree(root).write(out, encoding="utf-8", xml_declaration=True)
            else: return f"Unsupported conversion target: {target}"
            return f"Converted to {target.upper()}. Saved: {out}"
        if action in ("analyze", "summarize", "ask_data"):
            if action == "ask_data": return process_tabular(path, action, params, speak)
            preview = json.dumps(data, indent=2, ensure_ascii=False)[:120000]
            result = ai_text(f"{action.title()} this structured data. Discuss schema, quality, important values, anomalies, and recommendations.\n\n{preview}")
            paths = save_report_bundle(path, params, f"{action}_report", result, {"analysis": result, "duplicate_keys": duplicates})
            return f"{result[:500]}{'...' if len(result) > 500 else ''}\n\n{paths_summary(paths)}"
        return "Unknown structured-data action. Try: validate, format, flatten, extract, convert, analyze, ask_data."
    except Exception as exc:
        return f"{extension.lstrip('.').upper()} {action} failed: {exc}"
