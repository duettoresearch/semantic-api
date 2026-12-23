# semantic-api

Rules, a concept catalog and a linter for APIs whose responses explain their own numbers. The first slice covers RevPAR and its parts. All fixtures are synthetic.

| File | Content |
|---|---|
| [docs/profile.md](docs/profile.md) | The rules: levels P0 to P4, binding, semantics, states, compatibility |
| [catalog/revpar.yaml](catalog/revpar.yaml) | The concepts |
| [lint.py](lint.py) | The linter |
| [tests/fixtures/openapi.yaml](tests/fixtures/openapi.yaml) | A clean example contract |
| [docs/assessment.md](docs/assessment.md) | Research behind the profile |

## Install

Needs [uv](https://docs.astral.sh/uv/) and Python 3.12 or later. Direct dependencies are pinned in `pyproject.toml`, all others in `uv.lock`.

```sh
uv sync --locked
```

## Lint

No catalog is released yet, so today the command is:

```sh
uv run --locked python lint.py tests/fixtures/openapi.yaml catalog/revpar.yaml --unreleased
```

After the first release, compare with the released catalog. This also runs T7 to T9:

```sh
git show <release-tag>:catalog/revpar.yaml > released.yaml
uv run --locked python lint.py tests/fixtures/openapi.yaml catalog/revpar.yaml --released released.yaml
```

To lint another API, give its OpenAPI file (YAML or JSON) as the first argument. Bundle it into one file first: the linter never fetches a URL or reads a file named by a `$ref`, and fails on such a reference. One of `--released` and `--unreleased` is required, so the comparison cannot be left out by accident.

| Exit status | Meaning |
|---|---|
| 0 | Clean |
| 1 | At least one rule is broken. Each line names the fault |
| 2 | An input or the command line cannot be used |

## Test

```sh
uv run --locked pytest
```

Each fault T1 to T9 has its own test. The test lints clean input, plants the fault, and requires that the planted fault is the only one reported.

## What the linter proves

`lint.py` checks the contract, its examples and the catalog. It checks every response, and the requests that webhooks and callbacks send.

| Fault | Checked rule |
|---|---|
| T1 | An operation sends a definition that differs from the catalog |
| T2 | A ratio does not recompute from its parts |
| T3 | The state of a ratio does not follow its parts |
| T4 | State and value disagree |
| T5 | One field name means two concepts |
| T6 | A measure has no known concept |
| T7 | A released concept is removed |
| T8 | Unit, aggregation or qualifiers change under the same id |
| T9 | Another attribute changes without a new revision |

It does not see these faults:

- A field removed or retyped in the contract (T10).
- A live response that differs from the contract (T11).
- A changed query under unchanged text (T12). Only tests with known values find it.
- Missing revenue that the producer itself sends as `present` 0.
- A plain number field with no `x-concept`. The linter knows a measure by its `MetricValue` type. A contract at P2 with plain numbers fails the lint, because its states cannot be checked.

The catalog has no code lists for dimensions yet.
