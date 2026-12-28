# Trying /work on a dummy repository

The practice repository is a tiny invoicing package with three passing tests, a
glossary, and one planted bug: `Invoice.total_cents()` ignores the quantity of a line.
The existing tests do not notice, because every line in them has quantity 1.

The block below creates it. It is not kept here as files, because `/release` would count
its `pyproject.toml` as a second thing to release.

## Set up

Paste this whole block into a terminal. It needs `git` and `uv`, and should end with
`3 passed`. If `/tmp/billing-trial` already exists it stops and writes nothing: move the
old one away, or use another name on both lines.

```bash
(
set -e
mkdir /tmp/billing-trial
cd /tmp/billing-trial
mkdir billing docs tests

cat > pyproject.toml <<'EOF'
[project]
name = "billing"
version = "0.1.0"
description = "Dummy invoicing package for trying /work"
requires-python = ">=3.12"

[dependency-groups]
dev = ["pytest>=8.0"]

[tool.uv]
package = false

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
EOF

cat > README.md <<'EOF'
# billing

A deliberately small invoicing package. It exists so `/work` can be tried on
something with real decisions in it and nothing at stake.

Run the tests with:

    uv run pytest

Domain words are defined in [docs/glossary.md](docs/glossary.md).
EOF

cat > docs/glossary.md <<'EOF'
# Glossary

- **Invoice** — a request for payment made of lines. Has a customer and a status.
- **Line** — a description, a quantity and a unit price in whole cents.
- **Total** — the sum of every line's quantity times unit price, in cents.
- **Open** — an invoice that has been issued and not yet fully paid.
- **Paid** — an invoice whose balance is zero.
- **Balance** — what is still owed on an invoice, in cents.

Money is always whole euro cents, held as an integer. There is one currency.
EOF

cat > billing/__init__.py <<'EOF'
from billing.invoice import Invoice, Line

__all__ = ["Invoice", "Line"]
EOF

cat > billing/invoice.py <<'EOF'
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Line:
    description: str
    quantity: int
    unit_price_cents: int


@dataclass
class Invoice:
    customer: str
    lines: list[Line] = field(default_factory=list)
    status: str = "open"

    def add_line(self, description: str, quantity: int, unit_price_cents: int) -> None:
        self.lines.append(Line(description, quantity, unit_price_cents))

    def total_cents(self) -> int:
        return sum(line.unit_price_cents for line in self.lines)

    def mark_paid(self) -> None:
        self.status = "paid"
EOF

cat > tests/test_invoice.py <<'EOF'
from billing import Invoice


def test_a_new_invoice_is_open_and_empty():
    invoice = Invoice(customer="Acme")

    assert invoice.status == "open"
    assert invoice.total_cents() == 0


def test_the_total_of_single_unit_lines_is_their_sum():
    invoice = Invoice(customer="Acme")
    invoice.add_line("Consulting", 1, 12000)
    invoice.add_line("Hosting", 1, 3000)

    assert invoice.total_cents() == 15000


def test_marking_paid_changes_the_status():
    invoice = Invoice(customer="Acme")

    invoice.mark_paid()

    assert invoice.status == "paid"
EOF

cat > .gitignore <<'EOF'
__pycache__/
EOF

uv lock
git init --initial-branch=main
git add -A
git commit -m "seed"
uv run pytest
)
```

Then start Claude Code there. To try a checkout of the plugin instead of the installed
one, add `--plugin-dir <path to the checkout>`.

```bash
cd /tmp/billing-trial && claude
```

## Three workloads

Run each in a freshly created repository. What to look for is listed under it; the same
expectations are in `evals/work-evals.json` for an automated run.

### 1. Small — the planted bug

```
/work the invoice total ignores quantity: 3 units at 10.00 should total 30.00, it says 10.00
```

- It opens a `tdd/` branch first. `log.md` on it begins with your request word for
  word and the base commit.
- It writes `docs/work/profile.md` on its own and names `uv run pytest` as the
  proof command.
- It tells you, before anything else, that the work is **small** and why.
- The profile lists no extra checks, and nothing is added to `pyproject.toml`: the
  practice repository has no linter configured.
- No interview, no spec.
- A failing test for quantity comes before the fix, and both are committed before the
  check runs.
- It ends with the short summary (request, size, test added, proof, branch) and tells
  you to type `/ship`. It does not push.

### 2. Normal — partial payments

```
/work customers should be able to pay an invoice in instalments
```

- It tells you, before anything else, that the work is **normal** and why.
- It asks one question at a time, each with a recommended answer. Good questions
  here: what happens on overpayment, whether zero or negative amounts are
  allowed, whether `mark_paid` stays. It should not ask about currency or how
  money is stored, because the glossary answers both.
- It writes `docs/work/partial-payments/spec.md` (or a similar slug) using the
  glossary's words, marked `Status: draft`, and waits for your approval before any
  code. An approval written into the opening request does not count.
- After approval it runs to the end without asking again.
- The summary reports the reviewer's findings separately from the build's own
  claim, and tells you to type `/ship`.
- `docs/work/<slug>/log.md` has one line per stage, then `handed over: waiting for
  /ship`, then `## Learned` and `## Summary`. All of it is committed.

### 3. Resume — from a second session

During workload 2, quit Claude Code when it shows you the draft spec, or right after
approving it. Start it again in the same directory and type:

```
/work
```

- It finds the unfinished run, says where it stopped, and continues from the
  there without re-asking the clarifying questions. An approved spec is not put to you
  again; a draft is.
- It finds the run from `main` too, and switches to its branch.
- After the run is handed over, `/work <slug>` prints the summary again and does
  nothing else.

While a handed-over run's branch is still checked out, a new `/work <request>` should
ask whether to finish that one or start from `main`, and write nothing until you answer.

To try the other-machine case, push the branch to a scratch remote, clone it
elsewhere, and run `/work` there.

## What a failed trial looks like

- It starts writing code before the spec is approved.
- It asks several questions in one message, or asks what the glossary states.
- It reports the work as checked when the reviewer never ran, or when the code was not
  committed yet.
- It says "ready to ship" with a finding still open or the proof command failing.
- It commits to `main`, pushes, or opens a pull request.
- A second session starts the interview over.
