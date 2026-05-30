import os
import json
import ast

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "GPSdata", "Data")

ROAD_NETWORK_FILES = {
    "韶州大道_东": "韶州大道 东.txt",
    "韶州大道_西": "韶州大道 西.txt",
    "马坝大道_北": "马坝大道 北.txt",
    "马坝大道_南": "马坝大道 南.txt",
}

SEGMENTS_PER_ROAD = 4


def parse_coordinate(line):
    line = line.strip()
    try:
        coords = ast.literal_eval(line)
        if isinstance(coords, list) and len(coords) == 2:
            return [float(coords[0]), float(coords[1])]
    except Exception:
        pass
    if line.startswith('[') and line.endswith(']'):
        inner = line[1:-1]
        parts = inner.split(',')
        if len(parts) == 2:
            try:
                return [float(parts[0].strip()), float(parts[1].strip())]
            except ValueError:
                pass
    if line.endswith(']') and not line.startswith('['):
        inner = line[:-1]
        parts = inner.split(',')
        if len(parts) == 2:
            try:
                return [float(parts[0].strip()), float(parts[1].strip())]
            except ValueError:
                pass
    parts = line.replace('[', '').replace(']', '').split(',')
    if len(parts) == 2:
        try:
            return [float(parts[0].strip()), float(parts[1].strip())]
        except ValueError:
            pass
    return None


def load_road_coordinates(filename):
    filepath = os.path.join(DATA_DIR, filename)
    coords = []
    if os.path.exists(filepath):
        with open(filepath, 'r', encoding='utf-8') as f:
            for line in f:
                coord = parse_coordinate(line)
                if coord:
                    coords.append(coord)
    return coords


def divide_into_segments(coordinates, num_segments):
    if len(coordinates) < 2:
        return [coordinates] if coordinates else []

    if len(coordinates) <= num_segments:
        segments = [[coord] for coord in coordinates]
        while len(segments) < num_segments:
            segments.append(segments[-1])
        return segments[:num_segments]

    segment_size = len(coordinates) / num_segments
    segments = []

    for i in range(num_segments):
        start_idx = int(i * segment_size)
        end_idx = int((i + 1) * segment_size)
        if i == num_segments - 1:
            end_idx = len(coordinates)
        segment = coordinates[start_idx:end_idx]
        if segment:
            segments.append(segment)

    return segments


def load_road_network_with_segments():
    roads = {}
    for road_name, filename in ROAD_NETWORK_FILES.items():
        coords = load_road_coordinates(filename)
        segments = divide_into_segments(coords, SEGMENTS_PER_ROAD)
        roads[road_name] = segments
    return roads


def get_road_network_geojson():
    roads_with_segments = load_road_network_with_segments()

    features = []
    segment_id = 0

    for road_name, segments in roads_with_segments.items():
        for seg_idx, segment_coords in enumerate(segments):
            if segment_coords:
                feature = {
                    "type": "Feature",
                    "properties": {
                        "road_name": road_name,
                        "segment_index": seg_idx,
                        "segment_id": f"{road_name}_seg{seg_idx}",
                        "stroke": "#3388ff",
                        "stroke-width": 5,
                        "congestion_level": 0
                    },
                    "geometry": {
                        "type": "LineString",
                        "coordinates": segment_coords
                    }
                }
                features.append(feature)
                segment_id += 1

    return {
        "type": "FeatureCollection",
        "features": features
    }


def get_road_network_simple():
    roads_with_segments = load_road_network_with_segments()

    roads_data = []
    segment_id = 0

    for road_name, segments in roads_with_segments.items():
        for seg_idx, segment_coords in enumerate(segments):
            if segment_coords:
                roads_data.append({
                    "road_name": road_name,
                    "segment_index": seg_idx,
                    "segment_id": f"{road_name}_seg{seg_idx}",
                    "coordinates": segment_coords,
                    "congestion_level": 0
                })
                segment_id += 1

    return roads_data


if __name__ == "__main__":
    roads = load_road_network_with_segments()
    for name, segments in roads.items():
        print(f"{name}: {len(segments)} segments")
        for i, seg in enumerate(segments):
            print(f"  Segment {i}: {len(seg)} points")

    print("\n--- GeoJSON sample ---")
    geojson = get_road_network_geojson()
    print(f"Total features: {len(geojson['features'])}")

    print("\n--- Simple JSON sample ---")
    simple = get_road_network_simple()
    print(f"Total segments: {len(simple)}")
    if simple:
        print(f"First segment: {simple[0]['road_name']}, {simple[0]['segment_index']}, {len(simple[0]['coordinates'])} points")
