import frappe
from frappe import _

from pinnaclehelpdesk.events.ticket_routing import (
    get_team_by_email_account,
)


@frappe.whitelist()
def get_issue_filters(ticket_id):
    """
    Return HD Issue filters based on the original
    incoming Email Account of the ticket.
    """

    ticket = frappe.get_doc(
        "HD Ticket",
        ticket_id,
    )

    ticket.check_permission("read")

    team = get_team_by_email_account(
        ticket.email_account
    )

    return {
        "team": team,
    }

def validate_issue_team(doc, method=None):
    """
    Ensure the selected issue belongs to the team
    mapped to the ticket's incoming Email Account.
    """

    if not doc.get("issue"):
        return

    expected_team = get_team_by_email_account(
        doc.email_account
    )

    issue_team = frappe.db.get_value(
        "HD Issue",
        doc.issue,
        "team",
    )

    if issue_team != expected_team:
        frappe.throw(
            _(
                "Issue '{0}' belongs to team '{1}'. "
                "Please select an issue belonging "
                "to team '{2}'."
            ).format(
                doc.issue,
                issue_team or "",
                expected_team,
            ),
            title=_("Invalid Issue Selection"),
        )

def get_current_ticket_id():
    """
    Extract the current ticket ID from the
    Helpdesk page's HTTP referrer.
    """

    if not frappe.request:
        return None

    referrer = frappe.request.headers.get("Referer", "")

    if not referrer:
        return None

    path = urlparse(referrer).path

    parts = path.strip("/").split("/")

    if (
        len(parts) == 3
        and parts[0] == "helpdesk"
        and parts[1] == "tickets"
    ):
        return unquote(parts[2])

    return None


@frappe.whitelist()
def get_issue_options(ticket_id=None):
    """
    Return issue options belonging to the team
    mapped to the ticket's incoming email account.
    """

    ticket_id = ticket_id or get_current_ticket_id()

    if not ticket_id:
        return []

    ticket = frappe.get_doc("HD Ticket", ticket_id)

    ticket.check_permission("read")

    team = get_team_by_email_account(
        ticket.email_account
    )

    issues = frappe.get_list(
        "HD Issue",
        filters={
            "team": team,
        },
        fields=[
            "name",
            "issue_name",
        ],
        order_by="issue_name asc",
        limit_page_length=0,
    )

    return [
        {
            "label": issue.issue_name,
            "value": issue.name,
        }
        for issue in issues
    ]