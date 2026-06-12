from rest_framework import serializers
from .services import geocode_place_name


class RouteRequestSerializer(serializers.Serializer):
    start = serializers.CharField(
        help_text="Start location: 'latitude,longitude' (e.g. '34.052,-118.243') or place name (e.g. 'Los Angeles, CA')"
    )
    finish = serializers.CharField(
        help_text="Finish location: 'latitude,longitude' (e.g. '40.712,-74.005') or place name (e.g. 'New York, NY')"
    )

    def _parse_as_coords(self, val):
        """Try parsing as 'lat,lng'. Returns (lat, lng) or None."""
        parts = val.split(',')
        if len(parts) != 2:
            return None
        try:
            lat, lng = float(parts[0].strip()), float(parts[1].strip())
            if (-90 <= lat <= 90) and (-180 <= lng <= 180):
                return lat, lng
        except ValueError:
            pass
        return None

    def validate_coordinate(self, val):
        # 1. Try lat,lng
        coords = self._parse_as_coords(val)
        if coords:
            return coords

        # 2. Try geocoding as place name
        result = geocode_place_name(val)
        if result:
            return result

        raise serializers.ValidationError(
            f"Could not resolve '{val}'. Provide 'latitude,longitude' or a valid US place name."
        )

    def validate(self, data):
        start_coords = self.validate_coordinate(data['start'])
        finish_coords = self.validate_coordinate(data['finish'])
        data['start_coords'] = start_coords
        data['finish_coords'] = finish_coords
        return data

class FuelStopSerializer(serializers.Serializer):
    name = serializers.CharField()
    address = serializers.CharField()
    city = serializers.CharField()
    state = serializers.CharField()
    price_per_gallon = serializers.FloatField()
    distance_from_start_miles = serializers.FloatField()
    gallons_needed = serializers.FloatField()
    cost = serializers.FloatField()
    location = serializers.DictField()

class RouteResponseSerializer(serializers.Serializer):
    route_geometry = serializers.DictField()
    total_distance_miles = serializers.FloatField()
    total_fuel_cost = serializers.FloatField()
    total_gallons = serializers.FloatField()
    fuel_stops = FuelStopSerializer(many=True)
    start = serializers.DictField()
    finish = serializers.DictField()

