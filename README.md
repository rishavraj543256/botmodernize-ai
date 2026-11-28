# BotModernize AI

An independent synthetic demonstration of evidence-based modernization of Excel and VBA workflows. The migration decision is based on an independently authored reference output and a human review of discrepancies.

The public demonstration is intended to use synthetic inputs, deterministic rules, and bounded manual execution. It does not execute VBA, run arbitrary generated code, or claim compatibility with general-purpose macros. No employer data, sponsorship, or adoption is represented.

```mermaid
flowchart LR
    Source["Synthetic workbook and VBA"] --> Static["Bounded static analysis"]
    Static --> Rules["Supported rule representation"]
    Rules --> Candidate["Restricted Python transformation"]
    Golden["Independently authored reference"] --> Compare["Business-key parity"]
    Candidate --> Compare
    Compare --> Review["Human review and evidence package"]
```

## Private pilot boundaries

Use an access-controlled environment, independently approved reference outputs, encrypted storage and transport, and backups with a tested restore procedure. Keep external LLM access disabled unless explicitly approved. SSO, enterprise role mapping, private network policy, and organization-specific retention require separate implementation and verification.

## Run locally

Configure `DATABASE_URL` with a dedicated PostgreSQL database and `CORS_ORIGINS` with the frontend origin. Install `requirements-api.txt`, run `alembic upgrade head`, and start `uvicorn botmodernize.api:app`. In `frontend`, run `npm ci` and `npm run dev`. The dashboard accepts `VITE_API_URL` at build time. The API exposes Swagger at `/docs` and the database revision at `/ready`.

Create a demo session, assess the synthetic workbook, run parity with and without the deliberate calculation fault, approve the passing version, execute it, and download the migration ZIP. The API requires session ownership for project artifacts. Revalidation invalidates prior approval. ROI calculations are illustrative and distinguish active labor from elapsed processing time.

## Benchmarks

Run `python benchmark.py`. A single Windows 11 Python 3.14.3 run measured the following synthetic workloads with tracing enabled. Times exclude workbook I/O and dataset generation. No VBA runtime or AI model was used.

| Records | Python transformation | Parity comparison |
|---:|---:|---:|
| 1,000 | 0.0315 s | 0.0560 s |
| 10,000 | 0.4472 s | 0.6063 s |
| 100,000 | 3.2702 s | 7.0173 s |

All three runs had zero mismatches. See [raw measurements](benchmark-results.json).

## Scope limits

The compiler covers the two original demonstration rules. Static workbook inspection and standalone text VBA analysis do not imply formula evaluation, XLSM macro extraction, support for general VBA, or verified legacy runtime equivalence. Persistent scheduling, enterprise identity integration and local LLM inference are not implemented.
## Production demo and verification

- [Live workbench](https://botmodernize-ai-rishavraj.netlify.app/)
- [FastAPI documentation](https://botmodernize-ai.onrender.com/docs)
- [Readiness and Alembic revision](https://botmodernize-ai.onrender.com/ready)
- [Passing engineering CI](https://github.com/rishavraj543256/botmodernize-ai/actions/runs/46107688637)
- [Passing production Chromium verification](https://github.com/rishavraj543256/botmodernize-ai/actions/runs/46107708114)

The deployed API returned readiness at revision `0001_demo`. A synthetic production run verified cross-session access denial, approval and execution blocking after deliberate mismatches, clean revalidation, approval, idempotent execution, persisted read-back, and a valid evidence ZIP. Revalidation invalidated approval and blocked execution and package download until a new approval.

Chromium completed assessment, mismatch injection, clean validation, approval, execution and the ZIP download on Netlify. The workbench also passed the horizontal overflow check at 390 CSS pixels.

![Executed migration in the production workbench](docs/screenshots/execution.jpg)

[Assessment](docs/screenshots/assessment.jpg) · [Deliberate mismatch](docs/screenshots/mismatch.jpg) · [Mobile workbench](docs/screenshots/mobile.jpg)

