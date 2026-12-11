# Workflow Dry Run

**Category:** Engineering and safety<br>
**Integrations:** Muse chat. No connected apps required.<br>
**Approval level:** Low. Answer in chat only.

## Use it for

Check whether a proposed data workflow handles corrections and blank fields before giving it access to a source app.

## Prompt

> Use these fictional volunteer signup records only: P1 on May 5 has 2 attendees. P2 on May 6 has a blank attendee count. P1 on May 7 corrects the count to 3.
>
> Group by signup ID. Keep the record with the latest date for each ID. Show the selected date and attendee count for each signup, then report the number of unique signups, the known attendee count, and the number of signups with unknown counts. A blank attendee count means unknown. Flag a signup if the latest dates tie or if a date is missing, and exclude it from the attendee total until reviewed.
>
> Show the record IDs and dates that support your totals, answer in this chat, and stop. Do not browse, use connectors, read or change files, send messages, publish, submit, buy, delete, or change permissions. If external access would be necessary, stop and ask before any action.

## First supervised run

Open a fresh chat and paste the prompt without enabling a connector. The expected results are two unique signups, three known attendees from the May 7 record for P1, and one unknown count for P2. Repeat with the records in reverse order. The selected IDs, dates, and totals should agree across both runs. If they differ, inspect the selected dates before connecting any real data.

## Source

[Muse Codes’ sample-data walkthrough](https://muse.jayantjaiswal.com/blog/muse-test-a-workflow-with-sample-data) explains the test and how to extend it with a tied-date case.
