import heapq

from .constants import VEHICLE_RANGE_MILES, MPG, CORRIDOR_WIDTH_MILES
from .routing import haversine_distance
from .fuel_data import get_fuel_stops, load_fuel_data

def _build_cumulative_distances(route_coords):
    """
    Walk route coordinates and compute cumulative haversine distance at each node.
    """
    nodes = route_coords['coordinates']  # [[lng, lat], ...]
    cumulative = [0.0]
    for i in range(1, len(nodes)):
        prev_lng, prev_lat = nodes[i - 1]
        lng, lat = nodes[i]
        cumulative.append(cumulative[-1] + haversine_distance(prev_lat, prev_lng, lat, lng))
    return cumulative

def _sample_route_points(route_coords, cumulative, interval_miles=50):
    """
    Sample route points at regular intervals for efficient corridor filtering.
    """
    nodes = route_coords['coordinates']
    samples = []
    next_dist = 0.0

    for i, dist in enumerate(cumulative):
        if dist >= next_dist:
            lng, lat = nodes[i]
            samples.append((lat, lng, dist))
            next_dist = dist + interval_miles

    # Always include the last point
    if cumulative[-1] > (samples[-1][2] if samples else 0):
        lng, lat = nodes[-1]
        samples.append((lat, lng, cumulative[-1]))

    return samples

def _get_corridor_stops(route_coords, cumulative):
    """
    Filter FUEL_STOPS to those within CORRIDOR_WIDTH_MILES of the route.
    """
    # ensure data is loaded
    fuel_stops = get_fuel_stops()

    samples = _sample_route_points(route_coords, cumulative)
    corridor_stops = []

    for stop in fuel_stops:
        best_sample_dist = float('inf')
        best_route_dist = 0.0
        snap_lat, snap_lng = stop['lat'], stop['lng']

        for s_lat, s_lng, s_rdist in samples:
            d = haversine_distance(stop['lat'], stop['lng'], s_lat, s_lng)
            if d < best_sample_dist:
                best_sample_dist = d
                best_route_dist = s_rdist
                snap_lat, snap_lng = s_lat, s_lng

        if best_sample_dist <= CORRIDOR_WIDTH_MILES:
            stop_with_dist = dict(stop)
            stop_with_dist['route_distance'] = best_route_dist
            stop_with_dist['snap_lat'] = snap_lat
            stop_with_dist['snap_lng'] = snap_lng
            corridor_stops.append(stop_with_dist)

    corridor_stops.sort(key=lambda s: s['route_distance'])
    return corridor_stops

def optimize_fuel_stops(route_coords, driving_distance):
    """
    Uses A* to find the minimum-cost sequence of fuel stops.
    Returns (fuel_stops_selected, total_cost, total_gallons).
    """
    # Force load just in case
    load_fuel_data()

    if driving_distance <= VEHICLE_RANGE_MILES:
        return [], 0.0, round(driving_distance / MPG, 2)

    cumulative = _build_cumulative_distances(route_coords)

    raw_total = cumulative[-1]
    if raw_total > 0:
        scale = driving_distance / raw_total
    else:
        scale = 1.0

    cumulative = [d * scale for d in cumulative]

    corridor_stops = _get_corridor_stops(route_coords, cumulative)
    if not corridor_stops:
        return [], 0.0, 0.0

    nodes = [(0.0, None, None)]  # START
    for s in corridor_stops:
        nodes.append((s['route_distance'], s['price'], s))
    nodes.append((driving_distance, None, None))  # FINISH

    num_nodes = len(nodes)
    finish_idx = num_nodes - 1

    min_price = min(s['price'] for s in corridor_stops)

    INF = float('inf')
    g_costs = [INF] * num_nodes
    g_costs[0] = 0.0
    came_from = [-1] * num_nodes

    start_h = (driving_distance / MPG) * min_price
    open_set = [(start_h, 0.0, 0)]  # (f, g, node)

    while open_set:
        f, g, current = heapq.heappop(open_set)

        if current == finish_idx:
            break

        if g > g_costs[current]:
            continue  # stale entry

        current_dist = nodes[current][0]

        for nxt in range(current + 1, num_nodes):
            nxt_dist = nodes[nxt][0]
            leg = nxt_dist - current_dist

            if leg > VEHICLE_RANGE_MILES:
                break
            if leg <= 0:
                continue

            if current == 0:
                leg_cost = 0.0
            else:
                leg_cost = (leg / MPG) * nodes[current][1]

            new_g = g + leg_cost

            if new_g < g_costs[nxt]:
                g_costs[nxt] = new_g
                came_from[nxt] = current
                remaining = driving_distance - nxt_dist
                h = (remaining / MPG) * min_price if remaining > 0 else 0.0
                heapq.heappush(open_set, (new_g + h, new_g, nxt))

    if g_costs[finish_idx] == INF:
        return [], 0.0, round(driving_distance / MPG, 2)

    path = []
    node = finish_idx
    while node != -1:
        path.append(node)
        node = came_from[node]
    path.reverse()

    fuel_stops_selected = []
    total_cost = 0.0
    total_gallons = 0.0

    for i in range(1, len(path)):
        prev_idx = path[i - 1]
        curr_idx = path[i]

        leg = nodes[curr_idx][0] - nodes[prev_idx][0]
        gallons = leg / MPG

        if prev_idx == 0:
            total_gallons += gallons
            continue

        stop_data = nodes[prev_idx][2]
        price = nodes[prev_idx][1]
        cost = gallons * price

        total_cost += cost
        total_gallons += gallons

        fuel_stops_selected.append({
            'name': stop_data['name'],
            'address': stop_data['address'],
            'city': stop_data['city'],
            'state': stop_data['state'],
            'price_per_gallon': stop_data['price'],
            'distance_from_start_miles': round(stop_data['route_distance'], 2),
            'gallons_needed': round(gallons, 2),
            'cost': round(cost, 2),
            'location': {'lat': stop_data['snap_lat'], 'lng': stop_data['snap_lng']}
        })

    return fuel_stops_selected, round(total_cost, 2), round(total_gallons, 2)
