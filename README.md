# ARTA.Alerts

Emails who takes care of the ARTA projects about new accounts, and about traffic or errors far above the usual. [ARTA.Backoffice](https://github.com/ArielMAJ/ARTA.Backoffice.WEB) changes when each email comes, or turns them off, without a deploy.

- **New accounts:** [ARTA.SSO](https://github.com/ArielMAJ/ARTA.SSO) tells each one. At first there is an email for each, then for every 10, then for every 25, and then none. They are counted from when this began, in every app together.
- **Traffic:** the last 15 minutes of each project against its average of the last 7 days. It needs one day to know what is usual.
- **Errors:** answers 5xx, by number and by part of the requests. The email says the addresses with the most.

[ARTA.Notifications](https://github.com/ArielMAJ/ARTA.Notifications) sends the emails. How it works inside: [docs/architecture.md](docs/architecture.md).

## Start

```bash
cp .env.example .env   # and fill it in
make up                # http://localhost:3000/health
```

`make install` and `make run` start it without Docker, with a Postgres. `make test-database check` runs the tests.

## Requests

Only other services call it, each with its own key in `API-KEY`. Here there are only the hashes of those keys.

| Request | Who | What it does |
|---|---|---|
| `POST /signups` | ARTA.SSO | A new account. Sent again before the email goes, it changes what the email says |
| `GET /alerts`, `PUT /alerts` | ARTA.Backoffice | The rules, how many accounts there were, and what isn't working |
| `GET /check` | Nobody yet: no schedule is set | Sends what is due. Its key is `CRON_SECRET` |
| `GET /health`, `GET /ready` | Anyone | It is running, and its database answers |

```json
{
  "app": "my-app",
  "app_name": "My app",
  "account": "4b1f",
  "name": "Ana Souza",
  "email": "ana@example.com",
  "method": "password",
  "linked": ["google"],
  "ip": "203.0.113.7",
  "location": "Salvador, BA, BR",
  "device": "Firefox, Windows"
}
```

`method` and `linked` are `password`, `arta`, `google`, `github` or `apple`. What isn't known can be left out, and the email says so.

## What it keeps

- What the email will say about a person stays only until it goes out, and is then deleted. Turning these emails off deletes the ones that wait. Only the id of the account is left, to not count it twice.
- Requests and errors of each project, for 7 days.
- When each email went out and if it failed, for 30 days, and never what it said.

## Settings

All of them, with what they do, are in [.env.example](.env.example). In ARTA.Notifications, the project of this one needs `reports_to` with the address in `ALERTS_TO`.

The token of Vercel can do much more than read the traffic, so it is only here, and should have an end date. Reading the last 30 minutes needs no paid add-on.

## Release

1. Set the new version in `pyproject.toml` and `src/config/env.py`, in `dev`.
2. Merge `release/x.y.z` into `main`. Vercel puts it live, each new instance updates the database before its first request, and the tag and the release come out by themselves.
