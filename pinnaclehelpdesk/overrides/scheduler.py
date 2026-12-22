import frappe


def update_email_pull_frequency():
    job_name = frappe.db.exists(
        "Scheduled Job Type",
        {
            "method": (
                "frappe.email.doctype.email_account."
                "email_account.pull"
            )
        }
    )

    if job_name:
        job = frappe.get_doc("Scheduled Job Type", job_name)

        job.frequency = "Cron"
        job.cron_format = "* * * * *"
        job.stopped = 0

        job.save(ignore_permissions=True)