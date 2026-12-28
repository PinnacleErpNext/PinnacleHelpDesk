import frappe
from frappe import _


MAX_BOTTLENECK_LENGTH = 120


def validate(doc, method=None):
    validate_bottleneck(doc)


def validate_bottleneck(doc):
    bottleneck = doc.get("bottleneck") or ""

    character_count = len(bottleneck)

    if character_count > MAX_BOTTLENECK_LENGTH:
        frappe.throw(
            _(
                "Bottleneck cannot exceed {0} characters. "
                "Current character count: {1}."
            ).format(
                MAX_BOTTLENECK_LENGTH,
                character_count,
            ),
            title=_("Bottleneck Character Limit Exceeded"),
        )