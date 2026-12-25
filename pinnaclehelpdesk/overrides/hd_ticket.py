import frappe
from frappe import _

from helpdesk.helpdesk.doctype.hd_ticket.hd_ticket import (
    get_default_email_content,
)


class HDTicketMixin:

    # --------------------------------------------------
    # Centralized outgoing email account selection
    # --------------------------------------------------

    def sender_email(self):
        """
        Prefer the original incoming email account.

        For tickets without an incoming email account,
        retain Helpdesk's native sender selection.
        """

        if self.email_account:
            email_account = frappe.get_doc(
                "Email Account",
                self.email_account,
            )

            if not email_account.enable_outgoing:
                frappe.throw(
                    _("Outgoing email is not enabled for {0}")
                    .format(email_account.name)
                )

            return email_account

        return super().sender_email()

    def get_outgoing_sender(self):
        email_account = self.sender_email()

        if not email_account:
            frappe.throw(
                _("Please configure an outgoing Email Account.")
            )

        return email_account.email_id

    # --------------------------------------------------
    # Acknowledgement email
    # --------------------------------------------------

    def send_acknowledgement_email(self):

        acknowledgement_email_content = frappe.db.get_single_value(
            "HD Settings",
            "acknowledgement_email_content",
        )

        default_acknowledgement_email_content = (
            get_default_email_content("acknowledgement")
        )

        try:
            frappe.sendmail(
                recipients=[self.raised_by],
                sender=self.get_outgoing_sender(),
                subject=_(
                    "Ticket #{0}: We've received your request"
                ).format(self.name),
                message=self._get_rendered_template(
                    acknowledgement_email_content,
                    default_acknowledgement_email_content,
                ),
                reference_doctype="HD Ticket",
                reference_name=self.name,
                now=True,
                expose_recipients="header",
                email_headers={
                    "X-Auto-Generated": "hd-acknowledgement"
                },
            )

        except Exception as e:
            frappe.throw(
                _(
                    "Could not send an acknowledgement email due to: {0}"
                ).format(e)
            )

    # --------------------------------------------------
    # Share feedback email
    # --------------------------------------------------

    def handle_email_feedback(self):

        if (
            self.is_new()
            or self.via_customer_portal
            or self.feedback_rating
            or not self.has_value_changed("status")
            or not self.key
        ):
            return

        [
            is_email_feedback_enabled,
            email_feedback_status,
        ] = frappe.get_cached_value(
            "HD Settings",
            "HD Settings",
            [
                "enable_email_ticket_feedback",
                "send_email_feedback_on_status",
            ],
        )

        send_feedback_email = int(is_email_feedback_enabled) and (
            email_feedback_status == self.status
            or email_feedback_status == ""
            and self.status == "Closed"
        )

        if not send_feedback_email:
            return

        last_communication = self.get_last_communication()

        url = (
            f"{frappe.utils.get_url()}"
            f"/ticket-feedback/new?key={self.key}"
        )

        feedback_email_content = frappe.db.get_single_value(
            "HD Settings",
            "feedback_email_content",
        )

        default_feedback_email_content = (
            get_default_email_content("share_feedback")
        )

        try:
            frappe.sendmail(
                recipients=[self.raised_by],
                sender=self.get_outgoing_sender(),
                subject=f"Re: {self.subject}",
                message=self._get_rendered_template(
                    feedback_email_content,
                    default_feedback_email_content,
                    {"url": url},
                ),
                reference_doctype="HD Ticket",
                reference_name=self.name,
                now=True,
                in_reply_to=(
                    last_communication.name
                    if last_communication
                    else None
                ),
                email_headers={
                    "X-Auto-Generated": "hd-email-feedback"
                },
            )

            frappe.msgprint(
                _("Feedback email has been sent to the customer")
            )

        except Exception as e:
            frappe.throw(
                _("Could not send feedback email,due to: {0}")
                .format(e)
            )

    # --------------------------------------------------
    # Reply from contact - notification to agents
    # --------------------------------------------------

    def send_reply_email_to_agent(self):

        assigned_agents = self.get_assigned_agents()

        if not assigned_agents:
            return

        recipients = [
            agent.get("name")
            for agent in assigned_agents
        ]

        email_content = frappe.db.get_single_value(
            "HD Settings",
            "reply_email_to_agent_content",
        )

        default_email_content = get_default_email_content(
            "reply_to_agents"
        )

        try:
            frappe.sendmail(
                recipients=recipients,
                sender=self.get_outgoing_sender(),
                subject=f"Re: {self.subject} - #{self.name}",
                message=self._get_rendered_template(
                    email_content,
                    default_email_content,
                    {
                        "ticket_url": frappe.utils.get_url(
                            "/helpdesk/tickets/" + str(self.name)
                        )
                    },
                ),
                reference_doctype="HD Ticket",
                reference_name=self.name,
                now=True,
            )

        except Exception as e:
            frappe.throw(_(e))