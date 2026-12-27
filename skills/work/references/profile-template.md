# How /work runs in this repository

Written by `/work` on its first run here and yours to edit. Every later run reads
it. `unknown` means it could not be detected: fill it in or leave it.

## Stack

- Language and version: <python 3.14 | typescript 5 | java 21 | unknown>
- Test framework: <pytest | vitest | junit5 | unknown>
- Package or build tool: <uv | npm | gradle | unknown>

## Proof command

The one command whose exit code says the work is green.

    <uv run pytest | npm test | ./gradlew check | unknown>

## Where things are written down

- Glossary or domain language: <path | none>
- Decision records: <path | none>
- Existing specs or plans: <path | none>
- Issue tracker: <GitHub Issues | none>

## Approvals

- Spec approval for normal work: <always | not needed>
- Spec approval for large work: always
- Shipping: always, by typing `/ship`. This line cannot be changed.

## Extra checks

Commands run after the build, beside the spec review. One per line, or none. Only
tools already configured in this repository.

    <uv run ruff check . | npm run lint | none>

## House rules

Constraints every spec here inherits. One per line, or none.

- <e.g. no new runtime dependencies without asking>
