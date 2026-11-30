# Setup guide: turning on episode processing

Three one-time steps. Do them in any order; each takes a few minutes. **Never paste a key into a chat, an issue or a file in the repo.** Keys go only into GitHub's secret form (steps 1 and 2).

Repo: https://github.com/tamirgen/Signal-trader

---

## 1. Anthropic API key (`ANTHROPIC_API_KEY`) — reads the transcripts

Claude reads each transcript and extracts the signals. This is a separate account from claude.ai chat.

1. Go to https://console.anthropic.com and sign in (or create an account with your email).
2. Add credit: **Settings → Billing → Buy credits**. A $10 starting balance is plenty. Each full episode costs roughly $0.20–0.50.
3. Set a spending limit: **Settings → Limits**, set a monthly limit (for example $20) so it can never run away.
4. Create the key: **Settings → API keys → Create key**. Name it `signal-trader`.
5. **Copy the key now** (starts with `sk-ant-`). It is shown only once.
6. Add it to GitHub:
   1. Open this page (you must be signed in to GitHub as the repository owner):

      https://github.com/tamirgen/Signal-trader/settings/secrets/actions

   2. Click **New repository secret**.
   3. **Name:** `ANTHROPIC_API_KEY` (exactly, all capitals).
   4. **Secret:** paste the key. Click **Add secret**.

## 2. Deepgram key (`DEEPGRAM_API_KEY`) — converts audio to text

Most podcast feeds publish only audio, so Deepgram's speech-to-text service creates the transcript. If a feed already includes a transcript, Deepgram isn't used and costs nothing.

1. Go to https://deepgram.com and click **Sign Up** (free; new accounts get starter credit, so you can test before paying).
2. After signing in, open your project and go to **API Keys → Create a New API Key**.
3. Name it `signal-trader`, set permissions to **Member** (the default is fine), and click **Create Key**.
4. **Copy the key now.** It is shown only once.
5. Add it to GitHub the same way as step 1: **New repository secret**, **Name:** `DEEPGRAM_API_KEY`, paste the key, **Add secret**.

