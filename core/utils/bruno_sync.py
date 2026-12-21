"""Merge imported OpenCollection requests without replacing local configuration."""

import argparse
import re
import tempfile
from copy import deepcopy
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml

type Document = dict[str, Any]
type Endpoint = tuple[str, str]


def sync_collections(generated: Path, maintained: Path) -> list[str]:
    if not (generated / "opencollection.yml").is_file():
        raise ValueError(f"Missing generated collection metadata: {generated}")

    incoming = load_documents(generated)
    existing = load_documents(maintained)
    generated_requests: dict[Endpoint, tuple[Path, Document]] = {}
    existing_requests: dict[Endpoint, list[tuple[Path, Document]]] = {}
    reports = []
    updates: dict[Path, Document] = {}
    deletions: set[Path] = set()

    for path, document in incoming.items():
        if "http" in document:
            key = endpoint(document)
            if key in generated_requests:
                raise ValueError(f"Duplicate generated endpoint {key}: {path}")
            generated_requests[key] = (path, document)

    if not generated_requests:
        raise ValueError(f"No HTTP requests found in generated collection: {generated}")

    for path, document in existing.items():
        if "http" in document:
            existing_requests.setdefault(endpoint(document), []).append(
                (path, document)
            )

    for key, (path, document) in generated_requests.items():
        matches = existing_requests.get(key, [])
        if matches:
            for existing_path, old in matches:
                merged = merge_request(document, old, reports, str(existing_path))
                normalize_suffixed_path_params(merged)
                if merged != old:
                    updates[existing_path] = merged
        else:
            if path in existing:
                raise ValueError(
                    f"New request would overwrite a different file: {path}"
                )
            added = deepcopy(document)
            normalize_suffixed_path_params(added)
            updates[path] = added
            reports.append(f"ADD request: {path}")

    for key, matches in existing_requests.items():
        if key not in generated_requests:
            for path, _ in matches:
                deletions.add(path)

    # Validate everything before writing, including new folder and collection metadata.
    for path, document in incoming.items():
        if path not in existing and "http" not in document:
            updates[path] = document

    serialized = {
        path: yaml.safe_dump(document, sort_keys=False, allow_unicode=True)
        for path, document in updates.items()
    }
    for path, text in serialized.items():
        destination = maintained / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=destination.parent, delete=False
        ) as stream:
            temporary = Path(stream.name)
            try:
                stream.write(text)
                stream.flush()
                temporary.chmod(
                    destination.stat().st_mode & 0o777
                    if destination.exists()
                    else 0o644
                )
                temporary.replace(destination)
            finally:
                temporary.unlink(missing_ok=True)
        reports.append(f"WRITE: {path}")
    for path in sorted(deletions):
        (maintained / path).unlink()
        reports.append(f"DELETE request absent from schema: {path}")
    return reports


def load_documents(directory: Path) -> dict[Path, Document]:
    documents = {}
    for path in sorted(directory.rglob("*")):
        if path.suffix not in {".yaml", ".yml"} or not path.is_file():
            continue
        relative = path.relative_to(directory)
        if "environments" in relative.parts:
            continue
        with path.open(encoding="utf-8") as stream:
            document = yaml.safe_load(stream)
        if not isinstance(document, dict):
            raise ValueError(f"Expected YAML mapping: {path}")
        documents[relative] = document
    return documents


def endpoint(document: Document) -> Endpoint:
    http = document["http"]
    if not isinstance(http, dict) or not isinstance(http.get("method"), str):
        raise ValueError("Request must have an HTTP method")
    for field in ("params", "headers"):
        entries = http.get(field, [])
        if not isinstance(entries, list):
            raise ValueError(f"Request {field} must be a list")
        for item in entries:
            if not isinstance(item, dict) or not isinstance(item.get("name"), str):
                raise ValueError(f"Request {field} entries must have a name")
            if "type" in item and not isinstance(item["type"], str):
                raise ValueError(f"Request {field} entry type must be a string")
    url = http.get("url")
    if not isinstance(url, str) or not url:
        raise ValueError("Request must have a non-empty URL")
    url = re.sub(r"^\{\{[^{}]+\}\}", "", url)
    path = urlsplit(url).path.rstrip("/")
    path = re.sub(r"\{\{[^{}]+\}\}|\{[^{}]+\}|:[^/.]+", "{}", path)
    return http["method"].upper(), path


