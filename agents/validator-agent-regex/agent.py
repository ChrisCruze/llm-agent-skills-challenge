"""
validator-agent-regex: Validates structured fields (phone, address, URL, zip)
using compiled regex patterns for E.164/NANP phone, street address, URL, and zip.
"""

import re

# --- Compiled patterns ---

# E.164: +1XXXXXXXXXX  or NANP: (NXX) NXX-XXXX / NXX-NXX-XXXX
_PHONE_E164 = re.compile(r"^\+1[2-9]\d{2}[2-9]\d{6}$")
_PHONE_NANP = re.compile(r"^(\(?\d{3}\)?[\s\-]?)(\d{3})[\s\-](\d{4})$")

# Street address: starts with a number, followed by optional direction, street name, suffix
_ADDRESS = re.compile(
    r"^\d+\s+"            # street number
    r"(?:[NSEW]\s+)?"     # optional directional prefix (N, S, E, W)
    r"[A-Za-z0-9\s]+"     # street name
    r"(?:St|Ave|Blvd|Dr|Rd|Ln|Way|Ct|Pl|Pkwy|Hwy|Fwy|Ter|Trl|Cir|Loop)\.?"
    r"(?:\s*,\s*.+)?$",   # optional city/state/zip suffix
    re.IGNORECASE,
)

# URL: http/https with domain
_URL = re.compile(
    r"^https?://"
    r"(?:[A-Za-z0-9\-]+\.)+[A-Za-z]{2,}"
    r"(?:/[^\s]*)?$"
)

# US zip code: 5-digit or ZIP+4
_ZIP = re.compile(r"\b\d{5}(?:-\d{4})?\b")


def _score_phone(phone: str) -> tuple[float, str]:
    phone = phone.strip()
    if _PHONE_E164.match(phone):
        return 1.0, f"Phone '{phone}' matches E.164 format"
    if _PHONE_NANP.match(phone):
        return 0.9, f"Phone '{phone}' matches NANP format"
    # Remove non-digits and try again
    digits = re.sub(r"\D", "", phone)
    if len(digits) in (10, 11):
        return 0.6, f"Phone '{phone}' has {len(digits)} digits but non-standard format"
    return 0.0, f"Phone '{phone}' does not match any known format"


def _score_address(address: str) -> tuple[float, str]:
    address = address.strip()
    if _ADDRESS.match(address):
        has_zip = bool(_ZIP.search(address))
        score = 1.0 if has_zip else 0.85
        return score, f"Address matches street address pattern (zip present: {has_zip})"
    # Partial credit: has a number at start
    if re.match(r"^\d+", address):
        return 0.5, f"Address starts with a number but doesn't fully match expected pattern"
    return 0.2, f"Address '{address[:40]}...' does not match street address pattern"


def _score_url(url: str) -> tuple[float, str]:
    url = url.strip()
    if not url:
        return 0.0, "No URL provided"
    if _URL.match(url):
        return 1.0, f"URL '{url}' is valid"
    if url.startswith("http"):
        return 0.5, f"URL '{url}' starts with http but has formatting issues"
    return 0.0, f"URL '{url}' is not a valid http/https URL"


class RegexValidatorAgent:
    """
    Validates enriched fields using compiled regex patterns:
    - Phone: E.164 (+1XXXXXXXXXX) or NANP
    - Address: street number + street name + suffix
    - Logo URL: valid http/https URL
    - Zip code presence in address
    """

    def validate(self, transaction: dict) -> dict:
        """
        Args:
            transaction: dict with any of: enriched_phone, enriched_address, enriched_logo_url

        Returns:
            {
                "scores": {"phone": float, "address": float, "logo": float},
                "reasoning": str,
                "status": "ok" | "error"
            }
        """
        scores: dict[str, float] = {}
        notes: list[str] = []

        phone = transaction.get("enriched_phone", "")
        address = transaction.get("enriched_address", "")
        logo_url = transaction.get("enriched_logo_url", "")

        if phone:
            score, note = _score_phone(phone)
            scores["phone"] = round(score, 4)
            notes.append(note)

        if address:
            score, note = _score_address(address)
            scores["address"] = round(score, 4)
            notes.append(note)

        if logo_url:
            score, note = _score_url(logo_url)
            scores["logo"] = round(score, 4)
            notes.append(note)

        if not scores:
            return {
                "scores": {},
                "reasoning": "No fields available to validate.",
                "status": "error",
            }

        return {
            "scores": scores,
            "reasoning": "; ".join(notes),
            "status": "ok",
        }


if __name__ == "__main__":
    agent = RegexValidatorAgent()
    result = agent.validate({
        "enriched_phone": "+12125551234",
        "enriched_address": "450 W 15th St, New York, NY 10011",
        "enriched_logo_url": "https://example.com/bluebottle.png",
    })
    print(result)
