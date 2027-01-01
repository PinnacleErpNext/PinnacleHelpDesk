import re
import base64
import binascii
from pathlib import PurePath
from html import escape

import frappe
from bs4 import BeautifulSoup
from frappe import _
from frappe.utils import cint, now_datetime, validate_email_address

DOCTYPE = "Pinnacle HD Email"
FIELDS = ("email_template", "sender", "recipients", "cc", "bcc", "subject", "content")


def require_agent():
    user = frappe.session.user
    if user == "Guest" or (
        user != "Administrator" and not frappe.db.exists("HD Agent", {"user": user})
    ):
        frappe.throw(_("Helpdesk agent access required."), frappe.PermissionError)
    if (
        user != "Administrator"
        and frappe.get_meta("HD Agent").has_field("is_active")
        and not frappe.db.get_value("HD Agent", {"user": user}, "is_active")
    ):
        frappe.throw(_("Inactive agent."), frappe.PermissionError)
    if user != "Administrator" and not frappe.db.get_value("User", user, "enabled"):
        frappe.throw(_("Not permitted."), frappe.PermissionError)


def allowed_sender_accounts():
    from pinnaclehelpdesk.events.ticket_routing import EMAIL_TEAM_MAPPING

    memberships = frappe.get_all(
        "HD Team Member",
        filters={
            "user": frappe.session.user,
            "parenttype": "HD Team",
            "parentfield": "users",
        },
        pluck="parent",
    )
    if not memberships:
        return []
    teams = set(
        frappe.get_all(
            "HD Team",
            filters={
                "name": ["in", memberships],
                "disabled": 0,
            },
            pluck="name",
        )
    )
    names = [account for account, team in EMAIL_TEAM_MAPPING.items() if team in teams]
    if not names:
        return []
    rows = frappe.get_all(
        "Email Account",
        filters={
            "name": ["in", names],
            "enable_outgoing": 1,
        },
        fields=["name", "email_id"],
        order_by="name asc",
    )
    return [
        dict(name=r.name, email_id=r.email_id, team=EMAIL_TEAM_MAPPING[r.name])
        for r in rows
        if r.email_id
    ]


def validate_sender(name, required=False):
    if not name and not required:
        return None
    for account in allowed_sender_accounts():
        if account["name"] == name:
            return account
    frappe.throw(
        _("Select an outgoing Email Account assigned to your team."),
        frappe.PermissionError,
    )


@frappe.whitelist(methods=["GET"])
def get_sender_accounts():
    require_agent()
    return allowed_sender_accounts()


def owned(name, permission="read", lock=False):
    if lock:
        rows = frappe.db.sql(
            "SELECT owner FROM `tabPinnacle HD Email` WHERE name=%s FOR UPDATE",
            (name,),
            as_dict=True,
        )
        if not rows or rows[0].owner != frappe.session.user:
            frappe.throw(_("Email not accessible."), frappe.PermissionError)
    doc = frappe.get_doc(DOCTYPE, name)
    if doc.owner != frappe.session.user:
        frappe.throw(_("Email not accessible."), frappe.PermissionError)
    doc.check_permission(permission)
    return doc


def plain_text(content):
    soup = BeautifulSoup(content or "", "html.parser")
    for tag in soup(["script", "style"]):
        tag.decompose()
    for tag in soup.find_all("br"):
        tag.replace_with("\n")
    return soup.get_text()


def values(data):
    data = frappe.parse_json(data)
    if not isinstance(data, dict):
        frappe.throw(_("Invalid email data."))
    out = {}
    for key in FIELDS:
        val = data.get(key) or ""
        if not isinstance(val, str):
            frappe.throw(_("Invalid email field."))
        if len(val) > (200000 if key == "content" else 10000):
            frappe.throw(_("Email field is too long."))
        out[key] = val
    if len(out["subject"]) > 140 or "\r" in out["subject"] or "\n" in out["subject"]:
        frappe.throw(_("Subject must be a single line of at most 140 characters."))
    out["content"] = escape(out["content"]).replace("\n", "<br>")
    return out


MAX_ATTACHMENTS = 10
MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024
MAX_TOTAL_BYTES = 10 * 1024 * 1024


