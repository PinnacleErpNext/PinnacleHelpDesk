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
            }
        ]
    }

    create_custom_fields(custom_fields, update=True)