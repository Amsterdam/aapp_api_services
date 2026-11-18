from django.db.models import Q
from rest_framework.decorators import api_view
from rest_framework.response import Response

from modules.models import Module


@api_view(["GET"])
def search(request):
    """PoC zoek-endpoint: zoekt modules op slug, retourneert deeplinks."""
    query = request.GET.get("q", "").strip().lower()
    if not query:
        return Response({"results": []})

    modules = Module.objects.filter(
        Q(slug__icontains=query)
        |Q(status__icontains=query)
        |Q(deeplink__icontains=query)
    )

    results = [
        {"url": m.deeplink, "description": m.slug}
        for m in modules
        if m.deeplink
    ]
    return Response({"results": results})