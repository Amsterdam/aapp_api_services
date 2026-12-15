from rest_framework import serializers


class WasteDeviceUpdateRecordSerializer(serializers.Serializer):
    bagNummeraanduidingId = serializers.CharField()
    afvalwijzerFractieCode = serializers.CharField(
        required=False, allow_null=True, allow_blank=True, max_length=50
    )
    afvalwijzerRoutenaam = serializers.CharField(
        required=False, allow_null=True, allow_blank=True, max_length=255
    )
    postcode = serializers.CharField(
        required=False, allow_null=True, allow_blank=True, max_length=20
    )
