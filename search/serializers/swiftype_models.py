"""
Pydantic models for the Swiftype Site Search API response.
 
Derived from real captured API responses (search/tests/fixtures/).
Purpose: validate the external Swiftype structure at the system boundary,
so the rest of the app works with typed Python objects instead of raw dicts.
 
Step 1: validated against swiftype_paspoort.json only.
"""
 
from datetime import datetime
 
from pydantic import BaseModel, Field
 
 
class Highlight(BaseModel):
    """Highlighted snippets per field. Not every field is highlighted for
    every record, so all fields are optional."""
    title: str | None = None
    sections: str | None = None
    description: str | None = None
    body: str | None = None
    sitepad: str | None = None
 
 
class Record(BaseModel):     
    model_config = {"populate_by_name": True}
    # Content fields     
    title: str     
    description: str     
    url: str     
    sitepad: str     
    body: str     
    sections: list[str]     
    image: str | None = None     
    info: str = ""
    
    # Metadata     
    type: str = ""     
    external_id: str     
    published_at: datetime | None = None     
    updated_at: datetime | None = None     
    popularity: int | None = None
    
    # Swiftype-internal fields — alias maps JSON name to Python name     
    index: str = Field(alias="_index")     
    document_type: str = Field(alias="_type")     
    score: float = Field(alias="_score")     
    version: None = Field(alias="_version", default=None)     
    explanation: None = Field(alias="_explanation", default=None)     
    sort: None = None     
    highlight: Highlight | None = None     
    id: str
 
 
 
class PageInfo(BaseModel):
    """Query statistics for one document type ('page' is a document type
    name in Swiftype, not pagination)."""
    query: str
    current_page: int
    num_pages: int
    per_page: int
    total_result_count: int
    facets: dict
 
 
class SwiftypeResponse(BaseModel):
    """Complete response from the Swiftype search endpoint.
 
    Note: 'records' and 'info' are keyed by document type name, which can
    vary per engine — hence dict[str, ...] instead of fixed attributes.
    """
    record_count: int
    records: dict[str, list[Record]]
    info: dict[str, PageInfo]
    errors: dict
 
    @property
    def has_errors(self) -> bool:
        """Swiftype always returns an errors object; check if it has content."""
        return bool(self.errors)
 
 
# ---------------------------------------------------------------------------
# Validation: run against a fixture (development/testing aid)
# ---------------------------------------------------------------------------
 
if __name__ == "__main__":
    import json
    from pathlib import Path
 
    fixture_path = (Path(__file__).parent / "tests" / "fixtures" / "swiftype_paspoort.json").resolve()
 
    with open(fixture_path) as f:
        data = json.load(f)
 
    response = SwiftypeResponse.model_validate(data)
 
    print(f"Validatie geslaagd: {fixture_path.name}")
    print(f"  record_count : {response.record_count}")
    print(f"  query        : {response.info['page'].query}")
    print(f"  pagina       : {response.info['page'].current_page} "
          f"van {response.info['page'].num_pages}")
    print(f"  totaal       : {response.info['page'].total_result_count} resultaten")
    print(f"  errors       : {response.has_errors}")
 
    first = response.records["page"][0]
    print(f"  eerste hit   : {first.title!r} (score {first._score})")