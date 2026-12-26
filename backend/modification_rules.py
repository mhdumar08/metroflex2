"""Pure rules for MetroFlex demo destination changes and net fare settlement."""
from datetime import timedelta
from gate_rules import JOURNEY_LIMIT_MINUTES

class ModificationRejected(Exception):
    def __init__(self, code, reason):
        self.code = code
        self.reason = reason
        super().__init__(reason)

def assert_modifiable(ticket, new_destination_id, now):
    if ticket.status not in ("issued", "entered") or ticket.exited_at is not None:
        raise ModificationRejected(409, "TICKET_NOT_MODIFIABLE")
    if now >= ticket.expires_at:
        raise ModificationRejected(410, "TICKET_EXPIRED")
    if ticket.status == "entered":
        if ticket.entered_at is None or now < ticket.entered_at:
            raise ModificationRejected(409, "INVALID_JOURNEY_TIME")
        if now - ticket.entered_at > timedelta(minutes=JOURNEY_LIMIT_MINUTES):
            raise ModificationRejected(410, "JOURNEY_TIME_LIMIT_EXCEEDED")
    elif ticket.entered_at is not None:
        raise ModificationRejected(409, "INVALID_JOURNEY_STATE")
    if new_destination_id == ticket.source_id:
        raise ModificationRejected(400, "SOURCE_AND_DESTINATION_MUST_DIFFER")
    if new_destination_id == ticket.destination_id:
        raise ModificationRejected(409, "DESTINATION_UNCHANGED")

def settlement(ticket, new_fare_paise):
    """Use net paid, not merely the previous fare, to avoid double charges."""
    if min(ticket.paid_fare_paise, ticket.current_fare_paise, new_fare_paise) < 0:
        raise ModificationRejected(409, "INVALID_FARE_DATA")
    paid = ticket.paid_fare_paise
    topup = max(0, new_fare_paise - paid)
    # Non-refundable policy: retain all money already paid.
    refund = 0
    review = 0
    return {
        "previous_fare_paise": ticket.current_fare_paise,
        "new_fare_paise": new_fare_paise,
        "fare_difference_paise": new_fare_paise - ticket.current_fare_paise,
        "paid_before_paise": paid,
        "additional_payment_paise": topup,
        "simulated_refund_paise": refund,
        "refund_review_paise": review,
        "paid_after_paise": paid + topup,
    }

def check_confirmation(ticket, quote, expected_version, expected_new_fare_paise,
                       simulated_payment):
    if ticket.version != expected_version:
        raise ModificationRejected(409, "TICKET_VERSION_CHANGED_REQUOTE")
    if quote["new_fare_paise"] != expected_new_fare_paise:
        raise ModificationRejected(409, "FARE_CHANGED_REQUOTE")
    if simulated_payment != "success":
        if quote["additional_payment_paise"]:
            raise ModificationRejected(402, "SIMULATED_SETTLEMENT_FAILED")
        raise ModificationRejected(400, "NO_SETTLEMENT_TO_FAIL")
