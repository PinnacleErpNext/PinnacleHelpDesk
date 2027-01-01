import frappe
from frappe import _
from frappe.model.document import Document

DOCTYPE = 'Pinnacle HD Email'
MANAGED = ( 'sent_by', 'queued_on', 'sent_on', 'email_queue', 'error_message', 'email_account')


class PinnacleHDEmail(Document):
    def validate(self):
        if self.status != 'Draft':
            frappe.throw(_('Only draft emails may be saved directly.'))
        if not self.is_new():
            rows = frappe.db.sql(
                'SELECT status FROM `tabPinnacle HD Email` WHERE name=%s FOR UPDATE',
                (self.name,), as_dict=True,
            )
            if not rows or rows[0].status != 'Draft':
                frappe.throw(_('Processed emails cannot be edited.'))
        from pinnaclehelpdesk.api.mailbox import validate_sender
        validate_sender(self.sender)
        for field in MANAGED:
            if self.get(field):
                frappe.throw(_('Delivery fields are managed by the mailbox.'))

    def on_trash(self):
        rows = frappe.db.sql(
            'SELECT status FROM `tabPinnacle HD Email` WHERE name=%s FOR UPDATE',
            (self.name,), as_dict=True,
        )
        if not rows or rows[0].status != 'Draft':
            frappe.throw(_('Only drafts can be deleted.'))
