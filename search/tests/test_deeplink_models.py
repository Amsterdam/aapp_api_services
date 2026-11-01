from search.serializers.deeplink_models import search_deeplinks, DEEPLINKS, DeeplinkResult

"""Tests for the deeplink search functionality. These tests validate that the 
search_deeplinks function correctly matches queries against the mock DEEPLINKS dataset,
 ensuring that both description and keywords are considered, and that the search is
  case-insensitive and handles empty queries appropriately.""" 
  

def test_match_on_description():    
    results = search_deeplinks("parkeren")
    assert len(results) == 1
    assert results[0].description == "Parkeren"

def test_match_on_keyword():
    results = search_deeplinks("vuilnis")
    assert len(results) == 1
    assert results[0].description == "Afvalwijzer"

def test_no_match():
    results = search_deeplinks("xyzzyqq")
    assert results == []

def test_case_insensitivity():
    results = search_deeplinks("PaRkErEn")
    assert len(results) == 1
    assert results[0].description.lower() == "parkeren"

def test_empty_query():
    results = search_deeplinks("")
    assert results == []  