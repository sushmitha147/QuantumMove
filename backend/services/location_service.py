"""All-India location presets, coordinate validation, and dynamic corridor generation."""

from __future__ import annotations

import math
import re

INDIA_BOUNDS = {
    "min_lat": 6.0,
    "max_lat": 37.6,
    "min_lng": 68.0,
    "max_lng": 97.5,
}

INDIAN_CITY_PRESETS = [
    {
        "place_name": "Hyderabad",
        "state_name": "Telangana",
        "code_prefix": "HYD",
        "rto_prefix": "TS-09",
        "lat": 17.4180,
        "lng": 78.4650,
    },
    {
        "place_name": "Bengaluru",
        "state_name": "Karnataka",
        "code_prefix": "BLR",
        "rto_prefix": "KA-01",
        "lat": 12.9716,
        "lng": 77.5946,
        "hubs": [
            "Majestic Bus Hub", "Malleshwaram Circle", "Yeshwanthpur Metro", "Hebbal Flyover", "Yelahanka Tech Hub",
            "KR Puram Terminal", "Indiranagar 100ft", "MG Road Trinity",
            "Electronic City Gate", "Silk Board Junction", "BTM Layout", "Jayanagar 4th Block",
        ],
    },
    {
        "place_name": "Mumbai",
        "state_name": "Maharashtra",
        "code_prefix": "MUM",
        "rto_prefix": "MH-01",
        "lat": 19.0760,
        "lng": 72.8777,
        "hubs": [
            "Dadar TT Hub", "Bandra Terminus", "Santacruz East", "Andheri Metro", "Goregaon Tech Park",
            "Thane West Depot", "Mulund Checknaka", "Kurla Terminal",
            "Colaba Depot", "CSMT Junction", "Lower Parel", "Worli Seaface",
        ],
    },
    {
        "place_name": "New Delhi",
        "state_name": "Delhi NCR",
        "code_prefix": "DEL",
        "rto_prefix": "DL-01",
        "lat": 28.6139,
        "lng": 77.2090,
        "hubs": [
            "Connaught Place Hub", "Karol Bagh Metro", "Rajouri Garden", "Janakpuri West", "Dwarka Sector 21",
            "Kashmere Gate ISBT", "Civil Lines", "Chandni Chowk",
            "Noida Sector 18", "Mayur Vihar", "ITO Junction", "Nehru Place",
        ],
    },
    {
        "place_name": "Chennai",
        "state_name": "Tamil Nadu",
        "code_prefix": "MAA",
        "rto_prefix": "TN-01",
        "lat": 13.0827,
        "lng": 80.2707,
        "hubs": [
            "CMBT Koyambedu", "Anna Nagar Arch", "Ambattur Estate", "Porur Junction", "DLF IT Park",
            "Chennai Central", "Egmore Station", "T Nagar Bus Stand",
            "Sholinganallur", "Velachery Terminal", "Guindy Metro", "Adyar Depot",
        ],
    },
    {
        "place_name": "Kolkata",
        "state_name": "West Bengal",
        "code_prefix": "CCU",
        "rto_prefix": "WB-01",
        "lat": 22.5726,
        "lng": 88.3639,
        "hubs": [
            "Esplanade Transit Hub", "Park Street", "Salt Lake Sector V", "New Town IT Hub", "Rajarhat Gate",
            "Howrah Terminal", "Shyambazar", "Ultadanga",
            "Garia Bus Stand", "Jadavpur 8B", "Ballygunge", "Park Circus",
        ],
    },
    {
        "place_name": "Pune",
        "state_name": "Maharashtra",
        "code_prefix": "PNQ",
        "rto_prefix": "MH-12",
        "lat": 18.5204,
        "lng": 73.8567,
        "hubs": [
            "Shivajinagar Hub", "University Circle", "Baner Road", "Wakad Chowk", "Hinjewadi Phase II",
            "Pune Station Depot", "Viman Nagar", "Koregaon Park",
            "Katraj Terminal", "Swargate Hub", "Kothrud Stand", "Deccan Gymkhana",
        ],
    },
    {
        "place_name": "Ahmedabad",
        "state_name": "Gujarat",
        "code_prefix": "AMD",
        "rto_prefix": "GJ-01",
        "lat": 23.0225,
        "lng": 72.5714,
    },
    {
        "place_name": "Jaipur",
        "state_name": "Rajasthan",
        "code_prefix": "JAI",
        "rto_prefix": "RJ-14",
        "lat": 26.9124,
        "lng": 75.7873,
    },
    {
        "place_name": "Kochi",
        "state_name": "Kerala",
        "code_prefix": "COK",
        "rto_prefix": "KL-07",
        "lat": 9.9312,
        "lng": 76.2673,
    },
    {
        "place_name": "Visakhapatnam",
        "state_name": "Andhra Pradesh",
        "code_prefix": "VIZ",
        "rto_prefix": "AP-31",
        "lat": 17.6868,
        "lng": 83.2185,
    },
    {
        "place_name": "Vijayawada",
        "state_name": "Andhra Pradesh",
        "code_prefix": "VJA",
        "rto_prefix": "AP-16",
        "lat": 16.5062,
        "lng": 80.6480,
    },
    {
        "place_name": "Lucknow",
        "state_name": "Uttar Pradesh",
        "code_prefix": "LKO",
        "rto_prefix": "UP-32",
        "lat": 26.8467,
        "lng": 80.9462,
    },
    {
        "place_name": "Chandigarh",
        "state_name": "Chandigarh",
        "code_prefix": "IXC",
        "rto_prefix": "CH-01",
        "lat": 30.7333,
        "lng": 76.7794,
    },
    {
        "place_name": "Bhopal",
        "state_name": "Madhya Pradesh",
        "code_prefix": "BHO",
        "rto_prefix": "MP-04",
        "lat": 23.2599,
        "lng": 77.4126,
    },
    {
        "place_name": "Indore",
        "state_name": "Madhya Pradesh",
        "code_prefix": "IDR",
        "rto_prefix": "MP-09",
        "lat": 22.7196,
        "lng": 75.8577,
    },
    {
        "place_name": "Bhubaneswar",
        "state_name": "Odisha",
        "code_prefix": "BBI",
        "rto_prefix": "OD-02",
        "lat": 20.2961,
        "lng": 85.8245,
    },
    {
        "place_name": "Guwahati",
        "state_name": "Assam",
        "code_prefix": "GAU",
        "rto_prefix": "AS-01",
        "lat": 26.1445,
        "lng": 91.7362,
    },
    {
        "place_name": "Patna",
        "state_name": "Bihar",
        "code_prefix": "PAT",
        "rto_prefix": "BR-01",
        "lat": 25.5941,
        "lng": 85.1376,
    },
    {
        "place_name": "Nagpur",
        "state_name": "Maharashtra",
        "code_prefix": "NAG",
        "rto_prefix": "MH-31",
        "lat": 21.1458,
        "lng": 79.0882,
    },
    {
        "place_name": "Surat",
        "state_name": "Gujarat",
        "code_prefix": "STV",
        "rto_prefix": "GJ-05",
        "lat": 21.1702,
        "lng": 72.8311,
    },
    {
        "place_name": "Coimbatore",
        "state_name": "Tamil Nadu",
        "code_prefix": "CJB",
        "rto_prefix": "TN-37",
        "lat": 11.0168,
        "lng": 76.9558,
    },
    {
        "place_name": "Mysuru",
        "state_name": "Karnataka",
        "code_prefix": "MYQ",
        "rto_prefix": "KA-09",
        "lat": 12.2958,
        "lng": 76.6394,
    },
    {
        "place_name": "Thiruvananthapuram",
        "state_name": "Kerala",
        "code_prefix": "TRV",
        "rto_prefix": "KL-01",
        "lat": 8.5241,
        "lng": 76.9366,
    },
    {
        "place_name": "Varanasi",
        "state_name": "Uttar Pradesh",
        "code_prefix": "VNS",
        "rto_prefix": "UP-65",
        "lat": 25.3176,
        "lng": 82.9739,
    },
    {
        "place_name": "Amritsar",
        "state_name": "Punjab",
        "code_prefix": "ATQ",
        "rto_prefix": "PB-02",
        "lat": 31.6340,
        "lng": 74.8723,
    },
    {
        "place_name": "Srinagar",
        "state_name": "Jammu & Kashmir",
        "code_prefix": "SXR",
        "rto_prefix": "JK-01",
        "lat": 34.0837,
        "lng": 74.7973,
    },
    {
        "place_name": "Ranchi",
        "state_name": "Jharkhand",
        "code_prefix": "IXR",
        "rto_prefix": "JH-01",
        "lat": 23.3441,
        "lng": 85.3096,
    },
    {
        "place_name": "Raipur",
        "state_name": "Chhattisgarh",
        "code_prefix": "RPR",
        "rto_prefix": "CG-04",
        "lat": 21.2514,
        "lng": 81.6296,
    },
    {
        "place_name": "Tirupati",
        "state_name": "Andhra Pradesh",
        "code_prefix": "TIR",
        "rto_prefix": "AP-03",
        "lat": 13.6288,
        "lng": 79.4192,
    },
    {
        "place_name": "Warangal",
        "state_name": "Telangana",
        "code_prefix": "WGL",
        "rto_prefix": "TS-03",
        "lat": 17.9689,
        "lng": 79.5941,
    },
    {
        "place_name": "Dehradun",
        "state_name": "Uttarakhand",
        "code_prefix": "DED",
        "rto_prefix": "UK-07",
        "lat": 30.3165,
        "lng": 78.0322,
    },
]

