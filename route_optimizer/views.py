from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .services import get_route, optimize_fuel_stops
from .serializers import RouteRequestSerializer, RouteResponseSerializer


def process_route_geom_for_marker(geom, stops, start_lat, start_lng, finish_lat, finish_lng):
    import csv
    geom_cords = geom['coordinates']
    with open('route.csv', 'w') as f:
        writer = csv.writer(f)
        writer.writerow(['lat', 'lng', 'name', 'color', 'iconSize', 'note'])

        # 1. Start marker
        writer.writerow([start_lat, start_lng, 'Start', 'blue', 60, 'Starting location'])

        # 2. Route path coordinates (as small breadcrumbs)
        # Skip the first and last to avoid duplicate markers on start/finish
        if len(geom_cords) > 2:
            for cord in geom_cords[1:-1]:
                writer.writerow([cord[1], cord[0], '', 'gray', 15, 'Route path'])
        elif len(geom_cords) < 2:
            for cord in geom_cords:
                writer.writerow([cord[1], cord[0], '', 'gray', 15, 'Route path'])

        # 3. Fuel stop markers
        for stop in stops:
            loc = stop['location']
            note = f"Refuel stop: {stop['gallons_needed']:.2f} gallons for ${stop['cost']:.2f} (${stop['price_per_gallon']:.3f}/gal)"
            writer.writerow([
                loc['lat'],
                loc['lng'],
                stop['name'],
                'green',
                90,
                note
            ])

        # 4. Finish marker
        writer.writerow([finish_lat, finish_lng, 'Finish', 'red', 60, 'Destination'])

class RouteOptimizerView(APIView):
    """
    POST endpoint to optimize route fuel stops.
    Expects JSON request with 'start' and 'finish' coordinates in 'lat,lng' format.
    """
    def post(self, request, *args, **kwargs):
        serializer = RouteRequestSerializer(
            data=request.data
        )
        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )

        validated_data = serializer.validated_data
        start_lat, start_lng = validated_data['start_coords']
        finish_lat, finish_lng = validated_data['finish_coords']

        # Get real route from OSRM (cached) or fallback to interpolation
        route_geom, driving_dist = get_route(
            start_lat, start_lng,
            finish_lat, finish_lng
        )

        stops, total_cost, total_gallons = optimize_fuel_stops(
            route_geom,
            driving_dist
        )

        # maps.co heler csv generator
        process_route_geom_for_marker(
            route_geom,
            stops,
            start_lat,
            start_lng,
            finish_lat,
            finish_lng
        )

        response_data = {
            'route_geometry': route_geom,
            'total_distance_miles': round(driving_dist, 2),
            'total_fuel_cost': total_cost,
            'total_gallons': total_gallons,
            'fuel_stops': stops,
            'start': {
                'lat': start_lat,
                'lng': start_lng
            },
            'finish': {
                'lat': finish_lat,
                'lng': finish_lng
            }
        }

        result_serializer = RouteResponseSerializer(response_data)
        return Response(result_serializer.data, status=status.HTTP_200_OK)
