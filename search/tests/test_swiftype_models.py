"""Tests for Swiftype response models."""
 
import json

from pathlib import Path
 
import pytest
 
from search.serializers.swiftype_models import SwiftypeResponse, Record, PageInfo
 
FIXTURES = Path(__file__).parent / "fixtures"
 
 
def test_swiftype_paspoort_validates():

    """Main paspoort fixture validates without error"""

    data = json.loads((FIXTURES / "swiftype_paspoort.json").read_text())

    resp = SwiftypeResponse.model_validate(data)
 
    assert resp.record_count == 10

    assert resp.info["page"].query == "paspoort"

    assert resp.info["page"].current_page == 1

    assert resp.info["page"].num_pages == 16

    assert not resp.has_errors
 
    first_record = resp.records["page"][0]

    assert isinstance(first_record, Record)

    assert first_record.title == "Tweede paspoort aanvragen"

    assert first_record.score > 40  # First result should have high score
 
 
def test_swiftype_no_results_empty_records():

    """Zero-results query has an empty records list"""

    data = json.loads((FIXTURES / "swiftype_no_results.json").read_text())

    resp = SwiftypeResponse.model_validate(data)
 
    assert resp.record_count == 0

    assert len(resp.records["page"]) == 0

    assert resp.info["page"].total_result_count == 0
    

def test_swiftype_paspoort_page2_pagination(): 

    """Test that pagination info is correct for page 2 of paspoort results"""

    data=json.loads((FIXTURES / "swiftype_paspoort_page2.json").read_text())

    resp=SwiftypeResponse.model_validate(data)

    assert resp.info["page"].current_page == 2

    assert resp.record_count > 0
 
 
@pytest.mark.parametrize("filename", [

    "swiftype_parkeervergunning.json",

    "swiftype_verhuizen.json",

    "swiftype_typo.json",
    
    "swiftype_paspoort_page2.json",

])

def test_all_fixtures_validate(filename):

    """ A catch-all for any additional fixtures added later."""

    data = json.loads((FIXTURES / filename).read_text())

    resp = SwiftypeResponse.model_validate(data)
 
    assert isinstance(resp, SwiftypeResponse)

    assert resp.has_errors is False

 