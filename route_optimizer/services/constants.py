import os
from django.conf import settings

ROUTE_CACHE_DIR = os.path.join(settings.BASE_DIR, 'route_cache')
NOMINATIM_URL = 'https://nominatim.openstreetmap.org/search'
OSRM_BASE_URL = 'http://router.project-osrm.org'

VEHICLE_RANGE_MILES = 500
MPG = 10.0
CORRIDOR_WIDTH_MILES = 50
METER_PER_MILE = 1609.34

EARTH_RADIUS = 3958.8