import json
import logging
import os
import urllib.request
import urllib.error
import urllib.parse

from .constants import ROUTE_CACHE_DIR, NOMINATIM_URL

logger = logging.getLogger(__name__)

def geocode_place_name(place_name):
    """
    Resolve a place name to (lat, lng) using Nominatim.
    Results are cached locally to avoid repeat API calls.
    Returns (lat, lng) or None.
    """
    cache_file = os.path.join(ROUTE_CACHE_DIR, 'geocode_cache.json')
    os.makedirs(ROUTE_CACHE_DIR, exist_ok=True)

    # Check cache
    cache = {}
    if os.path.exists(cache_file):
        with open(cache_file, 'r') as f:
            cache = json.load(f)

    key = place_name.strip().lower()
    if key in cache:
        return cache[key]['lat'], cache[key]['lng']

    # Call Nominatim
    params = urllib.parse.urlencode({
        'q': place_name,
        'format': 'json',
        'limit': 1,
        'countrycodes': 'us',
    })
    url = f"{NOMINATIM_URL}?{params}"

    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'SpotterAI/1.0'})
        with urllib.request.urlopen(req, timeout=10) as resp:
            results = json.loads(resp.read().decode())

        if not results:
            return None

        lat = float(results[0]['lat'])
        lng = float(results[0]['lon'])

        # Cache it
        cache[key] = {'lat': lat, 'lng': lng}
        with open(cache_file, 'w') as f:
            json.dump(cache, f)

        return lat, lng

    except (urllib.error.URLError, OSError, json.JSONDecodeError, KeyError, ValueError) as e:
        logger.warning("Nominatim geocoding failed for '%s': %s", place_name, e)
        return None
