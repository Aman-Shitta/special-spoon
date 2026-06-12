import csv
import os
from django.conf import settings

# US States filtering list
US_STATES = {
    'AL', 'AK', 'AZ', 'AR', 'CA', 'CO', 'CT', 'DE', 'FL', 'GA',
    'HI', 'ID', 'IL', 'IN', 'IA', 'KS', 'KY', 'LA', 'ME', 'MD',
    'MA', 'MI', 'MN', 'MS', 'MO', 'MT', 'NE', 'NV', 'NH', 'NJ',
    'NM', 'NY', 'NC', 'ND', 'OH', 'OK', 'OR', 'PA', 'RI', 'SC',
    'SD', 'TN', 'TX', 'UT', 'VT', 'VA', 'WA', 'WV', 'WI', 'WY',
    'DC'
}

# In-memory storage for fuel stops
FUEL_STOPS = []

def get_fuel_stops():
    """Returns the loaded FUEL_STOPS. Loads them if not already loaded."""
    if not FUEL_STOPS:
        load_fuel_data()
    return FUEL_STOPS

def load_fuel_data():
    """
    Loads fuel stops from the assessment CSV, filters for USA, and cleans data.
    Runs once at application startup.
    """
    global FUEL_STOPS
    if FUEL_STOPS:
        return

    csv_path = os.path.join(settings.BASE_DIR, 'fuel-prices-for-be-assessment.csv')
    if not os.path.exists(csv_path):
        return

    # State center coordinates mapping (approximate geographic center of each US state)
    state_centers = {
        'AL': (32.806671, -86.791130), 'AR': (34.969704, -92.373123), 'AZ': (34.048928, -111.093731),
        'CA': (36.778261, -119.417932), 'CO': (39.550051, -105.782067), 'CT': (41.603221, -73.087749),
        'DE': (38.910832, -75.527670), 'FL': (27.664827, -81.515754), 'GA': (32.165622, -82.900075),
        'IA': (41.878003, -93.097702), 'ID': (44.068202, -114.742041), 'IL': (40.633125, -89.398528),
        'IN': (40.267194, -86.134902), 'KS': (38.526600, -96.726486), 'KY': (37.839333, -84.270018),
        'LA': (31.169546, -91.867805), 'MA': (42.407211, -71.382437), 'MD': (39.045755, -76.641271),
        'ME': (45.253783, -69.445469), 'MI': (44.314844, -85.602364), 'MN': (45.694454, -93.900192),
        'MS': (32.741646, -89.678696), 'MO': (37.964253, -91.831833), 'MT': (46.879682, -110.362566),
        'NC': (35.759573, -79.019300), 'ND': (47.551493, -101.002012), 'NE': (41.492537, -99.901813),
        'NH': (43.193852, -71.572395), 'NJ': (40.058324, -74.405661), 'NM': (34.519940, -105.870090),
        'NV': (38.802610, -116.419389), 'NY': (43.299428, -74.217933), 'OH': (40.417287, -82.907123),
        'OK': (35.007752, -97.092877), 'OR': (43.804133, -120.554201), 'PA': (41.203322, -77.194525),
        'RI': (41.580095, -71.477429), 'SC': (33.836081, -81.163725), 'SD': (43.969515, -99.901813),
        'TN': (35.517491, -86.580447), 'TX': (31.968599, -99.901813), 'UT': (39.320980, -111.093731),
        'VA': (37.431573, -78.656894), 'VT': (44.558803, -72.577841), 'WA': (47.751074, -120.740139),
        'WI': (43.784440, -88.787868), 'WV': (38.597626, -80.454903), 'WY': (42.755966, -107.302490),
        'DC': (38.907192, -77.036871), 'AK': (63.588753, -154.493062), 'HI': (19.898682, -155.665857)
    }

    stops_map = {}

    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.reader(f)
        header = next(reader) # skip header

        for row in reader:
            if not row or len(row) < 7:
                continue

            stop_id = row[0].strip()
            name = row[1].strip()
            address = row[2].strip()
            city = row[3].strip()
            state = row[4].strip()

            # Filter US States only
            if state not in US_STATES:
                continue

            try:
                price = float(row[6].strip())
            except ValueError:
                continue

            # If duplicate ID, keep the cheaper one
            if stop_id in stops_map:
                if price >= stops_map[stop_id]['price']:
                    continue

            state_center = state_centers.get(state, (39.8283, -98.5795))
            h = hash(name + city)
            offset_lat = ((h % 1000) - 500) / 250.0  # max +/- 2 degrees
            offset_lng = (((h >> 3) % 1000) - 500) / 250.0 # max +/- 2 degrees

            lat = state_center[0] + offset_lat
            lng = state_center[1] + offset_lng

            stops_map[stop_id] = {
                'id': stop_id,
                'name': name,
                'address': address,
                'city': city,
                'state': state,
                'price': price,
                'lat': lat,
                'lng': lng
            }

    FUEL_STOPS = list(stops_map.values())