def normalize_suffixed_path_params(document: Document) -> None:
    http = document["http"]
    for param in http.get("params", [])[:]:
        if param.get("type") != "path":
            continue
        name = param["name"]
        variable = "{{" + name + "}}"
        pattern = rf"(?::{re.escape(name)}|{re.escape(variable)})(?=\.)"
        url, replacements = re.subn(pattern, variable, http["url"])
        if not replacements:
            continue
        http["params"].remove(param)
        if url == http["url"]:
            continue
        http["url"] = url
        variables = document.setdefault("runtime", {}).setdefault("variables", [])
        if not any(item["name"] == name for item in variables):
            variables.append({"name": name, "value": param.get("value", "")})

    for example in document.get("examples", []):
        if "request" in example:
            normalize_suffixed_path_params({"http": example["request"]})


def merge_request(
    generated: Document, existing: Document, reports: list[str], label: str
) -> Document:
    merged = deepcopy(generated)
    # Unknown fields include scripts, assertions, variables and local runtime settings.
    merged.update(deepcopy(existing))
    merged["info"] = deepcopy(generated.get("info", {}))
    merged["info"].update(deepcopy(existing.get("info", {})))
    if "description" in generated.get("info", {}):
        merged["info"]["description"] = generated["info"]["description"]
    if "examples" in generated:
        merged["examples"] = deepcopy(generated["examples"])
    http = deepcopy(generated["http"])
    http.update(deepcopy(existing["http"]))
    for field in ("params", "headers"):
        if field in generated["http"] or field in existing["http"]:
            http[field] = merge_entries(
                generated["http"].get(field, []),
                existing["http"].get(field, []),
                field,
                reports,
                label,
            )
    merged["http"] = http
    return merged


def merge_entries(
    generated: list[Document],
    existing: list[Document],
    field: str,
    reports: list[str],
    label: str,
) -> list[Document]:
    if not isinstance(generated, list) or not isinstance(existing, list):
        raise ValueError(f"{label}: {field} must be a list")
    for item in [*generated, *existing]:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str):
            raise ValueError(f"{label}: {field} entries must have a name")

    def key(item: Document) -> tuple[str, str]:
        name = item["name"]
        return (
            (item.get("type", "query"), name)
            if field == "params"
            else ("header", name.lower())
        )

    # Reserve exact enum/value matches first, so a custom value cannot steal one.
    matches: dict[int, int] = {}
    available = set(range(len(existing)))
    for index, item in enumerate(generated):
        match = next(
            (
                other
                for other in sorted(available)
                if key(item) == key(existing[other])
                and item.get("value") == existing[other].get("value")
            ),
            None,
        )
        if match is not None:
            matches[index] = match
            available.remove(match)
    for index, item in enumerate(generated):
        if index in matches:
            continue
        match = next(
            (other for other in sorted(available) if key(item) == key(existing[other])),
            None,
        )
        if match is not None:
            matches[index] = match
            available.remove(match)

    result = []
    for index, item in enumerate(generated):
        merged = deepcopy(item)
        if index in matches:
            old = existing[matches[index]]
            merged.update(deepcopy(old))
            if "description" in item:
                merged["description"] = item["description"]
            # Absence means enabled in Bruno, not "use the generated default".
            if "disabled" not in old:
                merged.pop("disabled", None)
        result.append(merged)
    for index in sorted(available):
        item = existing[index]
        result.append(deepcopy(item))
        reports.append(
            f"RETAIN {field} entry absent from generated request: "
            f"{label}: {item['name']} (review manually)"
        )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("generated", type=Path)
    parser.add_argument("maintained", type=Path)
    args = parser.parse_args()
    try:
        reports = sync_collections(args.generated, args.maintained)
    except (ValueError, OSError, yaml.YAMLError) as error:
        parser.exit(1, f"Bruno sync failed: {error}\n")
    for report in reports:
        print(report)
    print(
        "Bruno sync complete; local configuration preserved, removed endpoints deleted."
    )


if __name__ == "__main__":
    main()
