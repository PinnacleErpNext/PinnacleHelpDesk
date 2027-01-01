(() => {
  "use strict";
  if (window.__pinnacleMailbox) return;
  window.__pinnacleMailbox = true;
  const API = "/api/method/pinnaclehelpdesk.api.mailbox.";
  const fields = [
    "sender",
    "recipients",
    "cc",
    "bcc",
    "email_template",
    "subject",
    "content",
  ];
  let token,
    folder,
    offset = 0,
    generation = 0,
    panel,
    menu,
    sidebar,
    dialog,
    busy = false,
    permitted = false;
  let dirty = () => false;
  const el = (tag, text, cls) => {
    const n = document.createElement(tag);
    if (text != null) n.textContent = text;
    if (cls) n.className = cls;
    return n;
  };
  const button = (text, fn, cls) => {
    const b = el("button", text, cls);
    b.type = "button";
    b.addEventListener("click", fn);
    return b;
  };
  async function api(method, args = {}, post = false) {
    const url = API + method + (post ? "" : "?" + new URLSearchParams(args));
    const response = await fetch(url, {
      method: post ? "POST" : "GET",
      credentials: "same-origin",
      cache: "no-store",
      headers: post
        ? { "Content-Type": "application/json", "X-Frappe-CSRF-Token": token }
        : {},
      ...(post ? { body: JSON.stringify(args) } : {}),
    });
    const data = await response.json();
    if (!response.ok || data.exc || data.exc_type) {
      let message = data.exception || `Request failed (${response.status})`;
      try {
        const messages = JSON.parse(data._server_messages);
        message =
          messages.map((m) => JSON.parse(m).message).join("\n") || message;
      } catch (_) {}
      // Display errors as text, never interpret server HTML.
      throw new Error(message);
    }
    return data.message;
  }
  const agentPath = () =>
    /^\/helpdesk(?:\/|$)/.test(location.pathname) &&
    !/^\/helpdesk\/(my-tickets|customer|ticket\/new)(?:\/|$)/.test(
      location.pathname,
    );
  function findNav() {
    // Find the innermost nav containing the four actual Public Views rows.
    // Never match an outer nav merely because a descendant contains Closed.
    const expected = ["Unassigned", "Mine", "Assigned", "Closed"];
    const candidates = [];
    for (const nav of document.querySelectorAll("nav")) {
      if (nav.closest("#phd-mail-menu")) continue;
      const rows = [...nav.children].filter(
        (row) => row.id !== "phd-mail-menu" && !row.querySelector("nav"),
      );
      const matches = expected.map((label) =>
        rows.find(
          (row) =>
            row.textContent.trim() === label ||
            [...row.querySelectorAll("span")].some(
              (span) =>
                span.textContent.trim() === label && !span.children.length,
            ),
        ),
      );
      if (matches.every(Boolean) && new Set(matches).size === expected.length) {
        candidates.push({ nav, closed: matches[3] });
      }
    }
    return (
      candidates.find(
        (candidate) =>
          !candidates.some(
            (other) => other !== candidate && candidate.nav.contains(other.nav),
          ),
      ) || null
    );
  }
  function align() {
    if (!panel || !sidebar || !sidebar.isConnected) return;
    const outer = sidebar.closest(".border-e") || sidebar;
    panel.style.left = Math.max(0, outer.getBoundingClientRect().right) + "px";
  }
  function mount() {
    if (!permitted || !agentPath()) {
      menu?.remove();
      closePanel();
      return;
    }
    const target = findNav();
    // Public Views may be collapsed or temporarily absent during rerender.
    if (!target) {
      menu?.remove();
      return;
    }
    const { nav, closed } = target;
    sidebar = nav;
    if (!menu) {
      menu = el("div", null, "phd-mail-menu");
      menu.id = "phd-mail-menu";
      menu.append(
        button("✉  Sent", () => open("sent")),
        button("▤  Drafts", () => open("drafts")),
      );
    }
    // Insert INSIDE the existing nav, immediately after Closed.
    if (menu.parentElement !== nav || closed.nextElementSibling !== menu) {
      nav.insertBefore(menu, closed.nextSibling);
    }
    align();
  }
  function closePanel() {
    if (dialog?.open) return;
    generation++;
    panel?.remove();
    panel = null;
    folder = null;
  }
  async function open(next) {
    if (dialog?.open) return;
    folder = next;
    offset = 0;
    if (!panel) {
      panel = el("section", null, "phd-mail-panel");
      panel.id = "phd-mail-panel";
      document.body.append(panel);
    }
    align();
    await load();
  }
  async function load() {
    if (!panel) return;
    const id = ++generation,
      selected = folder;
    panel.replaceChildren();
    const head = el("header", null, "phd-mail-header");
    head.append(
      el("h2", selected === "drafts" ? "Drafts" : "Sent"),
      button("Refresh", load),
      button("New Email", () => compose()),
      button("Back to Helpdesk", closePanel),
    );
    const body = el("div", "Loading…", "phd-mail-body");
    panel.append(head, body);
    try {
      const result = await api("get_emails", {
        folder: selected,
        start: offset,
        page_length: 20,
      });
      if (id !== generation || !panel) return;
      body.replaceChildren();
      if (!result.rows.length)
        body.append(
          el(
            "p",
            selected === "drafts"
              ? "No drafts found."
              : "No outgoing emails found.",
          ),
        );
      else {
        const table = el("table"),
          thead = el("thead"),
          tr = el("tr");
        [
          "From",
          "To",
          "Subject",
          selected === "drafts" ? "Modified" : "Queued on",
          "Status",
        ].forEach((t) => tr.append(el("th", t)));
        thead.append(tr);
        table.append(thead);
        const tbody = el("tbody");
        result.rows.forEach((row) => {
          const r = el("tr");
          r.append(el("td", row.sender || "—"));
          r.append(el("td", row.recipients || "—"));
          const subject = el("td");
          subject.append(
            button(
              row.subject || "(No subject)",
              () => compose(row.name, selected !== "drafts"),
              "phd-mail-link",
            ),
          );
          r.append(
            subject,
            el(
              "td",
              (selected === "drafts" ? row.modified : row.queued_on) || "—",
            ),
            el("td", row.status),
          );
          tbody.append(r);
        });
        table.append(tbody);
        body.append(table);
      }
      const footer = el("footer", null, "phd-mail-actions");
      const prev = button("Previous", () => {
        offset = Math.max(0, offset - 20);
        load();
      });
      prev.disabled = offset === 0;
      const next = button("Next", () => {
        offset += 20;
        load();
      });
      next.disabled = !result.has_more;
      footer.append(prev, next);
      body.append(footer);
    } catch (e) {
      if (id === generation) body.textContent = e.message;
    }
  }
  async function compose(name = null, readOnly = false) {
    if (dialog?.open || busy) return;
    busy = true;
    let data = {},
      accounts = [],
      templates = [];
    try {
      if (name) data = await api("get_email", { name });
      if (!readOnly && (!data.status || data.status === "Draft")) {
        accounts = await api("get_sender_accounts");
        templates = await api("get_templates");
      }
    } catch (e) {
      alert(e.message);
      return;
    } finally {
      busy = false;
    }
    if (!panel) return;
    readOnly = readOnly || (data.status && data.status !== "Draft");
    const d = el("dialog", null, "phd-mail-dialog");
    dialog = d;
    document.body.append(d);
    const head = el("header", null, "phd-mail-header");
    head.append(
      el("h2", readOnly ? "Email details" : name ? "Edit Draft" : "New Email"),
      button("×", requestClose),
    );
    d.append(head);
    const form = el("div", null, "phd-mail-form"),
      inputs = {};
    const labels = {
      sender: "From",
      recipients: "To",
      cc: "CC",
      bcc: "BCC",
      email_template: "Email Template",
      subject: "Subject",
      content: "Message",
    };
    fields.forEach((key) => {
      const label = el("label", labels[key]);
      const input = el(
        ["sender", "email_template"].includes(key) && !readOnly
          ? "select"
          : key === "content"
            ? "textarea"
            : "input",
      );
      if (key === "sender" && !readOnly) {
        const placeholder = el(
          "option",
          accounts.length
            ? "Select Email Account"
            : "No authorized outgoing accounts",
        );
        placeholder.value = "";
        input.append(placeholder);
        accounts.forEach((account) => {
          const option = el(
            "option",
            `${account.name} — ${account.email_id} (${account.team})`,
          );
          option.value = account.name;
          input.append(option);
        });
        if (data.sender && !accounts.some((a) => a.name === data.sender)) {
          const option = el("option", `${data.sender} (no longer available)`);
          option.value = data.sender;
          option.disabled = true;
          input.append(option);
        }
      } else if (key === "email_template" && !readOnly) {
        const placeholder = el("option", "Select Email Template");
        placeholder.value = "";
        input.append(placeholder);
        templates.forEach((t) => {
          const option = el("option", t.name);
          option.value = t.name;
          input.append(option);
        });
        if (
          data.email_template &&
          !templates.some((t) => t.name === data.email_template)
        ) {
          const option = el("option", data.email_template);
          option.value = data.email_template;
          input.append(option);
        }
      } else if (key === "content") input.rows = 10;
      else input.type = "text";
      input.value = data[key] || "";
      input.readOnly = !!readOnly;
      label.append(input);
      form.append(label);
      inputs[key] = input;
    });
    let savedFiles = data.attachments || [],
      pending = [],
      removed = new Set();
    const fileArea = el("div", null, "phd-mail-files"),
      fileList = el("div");
    fileArea.append(el("strong", "Attachments"), fileList);
    function renderFiles() {
      fileList.replaceChildren();
      for (const f of savedFiles.filter((f) => !removed.has(f.name))) {
        const row = el("div", null, "phd-mail-file-row");
        const link = el("a", f.file_name);
        if (f.file_url && /^\/(private\/)?files\//.test(f.file_url)) {
          link.href = f.file_url;
          link.target = "_blank";
          link.rel = "noopener noreferrer";
        }
        row.append(link);
        if (!readOnly)
          row.append(
            button("Remove", () => {
              removed.add(f.name);
              renderFiles();
            }),
          );
        fileList.append(row);
      }
      pending.forEach((f, i) => {
        const row = el("div", null, "phd-mail-file-row");
        row.append(
          el("span", f.name),
          button("Remove", () => {
            pending.splice(i, 1);
            renderFiles();
          }),
        );
        fileList.append(row);
      });
    }
    if (!readOnly) {
      const picker = el("input");
      picker.type = "file";
      picker.multiple = true;
      picker.setAttribute("aria-label", "Attach files");
      picker.addEventListener("change", () => {
        const added = [...picker.files];
        picker.value = "";
        const kept = savedFiles.filter((f) => !removed.has(f.name));
        const all = [...pending, ...added];
        if (
          kept.length + all.length > 10 ||
          all.some((f) => f.size > 5 * 1024 * 1024) ||
          kept.reduce((n, f) => n + Number(f.file_size || 0), 0) +
            all.reduce((n, f) => n + f.size, 0) >
            10 * 1024 * 1024
        ) {
          notice.textContent = "Maximum 10 files, 5 MB each, 10 MB total.";
          return;
        }
        pending.push(...added);
        renderFiles();
      });
      fileArea.append(picker);
    }
    renderFiles();
    form.append(fileArea);
    d.append(form);
    const notice = el("div", null, "phd-mail-notice");
    notice.setAttribute("role", "status");
    d.append(notice);
    const actions = el("footer", null, "phd-mail-actions");
    d.append(actions);
    const values = () =>
      Object.fromEntries(fields.map((k) => [k, inputs[k].value]));
    let snapshot = JSON.stringify(values());
    dirty = () =>
      !readOnly &&
      (JSON.stringify(values()) !== snapshot ||
        pending.length > 0 ||
        removed.size > 0);
    if (!readOnly) {
      let previousTemplate = inputs.email_template.value;
      inputs.email_template.addEventListener("change", () => {
        const selected = inputs.email_template.value;
        if (!selected) {
          previousTemplate = "";
          return;
        }
        if (
          (inputs.subject.value || inputs.content.value) &&
          !window.confirm(
            "Replace the current subject and message with this template?",
          )
        ) {
          inputs.email_template.value = previousTemplate;
          return;
        }
        run(async () => {
          try {
            const t = await api("get_template", { name: selected });
            inputs.subject.value = t.subject;
            inputs.content.value = t.content;
            previousTemplate = selected;
            notice.textContent =
              "Template applied. Review any placeholders before sending.";
          } catch (e) {
            inputs.email_template.value = previousTemplate;
            throw e;
          }
        });
      });
    }
    function finish() {
      d.close();
      d.remove();
      dialog = null;
      dirty = () => false;
      load();
    }
    async function run(fn) {
      if (busy) return;
      busy = true;
      notice.textContent = "Working…";
      [...d.querySelectorAll("button,input,textarea,select")].forEach(
        (n) => (n.disabled = true),
      );
      try {
        await fn();
        if (notice.textContent === "Working…") notice.textContent = "";
      } catch (e) {
        notice.textContent = e.message;
      } finally {
        busy = false;
        [...d.querySelectorAll("button,input,textarea,select")].forEach(
          (n) => (n.disabled = false),
        );
      }
    }
    async function save() {
      const uploads = await Promise.all(
        pending.map(
          (f) =>
            new Promise((resolve, reject) => {
              const reader = new FileReader();
              reader.onerror = () =>
                reject(new Error("Unable to read " + f.name));
              reader.onload = () =>
                resolve({
                  filename: f.name,
                  data: String(reader.result).split(",")[1],
                });
              reader.readAsDataURL(f);
            }),
        ),
      );
      const r = await api(
        "save_draft",
        {
          data: values(),
          uploads,
          remove_files: [...removed],
          ...(name ? { name } : {}),
        },
        true,
      );
      name = r.name;
      savedFiles = r.attachments || [];
      pending = [];
      removed.clear();
      renderFiles();
      snapshot = JSON.stringify(values());
    }
    function requestClose() {
      if (busy) return;
      if (!dirty()) {
        finish();
        return;
      }
      confirmation();
    }
    function confirmation() {
      const c = el("dialog", null, "phd-mail-dialog phd-mail-confirm");
      c.append(
        el("h2", "Unsaved Email"),
        el("p", "Save this email as a draft before closing?"),
      );
      const a = el("footer", null, "phd-mail-actions");
      c.append(a);
      document.body.append(c);
      const end = () => {
        c.close();
        c.remove();
      };
      a.append(
        button("Keep Editing", end),
        button("Discard", () => {
          end();
          run(async () => {
            if (name) await api("discard_draft", { name }, true);
            finish();
          });
        }),
        button("Save Draft", () => {
          end();
          run(async () => {
            await save();
            finish();
          });
        }),
      );
      c.addEventListener("cancel", (e) => {
        e.preventDefault();
        end();
      });
      c.showModal();
    }
    if (readOnly) actions.append(button("Close", finish));
    else
      actions.append(
        button("Save Draft", () =>
          run(async () => {
            await save();
            finish();
          }),
        ),
        button("Cancel", requestClose),
        button(
          "Send",
          () =>
            run(async () => {
              const v = values();
              if (!accounts.some((a) => a.name === v.sender))
                throw new Error("Select an authorized From account.");
              if (
                !v.recipients.trim() ||
                !v.subject.trim() ||
                !v.content.trim()
              )
                throw new Error("To, Subject and Message are required.");
              await save();
              await api("send_email", { name }, true);
              finish();
            }),
          "phd-mail-primary",
        ),
      );
    d.addEventListener("cancel", (e) => {
      e.preventDefault();
      requestClose();
    });
    d.showModal();
  }
  async function init() {
    try {
      const info = await api("bootstrap");
      token = info.csrf_token;
      permitted = true;
    } catch (e) {
      console.warn("[Pinnacle Mailbox] Access/bootstrap failed:", e.message);
      return;
    }
    mount();
    let scheduled = false;
    new MutationObserver(() => {
      if (scheduled) return;
      scheduled = true;
      requestAnimationFrame(() => {
        scheduled = false;
        mount();
      });
    }).observe(document.body, { childList: true, subtree: true });
    window.addEventListener("resize", align);
    window.addEventListener("popstate", closePanel);
    document.addEventListener(
      "click",
      (e) => {
        if (
          panel &&
          !panel.contains(e.target) &&
          !menu?.contains(e.target) &&
          !dialog?.open &&
          e.target.closest("nav")
        )
          closePanel();
      },
      true,
    );
    window.addEventListener("beforeunload", (e) => {
      if (dirty()) {
        e.preventDefault();
        e.returnValue = "";
      }
    });
  }
  if (document.readyState === "loading")
    document.addEventListener("DOMContentLoaded", init, { once: true });
  else init();
})();
