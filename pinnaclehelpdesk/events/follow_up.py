import frappe
from frappe import _
from frappe.utils import get_datetime, now_datetime


def validate_follow_up(doc, method=None):
    """
    Validate newly scheduled follow-up dates
    and reset notification status on rescheduling.
    """

    if not doc.has_value_changed("next_follow_up"):
        return

    if not doc.next_follow_up:
        doc.last_follow_up_notified = None
        return

    follow_up = get_datetime(doc.next_follow_up)

    if follow_up <= now_datetime():
        frappe.throw(
            _("Next Follow Up must be a future date and time."),
            title=_("Invalid Follow Up"),
        )

    # Allow a new reminder after rescheduling.
    doc.last_follow_up_notified = None