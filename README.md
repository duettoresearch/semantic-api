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

**Do not use `lint.py` as a release gate.** It still passes some broken contracts: see [known gaps](#known-gaps).

No catalog is released yet, so today the command is:

```sh
uv run --locked python lint.py tests/fixtures/openapi.yaml catalog/revpar.yaml --unreleased
```

After the first release, compare with the released catalog. This also runs T7 to T9:

```sh
git show <release-tag>:catalog/revpar.yaml > released.yaml
uv run --locked python lint.py tests/fixtures/openapi.yaml catalog/revpar.yaml --released released.yaml
```

To lint another API, give its OpenAPI file (YAML or JSON) as the first argument. See [what it refuses](#what-the-linter-refuses) first. One of `--released` and `--unreleased` is required, so the comparison cannot be left out by accident.

| Exit status | Meaning |
|---|---|
| 0 | No fault found. The [known gaps](#known-gaps) are not checked |
| 1 | At least one rule is broken. Each line names the fault |
| 2 | An input or the command line cannot be used |

## Test

```sh
uv run --locked pytest
```

Each fault T1 to T9 has its own test. The test lints clean input, plants the fault, and requires that the planted fault is the only one reported.

## What the linter refuses

The linter is meant for a small subset of OpenAPI. It refuses the constructs below. It does not refuse every construct that it cannot check: see [known gaps](#known-gaps).

- An OpenAPI version other than 3.1.x.
- A `$ref` to a URL or another file. The linter never fetches or reads one. Bundle the contract into one file first.
- `$dynamicRef` and `$recursiveRef`.
- An alias of `MetricValue`. A measure must be a named property with a direct `$ref` to `#/components/schemas/MetricValue`.
- A measure that is not reached through `properties`, `items` or `allOf`, for example under `oneOf` or `additionalProperties`.
- A concept with a unit on a field that is not a `MetricValue`.
- A body with measures and no inline example, or whose examples leave out a measure.
- A file with duplicate keys, or with keys that are not text.

## What the linter proves

`lint.py` checks the contract, its examples and the catalog. It checks response bodies, and the request bodies that webhooks and callbacks send, except for the known gaps.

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

### Known gaps

These broken inputs pass with exit status 0 today:

- **B1:** a wrong measure in a response that is reached through a `discriminator` subtype.
- **B2:** a wrong measure in a response header.
- **B3:** a wrong measure in the `content` of a parameter.
- **B4:** a misspelled dataset name in `sumOverByDataset`, when linted with `--unreleased`.

Reviews found these four; there may be others. The cause is that the linter refuses known bad constructs one by one. A planned rewrite accepts a short list of constructs and locations and refuses everything else, with one test per location.

### Out of scope

The linter does not see these faults either:

- A field removed or retyped in the contract (T10).
- A live response that differs from the contract (T11).
- A changed query under unchanged text (T12). Only tests with known values find it.
- Missing revenue that the producer itself sends as `present` 0.
- A plain number field with no `x-concept`. The linter knows a measure by its `MetricValue` type. A contract at P2 with plain numbers fails the lint, because its states cannot be checked.

The catalog has no code lists for dimensions yet.
