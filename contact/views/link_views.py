import logging

from rest_framework import generics, status
from rest_framework.response import Response

from contact.exceptions import LinkDataException
from contact.serializers.links_serializers import LinksOutSerializer

logger = logging.getLogger(__name__)


class LinksView(generics.RetrieveAPIView):
    serializer_class = LinksOutSerializer
    links = {
        "acknowledgeChild": "https://www.amsterdam.nl/een-kind-erkennen-en-ouderlijk-gezag-regelen",
        "birth": "https://www.amsterdam.nl/geboorte-en-kind-erkennen",
        "boatChargingInfo": "https://www.amsterdam.nl/elektrische-boot-laden-en-betalen",
        "boatChargingPrivacyStatement": "https://www.amsterdam.nl/privacyverklaring-laden-pleziervaart",
        "boatChargingRequestVignette": "https://www.amsterdam.nl/vaarvignet-aanvragen",
        "boatChargingTermsAndConditions": "https://www.amsterdam.nl/sites/default/files/2026-12/Algemene-Voorwaarden-Laden-Pleziervaart.pdf",
        "chatPrivacy": "https://www.amsterdam.nl/privacyverklaring-klantcontact-en-dienstverlening",
        "citypass": "https://stadspas.amsterdam.nl/",
        "contactForm": "https://formulieren.amsterdam.nl/TriplEforms/DirectRegelen/formulier/nl-NL/evAmsterdam/contactformulier.aspx",
        "cityPassRequest": "https://formulieren.amsterdam.nl/TriplEforms/DirectRegelen/formulier/nl-NL/evAmsterdam/HulpBijLaagInkomen.aspx",
        "cityPassChildBudget": "https://stadspas.amsterdam.nl/tegoed-en-meer/kindtegoed",
        "cityPassUsage": "https://stadspas.amsterdam.nl/informatie/zo-werkt-het",
        "cityPassLowIncomeSupport": "https://www.amsterdam.nl/regelingen-bij-laag-inkomen",
        "contactNewsletterSignup": "https://cloud.nieuwsbrief.amsterdam.nl/nieuwsbrief-aanmelden?type=amsterdam",
        "documents": "https://www.amsterdam.nl/akten-uittreksels-en-verklaringen",
        "elections": "https://www.amsterdam.nl/verkiezingen/",
        "feedbackForm": "https://formulier.amsterdam.nl/thema/burgerzaken/amsterdam-app/Uw-mening/",  # doet het niet, vervang door juiste link indien beschikbaar
        "immigration": "https://www.amsterdam.nl/verhuizen-naar-amsterdam-vanuit-het-buitenland-immigratie",
        "income_help": "https://www.amsterdam.nl/hulp-bij-laag-inkomen",
        "kingsday": "https://www.amsterdam.nl/koningsdag-2027",
        "kingsdayEvents": "https://activiteiten.amsterdam.nl/?evt_mode=zoeken_1&zoeken_term=Koningsdag",
        "lifelessBirth": "https://www.amsterdam.nl/levenloos-geboren-kindje-registreren-bij-de-gemeente",
        "makeAppointMentWeesp": "https://formulieren.amsterdam.nl/TriplEforms/DirectRegelen/formulier/nl-NL/evAmsterdam/afspraakmaken.aspx",
        "marriage": "https://www.amsterdam.nl/trouwen-en-partnerschap",
        "marriagePermission": "https://www.amsterdam.nl/verklaring-van-huwelijksbevoegdheid-aanvragen",
        "my_parking": "https://parkeervergunningen.amsterdam.nl/",
        "my_reported_problems": "https://meldingen.amsterdam.nl/mijn-meldingen/login",
        "naturalisation": "https://www.amsterdam.nl/nederlandse-nationaliteit-aanvragen",
        "parking": "https://www.amsterdam.nl/parkeren-en-parkeervergunningen",
        "parking_request_license_plate_ga_bewoners": "https://www.amsterdam.nl/parkeervergunning-voor-gehandicapte-bewoners-kenteken-wijzigen",
        "parking_request_license_plate_ga_bezoekers": "https://www.amsterdam.nl/parkeervergunning-voor-gehandicapte-bezoekers-kenteken-wijzigen",
        "parking_request_license_plate_mantelzorgers": "https://www.amsterdam.nl/parkeervergunning-mantelzorgers-kenteken-wijzigen",
        "passing": "https://www.amsterdam.nl/aangifte-doen-van-overlijden",
        "passingForFuneralDirectors": "https://www.amsterdam.nl/aangifte-van-overlijden-door-uitvaartondernemers",
        "reported_problems_map": "https://meldingen.amsterdam.nl/meldingenkaart",
        "relocation": "https://www.amsterdam.nl/verhuizing-binnen-of-naar-amsterdam-doorgeven",  # controleer of dit de goede pagina is
        "rivm_report": "https://www.atlasleefomgeving.nl/stookwijzer",
        "sailingAndMooring": "https://www.amsterdam.nl/vaarvignet-aanvragen",  # duplicaat met boatChargingRequestVignette
        "waste": "https://www.amsterdam.nl/afval/",
        "waste_extra_info": "https://www.milieucentraal.nl/",
        "worldPrideEvents": "https://www.iamsterdam.com/uit/agenda?worldpride-amsterdam-2026=pride",
        "worldPridePracticalInfo": "https://www.amsterdam.nl/amsterdam-pride-2027",
    }

    def get(self, request, *args, **kwargs):
        output_serializer = self.get_serializer(data=self.links)
        if not output_serializer.is_valid():
            logger.error(
                f"Link data not in expected format: {output_serializer.errors}"
            )
            raise LinkDataException()

        return Response(output_serializer.data, status=status.HTTP_200_OK)