Cost: roughly $0.50 per two-hour episode (check Deepgram's pricing page for the current rate).

## 3. Turn on the dashboard (GitHub Pages)

1. Open this page (signed in as the owner):

   https://github.com/tamirgen/Signal-trader/settings/pages

2. Under **Build and deployment**, find **Source** and choose **GitHub Actions** from the dropdown. It saves automatically.
3. Next time the daily job runs, the dashboard appears at **https://tamirgen.github.io/Signal-trader/**.

The repo is public, so the dashboard is public: it shows paper positions, P&L and signals, never keys. To keep it private, make the repo private (Settings → General → Danger Zone → Change visibility); Pages on private repos requires a paid GitHub plan.

---

## 4. Test it

1. Open this page:

   https://github.com/tamirgen/Signal-trader/actions/workflows/daily.yml

2. Click **Run workflow** (grey button, right side), then the green **Run workflow** in the dropdown.
3. Wait 2–10 minutes (episodes take longer to transcribe), then click the run to open it.
4. Check the results:
   - **Summary page** (scroll down on the run page): today's "what and why" report with the sources checked, new episodes, signals found, trades and any problems.
   - **Dashboard:** the `pages` job shows a link once Pages is enabled.
   - **Repo:** a commit named "Daily update <date>" adds the new signals and `activity/<date>.md`.

Episodes older than 4 days are ignored, so the first test run may find nothing new for some shows. That is normal.

## What each message in the report means

| Message | What to do |
|---|---|
| `ANTHROPIC_API_KEY is not set` | Step 1 is missing or the secret name is misspelled. |
| `feed has no transcript and DEEPGRAM_API_KEY is not set` | Do step 2. The episode is retried on the next run. |
| `401` / `authentication_error` | The key is wrong or was regenerated. Create a new one and replace the secret. |
| `credit balance is too low` | Add credit in the Anthropic console (step 1.2). |
| `skipped: too short` | A clip, not a full episode. Ignored on purpose. |
| `feed not found` | Set `feed_url` for that show in `sources.yaml`. |

## Changing or removing a key later

On the secrets page, click the pencil icon next to a secret to replace its value (you can't view the old one), or the trash icon to delete it. Replacing a key takes effect on the next run.

## Optional: adding anything that isn't a podcast

Earnings calls, filings and letters have no feed. Save the transcript as a `.txt` or `.pdf` and upload it to the `inbox/` folder in the repo (**Add file → Upload files** on GitHub). The next daily run processes it and moves it to `inbox/processed/`. See `inbox/README.md` for the optional header lines (name, date, source).

---

## 5. Start the daily run on time (recommended; optional but it fixes the late-start problem)

GitHub's own scheduler has been starting our runs 7 to 9 hours late, which pushes every order to the next day's open. A free outside scheduler can call GitHub at exact times instead. The risk to understand: you give that service a **token** that can start workflows in this one repo, so keep it narrow.

**A. Create the token** (GitHub, profile menu, Settings, Developer settings, Personal access tokens, **Fine-grained tokens**, Generate new token)
1. Name: `signal-trader-scheduler`. Expiration: 90 days (put a reminder in your calendar; when it expires, make a new one and replace it below).
2. Repository access: **Only select repositories**, choose `Signal-trader`.
3. Permissions, Repository permissions: **Actions: Read and write**. Leave everything else at "No access" (Metadata read-only is added automatically).
4. Generate, then **copy the token now**; GitHub shows it once.

**B. Create the schedule at cron-job.org** (free account; turn on its two-factor login)
Create two cron jobs with these settings (identical except the time):
- **URL:** `https://api.github.com/repos/tamirgen/Signal-trader/actions/workflows/daily.yml/dispatches`
- **Request method:** POST
- **Request body:** `{"ref":"main"}`
- **Headers:** `Authorization: Bearer <your token>`, `Accept: application/vnd.github+json`, `X-GitHub-Api-Version: 2022-11-28`, `Content-Type: application/json`
- **Schedule:** Monday to Friday, time zone **America/New_York**, one job at **09:35** and one at **15:07**.
- Success looks like HTTP status **204**. Turn on failure notifications to your email.

**C. Test:** run one job manually from cron-job.org, then open the repo's Actions tab: a new `daily` run should start within seconds. (On a weekend or holiday the run just fetches episodes and does not trade.)

**Optional third job, for fresher prices in the phone app:** a job with the same settings but the URL
`https://api.github.com/repos/tamirgen/Signal-trader/actions/workflows/refresh.yml/dispatches`, Monday to Friday, every 15 minutes between 09:30 and 16:00 America/New_York. This replaces GitHub's own 15-minute schedule, which may also run late. (The phone app's Refresh button can only show what has been published, so this is what keeps the prices current.)

Never paste the token into a chat. If it leaks, delete it in GitHub and make a new one.

---

## 6. Phone notifications (about 5 minutes)

You get a push message on your phone when **orders are actually placed** (buys or sells) and when **a daily run fails**.
Nothing else: runs that do nothing stay silent, so a buzz always means something happened.

1. **Install the free "ntfy" app** (App Store for iPhone, Google Play for Android). Allow notifications when asked.
2. **Make up a long random topic name**, 20 to 40 letters and digits, for example from your password manager. It is the only password on the free service, so don't reuse a word you'd guess and don't share it. Never put it in the repo or in a chat with others.
3. In the app tap **+** (Subscribe to topic), type that name, keep the default server (ntfy.sh), and subscribe.
4. In GitHub, open this page (signed in as the owner):

   https://github.com/tamirgen/Signal-trader/settings/secrets/actions

   Click **New repository secret**, name it **`NTFY_TOPIC`**, paste the same topic name, and save.
5. **Test it:** Actions tab, **notify-test**, **Run workflow**. Within seconds your phone should show "Signal Trader test". If not: check the topic matches exactly in both places and notifications are allowed for the app.

What a real alert looks like: "Signal Trader: 2 buy orders placed" with lines such as "BUY SMH $500" and a link that opens the phone app.
If you ever want to stop it, delete the `NTFY_TOPIC` secret. If you think the topic leaked, make a new one and replace both.

---

## If a GitHub link does not open

- **Pages under Settings need you to be signed in as the repository owner** (`tamirgen`). Signed out or on another account, GitHub shows "404 Not Found". Sign in first, then open the link again.
- If a link ends with a full stop or comma when you paste it, delete that last character.
- Without links: go to github.com, click your profile picture, **Your repositories**, **Signal-trader**. Then:
  **Settings** tab, then **Secrets and variables**, then **Actions** (for secrets and variables), or **Pages** (for the dashboard); the **Actions** tab (to run a workflow).

