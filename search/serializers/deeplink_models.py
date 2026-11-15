from pydantic import BaseModel

"""Mock dataset defining the deep links available in the app.
This will later be replaced by real deeplink data from an external source"""


class DeeplinkResult(BaseModel):
    url: str
    description: str
    keywords: list[str] = []


DEEPLINKS: list[DeeplinkResult] = [
    DeeplinkResult(
        url="app://parkeren/start",
        description="Parkeren",
        keywords=["parkeren", "parkeersessie", "parkeeractie"],
    ),
    DeeplinkResult(
        url="app://afvalwijzer",
        description="Afvalwijzer",
        keywords=["afval", "afvalwijzer", "vuilnis", "ophalen"],
    ),
    DeeplinkResult(
        url="app://werkzaamheden",
        description="Werkzaamheden",
        keywords=["werkzaamheden", "storing", "onderhoud"],
    ),
    DeeplinkResult(
        url="app://stadspas",
        description="Stadspas",
        keywords=["stadspas", "kortingen", "uitjes"],
    ),
    DeeplinkResult(
        url="app://nieuws", description="Nieuws", keywords=["nieuws", "actualiteiten"]
    ),
]


def search_deeplinks(query: str) -> list[DeeplinkResult]:

    query = query.strip().lower()
    if not query:
        return []

    return [
        deeplink
        for deeplink in DEEPLINKS
        if query in deeplink.description.lower()
        or any(query in keyword.lower() for keyword in deeplink.keywords)
    ]


if __name__ == "__main__":
    for query in ["parkeren", "afval", "werkzaamheden", "stadspas", "nieuws"]:
        results = search_deeplinks(query)
        print(f"Results for '{query}':")
        for result in results:
            print(f"- {result.description} ({result.url})")
        print()
