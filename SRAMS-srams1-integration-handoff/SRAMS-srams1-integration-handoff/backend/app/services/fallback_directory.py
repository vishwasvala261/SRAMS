"""
Separated development/offline fallback directory dataset.

Used strictly when external LGD upstream endpoints are unreachable due to network
outages. Responses from this module are flagged internally via metadata (`source="fallback"`)
so fallback records are never silently confused with freshly fetched live directory data.
"""

FALLBACK_STATES = [
    {"code": "27", "name": "Maharashtra"},
    {"code": "29", "name": "Karnataka"},
    {"code": "24", "name": "Gujarat"},
    {"code": "7", "name": "Delhi"},
    {"code": "33", "name": "Tamil Nadu"},
]

FALLBACK_DISTRICTS_BY_STATE = {
    "27": [
        {"code": "466", "name": "Ahilyanagar", "state_code": "27"},
        {"code": "469", "name": "Chhatrapati Sambhajinagar", "state_code": "27"},
        {"code": "480", "name": "Kolhapur", "state_code": "27"},
        {"code": "482", "name": "Mumbai", "state_code": "27"},
        {"code": "483", "name": "Mumbai Suburban", "state_code": "27"},
        {"code": "484", "name": "Nagpur", "state_code": "27"},
        {"code": "486", "name": "Nashik", "state_code": "27"},
        {"code": "490", "name": "Pune", "state_code": "27"},
        {"code": "496", "name": "Thane", "state_code": "27"},
    ],
    "29": [
        {"code": "525", "name": "Bengaluru Urban", "state_code": "29"},
        {"code": "539", "name": "Mysuru", "state_code": "29"},
    ],
    "24": [
        {"code": "438", "name": "Ahmedabad", "state_code": "24"},
        {"code": "459", "name": "Surat", "state_code": "24"},
    ],
    "7": [
        {"code": "80", "name": "New Delhi", "state_code": "7"},
    ],
    "33": [
        {"code": "568", "name": "Chennai", "state_code": "33"},
    ],
}

FALLBACK_PUNE_BLOCKS = [
    {"code": "4511", "name": "Ambegaon"},
    {"code": "4512", "name": "Baramati"},
    {"code": "4513", "name": "Bhor"},
    {"code": "4514", "name": "Daund"},
    {"code": "4515", "name": "Haveli"},
    {"code": "4516", "name": "Indapur"},
    {"code": "4517", "name": "Junnar"},
    {"code": "4518", "name": "Khed"},
    {"code": "4519", "name": "Maval"},
    {"code": "4520", "name": "Mulshi"},
    {"code": "4522", "name": "Purandar"},
    {"code": "4523", "name": "Shirur"},
]


def get_fallback_states():
    return sorted(FALLBACK_STATES, key=lambda x: x["name"])


def get_fallback_districts(state_code: str):
    items = FALLBACK_DISTRICTS_BY_STATE.get(str(state_code), [])
    return sorted(
        [{"code": d["code"], "name": d["name"]} for d in items],
        key=lambda x: x["name"],
    )


def get_fallback_blocks(district_code: str):
    if str(district_code) == "490":
        return list(FALLBACK_PUNE_BLOCKS)
    return []
