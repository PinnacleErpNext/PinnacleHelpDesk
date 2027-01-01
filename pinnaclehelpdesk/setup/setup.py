from frappe.custom.doctype.custom_field.custom_field import (
    create_custom_fields,
)


def after_migrate():
    create_helpdesk_custom_fields()


def create_helpdesk_custom_fields():
    custom_fields = {
        "HD Ticket": [
            {
                "fieldname": "issue",
                "label": "Issue",
                "fieldtype": "Link",
                "options": "HD Issue",
                "insert_after": "ticket_type",
                "reqd": 0,
                "read_only": 0,
                "in_list_view": 1,
                "in_standard_filter": 1,
                "description": (
                    "Select the issue to route the ticket "
                    "to the appropriate support team."
                ),
            },
            {
                "fieldname": "bottleneck",
                "label": "Bottleneck",
                "fieldtype": "Small Text",
                "insert_after": "issue",
                "reqd": 0,
                "read_only": 0,
                "in_list_view": 0,
                "description": "Maximum 120 words.",
            },
            {
                "fieldname": "next_follow_up",
                "label": "Next Follow Up",
                "fieldtype": "Datetime",
                "insert_after": "bottleneck",
                "reqd": 0,
                "hidden": 0,
                "read_only": 0,
                "in_list_view": 0,
                "in_standard_filter": 1,
                "description": "Schedule the next follow-up reminder.",
            },
            {
                "fieldname": "last_follow_up_notified",
                "label": "Last Follow Up Notified",
                "fieldtype": "Datetime",
                "insert_after": "next_follow_up",
                "hidden": 1,
                "read_only": 1,
                "no_copy": 1,
                "print_hide": 1,
            },
            {
                "fieldname": "follow_up_count",
                "label": "Follow Up Count",
                "fieldtype": "Int",
                "insert_after": "next_follow_up",
                "default": "0",
                "read_only": 1,
                "no_copy": 1,
                "in_list_view": 1,
                "in_standard_filter": 1,
            },
        ]
    }

    create_custom_fields(custom_fields, update=True)
