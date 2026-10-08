<p align="center">
  <img src="extension/public/icons/icon-128.png" width="72" height="72" alt="" />
</p>

<h1 align="center">Cronobit</h1>

<p align="center">
  Track your time per task from Chrome and send it to Jira as worklogs.<br />
  Self-hosted, open source and built for software teams.
</p>

<p align="center">
  <a href="README.md">Español</a> ·
  <a href="docs/despliegue.md">Deployment (es)</a> ·
  <a href="docs/jira.md">Jira (es)</a> ·
  <a href="CHANGELOG.md">Changelog</a> ·
  <a href="CONTRIBUTING.md">Contributing</a>
</p>

<p align="center">
  <a href="https://github.com/kewingJ/cronobit/actions/workflows/ci.yml"><img src="https://github.com/kewingJ/cronobit/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-3A3DAF" alt="MIT license" /></a>
</p>

---

<p align="center">
  <img src="docs/img/extension.png" width="840" alt="Extension popup and side panel with a running timer and today's entries" />
</p>

## What it is

Cronobit is a Toggl Track-style time tracker that lives **next to Jira**. You start the timer with one click from the issue you are working on and stop it when you switch tasks. At the end of the day you review what you tracked and send it to Jira as worklogs.

It runs on **your own server** with Docker. Your data stays on your infrastructure, and Jira credentials never leave the backend.

## Features

**Chrome extension**
- A **Start** button inside every Jira issue and in the popup: one big action to start and stop.
- The time is always in sight: in the toolbar icon, the popup, the side panel and the issue itself.
- **Works offline:** whatever you track is saved and sent when the connection is back.

**Jira Cloud**
- Each person connects their own account, so worklogs are logged under their name.
- The issues assigned to you are imported as tasks.
- **Review and send:** before anything is sent, you adjust each worklog's comment. If you edit or delete an entry that was already sent, its Jira worklog is updated or deleted, never duplicated.
- Move the issue to another status (In progress, In review…) without leaving Cronobit.

**Web**
- Your week, where you can also add entries by hand.
- Reports by project, task, person, tag or day, with a chart and CSV export.
- Team management: roles and invitation links.

**Everywhere**
- Spanish and English, light and dark themes, keyboard accessible.

<p align="center">
  <img src="docs/img/reportes.png" width="840" alt="Weekly report in the web app: total, hours-per-day chart and a table by project" />
</p>

## Install in 3 steps

You need [Docker](https://docs.docker.com/get-docker/) (Docker Desktop on Windows and macOS). Node and Python are not required.

**1. Server.** Get the code and run the installer:

```bash
git clone https://github.com/kewingJ/cronobit.git
cd cronobit
./scripts/setup.sh            # Linux / macOS
# Windows: powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
```

The script:
- asks how the server will be used (only on your computer, in the office, across homes with Tailscale, or on a VPS with a domain);
- generates the secrets and starts the services;
- builds the extension into `dist-extension/`;
- creates the administrator.

**2. Extension** (once per computer). Open `chrome://extensions`, turn on **Developer mode**, click **Load unpacked** and choose the `dist-extension` folder. You can also unzip the file from the [latest release](https://github.com/kewingJ/cronobit/releases/latest) and load that folder.

**3. Connect.** In the extension's welcome page, type the server URL the script printed and sign in. To connect Jira, go to Options → Jira and use your API token.

To invite your team, open the web app (same URL), go to **Team → Invite** and share the link.

## Deployment modes

Every mode runs the same code; only `.env` changes.

| Mode | For | Typical URL |
|---|---|---|
| `local` | Trying it on your computer | `http://localhost` |
| `lan` | A team in the same office | `http://192.168.1.50` |
| `tailscale` | A team working from different homes | `http://100.x.y.z` |
| `vps` | A server on the internet, with automatic HTTPS | `https://cronobit.your-domain.com` |

## FAQ

**Does Docker install the Chrome extension?**
No. Chrome does not let other programs install extensions. You load it by hand once per computer (step 2). It will be on the Chrome Web Store later.

**Do I need Jira?**
No. You can track time against tasks created by hand and use the reports. Jira is optional, and each person decides whether to connect their account.

**Where is my data stored?**
On the server you install (PostgreSQL). Cronobit sends nothing to third parties and has no telemetry. See [docs/privacidad.md](docs/privacidad.md) (Spanish).

**What if the server is down or I'm offline?**
The extension keeps tracking and stores your changes. When the connection is back, they are sent in order, without duplicates.

**Does it work with Jira Server / Data Center?**
Not yet. Version 0.1 supports Jira Cloud (`*.atlassian.net`) with an API token.

**Edge or Firefox?**
Only Chrome is tested for now. Edge and Firefox are on the roadmap.

## Roadmap

- **v1:**
  - Jira OAuth;
  - reminders, idle detection, Pomodoro and keyboard shortcuts;
  - timesheet approval;
  - clients, rates and billable amounts;
  - real-time updates and scheduled email reports;
  - Edge and Firefox;
  - Chrome Web Store.
- **Later:**
  - a Jira app that needs no extension (Forge);
  - GitHub, GitLab and Linear;
  - calendar;
  - desktop and mobile apps.

## Development

```bash
make install   # dependencies (pnpm + uv)
make dev       # database, API and worker with reload
make test      # backend and frontend tests
make e2e       # end-to-end tests (Playwright) on a separate stack
```

See [CONTRIBUTING.md](CONTRIBUTING.md) to propose changes.

## Author

Created and maintained by **[@kewingJ](https://github.com/kewingJ)**. Contributions are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE) © 2026 kewingJ. You are free to use, modify and host it.
