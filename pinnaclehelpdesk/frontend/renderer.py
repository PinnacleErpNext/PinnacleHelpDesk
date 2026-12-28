from frappe.website.page_renderers.template_page import TemplatePage


class PinnacleHelpdeskRenderer(TemplatePage):
    """
    Extend Helpdesk website rendering without modifying
    Frappe or Helpdesk core files.
    """

    CUSTOM_CSS = "/assets/pinnaclehelpdesk/css/helpdesk_custom.css"

    CUSTOM_JS = "/assets/pinnaclehelpdesk/js/helpdesk_custom.js"
    
    BOTTLENECK_JS = (
    "/assets/pinnaclehelpdesk/js/bottleneck_validation.js"
    )

    FOLLOW_UP_JS = (
    "/assets/pinnaclehelpdesk/js/follow_up_notification.js"
    )
    
    def __init__(self, path, http_status_code=None):
        """
        Resolve Helpdesk SPA routes to the original
        Helpdesk entry-point template.
        """

        self.original_path = path

        normalized_path = path.strip("/")

        self.is_helpdesk_route = (
            normalized_path == "helpdesk" or normalized_path.startswith("helpdesk/")
        )

        if self.is_helpdesk_route:
            super().__init__(
                path="helpdesk",
                http_status_code=http_status_code,
            )
        else:
            super().__init__(
                path=path,
                http_status_code=http_status_code,
            )

    def can_render(self):
        """
        Handle only Helpdesk routes using the original
        Helpdesk entry-point template.
        """

        if not self.is_helpdesk_route:
            return False

        if not super().can_render():
            return False

        return (
            getattr(self, "app", None) == "helpdesk"
            and getattr(self, "template_path", None) == "www/helpdesk/index.html"
        )

    def render_template(self):
        """
        Preserve original Helpdesk rendering and inject
        Pinnacle frontend assets into the HTML response.
        """

        html = super().render_template()

        if "</head>" not in html:
            return html

        custom_assets = []

        if self.CUSTOM_CSS not in html:
            custom_assets.append(
                f'<link rel="stylesheet" ' f'href="{self.CUSTOM_CSS}">'
            )

        if self.CUSTOM_JS not in html:
            custom_assets.append(f"<script defer " f'src="{self.CUSTOM_JS}"></script>')

        if self.BOTTLENECK_JS not in html:
            custom_assets.append(
                f'<script defer '
                f'src="{self.BOTTLENECK_JS}"></script>'
            )

        if self.FOLLOW_UP_JS not in html:
            custom_assets.append(
                f'<script defer '
                f'src="{self.FOLLOW_UP_JS}"></script>'
            )

        if not custom_assets:
            return html

        injection = "\n".join(custom_assets)

        return html.replace(
            "</head>",
            f"\n{injection}\n</head>",
            1,
        )
