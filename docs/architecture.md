# Architecture

From the outside to the inside, in the levels of the [C4 model](https://c4model.com). A change that makes one of these diagrams wrong also changes the diagram, in the same pull request.

## 1. Context

```mermaid
flowchart LR
    sso["ARTA.SSO"] -->|each new account| alerts["ARTA.Alerts<br/><i>FastAPI, this repository</i>"]
    backoffice["ARTA.Backoffice"] -->|when to send| alerts
    alerts -->|requests and errors| vercel["Vercel"]
    vercel -->|every 15 minutes| alerts
    alerts --> database[("PostgreSQL<br/><i>only of this one</i>")]
    alerts -->|report| notifications["ARTA.Notifications"]
    notifications -->|email| owner(["Who takes care<br/>of the platform"])
```

If this stops, people still create accounts and use the apps. Only the emails wait.

## 2. Components

```mermaid
flowchart TD
    request(["Request"]) --> protection["protection<br/><i>size and headers</i>"]
    protection --> access["access, rate_limits<br/><i>who has this key</i>"]
    access --> entrypoints["entrypoints/alerts"]
    entrypoints --> rules["rules<br/><i>what the backoffice chose</i>"]
    entrypoints --> signups["signups<br/><i>who is due</i>"]
    entrypoints --> spikes["spikes<br/><i>is it above the usual?</i>"]
    spikes --> metrics["vercel<br/><i>the last 15 minutes</i>"]
    signups --> writer["writer, languages<br/><i>what the email says</i>"]
    spikes --> writer
    writer --> mail["mail<br/><i>the only part that knows ARTA.Notifications</i>"]
    rules --> database[("PostgreSQL")]
    signups --> database
    spikes --> database
    mail --> database
```

## 3. A check

It is made to be asked for every 15 minutes, but no schedule is set yet, so nothing asks for it.

```mermaid
sequenceDiagram
    participant SSO as ARTA.SSO
    participant Alerts as ARTA.Alerts
    participant Database as PostgreSQL
    participant Vercel
    participant Notifications as ARTA.Notifications
    SSO->>Alerts: a new account
    Alerts->>Database: its number, and what the email will say
    loop every 15 minutes
        Vercel->>Alerts: check
        Alerts->>Database: which accounts are due?
        Alerts->>Notifications: one email, or one for each batch
        Alerts->>Database: deletes what was said about them
        Alerts->>Vercel: requests and errors of each project
        Alerts->>Database: remembers them for 7 days
        opt much more than usual, or many errors
            Alerts->>Notifications: a spike, once in some hours
        end
    end
```

- Who signs up never waits for an email.
- Each email has a key, such as `signups:21-30`. ARTA.Notifications never sends the same one twice, so it is safe to ask again.
- When it isn't known if an email went out, it counts as sent. Otherwise the next ones would wait behind it forever.
- 15 minutes let the database sleep between checks, which keeps it in the free plan.

## 4. Data

| Table | What is there | Until when |
|---|---|---|
| `alert_settings` | each change of the rules, and who made it. The last one is in use | always |
| `signups` | the app, the id and the number of each account, and what the email will say | the last part, until the email goes out |
| `checks`, `traffic` | requests and errors of each project in each check, or why they couldn't be read | 7 days |
| `spikes` | which project was already told, to not repeat it | always |
| `deliveries` | when each email went out, or why it didn't | 30 days |

The numbers of the accounts are given one at a time, also with many instances, by a lock in the database.

## 5. From a change to production

```mermaid
flowchart LR
    feature["feature/*"] -->|pull request, tests and scans| dev
    dev --> release["release/x.y.z"]
    release -->|pull request| main
    main --> vercel["Vercel, in São Paulo"]
    main --> tag["tag and release on GitHub"]
```
