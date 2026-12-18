# Saving answers from the published test pages

Published test pages (`/test/scalp-balance/`, `/test/conditioner/`) cannot use
`server.py`, so they save answers to a Google Sheet through a small script.
This is a one-time setup, about five minutes.

## Set it up

1. Go to https://sheets.new and name the spreadsheet, for example `nollis market tests`.
2. In the sheet, open **Extensions → Apps Script**.
3. Delete what is in the editor and paste in the whole of `Code.gs` from this folder. Click Save.
4. In the function dropdown at the top choose **setup** and click **Run**.
   Google asks you to authorise the script: choose your account, then
   Advanced → Go to (project name) → Allow. Three tabs, `Responses`,
   `Waitlist` and `Summary`, appear in the sheet.
5. Click **Deploy → New deployment**. Click the cog next to "Select type" and
   choose **Web app**. Set:
   - Execute as: **Me**
   - Who has access: **Anyone**
   Click **Deploy** and copy the **Web app URL** (it starts with
   `https://script.google.com/macros/s/`).
6. Open `site/test/config.js`, paste the URL between the quotes, commit and push.

## Good to know

- The email waitlist (shown only to people who say they would buy) is saved on the
  `Waitlist` tab, separate from the answers, so feedback stays anonymous. One row per
  email address. These are personal details: keep the sheet private and only email
  people about the launch.

- Anyone who has the web app URL can send answers to the sheet. It is visible in the
  page source, so treat the sheet as open to junk entries and delete any you spot.
- If you change `Code.gs` later, use **Deploy → Manage deployments → Edit → New version**,
  otherwise the published script stays on the old code.
- Times in the sheet use the script's time zone (Project settings in Apps Script).
- The published pages do not read the script's reply, so a script error will not show
  to the tester. If the sheet stays empty, open **Executions** in Apps Script to see why.
