# Integration design: plugging into an existing booking platform

This page is a design only. Nothing on it is built in this repository.

```mermaid
flowchart LR
    BP["Booking platform<br/>(owns visits)"] -->|"1 POST /campaigns"| API
    subgraph Voice agent service
        API[API] --> Q[(Job queue)]
        Q --> W["Workers<br/>LangGraph"]
        W <--> PG[("PostgreSQL<br/>state, slots, outbox")]
        W --> MG[("MongoDB<br/>transcripts, logs")]
        PG --> OB[Outbox sender]
    end
    W -->|"2 start call"| TEL["Telephony<br/>Twilio / Exotel"]
    TEL -->|"3 webhook: key, speech, status"| API
    OB -->|"4 webhook: visit.updated"| BP
    W -->|urgent case| H[Human console]
    H -->|"5 POST /cases/id/decision"| API
```

**APIs we expose**

| Endpoint | Purpose |
|---|---|
| `POST /campaigns {date}` | Start calling. Returns `202` and a `campaign_id`; the same date twice returns the same campaign |
| `GET /campaigns/{id}/schedule` | Final schedule with reasons |
| `POST /cases/{id}/decision {keep or release}` | A person's answer; resumes the paused graph |

**APIs we need from the platform:** `GET /visits?date=`, `GET /technician-slots?date=`, `GET /waiting-list`, and `PATCH /visits/{id}` with a version number, so we never overwrite a newer change.

**Webhooks**

| Direction | Event | Handling |
|---|---|---|
| Telephony to us | `call.input`, `call.status` | Check signature, store `event_id`, put on queue, reply `200` at once. The worker resumes the graph whose `thread_id` is the call |
| Us to platform | `visit.confirmed`, `visit.rescheduled`, `visit.cancelled`, `case.urgent` | Signed, with an `event_id` so the platform can ignore repeats |

**Database tables added to the current schema**

| Table | Why |
|---|---|
| `campaigns(id, date UNIQUE, status)` | One campaign per day |
| `webhook_events(event_id PRIMARY KEY, received_at)` | A repeated webhook is dropped by the primary key |
| `outbox(id, event, payload, sent_at)` | Written in the same transaction as the visit change |
| `external_ids(visit_id, platform_visit_id)` | Maps our ids to theirs |

**Failure handling**

| What fails | What happens |
|---|---|
| Telephony webhook arrives twice | Second insert into `webhook_events` fails, so it is ignored |
| Platform is down when we send an update | The row stays in `outbox`; retry with growing delays, alert after 1 hour |
| Model is down or too slow | 3 tries, then the call goes to a person. Hazard and opt-out rules still work because they do not use the model |
| Worker crashes during a call | State is in PostgreSQL after every step, so another worker continues |
| Two calls want the same slot | `UNIQUE(slot_id)` lets one win; the other customer is offered another time |
| MongoDB is down | Booking data is already safe in PostgreSQL; the log goes to `outbox` and is written later |
| No person reviews a case in time | The visit stays `on_hold`: slot kept, technician not sent; remind the supervisor |

**Privacy:** call only between 9 AM and 9 PM, check the opt-out flag before every dial, encrypt phone numbers, delete transcripts after 90 days (MongoDB TTL index).
