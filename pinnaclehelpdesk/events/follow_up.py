import frappe

from frappe import _
from frappe.utils import cint, get_datetime, now_datetime


def validate_follow_up(doc, method=None):

    previous = doc.get_doc_before_save()

    # Preserve the existing counter.
    # Prevent agents from manually modifying it.
    doc.follow_up_count = (
        cint(previous.get("follow_up_count"))
        if previous else 0
    )

    # Only process actual follow-up datetime changes.
    if not doc.has_value_changed("next_follow_up"):
        return

    # Clearing the follow-up resets the notification marker.
    if not doc.next_follow_up:
        doc.last_follow_up_notified = None
        return

    follow_up = get_datetime(doc.next_follow_up)

    # Validate the new follow-up datetime.
    if follow_up <= now_datetime():
        frappe.throw(
            _("Next Follow Up must be a future date and time."),
            title=_("Invalid Follow Up"),
        )

    # Reset notification marker for the new follow-up.
    doc.last_follow_up_notified = None