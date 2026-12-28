function setupForm({ doc, call, updateField, toast, $dialog }) {
  return {
    actions: [
      {
        label: "Select Issue",
        variant: "subtle",

        onClick: async () => {
          if (!doc?.name) {
            return;
          }

          try {
            const data = await call("pinnaclehelpdesk.api.issue.get_issues", {
              ticket_id: doc.name,
            });

            if (!data?.issues?.length) {
              toast.info("No issues configured for this team.");
              return;
            }

            const actions = data.issues.map((issue) => ({
              label: issue.issue_name,
              variant: "subtle",

              onClick({ close }) {
                updateField("issue", issue.name);

                close();
              },
            }));

            actions.push({
              label: "Cancel",
              variant: "outline",

              onClick({ close }) {
                close();
              },
            });

            $dialog({
              title: "Select Issue",
              message: `Team: ${data.team}`,
              actions: actions,
            });
          } catch (error) {
            toast.error(error?.message || "Unable to fetch issues.");
          }
        },
      },
    ],
  };
}
