# Semantic API

**The caller of an API cannot tell from the contract what a number means or what a call does.** Two fields can share a name and count different things. Two POST calls can look the same, while one only simulates a price and the other publishes it.

Semantic API is a set of rules, a profile, that puts this meaning in the contract and in the responses. An agent, a web client or a script can then read it. The profile builds on OpenAPI 3.1, JSON Schema and HTTP, and adds a catalog of concepts with permanent ids.

**Status: draft 0.1, open for review.** Duetto sponsors Semantic API as a public initiative and maintains the draft. It is licensed under the [Apache License 2.0](LICENSE). Every rule can still change. The linter checks contracts and catalogs. It does not test a running server, so the rules for how a server behaves are only proposed.

## Where to start

- **New here:** read [how it works](website/src/content/how-it-works.md) for numbers, then [what a call does](website/src/content/operations.md) for operations.
- **You want the rules:** read [the profile](docs/profile.md). It fits any domain.
- **You want an example:** read [a hotel revenue management system](docs/example-rms.md). All its data is synthetic.
- **You want to run it:** [install](#install), then [lint](#lint) the example contract.
- **You want to take part:** read [how to contribute](CONTRIBUTING.md).

A summary can divide correctly and still disagree with the daily results. The [reconciliation test](tests/test_rollup.py) shows how a client can catch that.

| File | Content |
|---|---|
| [docs/profile.md](docs/profile.md) | The rules: levels P0 to P4, binding, semantics, states, compatibility and operations |
| [docs/example-rms.md](docs/example-rms.md) | The hotel example, and the rules of the hotel catalog |
| [catalog/revpar.yaml](catalog/revpar.yaml) | The hotel catalog: revenue per available room (RevPAR) and its parts |
| [catalog/rms.yaml](catalog/rms.yaml) | The actions of a hotel revenue management system |
| [lint.py](lint.py) | The linter command. Its parts are in [linter/](linter) |
| [tests/fixtures/openapi.yaml](tests/fixtures/openapi.yaml) | A clean example contract with measures, for `catalog/revpar.yaml` |
| [tests/fixtures/rms-openapi.yaml](tests/fixtures/rms-openapi.yaml) | A clean example contract with actions, for `catalog/rms.yaml` |
| [tests/fixtures/library-openapi.yaml](tests/fixtures/library-openapi.yaml), [library-catalog.yaml](tests/fixtures/library-catalog.yaml) | The library example of the profile: contract and catalog |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to take part |

## Install

Needs [uv](https://docs.astral.sh/uv/) and Python 3.12 or later. Direct dependencies are pinned in `pyproject.toml`, all others in `uv.lock`.

```sh
uv sync --locked
```

## Lint

`lint.py` may be used as a release gate for what it [proves](#what-the-linter-proves). It does not check the [known gaps](#known-gaps).

The repository has three pairs of a contract and a catalog. No catalog is released yet, so today the commands are:

```sh
# Measures of a hotel
uv run --locked python lint.py tests/fixtures/openapi.yaml catalog/revpar.yaml --unreleased
# Actions of a hotel revenue management system
uv run --locked python lint.py tests/fixtures/rms-openapi.yaml catalog/rms.yaml --unreleased
# Actions of the library in the profile
uv run --locked python lint.py tests/fixtures/library-openapi.yaml tests/fixtures/library-catalog.yaml --unreleased
```

The catalog must have a `dimensions` list and a `datasets` list, unless it has actions and no measures. A released catalog may be older than the `datasets` list.

After the first release, compare with the released catalog. This also runs T7 to T9, and A26 when there are actions:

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

On a clean run, the last line names the checks that ran: T1 to T6, or T1 to T9 with a released catalog. When the rules for actions apply, it adds A1 to A25, or A1 to A26 with a released catalog.

## Test

```sh
uv run --locked pytest
```

Each fault T1 to T9 has its own test. The test lints clean input, plants the fault, and requires that the planted fault is the only one reported. Each action check A1 to A26 has its own tests too. Some of their plants break a second rule as well, and the test then requires only the named one.

The catalog check also rejects invalid group parents, replacement across kinds and cycles in each relationship. Run `uv run --locked pytest tests/test_concept_links.py tests/test_rollup.py` for focused checks. The R1 comparison is a separate synthetic test. The CLI checks each example independently.

## What the linter accepts

The linter accepts a listed set of OpenAPI keywords and locations, and refuses everything else. [linter/accepted.py](linter/accepted.py) is the full list, for every object from the document root down. In short:

- OpenAPI 3.1.x, with the 2020-12 schema dialect.
- `paths` and `webhooks`, with their operations, parameters, request bodies, responses, headers and callbacks.
- `components`: `schemas`, `responses`, `parameters`, `requestBodies`, `headers` and `securitySchemes`.
- In a schema: `properties`, `items`, `allOf`, `oneOf`, `additionalProperties`, `$ref`, `x-concept`, `type`, `required`, `enum`, `const`, the usual limits such as `minimum` and `pattern`, and descriptions and examples.
- `x-` keys directly under `paths` and `responses`, when the value is text, a number, true, false or null.
- `x-action` on an operation under `paths`, in one of the two forms of [section 8.3 of the profile](docs/profile.md#83-how-an-operation-binds-to-an-action).

In a catalog, the linter accepts the attributes of [section 3 of the profile](docs/profile.md#3-the-catalog) and the optional map `units`. A catalog with at least one action may also have `actors`, `permissions` and `problems` at the top, `states` on an entity and `action` on an action. In a catalog without an action, these keys are a fault.

A measure may stand only in a body: a response, a request, a webhook or a callback, inline or in a component. It must be a named property with a direct `$ref` to `#/components/schemas/MetricValue`, reached through `properties`, `items` or `allOf`.

### Limits on count codes

The map `units` lists the count codes of a catalog, and may say where each one adds up:

```yaml
units:
  room_night: {sumOverOnly: [property, night]}
```

With the map, the linter reports a count whose code is not listed, and a measure whose `aggregation` goes beyond the limit of its code. With a released catalog, it also reports a limit that is loosened or removed. That is fault T8 on the code itself, and the fix is a new code. It does not report a limit that is added or made narrower.

**Without the map, no count code is limited.** A catalog that uses `room_night` without `units` is not checked for its limit.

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
- `x-action` in any other form, or below a webhook or a callback (A2).
- With actions: TRACE, and a success name other than `200`, `201`, `202` and `204`, such as `2XX` (A5).
- With actions: a request body in which the linter cannot find the inputs (A12). See [the limits](#limits-of-this-version).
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
- A dataset or dimension name in the catalog that is not on its closed list. With `units`, also a count code that is not in the map.
- Any broken action rule other than A2, A5 and A12.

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
| T8 | Unit, aggregation or qualifiers change under the same id, or a released limit in `units` is loosened or removed |
| T9 | Another attribute changes without a new revision |

### Action checks

These rules apply when the catalog has an action, or an operation under `paths` has `x-action`. The rules are in [section 8 of the profile](docs/profile.md#8-operation-semantics-actions). A message for exit status 1 starts with the number, except where the table says otherwise. A fault in the released catalog itself starts with `released`, for example `released A1`.

| Check | What it reports | Profile |
|---|---|---|
| A1 | A wrong or missing field, name or reference in the actions, entities or problems of the catalog. A wrong shape starts with `CATALOG` | 8.2 |
| A2 | An `x-action` in a form that is not accepted. Exit status 2, starts with `INPUT` and the rule number | 8.3 |
| A3 | An operation without `x-action` | 8.3 |
| A4 | An id that is not an action, the wrong form for the method, or one action bound twice on a path | 8.3 |
| A5 | TRACE, or a success name that is not accepted. Exit status 2, starts with `INPUT` and the rule number | 8.4, 8.5 |
| A6 | A method that does not fit the action | 8.4 |
| A7 | A HEAD that differs from the GET of its path | 8.4 |
| A8 | A `target` that is missing, refused or not a path parameter | 8.3 |
| A9 | A required input without a required field, a mapped field that does not exist, or an input that shares its field with another input or with the target | 8.3 |
| A10 | A required parameter or body field that no input names | 8.3 |
| A11 | A request body that is missing or must not be there | 8.4 |
| A12 | A request body that the linter cannot read. Exit status 2, starts with `INPUT` and the rule number | |
| A13 | Success codes that do not fit the action | 8.5 |
| A14 | A PUT that can create, but needs an existing instance | 8.5 |
| A15 | A missing or refused `idempotencyKey` | 8.3 |
| A16 | A refused `ifMatch` | 8.3 |
| A17 | A header `Idempotency-Key` or `If-Match` that does not agree with the binding | 8.3 |
| A18 | An action with permissions that allows an anonymous call | 8.3 |
| A19 | An expected problem that the catalog does not define or the operation does not declare | 8.7 |
| A20 | A monitor that is missing, refused or not a GET that reads progress | 8.8 |
| A21 | A monitor that the caller of the action may not read | 8.8 |
| A22 | A 202 body or a monitor body without the fixed fields | 8.8 |
| A23 | An entity with actions and no home read | 8.9 |
| A24 | `availableActions` that is missing, in the wrong form or in the wrong place | 8.9 |
| A25 | A catalog with a measure, and no response that carries one. Starts with `CONTRACT` | 8.1 |
| A26 | A released action that changed under the same id | 8.11 |

Faults of the catalog are reported first, and the contract is then not checked. Faults A3 and A4 hide the other action faults of the contract, because those checks need every binding. Fix them and run the linter again.

**The linter cannot detect a mislabelled effect.** An operation that publishes can declare `compute`, and the contract passes. Only a test against a running server can show it. This repository has no such test. [Section 8.10 of the profile](docs/profile.md#810-what-a-linter-can-check) lists what else only a server can show.

### Limits of this version

These are limits of the linter, not rules of the profile:

- A PATCH takes only the media type `application/merge-patch+json`.
- The request body of a POST, PUT or PATCH with an action has `type: object` and `properties`, inline or in a component that it names directly. It has no `allOf` or `oneOf` at the top.
- The schema of a problem is inline in the media type, not in a schema component. The response may be a component.
- The named fields of a problem, a 202 body, a monitor body and `availableActions` have exactly the form in the profile. Only a `title`, a `description` and more fields may be added.

### Known gaps

These inputs pass with exit status 0 today:

- A count that adds up where its code should not, such as `room_night`, in a catalog without `units`. A released catalog without `units` also has no limit to compare with.
- A `security` requirement that names a scheme which does not exist.
- A change to `actors`, `permissions` or `problems` at the top of a released catalog, such as a new `type` URI for a problem.
- Two paths that differ only in the name of a parameter, such as `/a/{x}` and `/a/{y}`, when both bind the same action.
- `availableActions` below the top level of a body, such as in the items of a collection. A24 reads the top level only.
- A HEAD whose parameters or `security` differ from those of its GET. A7 compares `x-action`, the status codes and `content` only.
- An action id in `semantics.concepts`, in a body that carries no measure.
- A 204 response that declares `content`.
- An action with `result: {cardinality: one}` whose only success is a 204, or a 200 without a body. A home read of an entity with actions, a 202 and a monitor are checked, because A22 and A24 need their body.
- An example field that the schema does not declare, when it is a plain number or an object without both `state` and `value`.
- A wrong value under a `format` that has no checker here. This covers names that do not exist, such as `datetim`, and known ones such as `uri`, `uri-reference`, `duration`, `hostname`, `iri` and `json-pointer`. They have no effect.
- An example in a body without measures that does not match its schema.
- A dataset or dimension name in the text of a `definition`. Only `aggregation` is checked.
- A second YAML merge key in one mapping, when it is written with the explicit tag `!!merge`. This is the one exception to the refusal of duplicate keys.

Reviews may find others.

### Out of scope

The linter does not see these faults either:

- A field removed or retyped in the contract (T10), or a binding that changed since the last release.
- A live response that differs from the contract (T11).
- A changed query under unchanged text (T12). Only tests with known values find it.
- Missing revenue that the producer itself sends as `present` 0.
- A plain number field with no `x-concept`. The linter knows a measure by its `MetricValue` type. A contract at P2 with plain numbers fails the lint, because its states cannot be checked. If the catalog has actions and no measures, plain numbers pass.
- An action whose effect, side effects or other fields are not true, and everything else that only a running server can show.

The catalog has no code lists for dimensions yet.
