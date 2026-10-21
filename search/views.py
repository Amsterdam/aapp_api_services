from asyncio import timeout
import logging
from rest_framework.views import APIView
from rest_framework.response import Response
import requests                          
from django.conf import settings
from django.db.models import Prefetch
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter
from rest_framework import generics, status
from rest_framework.response import Response

from core.utils.openapi_utils import extend_schema_for_api_key


logger = logging.getLogger(__name__)
SWIFTYPE_URL= "https://search-api.swiftype.com/api/v1/public/engines/search.json"
ENGINE_KEY = "zw32MDuzZjzNC8VutizD"

@extend_schema_for_api_key()
class SearchStartView(generics.GenericAPIView):

    def get(self, request): 
        q = request.query_params.get("q") 
        if not q: 
            return Response({"error": "q parameter is verplicht"}, status=400)  
        try: 
            resp = requests.get( 
                SWIFTYPE_URL, 
                params={"engine_key": ENGINE_KEY, "q": q, "per_page": 10}, 
                timeout=5, 
            ) 

            resp.raise_for_status() 
            data = resp.json() 

        except requests.RequestException as e: 
            return Response({"error": f"Zoekdienst niet bereikbaar: {e}"}, status=502)  

        results = [] 
        for dt, records in data.get("records", {}).items(): 
            for r in records: 
                results.append({ 
                    "titel": r.get("title"), 
                    "url": r.get("url"), 
                    "fragment": r.get("body", "")[:200], 
                    "bron": "amsterdam.nl", 
                })  

        return Response({ 
            "q": q, 
            "aantal": data.get("record_count", len(results)), 
            "results": results, 
        }) 