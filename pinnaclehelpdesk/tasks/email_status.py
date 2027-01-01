import frappe

DOCTYPE = 'Pinnacle HD Email'


def sync_email_status():
    # Join to avoid querying the queue for each historical record.
    rows = frappe.db.sql('''
        SELECT m.name, m.status AS mail_status, q.status AS queue_status,
               q.modified AS queue_modified
        FROM `tabPinnacle HD Email` m
        JOIN `tabEmail Queue` q ON q.name = m.email_queue
        WHERE m.status IN ('Queued', 'Failed')
          AND q.reference_doctype = %s AND q.reference_name = m.name
    ''', (DOCTYPE,), as_dict=True)
    for row in rows:
        if row.queue_status == 'Sent':
            updates = {'status': 'Sent', 'sent_on': row.queue_modified, 'error_message': ''}
        elif row.queue_status == 'Error':
            updates = {'status': 'Failed', 'error_message': 'Email delivery failed. Contact your administrator.'}
        elif row.queue_status in ('Not Sent', 'Sending', 'Partially Sent'):
            updates = {'status': 'Queued', 'error_message': ''}
        else:
            continue
        if updates['status'] != row.mail_status:
            frappe.db.set_value(DOCTYPE, row.name, updates)
