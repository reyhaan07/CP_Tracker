# CP Tracker

**Every problem you solve on LeetCode, Codeforces and AtCoder, logged in your own repo without you doing anything.**

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="cp-tracker/card-dark.svg">
  <img src="cp-tracker/card-light.svg" alt="My stats card: problems solved per site, best streak and submissions per day">
</picture>

It is a GitHub Action, so there is no server, no browser extension and no login. You add one file to a repo and get:

- **A log** of every solve: date, problem, link, difficulty, topics. It is a CSV, which GitHub shows as a searchable table ([mine](cp-tracker/solved.csv)).
- **A stats card** like the one above for your profile, in light and dark.
- **Rows in a Google Sheet** too, if your college or study group keeps one ([how](#fill-a-google-sheet-too)).

It has kept my own tracking sheet up to date since July 2026.

## Set it up

**1. Add this file** to any repo of yours as `.github/workflows/cp-tracker.yml`. Your profile repo (`your-name/your-name`) is a good place. Put in your usernames and delete the sites you don't use.

```yaml
name: CP Tracker

on:
  schedule:
    - cron: "17 */6 * * *" # every six hours
  workflow_dispatch: # adds a "Run workflow" button

permissions:
  contents: write # to save the log in this repo

jobs:
  track:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: reyhaan07/CP_Tracker@v1
        with:
          leetcode: your-username
          codeforces: your-handle
          atcoder: your-username
          timezone: Asia/Kolkata
```

**2. Run it once:** open the **Actions** tab, choose **CP Tracker**, press **Run workflow**. After half a minute your repo has a `cp-tracker` folder with the log and the cards.

**3. Show the card** by pasting this into that repo's README:

```html
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="cp-tracker/card-dark.svg">
  <img src="cp-tracker/card-light.svg" alt="Problems I solved on LeetCode, Codeforces and AtCoder">
</picture>
```

That's all. New solves are logged from now on.

## Options

| Input | Default | |
|---|---|---|
| `leetcode`, `codeforces`, `atcoder` | | Your username on each site. One is enough. |
| `timezone` | `UTC` | Decides which day a late-night solve belongs to. |
| `show-ratings` | `false` | Also show your contest ratings on the card. |
| `output` | `cp-tracker` | Folder for the log and the cards. |
| `commit` | `true` | `false` writes the files but leaves committing to you. |
| `google-sheet-id`, `google-sheet-tab`, `google-service-account` | | See below. |

## Fill a Google Sheet too

New solves are added below your table as

`DATE | PROGRAM TITLE | LINK | DIFFICULTY | PLATFORM | TOPIC | COUNT`

`COUNT` goes on from the last number in the sheet, and a problem whose link is already there is skipped. Existing rows are never changed.

<details>
<summary><b>Connect your sheet (about 5 minutes, once)</b></summary>

1. In the [Google Cloud console](https://console.cloud.google.com/), create a project and enable the **Google Sheets API** under *APIs & Services → Library*.
2. Under *APIs & Services → Credentials*, create a **service account**. Open it, then *Keys → Add key → JSON*. A file downloads. Treat it like a password and never commit it.
3. Open the file, copy the `client_email`, and **share your sheet** with that address as **Editor**. Forgetting this is the usual reason for a `403` error.
4. In your repo, open *Settings → Secrets and variables → Actions* and add two secrets:
   - `GOOGLE_SERVICE_ACCOUNT`: the whole content of the JSON file
   - `GOOGLE_SHEET_ID`: the part of the sheet's address between `/d/` and `/edit`
5. Add three lines below `timezone` in your workflow:

   ```yaml
             google-sheet-id: ${{ secrets.GOOGLE_SHEET_ID }}
             google-sheet-tab: Sheet1
             google-service-account: ${{ secrets.GOOGLE_SERVICE_ACCOUNT }}
   ```

The first run adds everything the log has and the sheet doesn't. If the sheet refuses the rows, for example because a range is protected, the run turns red, the log is saved anyway, and the rows are sent again next time.

</details>

## Good to know

- **LeetCode only shows your last 20 solves.** The log starts with those and grows from there. The totals and the heatmap on the card are complete from the first run. Codeforces and AtCoder give the full history.
- **Easy, Medium and Hard** are LeetCode's own labels. For Codeforces they mean a rating up to 1200, up to 1800 and above. For AtCoder it is up to 800, up to 1600 and above.
- **Your edits stay.** Fix a difficulty in `solved.csv` by hand and later runs keep it.
- **GitHub pauses scheduled workflows** after 60 days without a commit in the repo. Every solve is a commit, so this only happens after a long break. Press **Enable workflow** in the Actions tab to go on.
- **Only public data is read.** There is no password or cookie to give away.

AtCoder data comes from [AtCoder Problems](https://github.com/kenkoooo/AtCoderProblems) by [@kenkoooo](https://github.com/sponsors/kenkoooo), who runs it for the whole community.

## Contributing

CodeChef, CSES or HackerRank missing? A site is [one small file](trackers/codeforces.py) with a `fetch` function. [How it works](docs/how-it-works.md) explains the rest, and the tests run without internet:

```bash
pip install -r requirements.txt pytest
python -m pytest
```

If CP Tracker saves you some typing, a ⭐ helps others find it.

## License

[MIT](LICENSE)
