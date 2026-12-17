from copy import deepcopy
from pathlib import Path

import pytest
import yaml

from core.utils.bruno_sync import endpoint, sync_collections


def write_yaml(root: Path, name: str, document: dict) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
    return path


def request(url: str = "{{baseUrl}}/news/api/v1/articles", **http: object) -> dict:
    return {
        "info": {"name": "articles", "type": "http", "seq": 1},
        "http": {"method": "GET", "url": url, **http},
    }


@pytest.fixture
def collections(tmp_path):
    generated = tmp_path / "generated"
    maintained = tmp_path / "maintained"
    write_yaml(generated, "opencollection.yml", {"info": {"name": "News API"}})
    write_yaml(maintained, "opencollection.yml", {"info": {"name": "Local News API"}})
    return generated, maintained


def test_sync_preserves_local_configuration_and_refreshes_schema_content(collections):
    generated, maintained = collections
    old = request(
        "https://local.example/news/api/v1/articles?local=true",
        headers=[{"name": "X-Api-Key", "value": "{{apiKey}}"}],
        params=[{"name": "page", "type": "query", "value": "", "disabled": False}],
        auth={"type": "bearer", "token": "{{token}}"},
        body={"type": "json", "data": '{"custom": "{{value}}"}'},
    )
    old.update(
        runtime={"variables": [{"name": "id", "value": "custom"}]},
        scripts=[{"type": "before-request", "code": "custom script"}],
        assertions=[{"expression": "res.status", "value": "200"}],
        settings={"timeout": 500},
        examples=[{"name": "outdated"}],
    )
    incoming = request(
        params=[
            {"name": "page", "type": "query", "value": "1", "description": "Updated"},
            {"name": "search", "type": "query", "value": ""},
        ],
        headers=[
            {"name": "x-api-key", "value": "", "disabled": True},
            {"name": "Accept", "value": "application/json"},
        ],
        auth={"type": "none"},
        body={"type": "json", "data": "{}"},
    )
    incoming["examples"] = [{"name": "new response"}]
    original = write_yaml(maintained, "articles/local.yml", old)
    write_yaml(generated, "api/different_name.yml", incoming)
    collection_before = (maintained / "opencollection.yml").read_bytes()
    environment = write_yaml(
        maintained, "environments/local.yml", {"variables": [{"value": "keep"}]}
    )
    environment_before = environment.read_bytes()

    sync_collections(generated, maintained)

    merged = yaml.safe_load(original.read_text())
    for field in ("runtime", "scripts", "assertions", "settings", "info"):
        assert merged[field] == old[field]
    for field in ("url", "auth", "body"):
        assert merged["http"][field] == old["http"][field]
    assert merged["http"]["params"] == [
        {**old["http"]["params"][0], "description": "Updated"},
        incoming["http"]["params"][1],
    ]
    assert merged["http"]["headers"] == [
        old["http"]["headers"][0],
        incoming["http"]["headers"][1],
    ]
    assert merged["examples"] == incoming["examples"]
    assert not (maintained / "api/different_name.yml").exists()
    assert (maintained / "opencollection.yml").read_bytes() == collection_before
    assert environment.read_bytes() == environment_before


def test_repeated_params_preserve_values_states_and_are_idempotent(collections):
    generated, maintained = collections
    old_params = [
        {"name": "district", "type": "query", "value": "{{district}}"},
        {"name": "district", "type": "query", "value": "west", "disabled": True},
        {"name": "district", "type": "query", "value": "removed", "disabled": False},
        {"name": "district", "type": "path", "value": "{{pathDistrict}}"},
        {"name": "legacy", "type": "query", "value": "keep"},
    ]
    generated_params = [
        {"name": "district", "type": "query", "value": value, "disabled": True}
        for value in ("west", "noord")
    ] + [{"name": "district", "type": "path", "value": ""}]
    path = write_yaml(maintained, "local.yml", request(params=old_params))
    write_yaml(generated, "generated.yml", request(params=generated_params))

    reports = sync_collections(generated, maintained)

    merged = yaml.safe_load(path.read_text())
    assert merged["http"]["params"] == [
        old_params[1],
        old_params[0],
        old_params[3],
        old_params[2],
        old_params[4],
    ]
    assert any("legacy" in report and "RETAIN" in report for report in reports)
    assert any("district" in report and "RETAIN" in report for report in reports)
    first_sync = path.read_bytes()
    sync_collections(generated, maintained)
    assert path.read_bytes() == first_sync


def test_adds_requests_and_deletes_removed_requests_preserving_folder_configuration(
    collections,
):
    generated, maintained = collections
    removed = write_yaml(maintained, "old.yml", request("/removed"))
    folder = write_yaml(maintained, "api/folder.yml", {"auth": {"token": "{{token}}"}})
    folder_before = folder.read_bytes()
    write_yaml(generated, "api/folder.yml", {"info": {"name": "api"}})
    incoming = request("/new")
    write_yaml(generated, "api/new.yml", incoming)
    write_yaml(generated, "health/folder.yml", {"info": {"name": "health"}})
    write_yaml(generated, "health/get.yml", request("/health"))

    reports = sync_collections(generated, maintained)

    assert yaml.safe_load((maintained / "api/new.yml").read_text()) == incoming
    assert (maintained / "health/folder.yml").exists()
    assert folder.read_bytes() == folder_before
    assert not removed.exists()
    assert any("DELETE request" in report and "old.yml" in report for report in reports)


