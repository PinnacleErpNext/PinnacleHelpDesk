class HDTicketListMixin:

    @classmethod
    def default_list_data(cls, show_customer_portal_fields=False):
        """
        Customize the HD Ticket default agent list view
        without modifying the core Helpdesk application.
        """

        # Get the original Helpdesk list configuration.
        data = super().default_list_data(show_customer_portal_fields)

        # Do not modify the customer portal columns.
        if show_customer_portal_fields:
            return data

        # Columns to remove from the agent list view.
        remove_columns = {
            "resolution_by",
            "priority",
            "ticket_type",
            "agent_group",
            "contact",
        }

        # Preserve all remaining standard columns.
        columns = [
            column
            for column in data.get("columns", [])
            if column.get("key") not in remove_columns
        ]

        # Rename the existing ID column.
        for column in columns:
            if column.get("key") == "name":
                column["label"] = "Ticket Number"
                column["width"] = "8rem"

        # New custom columns.
        custom_columns = [
            {
                "label": "From Email",
                "type": "Data",
                "key": "raised_by",
                "width": "16rem",
            },
            {
                "label": "Issue",
                "type": "Link",
                "key": "issue",
                "options": "HD Issue",
                "width": "12rem",
            },
            {
                "label": "Bottleneck",
                "type": "Small Text",
                "key": "bottleneck",
                "width": "16rem",
            },
            {
                "label": "Next Follow",
                "type": "Datetime",
                "key": "next_follow_up",
                "width": "12rem",
            },
            {
                "label": "Follow Up Count",
                "type": "Int",
                "key": "follow_up_count",
                "width": "10rem",
            },
        ]

        # Prevent duplicate columns.
        existing_keys = {column.get("key") for column in columns}

        for column in custom_columns:
            if column["key"] not in existing_keys:
                columns.append(column)
                existing_keys.add(column["key"])

        # Define the preferred column order.
        column_order = [
            "name",
            "subject",
            "status",
            "raised_by",
            "issue",
            "bottleneck",
            "next_follow_up",
            "follow_up_count",
            "_assign",
            "customer",
            "response_by",
            "feedback_rating",
            "creation",
        ]

        column_map = {column["key"]: column for column in columns}

        ordered_columns = [column_map[key] for key in column_order if key in column_map]

        # Preserve any additional columns introduced
        # by future Helpdesk versions.
        ordered_columns.extend(
            column for column in columns if column["key"] not in column_order
        )

        data["columns"] = ordered_columns

        # Preserve the original rows.
        rows = list(data.get("rows") or [])

        # Ensure every visible column has its field fetched.
        for column in ordered_columns:
            key = column.get("key")

            if key and key not in rows:
                rows.append(key)

        data["rows"] = rows

        return data
