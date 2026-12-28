import frappe
from frappe import _


@frappe.whitelist()
def get_issues(ticket_id: str) -> dict:
    """
    Return issues belonging to the current ticket's team.
    """

    ticket = frappe.get_doc("HD Ticket", ticket_id)

    ticket.check_permission("read")
    ticket.check_permission("write")

    if not ticket.agent_group:
        frappe.throw(_("Please assign a Team to this ticket first."))

    issues = frappe.get_list(
        "HD Issue",
        filters={
            "team": ticket.agent_group,
        },
        fields=[
            "name",
            "issue_name",
            "issue_description",
        ],
        order_by="issue_name asc",
        limit_page_length=0,
    )

    return {
        "ticket": ticket.name,
        "team": ticket.agent_group,
        "current_issue": ticket.get("issue"),
        "issues": issues,
    }


@frappe.whitelist()
def get_ticket_team(ticket_id: str) -> dict:
    """
    Return the current ticket's assigned team.
    """

    ticket = frappe.get_doc("HD Ticket", ticket_id)

    ticket.check_permission("read")
    ticket.check_permission("write")

    return {
        "ticket": ticket.name,
        "team": ticket.agent_group or "",
    }
