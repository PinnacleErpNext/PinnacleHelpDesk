def before_save(doc, method=None):
    """
    Before saving a Helpdesk ticket, ensure that the
    ticket is routed to the appropriate support team.
    """

    route_ticket_by_email(doc)

def route_ticket_by_email(doc, method=None):
    """
    Route incoming Helpdesk tickets to their respective
    support teams based on the incoming Email Account.

    Individual agent assignment remains manual.
    """

    # Preserve existing team assignment
    if doc.agent_group:
        return

    # Route tickets based on incoming email account
    if doc.email_account == "GSP Account":
        doc.agent_group = "GSP team"

    elif doc.email_account == "GST Return Team":
        doc.agent_group = "GST Support Team"

    else:
        doc.agent_group = "GSP & GST Support Team"