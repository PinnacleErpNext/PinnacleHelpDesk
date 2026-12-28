import re
from pathlib import Path

import frappe


def remove_tags_from_sidebar():
    """
    Remove the Tags section from the Helpdesk agent ticket sidebar.

    This patch only modifies the frontend Vue component.
    Existing tags, APIs and database records remain unchanged.
    """

    helpdesk_path = Path(frappe.get_app_path("helpdesk")).parent

    sidebar_path = (
        helpdesk_path
        / "desk"
        / "src"
        / "components"
        / "ticket-agent"
        / "TicketDetailsTab.vue"
    )

    if not sidebar_path.is_file():
        raise FileNotFoundError(f"Helpdesk sidebar not found: {sidebar_path}")

    content = sidebar_path.read_text(encoding="utf-8")

    marker = "<!-- Tags -->"

    # Check whether the patch is already applied.
    if marker not in content:
        if re.search(r"<Tags\b", content):
            raise RuntimeError("Tags component exists, but its marker has changed.")

        print("Tags sidebar patch already applied.")
        return

    start = content.index(marker)

    # Allow additional HTML comments between the
    # Tags marker and its opening div.
    opening = re.match(
        r"<!-- Tags -->\s*" r"(?:<!--.*?-->\s*)*" r"<div\b[^>]*>",
        content[start:],
        flags=re.DOTALL,
    )

    if not opening:
        raise RuntimeError("Unable to identify the Tags opening container.")

    # Locate the matching closing div.
    depth = 1
    end = None

    search_start = start + opening.end()

    for match in re.finditer(
        r"<!--.*?-->|<div\b[^>]*>|</div\s*>",
        content[search_start:],
        flags=re.DOTALL,
    ):
        tag = match.group()

        # Ignore HTML comments.
        if tag.startswith("<!--"):
            continue

        if tag.startswith("</"):
            depth -= 1

        elif not tag.endswith("/>"):
            depth += 1

        if depth == 0:
            end = search_start + match.end()
            break

    if end is None:
        raise RuntimeError("Unable to locate the Tags closing container.")

    tags_block = content[start:end]

    # Verify that the identified block is the Tags section.
    if not re.search(r"<Tags\b", tags_block):
        raise RuntimeError("Expected Tags component was not found.")

    # Remove the complete Tags block, including indentation.
    line_start = content.rfind("\n", 0, start) + 1

    if not content[line_start:start].strip():
        start = line_start

    if content[end : end + 1] == "\n":
        end += 1

    updated_content = content[:start] + content[end:]

    # Remove the Tags component import.
    updated_content, removed_imports = re.subn(
        r"^[ \t]*import Tags from " r'["\']\.\./tag/Tags\.vue["\'];?[ \t]*\n',
        "",
        updated_content,
        flags=re.MULTILINE,
    )

    if removed_imports != 1:
        raise RuntimeError("Expected exactly one Tags component import.")

    # Final safety check before writing.
    if re.search(r"<Tags\b", updated_content):
        raise RuntimeError("Additional Tags component references found.")

    sidebar_path.write_text(
        updated_content,
        encoding="utf-8",
    )

    print("Tags successfully removed from Helpdesk sidebar.")
    print(f"Modified file: {sidebar_path}")
