"""Domain rules for claiming a print job, independent of HTTP and SQL."""

class BusinessRuleViolation(Exception):
    """A requested operation violates the print shop's business rules."""


def validate_claim(order):
    if order is None:
        raise LookupError('Invalid or inactive Claim PIN.')
    if order['payment_status'] != 'Paid':
        raise BusinessRuleViolation('Payment has not been confirmed.')
    if order['status'] != 'Ready for Pickup':
        raise BusinessRuleViolation('Order is not yet ready for pickup.')


def validate_handover(confirmed):
    if confirmed is not True:
        raise ValueError('Physical handover must be confirmed.')
