"""
Controlled mapping of LGD state / union-territory codes to official two-letter codes
(ISO 3166-2:IN subdivision codes).

The key is the LGD state code returned by the government directory; the value is the
standard two-letter abbreviation used in Department IDs. Department IDs never use
state text typed by the user.
"""

LGD_STATE_TO_ABBREVIATION = {
    "1": "JK",  # Jammu and Kashmir
    "2": "HP",  # Himachal Pradesh
    "3": "PB",  # Punjab
    "4": "CH",  # Chandigarh
    "5": "UK",  # Uttarakhand
    "6": "HR",  # Haryana
    "7": "DL",  # Delhi
    "8": "RJ",  # Rajasthan
    "9": "UP",  # Uttar Pradesh
    "10": "BR",  # Bihar
    "11": "SK",  # Sikkim
    "12": "AR",  # Arunachal Pradesh
    "13": "NL",  # Nagaland
    "14": "MN",  # Manipur
    "15": "MZ",  # Mizoram
    "16": "TR",  # Tripura
    "17": "ML",  # Meghalaya
    "18": "AS",  # Assam
    "19": "WB",  # West Bengal
    "20": "JH",  # Jharkhand
    "21": "OD",  # Odisha
    "22": "CG",  # Chhattisgarh
    "23": "MP",  # Madhya Pradesh
    "24": "GJ",  # Gujarat
    "27": "MH",  # Maharashtra
    "28": "AP",  # Andhra Pradesh
    "29": "KA",  # Karnataka
    "30": "GA",  # Goa
    "31": "LD",  # Lakshadweep
    "32": "KL",  # Kerala
    "33": "TN",  # Tamil Nadu
    "34": "PY",  # Puducherry
    "35": "AN",  # Andaman and Nicobar Islands
    "36": "TG",  # Telangana
    "37": "LA",  # Ladakh
    "38": "DH",  # Dadra and Nagar Haveli and Daman and Diu
}


def state_abbreviation(lgd_state_code: str):
    """Return the two-letter code for an LGD state code, or None if unmapped."""
    return LGD_STATE_TO_ABBREVIATION.get(str(lgd_state_code).strip())
