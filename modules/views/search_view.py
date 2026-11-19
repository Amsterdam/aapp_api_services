"""PoC zoek-endpoint voor de modules-app.

Zoekt parallel in de lokale Module-tabel (deeplinks) en in Swiftype,
en voegt de resultaten samen met deeplinks vooraan.
"""

from concurrent.futures import ThreadPoolExecutor

import requests
from django.conf import settings
from django.db.models import Q
from rest_framework.decorators import api_view
from rest_framework.response import Response

from modules.models import Module


def _search_modules(query):
    print(f"[modules] zoeken op slug/status/deeplink: {query!r}")
    modules = Module.objects.filter(
        Q(slug__icontains=query)
        | Q(status__icontains=query)
        | Q(deeplink__icontains=query)
    )
    results = [
        {"url": m.deeplink, "description": m.slug}
        for m in modules
        if m.deeplink
    ]
    print(f"[modules] {len(results)} resultaten")
    return results


def _search_swiftype(query):
    if not settings.SWIFTYPE_URL or not settings.ENGINE_KEY:
        print(f"[swiftype] niet geconfigureerd, skip")
        return []
    print(f"[swiftype] GET {settings.SWIFTYPE_URL} q={query!r}")
    resp = requests.get(
        settings.SWIFTYPE_URL,
        params={"engine_key": settings.ENGINE_KEY, "q": query},
        timeout=5,
    )
    print(f"[swiftype] status={resp.status_code}")
    resp.raise_for_status()
    records = resp.json().get("records", {}).get("page", [])
    print(f"[swiftype] {len(records)} resultaten")
    return [
        {"url": r.get("url"), "description": r.get("title")}
        for r in records
    ]


@api_view(["GET"])
def search(request):
    """PoC zoek-endpoint: zoekt modules op slug, retourneert deeplinks."""
    query = request.GET.get("q", "").strip().lower()
    print(f"[search] binnen, q = {query!r}")
    if not query:
        return Response({"results": []})

    with ThreadPoolExecutor(max_workers=2) as pool:
        modules_future = pool.submit(_search_modules, query)
        swiftype_future = pool.submit(_search_swiftype, query)
        results = modules_future.result() + swiftype_future.result()

    print(f"[search] totaal {len(results)} resultaten")
    return Response({"results": results})