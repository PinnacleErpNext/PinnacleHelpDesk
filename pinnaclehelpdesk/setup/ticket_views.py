import json

import frappe
from frappe.model.base_document import get_controller

TICKET_VIEWS = [
    {
        "label": "Unassigned",
        "icon": "lucide-inbox",
        "filters": [
            ["_assign", "is", "not set"],
        ],
    },
    {
        "label": "Mine",
        "icon": "lucide-user",
        "filters": [
            ["_assign", "like", "%@me%"],
        ],
    },
    {
        "label": "Assigned",
        "icon": "lucide-users",
        "filters": [
            ["_assign", "is", "set"],
            ["_assign", "not like", "%@me%"],
            ["_assign", "!=", "[]"],
        ],
    },
    {
        "label": "Closed",
        "icon": "lucide-lock",
        "filters": [
            ["status", "=", "Closed"],
        ],
    },
]

def setup_ticket_views():
    """
    Create or update Pinnacle Helpdesk ticket views.

    Synchronize all custom views with the finalized
    HD Ticket agent list configuration.
    """

    if not frappe.db.exists("DocType", "HD View"):
        return

    # Fetch the finalized agent list configuration.
    controller = get_controller("HD Ticket")

    list_data = controller.default_list_data(
        show_customer_portal_fields=False
    )

    for config in TICKET_VIEWS:
        create_or_update_view(config, list_data)


def create_or_update_view(config, list_data):
    """
    Create or update a public agent-side ticket view.

    All views share the same finalized columns and rows,
    but maintain their individual filters.
    """

    existing_view = frappe.db.exists(
        "HD View",
        {
            "dt": "HD Ticket",
            "label": config["label"],
            "is_customer_portal": 0,
            "public": 1,
        },
    )

    if existing_view:
        view = frappe.get_doc("HD View", existing_view)
    else:
        view = frappe.new_doc("HD View")

    view.update({
        "label": config["label"],
        "icon": config["icon"],
        "dt": "HD Ticket",
        "type": "list",
        "is_default": 0,
        "is_customer_portal": 0,
        "is_standard": 1,
        "public": 1,
        "pinned": 0,

        # Individual view filters.
        "filters": json.dumps(config["filters"]),

        # Inherit the default agent columns.
        "load_default_columns": 1,

        # Synchronize the finalized list configuration.
        "columns": json.dumps(list_data["columns"]),
        "rows": json.dumps(list_data["rows"]),
    })

    if view.is_new():
        view.insert(ignore_permissions=True)
    else:
        view.save(ignore_permissions=True)