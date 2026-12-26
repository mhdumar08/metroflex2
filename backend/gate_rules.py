"""Pure validation rules for MetroFlex's local, owner-authenticated gate simulator."""
from datetime import timedelta

JOURNEY_LIMIT_MINUTES = 120

class GateRejected(Exception):
    def __init__(self, code, reason):
        self.code = code
        self.reason = reason
        super().__init__(reason)

def validate_selected_ticket(actual_id, expected_id):
    """Ensure a scanned ticket matches the explicitly selected passenger ticket."""
    if expected_id is not None and str(actual_id) != str(expected_id):
        raise GateRejected(409, "QR_DOES_NOT_MATCH_SELECTED_TICKET")

def validate_scan(ticket, direction, station_id, presented_version, now, allowed_exit_ids=None):
    if direction not in ("entry", "exit"):
        raise ValueError("Unknown gate direction")
    if presented_version != ticket.version:
        raise GateRejected(409, "SUPERSEDED_TICKET")
    if now >= ticket.expires_at:
        raise GateRejected(410, "TICKET_EXPIRED")
    if ticket.paid_fare_paise < ticket.current_fare_paise:
        raise GateRejected(402, "INSUFFICIENT_PAID_FARE")
    if direction == "entry":
        if ticket.status != "issued" or ticket.entered_at is not None:
            raise GateRejected(409, "ENTRY_NOT_ALLOWED")
        if station_id != ticket.source_id:
            raise GateRejected(409, "INCORRECT_ENTRY_STATION")
        return "entered"
    if ticket.status != "entered" or ticket.entered_at is None or ticket.exited_at is not None:
        raise GateRejected(409, "EXIT_NOT_ALLOWED")
    elapsed = now - ticket.entered_at
    if elapsed < timedelta(0):
        raise GateRejected(409, "INVALID_JOURNEY_TIME")
    if elapsed > timedelta(minutes=JOURNEY_LIMIT_MINUTES):
        raise GateRejected(410, "JOURNEY_TIME_LIMIT_EXCEEDED")
    if station_id == ticket.source_id:
        raise GateRejected(409, "SAME_STATION_EXIT_NOT_ALLOWED")
    # Do not infer route order from fare or numeric station IDs.
    # Without a resolved route, default to the booked destination only.
    allowed = {ticket.destination_id} if allowed_exit_ids is None else set(allowed_exit_ids)
    if station_id not in allowed:
        raise GateRejected(409, "EXIT_STATION_NOT_ON_BOOKED_ROUTE")
    return "completed"
