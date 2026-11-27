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
