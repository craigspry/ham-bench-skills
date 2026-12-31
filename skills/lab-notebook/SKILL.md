---
name: lab-notebook
description: Draft, review, preview or publish Markdown lab notebook entries from local measurements and experiments. Use for the static notebook viewer, its catalogue and deployment.
---

Read notebook/README.md from the lab root. Look for notebook.local/site.json or the operator's selected source. Keep raw records unchanged. Write a curated entry using notebook/template.md, with the question and result first. Separate measurements, calculations, observations, hypotheses and unknowns. Include timezone, calibration plane, firmware, setup, repeatability and relevant limitations. Mark incomplete work explicitly.

When photos would help, say which angle or detail is needed. If available, use the personal lab-photo skill. Review visible details and strip metadata from copies before including them. Check CSV headers, units, sample counts and run labels against the original records.

List only intended public assets in site.json. Check the entire catalogue and staged files for private data, credentials, identifiers and unintended content. Stage and preview locally, verifying navigation, plot labels, images and downloads. Report the preview URL and outstanding uncertainties.

Staging replaces notebook/dist but does not publish. Only transfer externally when the operator has authorized publication of those entries to that destination. Use the configured hosting tool, review a dry run where supported, and verify the published page and downloads. Keep credentials outside the site.
