# Bengaluru Jatre Ticket Watcher

Automated BookMyShow ticket watcher running every 5 minutes on GitHub Actions, sending instant push notifications via [ntfy.sh](https://ntfy.sh).

- **Target Event:** Bengaluru Jatre Grand Finale Concert (Sunidhi Chauhan & Sanjith Hegde)
- **URL:** `https://in.bookmyshow.com/events/bengaluru-jatre-grand-finale-concert/et5s4zc8ye`

## 1. Set Up ntfy on Your Phone

1. Install the **ntfy** app on Android (Google Play / F-Droid) or iOS (App Store).
2. Open the app, tap **+** (Subscribe to topic), and enter a hard-to-guess topic name (for example: `bms-jatre-alert-9x4k2`).
3. Keep note of this exact topic name — you will add it as a GitHub Secret below.

## 2. Push This Project to GitHub

Open a terminal inside this project folder and run:

```bash
git init
git add .
git commit -m "Add BookMyShow ticket watcher"
git branch -M main
```

Create a new repository on GitHub (private or public; **private** is recommended so nobody else sees your workflow runs), then push:

```bash
git remote add origin https://github.com/<YOUR_USERNAME>/<YOUR_REPO>.git
git push -u origin main
```

## 3. Add the `NTFY_TOPIC` Secret

1. Open your repository on GitHub.
2. Go to **Settings** -> **Secrets and variables** -> **Actions**.
3. Click **New repository secret**.
4. Set **Name** to `NTFY_TOPIC`.
5. Set **Secret** to your ntfy topic name (e.g. `bms-jatre-alert-9x4k2`).
6. Click **Add secret**.

## 4. Trigger a Manual Test Alert

1. In your GitHub repository, open the **Actions** tab.
2. Select **BookMyShow Ticket Watcher** in the left sidebar.
3. Click **Run workflow** -> check **Send a test ntfy.sh alert immediately** (`test_alert: true`) -> click **Run workflow**.
4. Within ~30 seconds you should receive an urgent push notification on your phone. Tapping it opens the BookMyShow event page.

> **Note:** GitHub Actions scheduled workflows (`*/5 * * * *`) can occasionally be delayed by a few minutes during peak load, and GitHub may pause schedules on inactive repos after 60 days.
