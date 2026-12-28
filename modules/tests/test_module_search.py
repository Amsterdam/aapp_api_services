import pytest

from modules.models import Module


@pytest.mark.django_db
def test_module_search_returns_deeplink():
    Module.objects.create(
        slug="afvalwijzer",
        deeplink="amsterdam://afvalwijzer",
    )
    result = Module.objects.filter(slug__icontains="afval").first()
    assert result is not None
    assert result.deeplink == "amsterdam://afvalwijzer"
