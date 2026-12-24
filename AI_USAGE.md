
# AI Usage

## Tools and scope

I used ChatGPT as a development assistant for architecture
discussions, implementation suggestions, code review,
debugging, test generation, and documentation.

It also assisted with Docker configuration, GitHub Actions,
database initialization, and deployment troubleshooting.

AI-generated suggestions were reviewed against the assignment
specification and validated through local executions, SQL
queries, automated tests, and CI workflows.

## Where AI was wrong

### Incomplete dbt price model

An early AI-generated version of `price.sql` omitted the
`discount` and `price_change` fields.

After reviewing the specification, I corrected the model
using SQL window functions to calculate price changes in
chronological order, including late-arriving observations.

### Incorrect pipeline run lifecycle

An initial AI-assisted orchestration design created the
run record during ingestion rather than at pipeline startup.

This meant that crawling or validation failures could occur
without being recorded in `scrape_runs`.

I corrected the design by creating the run at the beginning
of orchestration, propagating a single `run_id` through the
pipeline, and marking the run as successful only after all
steps had completed successfully.

## Responsibility

AI was used as a development aid, not as a substitute for
engineering judgment.

I reviewed the proposed solutions, selected the technical
approaches, and validated the system through actual
executions and inspection of the collected data.
