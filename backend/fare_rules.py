"""Fare arithmetic in integer paise; based on the supplied 20% matrix."""
from typing import Literal

FareType = Literal["standard", "discounted"]

def fare_for(amount_paise: int, fare_type: FareType = "discounted") -> int:
    if amount_paise < 0:
        raise ValueError("Fare cannot be negative")
    if fare_type == "standard":
        return amount_paise
    if fare_type == "discounted":
        if amount_paise * 4 % 5:
            raise ValueError("Discount requires a defined rounding policy")
        return amount_paise * 4 // 5
    raise ValueError("Unknown fare type")


def adjustment(original: int, revised: int) -> dict:
    return {
        "original_fare_paise": original,
        "revised_fare_paise": revised,
        "difference_paise": revised - original,
        "additional_payment_paise": max(0, revised - original),
        "potential_refund_paise": 0,
        "refund_requires_eligibility_check": False,
        "refund_policy": "non_refundable",
    }
