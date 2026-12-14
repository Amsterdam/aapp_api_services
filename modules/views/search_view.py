"""PoC zoek-endpoint voor de modules-app.

Zoekt parallel in de lokale Module-tabel (deeplinks) en in Swiftype,
en voegt de resultaten samen met deeplinks vooraan.
De Swiftype-call is adaptief gebouwd: bij een falende call of
configuratie schakelt het endpoint naar deeplinks-only ( verder een lege lijst)
in plaats van een fout te retourneren.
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


GRAPHQL_SEARCH_QUERY = 
query($s: String!) {
  search(searchQuery: $s) {
    name
    results {
      title
      excerpt
      path
    }
  }
}



def _search_drupal(query):
    """Doe een GraphQL-zoekcall naar Drupal; geef bij falen een lege lijst terug."""
    if not settings.DRUPAL_URL:
        print("[drupal] niet geconfigureerd, skip")
        return []

    try:
        response = requests.post(
            settings.DRUPAL_URL,
            json={"query": GRAPHQL_SEARCH_QUERY, "variables": {"s": query}},
            headers={"Content-Type": "application/json"},
            timeout=10,
        )
        response.raise_for_status()
               body = response.json()
        results = [
            {
                "url": node["path"],
                "description": node["title"],
                "excerpt": node.get("excerpt", "") or "",
            }
            for node in body["data"]["search"]["results"]
        ]
        print(f"[drupal] status={response.status_code}, {len(results)} resultaten")
        return results
    except (requests.exceptions.RequestException, KeyError, ValueError) as err:
        print(f"[drupal] call mislukt: {err}")
        return []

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

        modules_results = modules_future.result()
        try:
            swiftype_results = swiftype_future.result()
        except Exception as e:
            print(f"[swiftype] future failed, degrade naar deeplinks-only: {e}")
            swiftype_results = []

        results = modules_results + swiftype_results

    print(f"[search] totaal {len(results)} resultaten")
    return Response({"results": results})