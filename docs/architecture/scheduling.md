# TenderLens scheduled automation

Run the APScheduler worker as a separate process. FastAPI and the worker share MongoDB. Configure both processes to use the same persistent document storage path if both handle PDFs.

| Job | Default interval | Work |
| --- | --- | --- |
| Collection | 60 minutes | Runs enabled, permitted public connectors and authorized feeds. Incremental adapters resume from the last fully successful cursor. Failed or partial runs retain the cursor so already ingested rows can be replayed safely. |
| Documents | 10 minutes | Discovers current-version document links, processes approved PDFs with bounded retries, and generates or reuses versioned extraction and classification results. |
| Recommendations | 30 minutes | Refreshes the bounded match candidate set. Evaluates newly discovered active tenders within the configured lookback and sends in-app alerts at the customer's threshold. Tenders that fail verified eligibility checks are excluded from new-match alerts. |
| Reminders | 15 minutes | Computes deadlines in IST, generates the nearest applicable reminder, and emits alerts for persisted changes to saved notices. |

Set the SCHEDULE_* variables in the environment to change intervals and per-run limits. An interval of 0 disables that repeating job. An explicit one-shot run takes a job name of collection, documents, recommendations, or reminders. The API exposes execution history at GET /api/v1/admin/automation/runs.

The current registry has zero approved unattended government connectors. Collection therefore logs no_permitted_sources. The Rajasthan access probe requires an administrator trigger. Approved PDFs and manually imported official notices can proceed through scheduled processing.

~~~mermaid
flowchart LR
    Scheduler[APScheduler worker] --> Lease[MongoDB job lease]
    Lease --> Collection[Permitted collection and incremental checkpoints]
    Lease --> Documents[PDF processing and versioned extraction]
    Lease --> Matches[Recommendation refresh]
    Lease --> Reminders[IST reminders and new versions]
    Matches --> Alerts[Owner-scoped in-app notifications]
    Reminders --> Alerts
    Lease --> History[Persistent execution history]
~~~

APScheduler coalesces invocations and limits each job to one local instance. A renewable MongoDB lease coordinates worker processes. An expired lease lets a later invocation mark the previous run abandoned and resume from its checkpoint. Collection uses a separate source lease, and PDF and insights processing retain their existing per-record claims. Notification keys prevent repeats for the same newly discovered tender, revision event or deadline and reminder threshold.

Schedules are configured at startup. The scheduler runs enabled jobs on startup and resumes regular intervals after that. It does not replay every missed interval. Document, profile and shortlist batches move through persistent cursors, so completion latency grows with backlog size. Reminder delivery requires a worker invocation during the relevant window. Past reminders are skipped, and missed thresholds can collapse into the next applicable reminder. The recommendation worker uses the configured candidate and lookback limits.

Free web hosting may sleep, restart or restrict workers. Render Free web services spin down after 15 minutes without inbound traffic. Their local filesystem is ephemeral, and persistent disks and dedicated background workers require paid compute. Run one-shot jobs from an external scheduler where the host supports it, or run an always-on worker. Use persistent storage for downloaded PDFs and MongoDB for job state and alerts. [Render Free hosting limits](https://render.com/docs/free)