DEFAULT_LOCATION = {
    "place_name": "Hyderabad",
    "state_name": "Telangana",
    "code_prefix": "HYD",
    "rto_prefix": "TS-09",
    "lat": 17.4180,
    "lng": 78.4650,
}


def validate_india_coordinates(lat: float, lng: float) -> None:
    if not (
        INDIA_BOUNDS["min_lat"] <= lat <= INDIA_BOUNDS["max_lat"]
        and INDIA_BOUNDS["min_lng"] <= lng <= INDIA_BOUNDS["max_lng"]
    ):
        raise ValueError(
            f"Coordinates ({lat:.4f}, {lng:.4f}) lie outside India geographic bounds "
            f"(lat {INDIA_BOUNDS['min_lat']}–{INDIA_BOUNDS['max_lat']}, lng {INDIA_BOUNDS['min_lng']}–{INDIA_BOUNDS['max_lng']})."
        )


def derive_code_prefix(place_name: str, explicit_prefix: str | None = None) -> str:
    if explicit_prefix:
        clean = re.sub(r"[^A-Za-z0-9]", "", explicit_prefix.upper())[:4]
        if clean:
            return clean
    letters = re.sub(r"[^A-Za-z]", "", place_name.upper())
    return (letters[:3] or "IND").ljust(3, "X")


