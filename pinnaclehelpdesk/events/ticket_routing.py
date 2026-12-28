import frappe
from frappe import _


EMAIL_TEAM_MAPPING = {
    "GSP Account": "GSP team",
    "GST Return Team": "GST Support Team",
}

DEFAULT_TEAM = "GSP & GST Support Team"


def before_save(doc, method=None):
    """
    Route the ticket and validate the selected issue.
    """

    route_ticket_by_email(doc)
    validate_issue_team(doc)


def get_team_by_email_account(email_account):
    """
    Return the support team mapped to the incoming email account.
    """

    return EMAIL_TEAM_MAPPING.get(
        email_account,
        DEFAULT_TEAM,
    )


def route_ticket_by_email(doc, method=None):
    """
    Route Helpdesk tickets based on the incoming Email Account.

    Preserve existing team assignments.
    Individual agent assignment remains manual.
    """

    if doc.agent_group:
        return

    doc.agent_group = get_team_by_email_account(
        doc.email_account
    )


def validate_issue_team(doc, method=None):
    """
    Ensure that the selected HD Issue belongs
    to the ticket's assigned team.
    """

    if not doc.get("issue"):
        return

    if not doc.agent_group:
        frappe.throw(
            _("Please select a Team before selecting an Issue.")
        )

    issue_team = frappe.db.get_value(
        "HD Issue",
        doc.issue,
        "team",
    )

    if not issue_team:
        frappe.throw(
            _("Issue '{0}' does not have a valid Team.").format(
                doc.issue
            )
        )

    if issue_team != doc.agent_group:
        frappe.throw(
            _(
                "Issue '{0}' belongs to Team '{1}', "
                "but this ticket belongs to Team '{2}'."
            ).format(
                doc.issue,
                issue_team,
                doc.agent_group,
            )
        )