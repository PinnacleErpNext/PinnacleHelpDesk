import frappe

from frappe.utils import (
    cint,
    get_datetime,
    now_datetime,
    format_datetime,
    get_url,
)

EVENT_NAME = "pinnacle_follow_up_reminder"


def process_due_follow_ups():
    """
    Find tickets whose scheduled follow-up time
    has been reached but not yet notified.
    """

    tickets = frappe.db.sql(
        """
        SELECT name
        FROM `tabHD Ticket`
        WHERE next_follow_up IS NOT NULL
          AND next_follow_up <= %(current_time)s
          AND (
              last_follow_up_notified IS NULL
              OR last_follow_up_notified != next_follow_up
          )
          AND status NOT IN ('Closed', 'Resolved')
        ORDER BY next_follow_up ASC
        LIMIT 200
        """,
        {
            "current_time": now_datetime(),
        },
        as_dict=True,
    )

    for ticket in tickets:
        try:
            process_ticket_reminder(ticket.name)

            frappe.db.commit()

        except Exception:
            frappe.db.rollback()

            frappe.log_error(
                title=f"Follow Up Reminder Failed: {ticket.name}",
                message=frappe.get_traceback(),
            )


def process_ticket_reminder(ticket_name):

    # Lock the ticket to prevent duplicate processing.
    rows = frappe.db.sql(
        """
        SELECT
            name,
            subject,
            status,
            next_follow_up,
            last_follow_up_notified,
            follow_up_count
        FROM `tabHD Ticket`
        WHERE name = %(ticket)s
        FOR UPDATE
        """,
        {
            "ticket": ticket_name,
        },
        as_dict=True,
    )

    if not rows:
        return

    ticket = rows[0]

    # Skip tickets without a scheduled follow-up.
    if not ticket.next_follow_up:
        return

    # Skip resolved or closed tickets.
    if ticket.status in ("Closed", "Resolved"):
        return

    follow_up = get_datetime(ticket.next_follow_up)

    # Skip follow-ups that are not due yet.
    if follow_up > now_datetime():
        return

    # Prevent duplicate reminders and duplicate counting.
    if ticket.last_follow_up_notified:

        last_notified = get_datetime(
            ticket.last_follow_up_notified
        )

        if last_notified == follow_up:
            return

    # Get assigned agents.
    recipients = get_assigned_agent_users(ticket.name)

    if not recipients:
        return

    # Send reminder to assigned agents.
    for user in recipients:

        send_follow_up_email(ticket, user)

        publish_follow_up_notification(ticket, user)

    # Increment only once per successfully processed
    # follow-up, regardless of the number of agents.
    frappe.db.set_value(
        "HD Ticket",
        ticket.name,
        {
            "last_follow_up_notified": follow_up,
            "follow_up_count": cint(
                ticket.follow_up_count
            ) + 1,
        },
        update_modified=False,
    )


def get_assigned_agent_users(ticket_name):
    """
    Find active users assigned to the ticket
    through Frappe's assignment mechanism.
    """

    assigned_users = frappe.get_all(
        "ToDo",
        filters={
            "reference_type": "HD Ticket",
            "reference_name": ticket_name,
            "status": "Open",
        },
        pluck="allocated_to",
    )

    ticket = frappe.get_doc("HD Ticket", ticket_name)

    recipients = set()

    for user in assigned_users:

        if not user:
            continue

        if not frappe.db.exists(
            "HD Agent",
            {"user": user},
        ):
            continue

        if not frappe.db.get_value(
            "User",
            user,
            "enabled",
        ):
            continue

        if not frappe.has_permission(
            "HD Ticket",
            ptype="read",
            doc=ticket,
            user=user,
        ):
            continue

        recipients.add(user)

    return sorted(recipients)


def send_follow_up_email(ticket, user):
    """
    Queue the follow-up reminder email.
    """

    email = frappe.db.get_value(
        "User",
        user,
        "email",
    )

    if not email:
        frappe.throw(f"No email address configured for user {user}")

    agent_name = (
        frappe.db.get_value(
            "User",
            user,
            "full_name",
        )
        or user
    )

    ticket_url = get_url(f"/helpdesk/tickets/{ticket.name}")

    message = frappe.render_template(
        """
        <p>Hello {{ agent_name | e }},</p>

        <p>
            This is a reminder that your scheduled
            ticket follow-up is now due.
        </p>

        <table cellpadding="8" cellspacing="0"
               style="border-collapse: collapse;">

            <tr>
                <td><strong>Ticket</strong></td>
                <td>#{{ ticket_name | e }}</td>
            </tr>

            <tr>
                <td><strong>Subject</strong></td>
                <td>{{ subject | e }}</td>
            </tr>

            <tr>
                <td><strong>Follow Up Time</strong></td>
                <td>{{ follow_up | e }}</td>
            </tr>

        </table>

        <p>Please review the ticket and take
           the necessary action.</p>

        <p>
            <a href="{{ ticket_url | e }}"
               style="
                   background: #2563eb;
                   color: white;
                   padding: 10px 18px;
                   text-decoration: none;
                   border-radius: 5px;
               ">
                Open Ticket
            </a>
        </p>

        <p>
            Regards,<br>
            Pinnacle Helpdesk
        </p>
        """,
        {
            "agent_name": agent_name,
            "ticket_name": ticket.name,
            "subject": ticket.subject or "",
            "follow_up": format_datetime(ticket.next_follow_up),
            "ticket_url": ticket_url,
        },
    )

    frappe.sendmail(
        recipients=[email],
        subject=f"Follow Up Reminder - Ticket #{ticket.name}",
        message=message,
        reference_doctype="HD Ticket",
        reference_name=ticket.name,
        delayed=True,
    )


def publish_follow_up_notification(ticket, user):
    """
    Deliver a realtime notification to the agent
    after the reminder transaction commits.
    """

    frappe.publish_realtime(
        event=EVENT_NAME,
        message={
            "ticket": ticket.name,
            "subject": ticket.subject or "",
            "follow_up": str(ticket.next_follow_up),
            "formatted_follow_up": format_datetime(ticket.next_follow_up),
            "notification_id": (f"{ticket.name}-{ticket.next_follow_up}"),
        },
        user=user,
        after_commit=True,
    )
