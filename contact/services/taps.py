from typing import Any, Dict, Tuple

from django.conf import settings

from contact.enums.taps import TapFilters, TapIcons, TapLayers, TapProperties
from contact.services.service_abstract import ServiceAbstract
from core.utils.coordinates_utils import rd_to_wgs

TAP_MUNICIPALITY_PLACES = ["Amsterdam", "Weesp", "Amsterdamse bos"]


def tap_is_in_amsterdam_municipality(properties: Dict[str, Any]) -> bool:
    return properties.get("plaats") in TAP_MUNICIPALITY_PLACES


def tap_title_from_properties(properties: Dict[str, Any]) -> str:
    description = (properties.get("beschrijvi") or "").lower()
    return "Drinkfontein" if "fontein" in description else "Watertap"


def tap_geometry_from_properties(
    properties: Dict[str, Any], geometry: Dict[str, Any] | None = None
) -> Dict[str, Any]:
    """Return a GeoJSON Point in WGS84 from tap properties or source geometry."""
    latitude = properties.get("latitude")
    longitude = properties.get("longitude")
    if latitude is not None and longitude is not None:
        return {"type": "Point", "coordinates": [longitude, latitude]}

    if geometry is None:
        return {}

    geometry_type = geometry.get("type")
    coordinates = geometry.get("coordinates")
    if geometry_type == "MultiPoint":
        if not isinstance(coordinates, list) or not coordinates:
            return {}
        coordinates = coordinates[0]
    elif geometry_type != "Point":
        return {}

    if not isinstance(coordinates, (list, tuple)) or len(coordinates) < 2:
        return {}

    longitude, latitude = rd_to_wgs(coordinates[0], coordinates[1])
    return {"type": "Point", "coordinates": [longitude, latitude]}


class TapService(ServiceAbstract):
    data_url = settings.TAP_URL

    def __init__(self) -> None:
        super().__init__()

    def get_full_data(self) -> Dict[str, Any]:
        all_taps = self.get_geojson_items()
        taps = self.filter_data(all_taps)

        full_tap_data = []

        for tap in taps:
            properties = tap.get("properties", {}) or {}
            custom_properties = self.get_custom_properties(properties)
            new_properties = {**properties, **custom_properties}

            # TODO: When out of MVP stage: implement a way to store all available properties in a database,
            # so that filters can be made on them and properties for the frontend can be selected.
            full_tap_data.append(
                {
                    "id": int(tap.get("id").split(".")[1]),
                    "type": tap.get("type"),
                    "geometry": tap_geometry_from_properties(
                        properties, tap.get("geometry")
                    ),
                    "properties": new_properties,
                }
            )

        full_data = self.build_response_payload(
            items=full_tap_data,
            filters=TapFilters,
            layers=TapLayers,
            properties_to_include=TapProperties,
            list_property=None,
            icons=TapIcons,
        )

        return full_data

    def get_items(self) -> list[dict]:
        all_taps = self.get_complete_geojson_items()
        taps = self.filter_data(all_taps)

        full_tap_data = []

        for tap in taps:
            properties = tap.get("properties")
            if properties is None:
                properties = {}
            elif not isinstance(properties, dict):
                raise ValueError("Tap properties must be an object or null")
            custom_properties = self.get_custom_properties(properties)
            new_properties = {**properties, **custom_properties}

            # TODO: When out of MVP stage: implement a way to store all available properties in a database,
            # so that filters can be made on them and properties for the frontend can be selected.
            full_tap_data.append(
                {
                    "id": int(tap.get("id").split(".")[1]),
                    "type": tap.get("type"),
                    "geometry": tap_geometry_from_properties(
                        properties, tap.get("geometry")
                    ),
                    "properties": new_properties,
                }
            )
        return full_tap_data

    def filter_data(self, data: list[Dict[str, Any]]) -> list[Dict[str, Any]]:
        """
        We only want to return taps that are within the municipality of Amsterdam, so we filter data based on the "plaats" property,
        which should contain "Amsterdam" or "Weesp".
        """
        return [
            tap
            for tap in data
            if tap_is_in_amsterdam_municipality(tap.get("properties", {}) or {})
        ]

    def get_custom_properties(self, properties: Dict[str, Any]) -> Dict[str, Any]:
        """
        Returns a dictionary of custom properties for a tap, using a prefix to avoid conflicts.
        """
        title = tap_title_from_properties(properties)
        property_type = properties.get("type", "") or ""

        custom_type, malfunction_property, has_malfunction = (
            self._tap_custom_type_and_malfunction(property_type)
        )
        icon_type = self._tap_icon_type(title=title, has_malfunction=has_malfunction)

        return self._build_custom_properties(
            title=title,
            malfunction_property=malfunction_property,
            custom_type=custom_type,
            icon_type=icon_type,
        )

    def _tap_custom_type_and_malfunction(
        self, property_type: str
    ) -> Tuple[str | None, str | None, bool]:
        if "storing" in property_type.lower():
            return None, "Tijdelijk buiten gebruik", True

        if "24-7" in property_type:
            return "24 uur per dag beschikbaar", None, False

        return property_type, None, False

    def _tap_icon_type(self, *, title: str, has_malfunction: bool) -> str:
        if has_malfunction:
            return TapIcons.MALFUNCTION.value.label

        if title == "Drinkfontein":
            return TapIcons.FOUNTAIN.value.label

        return TapIcons.TAP.value.label

    def _build_custom_properties(
        self,
        *,
        title: str,
        malfunction_property: str | None,
        custom_type: str | None,
        icon_type: str,
    ) -> Dict[str, Any]:
        prefix = self.properties_prefix
        return {
            f"{prefix}title": title,
            f"{prefix}malfunction": malfunction_property,
            f"{prefix}type": custom_type,
            f"{prefix}icon_type": icon_type,
        }

    def get_geometry_from_properties(
        self, properties: Dict[str, Any]
    ) -> Dict[str, Any]:
        return tap_geometry_from_properties(properties)