def is_hyderabad_default(place_name: str, lat: float, lng: float) -> bool:
    return (
        place_name.strip().lower() == "hyderabad"
        and abs(lat - DEFAULT_LOCATION["lat"]) < 0.15
        and abs(lng - DEFAULT_LOCATION["lng"]) < 0.15
    )


def build_dynamic_network(
    place_name: str,
    lat: float,
    lng: float,
    *,
    state_name: str = "India",
    code_prefix: str | None = None,
    rto_prefix: str | None = None,
) -> dict:
    """
    Generate a 3-corridor, 12-stop, 6-bus transit network anchored around ANY Indian (lat, lng).
    Uses cosine latitude scaling so corridor distances stay realistic (~8–12 km) across India.
    """
    validate_india_coordinates(lat, lng)

    matched_preset = next(
        (
            p
            for p in INDIAN_CITY_PRESETS
            if p["place_name"].lower() == place_name.strip().lower()
            or (abs(p["lat"] - lat) < 0.08 and abs(p["lng"] - lng) < 0.08)
        ),
        None,
    )

    short_name = place_name.split(",")[0].strip() or "India Transit"
    prefix = derive_code_prefix(
        short_name,
        code_prefix or (matched_preset["code_prefix"] if matched_preset else None),
    )
    rto = rto_prefix or (matched_preset["rto_prefix"] if matched_preset else "IN-01")
    hubs = (matched_preset or {}).get("hubs") or [
        f"{short_name} Central Hub",
        f"{short_name} West Bazaar",
        f"{short_name} Junction",
        f"{short_name} IT Corridor",
        f"{short_name} Tech Terminal",
        f"{short_name} North Rail Hub",
        f"{short_name} City Square",
        f"{short_name} Flyover",
        f"{short_name} South Ring",
        f"{short_name} Market Gate",
        f"{short_name} Metro Link",
        f"{short_name} East Station",
    ]

    d_lat = 1.0 / 111.0
    d_lng = 1.0 / (111.0 * max(0.35, math.cos(math.radians(lat))))

    def pt(km_east: float, km_north: float) -> tuple[float, float]:
        return round(lat + km_north * d_lat, 5), round(lng + km_east * d_lng, 5)

    # Stop positions relative to chosen center (km_east, km_north)
    stop_offsets = [
        ("S1", hubs[0], 0.0, 0.0, "Central Interchange", 16, True),
        ("S2", hubs[1], -2.1, -0.3, "West Transit", 9, False),
        ("S3", hubs[2], -4.2, -0.9, "Mid Corridor", 11, False),
        ("S4", hubs[3], -6.1, 0.1, "Tech Corridor", 14, True),
        ("S5", hubs[4], -8.1, 1.5, "West Terminal", 12, False),
        ("S6", hubs[5], 5.6, 0.4, "North Rail Hub", 15, True),
        ("S7", hubs[6], 4.2, 0.8, "Core Commercial", 8, False),
        ("S8", hubs[7], 1.7, 0.9, "Spine Junction", 10, False),
        ("S9", hubs[8], 7.4, -5.8, "East Gateway", 11, False),
        ("S10", hubs[9], 6.0, -4.1, "South Residential", 7, False),
        ("S11", hubs[10], 5.0, -3.5, "Metro Link", 6, False),
        ("S12", hubs[11], 4.1, -3.1, "East Bus Terminal", 10, False),
    ]

    stops_data = []
    stop_coords = {}
    for sid, name, ke, kn, zone, wait_p, crowded in stop_offsets:
        slat, slng = pt(ke, kn)
        stop_coords[sid] = (slat, slng)
        stops_data.append(
            {
                "id": sid,
                "name": name,
                "lat": slat,
                "lng": slng,
                "zone": zone,
                "waiting_passengers": wait_p,
                "is_crowded": crowded,
            }
        )

    def mid_pt(a: tuple[float, float], b: tuple[float, float], bend_lat: float = 0.0, bend_lng: float = 0.0) -> list[float]:
        return [
            round((a[0] + b[0]) / 2.0 + bend_lat * d_lat, 5),
            round((a[1] + b[1]) / 2.0 + bend_lng * d_lng, 5),
        ]

    r1_poly = [
        list(stop_coords["S1"]),
        mid_pt(stop_coords["S1"], stop_coords["S2"], 0.15, 0.0),
        list(stop_coords["S2"]),
        mid_pt(stop_coords["S2"], stop_coords["S3"], -0.15, 0.1),
        list(stop_coords["S3"]),
        mid_pt(stop_coords["S3"], stop_coords["S4"], 0.2, -0.1),
        list(stop_coords["S4"]),
        mid_pt(stop_coords["S4"], stop_coords["S5"], 0.1, 0.15),
        list(stop_coords["S5"]),
    ]

    r2_poly = [
        list(stop_coords["S6"]),
        mid_pt(stop_coords["S6"], stop_coords["S7"], 0.12, 0.0),
        list(stop_coords["S7"]),
        mid_pt(stop_coords["S7"], stop_coords["S8"], 0.18, 0.05),
        list(stop_coords["S8"]),
        mid_pt(stop_coords["S8"], stop_coords["S1"], -0.1, 0.08),
        list(stop_coords["S1"]),
    ]

    r3_poly = [
        list(stop_coords["S9"]),
        mid_pt(stop_coords["S9"], stop_coords["S10"], 0.05, -0.12),
        list(stop_coords["S10"]),
        mid_pt(stop_coords["S10"], stop_coords["S11"], -0.05, 0.06),
        list(stop_coords["S11"]),
        list(stop_coords["S12"]),
    ]

    routes_data = [
        {
            "id": "R1",
            "code": "QM-101",
            "name": f"{hubs[0]} – {hubs[4]} (Demo Corridor)",
            "origin": hubs[0],
            "destination": hubs[4],
            "distance_km": 12.4,
            "base_travel_minutes": 32,
            "current_delay_minutes": 0,
            "demand_multiplier": 1.0,
            "min_headway_minutes": 20,
            "min_service_trips": 3,
            "color": "#8b5cf6",
            "polyline_json": r1_poly,
            "stops": [
                ("S1", 1, 0.0, 0, 1.35),
                ("S2", 2, 2.5, 7, 0.90),
                ("S3", 3, 5.4, 14, 1.00),
                ("S4", 4, 8.8, 23, 1.25),
                ("S5", 5, 12.4, 32, 1.15),
            ],
        },
        {
            "id": "R2",
            "code": "QM-102",
            "name": f"{hubs[5]} – {hubs[0]} (Demo Corridor)",
            "origin": hubs[5],
            "destination": hubs[0],
            "distance_km": 9.2,
            "base_travel_minutes": 25,
            "current_delay_minutes": 0,
            "demand_multiplier": 1.0,
            "min_headway_minutes": 25,
            "min_service_trips": 2,
            "color": "#38bdf8",
            "polyline_json": r2_poly,
            "stops": [
                ("S6", 1, 0.0, 0, 1.30),
                ("S7", 2, 2.2, 6, 0.95),
                ("S8", 3, 5.8, 15, 1.05),
                ("S1", 4, 9.2, 25, 1.20),
            ],
        },
        {
            "id": "R3",
            "code": "QM-103",
            "name": f"{hubs[8]} – {hubs[11]} (Demo Corridor)",
            "origin": hubs[8],
            "destination": hubs[11],
            "distance_km": 7.8,
            "base_travel_minutes": 22,
            "current_delay_minutes": 0,
            "demand_multiplier": 1.0,
            "min_headway_minutes": 25,
            "min_service_trips": 2,
            "color": "#a3e635",
            "polyline_json": r3_poly,
            "stops": [
                ("S9", 1, 0.0, 0, 1.10),
                ("S10", 2, 2.7, 8, 0.95),
                ("S11", 3, 5.1, 15, 0.90),
                ("S12", 4, 7.8, 22, 1.15),
            ],
        },
    ]

    bus_specs = [
        ("101", "R1", 28, 21, 11, 4, "active", 0.22, 1, "S2", 27.5, 410.0, "observed"),
        ("102", "R1", 22, 17, 9, 4, "active", 0.68, -1, "S4", 25.0, 410.0, "simulated"),
        ("103", "R2", 24, 18, 10, 4, "active", 0.35, 1, "S7", 24.5, 370.0, "observed"),
        ("104", "R2", 16, 12, 7, 3, "active", 0.78, -1, "S8", 26.0, 370.0, "simulated"),
        ("105", "R3", 14, 10, 6, 2, "active", 0.45, 1, "S10", 28.0, 330.0, "simulated"),
        ("106", "R1", 0, 0, 0, 0, "standby", 0.0, 1, "S1", 0.0, 410.0, "estimated"),
    ]

    buses_data = []
    for num, rid, occ, paid, free, alig, status, prog, direction, st_id, spd, cost, origin in bus_specs:
        slat, slng = stop_coords[st_id]
        buses_data.append(
            {
                "id": f"{prefix}-{num}",
                "fleet_number": f"{rto}-QM-{num}",
                "route_id": rid,
                "capacity": 50,
                "current_occupancy": occ,
                "paid_boardings": paid,
                "free_boardings": free,
                "alightings": alig,
                "status": status,
                "sim_progress": prog,
                "sim_direction": direction,
                "current_stop_id": st_id,
                "lat": slat,
                "lng": slng,
                "speed_kmh": spd,
                "operating_cost_per_trip": cost,
                "data_origin": origin,
            }
        )

    baseline_trips = [
        {"trip_code": "T-R1-01", "route_id": "R1", "bus_id": f"{prefix}-101", "direction": "outbound", "departure_min": 450, "duration_min": 32, "demand": 44.0},
        {"trip_code": "T-R1-02", "route_id": "R1", "bus_id": f"{prefix}-102", "direction": "return", "departure_min": 470, "duration_min": 32, "demand": 40.0},
        {"trip_code": "T-R1-03", "route_id": "R1", "bus_id": f"{prefix}-101", "direction": "return", "departure_min": 495, "duration_min": 32, "demand": 58.0},
        {"trip_code": "T-R1-04", "route_id": "R1", "bus_id": f"{prefix}-102", "direction": "outbound", "departure_min": 515, "duration_min": 32, "demand": 62.0},
        {"trip_code": "T-R2-01", "route_id": "R2", "bus_id": f"{prefix}-103", "direction": "outbound", "departure_min": 455, "duration_min": 25, "demand": 38.0},
        {"trip_code": "T-R2-02", "route_id": "R2", "bus_id": f"{prefix}-104", "direction": "return", "departure_min": 480, "duration_min": 25, "demand": 34.0},
        {"trip_code": "T-R2-03", "route_id": "R2", "bus_id": f"{prefix}-103", "direction": "return", "departure_min": 500, "duration_min": 25, "demand": 42.0},
        {"trip_code": "T-R3-01", "route_id": "R3", "bus_id": f"{prefix}-105", "direction": "outbound", "departure_min": 460, "duration_min": 22, "demand": 26.0},
        {"trip_code": "T-R3-02", "route_id": "R3", "bus_id": f"{prefix}-105", "direction": "return", "departure_min": 495, "duration_min": 22, "demand": 28.0},
    ]

    return {
        "location": {
            "place_name": short_name,
            "state_name": state_name or (matched_preset["state_name"] if matched_preset else "India"),
            "code_prefix": prefix,
            "rto_prefix": rto,
            "lat": round(lat, 5),
            "lng": round(lng, 5),
        },
        "stops": stops_data,
        "routes": routes_data,
        "buses": buses_data,
        "baseline_trips": baseline_trips,
    }
