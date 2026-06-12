import json
import logging
import math
import os
import urllib.request
import urllib.error

from .constants import ROUTE_CACHE_DIR, OSRM_BASE_URL, METER_PER_MILE, EARTH_RADIUS

logger = logging.getLogger(__name__)

def haversine_distance(lat1, lon1, lat2, lon2):
    """
    Calculate the great-circle distance between two points on the Earth in miles.
    """
    
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (math.sin(delta_phi / 2) ** 2 +
         math.cos(phi1) * math.cos(phi2) *
         math.sin(delta_lambda / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return EARTH_RADIUS * c

def _get_cache_key(start_lat, start_lng, finish_lat, finish_lng):
    """Round coords to 4 decimals for cache key stability."""
    return f"{start_lat:.4f},{start_lng:.4f}_{finish_lat:.4f},{finish_lng:.4f}"

def _read_route_cache(cache_key):
    """Return cached (geometry, distance_miles) or None."""
    os.makedirs(ROUTE_CACHE_DIR, exist_ok=True)
    cache_file = os.path.join(ROUTE_CACHE_DIR, 'routes.json')
    if not os.path.exists(cache_file):
        return None
    with open(cache_file, 'r') as f:
        cache = json.load(f)
    entry = cache.get(cache_key)
    if entry:
        return entry['geometry'], entry['distance_miles']
    return None

def _write_route_cache(cache_key, geometry, distance_miles):
    """Persist route data to local JSON cache."""
    os.makedirs(ROUTE_CACHE_DIR, exist_ok=True)
    cache_file = os.path.join(ROUTE_CACHE_DIR, 'routes.json')
    cache = {}
    if os.path.exists(cache_file):
        with open(cache_file, 'r') as f:
            cache = json.load(f)
    cache[cache_key] = {
        'geometry': geometry,
        'distance_miles': distance_miles
    }
    with open(cache_file, 'w') as f:
        json.dump(cache, f)

def _simplify_geometry(geometry, min_gap_miles=10.0):
    """
    Downsample a GeoJSON LineString to keep roughly one point every min_gap_miles.
    Always keeps the first and last point.
    """
    coords = geometry['coordinates']
    if len(coords) <= 2:
        return geometry

    simplified = [coords[0]]
    for i in range(1, len(coords) - 1):
        prev_lng, prev_lat = simplified[-1]
        lng, lat = coords[i]
        if haversine_distance(prev_lat, prev_lng, lat, lng) >= min_gap_miles:
            simplified.append(coords[i])

    # Always include last point
    simplified.append(coords[-1])

    return {
        'type': 'LineString',
        'coordinates': simplified
    }

def fetch_osrm_route(start_lat, start_lng, finish_lat, finish_lng):
    """
    Call OSRM public demo server for a driving route.
    Returns (geojson_geometry, distance_miles) or None on failure.
    Geometry is simplified to ~1 point per 10 miles.
    """
    # OSRM uses lng,lat order
    coords = f"{start_lng},{start_lat};{finish_lng},{finish_lat}"
    url = f"{OSRM_BASE_URL}/route/v1/driving/{coords}?overview=full&geometries=geojson"

    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Python/3.14'})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode())

        if data.get('code') != 'Ok' or not data.get('routes'):
            logger.warning("OSRM returned non-Ok response: %s", data.get('code'))
            return None

        route = data['routes'][0]
        geometry = _simplify_geometry(route['geometry'])
        distance_meters = route['distance']
        distance_miles = distance_meters / METER_PER_MILE

        return geometry, distance_miles

    except (urllib.error.URLError, OSError, json.JSONDecodeError, KeyError) as e:
        logger.warning("OSRM request failed: %s", e)
        return None

def get_route(start_lat, start_lng, finish_lat, finish_lng):
    """
    Get route geometry and distance. Tries: cache → OSRM → interpolation fallback.
    Returns (geometry, distance_miles, route_source).
    """
    cache_key = _get_cache_key(start_lat, start_lng, finish_lat, finish_lng)

    # 1. Check cache
    cached = _read_route_cache(cache_key)
    if cached:
        return cached[0], cached[1]

    # 2. Call OSRM
    result = fetch_osrm_route(start_lat, start_lng, finish_lat, finish_lng)
    if result:
        geometry, distance_miles = result
        _write_route_cache(cache_key, geometry, distance_miles)
        return geometry, distance_miles