@pytest.mark.parametrize("existing_variable", [False, True])
def test_suffixed_path_params_become_request_variables(collections, existing_variable):
    generated, maintained = collections
    url = "{{baseUrl}}/waste/api/v1/guide/:bag_nummeraanduiding_id.ics"
    param = {"name": "bag_nummeraanduiding_id", "type": "path", "value": ""}
    incoming = request(url, params=[param])
    incoming["examples"] = [{"request": deepcopy(incoming["http"])}]
    write_yaml(generated, "guide/ics.yml", incoming)
    old = request(
        url,
        params=[
            {**param, "value": "0363200000286134"},
            {"name": "download", "type": "query", "value": "true"},
        ],
    )
    variables = [{"name": "other", "value": "keep"}]
    if existing_variable:
        variables.append({"name": param["name"], "value": "custom", "disabled": True})
    old["runtime"] = {"variables": variables}
    path = write_yaml(maintained, "guide/local.yml", old)

    sync_collections(generated, maintained)

    merged = yaml.safe_load(path.read_text())
    expected_url = "{{baseUrl}}/waste/api/v1/guide/{{bag_nummeraanduiding_id}}.ics"
    assert merged["http"]["url"] == expected_url
    assert merged["http"]["params"] == [old["http"]["params"][1]]
    assert merged["runtime"]["variables"] == (
        variables
        if existing_variable
        else [*variables, {"name": param["name"], "value": "0363200000286134"}]
    )
    example = merged["examples"][0]["request"]
    assert example["url"] == expected_url
    assert example["params"] == []
    assert not (maintained / "guide/ics.yml").exists()
    first_sync = path.read_bytes()
    sync_collections(generated, maintained)
    assert path.read_bytes() == first_sync


def test_new_suffixed_request_uses_variables_but_plain_path_params_are_unchanged(
    collections,
):
    generated, maintained = collections
    incoming = request(
        "{{baseUrl}}/waste/api/v1/:version/guide/:bag_id.ics",
        params=[
            {"name": "version", "type": "path", "value": "current"},
            {"name": "bag_id", "type": "path", "value": ""},
        ],
    )
    write_yaml(generated, "ics.yml", incoming)

    sync_collections(generated, maintained)

    merged = yaml.safe_load((maintained / "ics.yml").read_text())
    assert (
        merged["http"]["url"]
        == "{{baseUrl}}/waste/api/v1/:version/guide/{{bag_id}}.ics"
    )
    assert merged["http"]["params"] == [incoming["http"]["params"][0]]
    assert merged["runtime"]["variables"] == [{"name": "bag_id", "value": ""}]


def test_updates_all_local_variants_of_an_endpoint(collections):
    generated, maintained = collections
    for name in ("first", "second"):
        write_yaml(
            maintained,
            f"{name}.yml",
            request(params=[{"name": "page", "value": name}]),
        )
    write_yaml(
        generated, "api/new.yml", request(params=[{"name": "search", "value": ""}])
    )

    sync_collections(generated, maintained)

    for name in ("first", "second"):
        params = yaml.safe_load((maintained / f"{name}.yml").read_text())["http"][
            "params"
        ]
        assert {"name": "page", "value": name} in params
        assert {"name": "search", "value": ""} in params
    assert not (maintained / "api/new.yml").exists()


@pytest.mark.parametrize(
    "failure", ["duplicate", "collision", "invalid-yaml", "bad-params"]
)
def test_invalid_input_fails_before_writing_any_files(collections, failure):
    generated, maintained = collections
    original = write_yaml(maintained, "existing.yml", request())
    write_yaml(maintained, "removed.yml", request("/removed"))
    original_before = original.read_bytes()
    updated = request(params=[{"name": "new", "value": ""}])
    write_yaml(generated, "a-valid.yml", updated)
    if failure == "duplicate":
        write_yaml(generated, "duplicate.yml", deepcopy(updated))
    elif failure == "collision":
        write_yaml(generated, "existing.yml", request("/different"))
    elif failure == "invalid-yaml":
        (generated / "invalid.yml").write_text("http: [", encoding="utf-8")
    else:
        write_yaml(generated, "invalid.yml", request("/bad", params="not a list"))
        write_yaml(maintained, "bad.yml", request("/bad"))
    before = {
        path.relative_to(maintained): path.read_bytes()
        for path in maintained.rglob("*.yml")
    }

    with pytest.raises((ValueError, yaml.YAMLError)):
        sync_collections(generated, maintained)

    assert {
        path.relative_to(maintained): path.read_bytes()
        for path in maintained.rglob("*.yml")
    } == before
    assert original.read_bytes() == original_before


@pytest.mark.parametrize(
    "url",
    [
        "{{baseUrl}}/news/api/v1/articles/:id",
        "https://example.test/news/api/v1/articles/{article_id}/?page=2",
        "{{server}}/news/api/v1/articles/{{articleId}}",
    ],
)
def test_endpoint_matching_ignores_server_and_path_variable_names(url):
    assert endpoint(request(url)) == ("GET", "/news/api/v1/articles/{}")


@pytest.mark.parametrize("variable", [":bag_id", "{bag_id}", "{{bag_id}}"])
def test_endpoint_matching_preserves_path_suffix(variable):
    assert endpoint(request(f"{{{{baseUrl}}}}/waste/api/v1/guide/{variable}.ics")) == (
        "GET",
        "/waste/api/v1/guide/{}.ics",
    )


def test_empty_generated_collection_does_not_delete_requests(collections):
    generated, maintained = collections
    path = write_yaml(maintained, "local.yml", request())
    before = path.read_bytes()

    with pytest.raises(ValueError, match="No HTTP requests"):
        sync_collections(generated, maintained)

    assert path.read_bytes() == before