@frappe.whitelist(methods=["GET"])
def get_templates(search=""):
    require_agent()
    return frappe.get_list(
        "Email Template",
        filters={"name": ["like", "%" + str(search)[:100] + "%"]},
        fields=["name"],
        order_by="name asc",
        limit_page_length=50,
    )


@frappe.whitelist(methods=["GET"])
def get_template(name):
    require_agent()
    doc = frappe.get_doc("Email Template", name)
    doc.check_permission("read")
    return {
        "name": doc.name,
        "subject": doc.subject or "",
        "content": plain_text(doc.response_html if doc.use_html else doc.response),
    }


def linked_files(name):
    return frappe.get_all(
        "File",
        filters={
            "attached_to_doctype": DOCTYPE,
            "attached_to_name": name,
            "is_folder": 0,
        },
        fields=["name", "file_name", "file_url", "file_size", "is_private"],
        order_by="creation asc",
    )


def update_attachments(doc, uploads, remove_files):
    from frappe.utils.file_manager import save_file

    uploads = frappe.parse_json(uploads) if uploads is not None else []
    remove_files = frappe.parse_json(remove_files) if remove_files is not None else []
    if not isinstance(uploads, list) or not isinstance(remove_files, list):
        frappe.throw(_("Invalid attachment data."))
    existing = {f.name: f for f in linked_files(doc.name)}
    if any(not isinstance(n, str) or n not in existing for n in remove_files):
        frappe.throw(_("Invalid attachment removal."), frappe.PermissionError)
    kept = [f for n, f in existing.items() if n not in remove_files]
    if len(kept) + len(uploads) > MAX_ATTACHMENTS:
        frappe.throw(_("At most 10 attachments per email."))
    total = sum(cint(f.file_size) for f in kept)
    decoded = []
    for item in uploads:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("filename"), str)
            or not isinstance(item.get("data"), str)
        ):
            frappe.throw(_("Invalid attachment."))
        filename = PurePath(item["filename"].replace("\\", "/")).name
        if (
            not filename
            or filename in (".", "..")
            or len(filename) > 180
            or any(ord(c) < 32 for c in filename)
        ):
            frappe.throw(_("Invalid filename."))
        if len(item["data"]) > (MAX_ATTACHMENT_BYTES * 4 // 3 + 8):
            frappe.throw(_("Attachment exceeds 5 MB."))
        try:
            content = base64.b64decode(item["data"], validate=True)
        except (ValueError, binascii.Error):
            frappe.throw(_("Invalid attachment encoding."))
        if len(content) > MAX_ATTACHMENT_BYTES:
            frappe.throw(_("Attachment exceeds 5 MB."))
        total += len(content)
        if total > MAX_TOTAL_BYTES:
            frappe.throw(_("Total attachments exceed 10 MB."))
        decoded.append((filename, content))
    for n in set(remove_files):
        frappe.delete_doc("File", n, ignore_permissions=True)
    for filename, content in decoded:
        save_file(filename, content, DOCTYPE, doc.name, is_private=1)


@frappe.whitelist(methods=["POST"])
def save_draft(data, name=None, uploads=None, remove_files=None):
    require_agent()
    if name:
        doc = owned(name, "write", lock=True)
        if doc.status != "Draft":
            frappe.throw(_("Only drafts can be edited."))
    else:
        doc = frappe.new_doc(DOCTYPE)
    vals = values(data)
    if vals["email_template"]:
        frappe.get_doc("Email Template", vals["email_template"]).check_permission(
            "read"
        )
    doc.update(vals)
    doc.status = "Draft"
    doc.save()
    update_attachments(doc, uploads, remove_files)
    return {
        "name": doc.name,
        "status": doc.status,
        "attachments": linked_files(doc.name),
    }


@frappe.whitelist()
def get_email(name):
    require_agent()
    doc = owned(name)
    return {
        **{key: doc.get(key) or "" for key in FIELDS},
        "content": plain_text(doc.content),
        "name": doc.name,
        "attachments": linked_files(doc.name),
        "status": doc.status,
        "sender": doc.sender,
        "sent_on": doc.sent_on,
        "queued_on": doc.queued_on,
        "error_message": doc.error_message,
    }


@frappe.whitelist(methods=["POST"])
def discard_draft(name):
    require_agent()
    doc = owned(name, "delete", lock=True)
    if doc.status != "Draft":
        frappe.throw(_("Only drafts can be discarded."))
    frappe.delete_doc(DOCTYPE, doc.name)
    return {"name": name}


@frappe.whitelist()
def get_emails(folder="sent", start=0, page_length=20):
    require_agent()
    if folder not in ("sent", "drafts"):
        frappe.throw(_("Invalid folder."))
    size = min(100, max(1, cint(page_length)))
    rows = frappe.get_list(
        DOCTYPE,
        filters={
            "owner": frappe.session.user,
            "status": (
                "Draft" if folder == "drafts" else ["in", ["Queued", "Sent", "Failed"]]
            ),
        },
        fields=[
            "name",
            "recipients",
            "subject",
            "status",
            "sender",
            "modified",
            "queued_on",
            "sent_on",
        ],
        order_by=(
            "modified desc, name desc"
            if folder == "drafts"
            else "queued_on desc, name desc"
        ),
        limit_start=max(0, cint(start)),
        limit_page_length=size + 1,
    )
    return {"rows": rows[:size], "has_more": len(rows) > size}


def addresses(value):
    if "\r" in (value or "") or "\n" in (value or ""):
        frappe.throw(_("Use comma-separated email addresses."))
    result = list(
        dict.fromkeys(x.strip() for x in re.split("[,;]", value or "") if x.strip())
    )
    for address in result:
        if any(c.isspace() for c in address) or "@" not in address:
            frappe.throw(_("Invalid email address."))
        validate_email_address(address, throw=True)
    return result


@frappe.whitelist(methods=["POST"])
def send_email(name):
    require_agent()
    doc = owned(name, "write", lock=True)
    # Repeated sends of the same saved record must not enqueue another message.
    if doc.status != "Draft":
        return {"name": doc.name, "status": doc.status}
    account = validate_sender(doc.sender, required=True)
    to, cc, bcc = (addresses(doc.get(key)) for key in ("recipients", "cc", "bcc"))
    if (
        not to
        or not doc.subject
        or not doc.subject.strip()
        or not plain_text(doc.content).strip()
    ):
        frappe.throw(_("Recipient, subject and message are required."))
    if "\r" in doc.subject or "\n" in doc.subject:
        frappe.throw(_("Invalid subject."))
    if len(to + cc + bcc) > 50:
        frappe.throw(_("At most 50 recipients per email."))
    # Re-escape any content edited outside the composer. Never interpret user HTML as a template.
    body = escape(plain_text(doc.content)).replace("\n", "<br>")
    files = linked_files(doc.name)
    if (
        len(files) > MAX_ATTACHMENTS
        or sum(cint(f.file_size) for f in files) > MAX_TOTAL_BYTES
        or any(cint(f.file_size) > MAX_ATTACHMENT_BYTES for f in files)
    ):
        frappe.throw(_("Attachment limit exceeded."))
    queue = frappe.sendmail(
        recipients=to,
        cc=cc,
        bcc=bcc,
        sender=account["email_id"],
        attachments=[{"fid": f.name} for f in files],
        subject=doc.subject,
        message=body,
        delayed=True,
        queue_separately=False,
        reference_doctype=DOCTYPE,
        reference_name=doc.name,
        add_unsubscribe_link=False,
        expose_recipients="header",
    )
    if not queue or not getattr(queue, "name", None):
        frappe.throw(
            _("No email queue entry was created. Check outgoing email configuration.")
        )
    if queue.email_account != account["name"]:
        frappe.throw(
            _(
                "Frappe selected a different outgoing account. Check Email Account configuration."
            )
        )
    frappe.db.set_value(
        DOCTYPE,
        doc.name,
        {
            "status": "Queued",
            "sent_by": frappe.session.user,
            "queued_on": now_datetime(),
            "email_queue": queue.name,
            "sender": account["name"],
            "email_account": queue.email_account,
            "error_message": "",
        },
    )
    return {"name": doc.name, "status": "Queued"}


@frappe.whitelist(methods=["GET"])
def bootstrap():
    require_agent()
    from frappe.sessions import get_csrf_token

    return {"csrf_token": get_csrf_token(), "user": frappe.session.user}
