# Semantic API interoperability profile for AI applications

**Draft 0.1** · [Prior art and scope](docs/briefs/2026-12-25-semantic-api-prior-art.md) · [Cross-operation example](tests/test_rollup.py)

Duetto’s profile gives agents, web clients and scripts a way to check whether two API operations mean the same thing by a metric. It combines OpenAPI 3.1 and JSON Schema with a concept catalog and executable conformance tests. The first example uses synthetic hotel revenue per available room (RevPAR).

A summary can divide revenue by capacity correctly and still disagree with the daily results. [Run the reconciliation test](tests/test_rollup.py) to see how a client can catch that discrepancy. The [profile](docs/profile.md) specifies when the comparison is valid.

| File | Content |
|---|---|
| [docs/profile.md](docs/profile.md) | The rules: levels P0 to P4, binding, semantics, states, compatibility |
| [catalog/revpar.yaml](catalog/revpar.yaml) | The concepts |
| [lint.py](lint.py) | The linter command. Its parts are in [linter/](linter) |
| [tests/fixtures/openapi.yaml](tests/fixtures/openapi.yaml) | A clean example contract |
| [docs/assessment.md](docs/assessment.md) | Research behind the profile |

## Install

Needs [uv](https://docs.astral.sh/uv/) and Python 3.12 or later. Direct dependencies are pinned in `pyproject.toml`, all others in `uv.lock`.

```sh
uv sync --locked
```

## Lint

`lint.py` may be used as a release gate for what it [proves](#what-the-linter-proves). It does not check the [known gaps](#known-gaps).

No catalog is released yet, so today the command is:

```sh
uv run --locked python lint.py tests/fixtures/openapi.yaml catalog/revpar.yaml --unreleased
```

The catalog must have a `datasets` list. A released catalog may be older than that list.

After the first release, compare with the released catalog. This also runs T7 to T9:

```sh
git show <release-tag>:catalog/revpar.yaml > released.yaml
uv run --locked python lint.py tests/fixtures/openapi.yaml catalog/revpar.yaml --released released.yaml
```

To lint another API, give its OpenAPI file (YAML or JSON) as the first argument. See [what it accepts](#what-the-linter-accepts) first. One of `--released` and `--unreleased` is required, so the comparison cannot be left out by accident.

| Exit status | Meaning |
|---|---|
| 0 | No fault found. The [known gaps](#known-gaps) are not checked |
| 1 | At least one rule is broken. Each line names the fault |
| 2 | An input or the command line cannot be used, or the contract uses something that is not accepted |

## Test

```sh
uv run --locked pytest
```

Each fault T1 to T9 has its own test. The test lints clean input, plants the fault, and requires that the planted fault is the only one reported.

The catalog check also rejects invalid group parents, replacement across kinds and cycles in each relationship. Run `uv run --locked pytest tests/test_concept_links.py tests/test_rollup.py` for focused checks. The R1 comparison is a separate synthetic test. The CLI checks each example independently.

## What the linter accepts

The linter accepts a listed set of OpenAPI keywords and locations, and refuses everything else. [linter/accepted.py](linter/accepted.py) is the full list, for every object from the document root down. In short:

- OpenAPI 3.1.x, with the 2020-12 schema dialect.
- `paths` and `webhooks`, with their operations, parameters, request bodies, responses, headers and callbacks.
- `components`: `schemas`, `responses`, `parameters`, `requestBodies`, `headers` and `securitySchemes`.
- In a schema: `properties`, `items`, `allOf`, `oneOf`, `additionalProperties`, `$ref`, `x-concept`, `type`, `required`, `enum`, `const`, the usual limits such as `minimum` and `pattern`, and descriptions and examples.
- `x-` keys directly under `paths` and `responses`, when the value is text, a number, true, false or null.

A measure may stand only in a body: a response, a request, a webhook or a callback, inline or in a component. It must be a named property with a direct `$ref` to `#/components/schemas/MetricValue`, reached through `properties`, `items` or `allOf`.

### The accepted MetricValue

A contract with measures must define `MetricValue` in this form, which follows section 6 of the [profile](docs/profile.md). Only `title` and `description` may be added or changed. The order of the names in `required`, `type` and `enum`, and of the two `oneOf` branches, must stay.

```yaml
MetricValue:
  type: object
  required: [state, value]
  properties:
    state: {type: string, enum: [present, not_captured, not_applicable, unavailable]}
    value: {type: [number, "null"]}
    reason: {type: string}
  oneOf:
    - properties: {state: {const: present}, value: {type: number}}
    - properties: {state: {enum: [not_captured, not_applicable, unavailable]}, value: {type: "null"}}
```

## What the linter refuses

These end with exit status 2. Each line names the keyword, name or `$ref`, and its path in the document:

- Any keyword or location that is not on the list. Examples: `discriminator`, `anyOf`, `not`, `patternProperties`, `$defs`, `links`, `encoding`, `components/examples`, `components/pathItems`, the `content` of a parameter or header, and other `x-` keys.
- A `$ref` to a URL or another file. The linter never fetches or reads one. Bundle the contract into one file first.
- `$dynamicRef` and `$recursiveRef`.
- A `$ref` that does not name an accepted schema, or a component of the right section. A component that is only a `$ref`, unless it is a schema.
- A schema that refers to itself, directly or through others, and holds a measure. A schema that refers to itself without a measure is accepted.
- A body without a schema.
- Any property in `MetricValue` other than `state`, `value` and `reason`.
- A file with duplicate keys, or with keys that are not text. This holds inside YAML merge keys (`<<`) too.

These end with exit status 1:

- A measure in a parameter or a header.
- A measure under `oneOf` or `additionalProperties`, or an alias of `MetricValue`.
- A schema that copies the `state` and `value` of `MetricValue`.
- A concept with a unit on a field that is not a `MetricValue`.
- `example`, `examples`, `default`, `enum` or `const` in a schema that holds a measure. Put the example in the body.
- An example with a `state` and a `value` at a place where the schema declares no measure field.
- A body with measures and no inline example, or whose examples leave out a measure field. Each field counts by its place, so one shown field does not stand for another with the same concept. An empty list shows nothing.
- A schema keyword with a value that JSON Schema does not allow, in any schema of the document.
- A definition of `MetricValue` in any other form than the [accepted one](#the-accepted-metricvalue).
- A dataset or dimension name in the catalog that is not on its closed list.

## What the linter proves

`lint.py` checks the contract, its examples and the catalog. It checks every body, also in components that no operation uses. A request body with a measure follows the same rules as a response.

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

These inputs pass with exit status 0 today:

- An example field that the schema does not declare, when it is a plain number or an object without both `state` and `value`.
- A wrong value under a `format` that has no checker here. This covers names that do not exist, such as `datetim`, and known ones such as `uri`, `uri-reference`, `duration`, `hostname`, `iri` and `json-pointer`. They have no effect.
- An example in a body without measures that does not match its schema.
- A dataset or dimension name in the text of a `definition`. Only `aggregation` is checked.
- A second YAML merge key in one mapping, when it is written with the explicit tag `!!merge`. This is the one exception to the refusal of duplicate keys.

Reviews may find others.

### Out of scope

The linter does not see these faults either:

- A field removed or retyped in the contract (T10).
- A live response that differs from the contract (T11).
- A changed query under unchanged text (T12). Only tests with known values find it.
- Missing revenue that the producer itself sends as `present` 0.
- A plain number field with no `x-concept`. The linter knows a measure by its `MetricValue` type. A contract at P2 with plain numbers fails the lint, because its states cannot be checked.

The catalog has no code lists for dimensions yet.
