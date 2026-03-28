"""
validator-agent-consistency: Checks internal consistency of enriched data.
- Does the phone area code region match the enriched address state?
- Does the merchant category (inferred from name keywords) match the address type?
"""

import re

# Area code → US state abbreviation (partial list, major codes)
AREA_CODE_STATE: dict[str, str] = {
    "212": "NY", "646": "NY", "718": "NY", "917": "NY", "347": "NY",
    "213": "CA", "310": "CA", "415": "CA", "408": "CA", "619": "CA",
    "312": "IL", "773": "IL",
    "713": "TX", "214": "TX", "512": "TX",
    "305": "FL", "407": "FL", "813": "FL",
    "617": "MA",
    "206": "WA",
    "404": "GA",
    "303": "CO",
    "602": "AZ",
    "503": "OR",
    "702": "NV",
}

# Keyword sets for category inference from merchant name
CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "restaurant": ["coffee", "cafe", "restaurant", "grill", "kitchen", "bistro", "diner", "pizza", "sushi"],
    "retail": ["store", "shop", "market", "boutique", "mart"],
    "pharmacy": ["pharmacy", "drug", "cvs", "walgreens", "rite aid"],
    "transportation": ["uber", "lyft", "taxi", "cab", "transit"],
    "entertainment": ["netflix", "spotify", "cinema", "theater", "theatre"],
    "grocery": ["grocery", "whole foods", "trader joe", "safeway", "kroger"],
}


def _extract_area_code(phone: str) -> str | None:
    """Extract 3-digit area code from E.164 (+1XXXXXXXXXX) or NANP format."""
    digits = re.sub(r"\D", "", phone)
    if len(digits) == 11 and digits.startswith("1"):
        return digits[1:4]
    if len(digits) == 10:
        return digits[:3]
    return None


def _extract_state(address: str) -> str | None:
    """Extract 2-letter US state abbreviation from an address string."""
    match = re.search(r"\b([A-Z]{2})\b\s*\d{5}", address)
    if match:
        return match.group(1)
    # Fallback: last 2-letter token before a zip-like pattern
    match = re.search(r",\s*([A-Z]{2})\s*\d{5}", address)
    if match:
        return match.group(1)
    return None


def _infer_category(name: str) -> str | None:
    name_lower = name.lower()
    for category, keywords in CATEGORY_KEYWORDS.items():
        if any(kw in name_lower for kw in keywords):
            return category
    return None


class ConsistencyValidatorAgent:
    """
    Checks two internal consistency dimensions:
    1. Phone area code region vs. address state
    2. Merchant category (from name keywords) vs. expected address patterns
    """

    def validate(self, transaction: dict) -> dict:
        """
        Args:
            transaction: dict with enriched_name, enriched_address, enriched_phone

        Returns:
            {
                "scores": {"phone": float, "address": float, "name": float},
                "reasoning": str,
                "status": "ok" | "error"
            }
        """
        name = transaction.get("enriched_name", "")
        address = transaction.get("enriched_address", "")
        phone = transaction.get("enriched_phone", "")

        scores: dict[str, float] = {}
        notes: list[str] = []

        # --- Check 1: Phone area code vs address state ---
        if phone and address:
            area_code = _extract_area_code(phone)
            state_from_address = _extract_state(address.upper())
            state_from_ac = AREA_CODE_STATE.get(area_code, None) if area_code else None

            if area_code and state_from_address and state_from_ac:
                if state_from_ac == state_from_address:
                    scores["phone"] = 1.0
                    notes.append(f"Area code {area_code} consistent with state {state_from_address}")
                else:
                    scores["phone"] = 0.3
                    notes.append(
                        f"Area code {area_code} maps to {state_from_ac} but address state is {state_from_address}"
                    )
            elif area_code:
                # Area code known but state not parseable from address, or vice versa
                scores["phone"] = 0.7
                notes.append(f"Area code {area_code} extracted; could not fully verify state consistency")
            else:
                scores["phone"] = 0.5
                notes.append("Could not extract area code for consistency check")

        # --- Check 2: Merchant name category vs address presence ---
        if name and address:
            inferred = _infer_category(name)
            if inferred:
                # Businesses in retail/restaurant categories typically have street addresses
                if re.search(r"\d+\s+\w+", address):
                    scores["address"] = 0.9
                    notes.append(f"Inferred category '{inferred}'; street address format looks valid")
                else:
                    scores["address"] = 0.5
                    notes.append(f"Inferred category '{inferred}'; address format is ambiguous")
                scores["name"] = 0.8
                notes.append(f"Category '{inferred}' inferred from name keywords")
            else:
                scores["address"] = 0.6
                notes.append("Could not infer category from name for consistency check")

        if not scores:
            return {
                "scores": {},
                "reasoning": "Insufficient data for consistency checks.",
                "status": "error",
            }

        return {
            "scores": scores,
            "reasoning": "; ".join(notes),
            "status": "ok",
        }


if __name__ == "__main__":
    agent = ConsistencyValidatorAgent()
    result = agent.validate({
        "enriched_name": "Blue Bottle Coffee",
        "enriched_address": "450 W 15th St, New York, NY 10011",
        "enriched_phone": "+12125551234",
    })
    print(result)
