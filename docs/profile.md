# Semantic API interoperability profile for AI applications · 0.1

**This is a draft for review.** It is public, and Duetto sponsors it. It is licensed under the [Apache License 2.0](../LICENSE).

With this profile, an agent, a web client or a script can read what a number means from the response. It can also read what a call does from the contract. The profile combines existing standards, such as OpenAPI 3.1 and HTTP, with rules of its own.

The rules are in the normative part below, and they fit any domain. The examples there come from a small, invented library that lends items. [A hotel revenue management system](example-rms.md) shows the same rules at work in one real domain, with synthetic data.

<!-- normative:start -->

## 1. Terms and scope

"Must" marks a rule. Each part has one of two marks:

| Mark | Meaning |
|---|---|
| **Implemented** | The linter or a test in this repository checks the part. The mark names the rules that they do not check |
| **Proposed** | Nothing in this repository checks or tests the rule |

The marks describe this repository only. The whole profile is a draft, and an implemented rule can still change.

| Term | Meaning |
|---|---|
| Concept | One meaning with a permanent id, for example `library.fees.per_loan` |
| Catalog | The one file that holds the concepts |
| Measure | A concept with a unit and an aggregation |
| Action | A concept with an `action` block: one thing that a caller can ask for |
| Group | A concept that is neither a measure nor an action |
| Entity | A group that an action can act on or return, such as `library.loan` |
| Qualifier | A choice that changes the number and that the caller must know, such as net or gross |
| Producer | Whoever publishes the API and its catalog |

The same rules apply whether a client calls HTTP directly or uses an MCP adapter.

## 2. Levels

**Implemented.** Not checked by the linter: whether each operation has an `operationId` that stays stable, whether each field has a `description`, whether `GET /concepts/{id}` exists, provenance, and whether CI runs the linter.

An API conforms to a level when it meets that level and every level below it. **P2 is the floor.**

| Level | The API must |
|---|---|
| P0 Shape | Publish OpenAPI 3.1 with JSON Schema, a stable `operationId` per operation, and a `description` on every field |
| P1 Concepts | Keep a catalog, put `x-concept` on every field that carries a concept, and serve `GET /concepts/{id}` |
| **P2 Definitions with data (floor)** | Send `semantics` and `qualifiers` in every response that carries a measure |
| P3 State and provenance | Send each value with a `state`, and send the source, snapshot and as-of time |
| P4 Drift gate | Run the linter in CI against the last released catalog, and block a merge on any fault. The [README](../README.md) lists what the linter checks |

An implementation should name its level, catalog version and tested operations. Passing the example linter alone does not establish a level.

## 3. The catalog

**Implemented.** Not checked by the linter: whether a definition is complete and true (rules 1 and 2), and whether a label says enough (rules 3 and 4). It checks that no two labels are the same.

Every concept has an `id`, a `revision`, a `label` and a `definition`. The key under `concepts` is the id. Every measure also has these attributes:

| Attribute | Content |
|---|---|
| `broader` | The id of the group above it |
| `unit` | Money, with the place of its currency, or a count, with its code. `per` names the divisor |
| `aggregation` | `sum`, `ratio` with the ids of its `numerator` and `denominator`, or `not_defined`. `sumOver` lists the only dimensions a sum adds up across. See rule 5 |
| `qualifiers` | The qualifiers it needs, with the allowed values and the default. `{}` means none |
| `source` | Where the definition comes from |

Rules:

1. The definition must say what is counted, over which population and which dates.
2. If the source does not state a fact, the definition must say so. Do not guess.
3. Two concepts must not share a label. A label must tell similar measures apart without the definition.
4. A variant of a well-known measure must have its own id, and its label must name the difference. Example: `Fees per loan (loans with a fee only)`.
5. When the limit of a sum depends on the dataset, use `sumOverByDataset` in place of `sumOver`. On a dataset that is not listed, or when the caller does not know the dataset, do not re-aggregate. `onlyIf` names the qualifier value that a dimension needs. `neverTogether` names dimensions that must not be combined in one query. All dimension names come from the `dimensions` list of the catalog, and all dataset names from its `datasets` list.

```yaml
aggregation:
  kind: sum
  sumOverByDataset: {current: [branch, day, topic], archive: [day, topic, item_type]}
  onlyIf: {branch: {currencyBasis: group_default}}
  neverTogether: {archive: [[item_type, topic]]}
```

### Limits on count codes

A catalog may state once where a count adds up, for every measure that uses its code. It does so in the optional map `units`:

```yaml
units:
  loan: {sumOverOnly: [branch, day]}
```

Here a loan can have several topics, so a sum across topics counts it more than once.

1. When `units` is present, it is a closed list. The code of every count must be in it. A code without a limit has the value `{}`. The names in `sumOverOnly` come from the `dimensions` list.
2. A measure with a code that has `sumOverOnly` must not add up across any other dimension. If it states a limit, it must use `sumOver`, not `sumOverByDataset`, `onlyIf` or `neverTogether`.
3. When `units` is absent, count codes are not limited, and the linter does not check them.
4. A released limit must not be loosened or removed under the same code, even if no measure uses the code. A wider limit needs a new code. A measure that moves to the new code has a new unit, so rule 2 of section 7 gives it a new id.

### Identity and relationships

Resolve ids within the producer's catalog. A label, a translated label or a shared spelling across two producers does not establish equivalence. Consumers must use the same id for a measure across requests and responses within a catalog. Producers must document each operation's bindings. A dynamic query must bind each returned measure column to its concept id, since a generic column name alone cannot do that. The linter does not check the rules of this paragraph.

The following relationships have separate rules. These are local constraints on the vocabulary.

| Relationship | Rule |
|---|---|
| `broader` | A measure must name a parent group. A group may name a parent group. Following parents must terminate at a root |
| `replacedBy` | A group may point to a successor group and a measure to a successor measure. Replacement must terminate. It does not authorize automatic substitution in historical results |
| `aggregation.numerator`, `aggregation.denominator` | Both must name measures. A calculation must never depend on itself, even indirectly through a different operand |

A consumer must never infer that siblings can be summed. For instance, group membership says nothing about whether two measures count the same loans.

## 4. How a field binds to a concept

**Implemented.** The linter knows a measure field by its type `MetricValue` (section 6). It does not find a plain number that lacks `x-concept`.

A measure field names its concept beside its type:

```yaml
feesPerLoan:
  $ref: "#/components/schemas/MetricValue"
  x-concept: library.fees.per_loan
```

1. Every measure field must have `x-concept`, and the id must be in the catalog.
2. One field name must mean one concept in the whole contract.
3. Two fields in one object must not carry the same concept.

## 5. How a response carries semantics (P2)

**Implemented** for the examples in a contract. Not checked by the linter: live responses, and currency rules 1 and 2 beyond the presence and form of the code.

```yaml
semantics:
  catalogVersion: 0.1.0
  concepts:
    library.fees.per_loan:
      revision: 1
      label: Fees per loan
      definition: Fees charged in the period, divided by loans made ...
      broader: library.fees
      unit: {kind: money, currencyFrom: qualifiers.currency, per: loan}
      aggregation: {kind: ratio, numerator: ..., denominator: ...}
      href: /concepts/library.fees.per_loan
qualifiers: {currency: USD, currencyBasis: group_default, feeBasis: net}
```

1. `semantics.concepts` must define every concept the response uses, and no others.
2. Each entry must equal the catalog entry. It leaves out `qualifiers` and `source`, and adds `href`.
3. `qualifiers` must hold a value for each qualifier that a concept in the response declares, and no others.
4. The qualifiers apply to every value in the response. Measures that need different values go in different responses.
5. A ratio must travel with its numerator and denominator in the same object, so that the caller can check it and aggregate it under rule 6 of section 7.

### Currency

1. A currency is never inferred. Do not derive it from the place, the country, the caller or the size of the number.
2. `currency` is an ISO 4217 code only when the producer can prove it. Otherwise it is `null`. The key is always present.
3. `currencyBasis` is always stated. It is stated also when `currency` is `null`. The value `group_default` means converted to the group currency. A catalog that needs another value must define it in its own rules.

## 6. State and provenance (P3)

**Implemented** for the examples in a contract. Not checked by the linter: rules 1 to 4 below beyond the form of the value, and provenance.

Each value is an object with `state` and `value`, and an optional `reason`.

| State | Meaning | `value` |
|---|---|---|
| `present` | Measured or computed. Zero is a real zero | A number |
| `not_captured` | The data should exist and did not arrive | `null` |
| `not_applicable` | The value cannot exist, for example a zero denominator | `null` |
| `unavailable` | There is no usable value, and the producer does not say which of the two cases applies | `null` |

`unavailable` is the general case. `not_captured` and `not_applicable` are specific cases of it.

1. A producer that knows the cause must send the specific state. A producer that cannot tell must send `unavailable`. It must not pick a specific state.
2. A client must treat `unavailable` as not usable. It must not show it as 0, add it to a sum or read a cause into it.
3. A withheld amount is `unavailable` with the reason `amount_withheld`.
4. A missing value must never arrive as `present` 0.

The state of a ratio follows its parts. Use the first row that matches:

| Parts | State of the ratio |
|---|---|
| Both `present`, denominator not 0 | `present` |
| Both `present`, denominator 0 | `not_applicable` |
| Any part `not_captured` | `not_captured` |
| Any part `unavailable` | `unavailable` |
| Any part `not_applicable` | `not_applicable` |

`unavailable` is also allowed in every row except the first.

Provenance has `source`, `snapshotId` and `asOf`. The rules of a catalog say what `asOf` means for its data.

A plain number that becomes an object is a change of row shape. An existing API needs a new major version for it. Until then it can stay at P2 and add the state as a new field beside the number.

## 7. Compatibility

**Implemented** for the catalog: rules 1 to 3 and the limits in `units` against the last released catalog, and the last sentence of rule 7. Not checked by the linter: a computed value or population that changes under unchanged text, a reused id, and rules 4 to 6.

1. A concept id is permanent from its first release and is never reused.
2. A change to the computed value, unit, aggregation, population or qualifiers needs a new id. The old concept stays, with `replacedBy`, for a stated period.
3. A wording fix raises `revision` and keeps the id. So does any other change that rule 2 does not cover.
4. Fields may be added within a major API version. To remove a field, or to change its type or concept, make a new major version.
5. Clients must ignore unknown fields, and must treat an unknown `state` as not usable.
6. A ratio is aggregated from the sums of its parts, and is never averaged. Each part may be summed only over the dimensions it adds up across. For a total over any other dimension, query again without that grouping. Example: loans add up across branches and days, not across topics.
7. A `sum` without a limit is unstated, and `not_defined` is undefined. Both mean: do not re-aggregate. Query again at the grain you need. Each part of a ratio must state its limit or be `not_defined`.

### Reconciliation across operations (R1)

**Implemented** as [a test of one pair of operations](../tests/test_rollup.py), not in the linter.

R1 is an optional test for producers claiming that one operation summarizes another.

1. Before comparing results, establish a common population, filter scope, source snapshot, as-of time, concept revisions, units and qualifiers.
2. The detail rows must partition the requested period without overlap or gaps.
3. Verify that both operands allow summing over the relevant dimension for the dataset.
4. Check each sum of the parts against the summary before dividing. Round only the final result.
5. When evidence is missing, report that the comparison cannot be made. A mismatch between comparable results is a failure.

R1 tests one agreed pair of operations. Generic support for proving that two arbitrary queries describe the same population remains open.

## 8. Operation semantics (Actions)

**Implemented** for the rules on the catalog and the contract. **Proposed** for the rules on how a server or a client behaves, because nothing in this repository tests them. Section 8.10 lists both kinds. Not checked by the linter: rule 8 of section 8.3 in a body that carries no measure, because the linter reads `semantics.concepts` only beside a measure.

An HTTP method does not say what a call does to the business. The catalog says it, as an action with a permanent id. The contract binds a method and a path to that action, and the method must not contradict it.

### 8.1 When the rules apply

1. The rules apply when the catalog has an action, or an operation in the contract has `x-action`. They then cover every operation under `paths`. They do not cover webhooks and callbacks, which must not have `x-action`.
2. An API at P2 or above that meets every rule of this section may add the mark "with Actions" to its level, for example "P2 with Actions". The mark is not a level, and no level needs it. P0 to P4 keep their meaning.
3. If the catalog has a measure, at least one response must still carry one as a `MetricValue`. A catalog that has actions and no measures may leave out `dimensions` and `datasets`.

### 8.2 Actions in the catalog

An action is an entry under `concepts`, with a `revision`, a `label`, a `definition` and an `action` block. It must not have `unit`, `aggregation`, `qualifiers` or `states`. An entity may list its `states`. A measure must not. The `broader` of an action must name an entity, and its `replacedBy` must name an action.

```yaml
actors: [member, staff]
permissions: [loan.read, loan.update, job.read]
problems:
  permission_denied: {type: "https://example.org/problems/permission-denied"}
  renewal_limit: {type: "https://example.org/problems/renewal-limit", status: 409}
concepts:
  library.loan:
    revision: 1
    label: Loan
    definition: One copy of one item lent to one member.
    states: [on_loan, returned]
  library.loan.renew:
    revision: 1
    label: Renew a loan
    definition: Moves the due date of an open loan later.
    action:
      target: library.loan
      scope: one
      effect: modify
      actors: [member, staff]
      permissions: [loan.update]
      inputs: {days: {required: false}}
      from: [on_loan]
      result: {cardinality: one, concept: library.loan}
      sideEffects: []
      completion: immediate
      repeat: additional_effect
      errors: [renewal_limit]
```

The example shows only two of the problems it needs. Section 8.7 lists the others.

| Field | Values | Required |
|---|---|---|
| `target` | The entity the action is about | Yes |
| `scope` | `one` instance, or `set` for the collection | Yes |
| `effect` | See the next table | Yes |
| `actors` | Names from the catalog list `actors`, at least one | Yes |
| `permissions` | Names from the catalog list `permissions`. The caller needs all of them | Yes, `[]` allowed |
| `inputs` | A role name, then `{required: true or false, concept: id}`. `concept` is optional and may be any concept. A role name has lower-case letters, digits and `_`, and starts with a letter | Yes, `{}` allowed |
| `from` | The states of `target` in which the call is allowed | For `transition`. Otherwise optional |
| `to` | One state of `target` | For `transition`. Optional for `create`, `replace`, `modify` and `retire`. Otherwise refused |
| `erases` | The entities whose data is destroyed, at least one | For `erase`. Otherwise refused |
| `result` | `cardinality`: `none`, `one` or `many`. `concept`: an entity, unless `none`. For a `deferred` action it is what exists once the action is effective | Yes |
| `sideEffects` | A list of `{kind, concept}`. The kinds are `message_sent`, `external_system_updated`, `money_moved` and `other_resource_changed`. `concept` is an entity. Only the last kind needs it | Yes, `[]` allowed |
| `completion` | `immediate` or `deferred` | Yes |
| `repeat` | `same_effect` or `additional_effect` | Yes |
| `errors` | Ids of domain problems | Yes, `[]` allowed |

| `effect` | Meaning |
|---|---|
| `read` | Returns existing data. Changes nothing |
| `compute` | Returns a derived result. Keeps nothing |
| `create` | Adds an instance |
| `replace` | Sets the whole state to the input. Creates the instance only where the binding declares 201 |
| `modify` | Changes part of the state |
| `transition` | Moves the instance between listed states |
| `retire` | Takes the target, or one named use of it, out of current use. Destroys nothing: the target and its history stay readable to permitted callers |
| `erase` | Irreversibly destroys the data of the entities in `erases`. The target itself is destroyed only if it is listed |

1. `read` and `compute` must have `sideEffects: []`, `completion: immediate` and `repeat: same_effect`. `replace` must have `repeat: same_effect`.
2. `target` is a concept. The path of the call may name a part or a use of it, such as its history.
3. `sideEffects` lists what the caller asks for. It leaves out server logs and audit records ([RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html) §9.2.1).
4. Each problem has its own `type`, an absolute URI. These ids are reserved, have a fixed status and give only `type`: `permission_denied` 403, `state_conflict` 409, `precondition_failed` 412, `precondition_required` 428, `key_missing` 400, `key_in_progress` 409 and `key_reused` 422. Any other problem gives `type` and a `status` from 400 to 599. `errors` must not list a reserved id.

### 8.3 How an operation binds to an action

Every operation under `paths` must have `x-action`:

```yaml
/loans/{loanId}:renew:
  post:
    x-action:
      id: library.loan.renew
      target: loanId
      inputs: {days: {in: body, name: days}}
      idempotencyKey: required
```

| Field | Values | Present |
|---|---|---|
| `id` | An action id | Always |
| `target` | The name of the required path parameter that identifies the target instance | When `scope: one`. Otherwise refused |
| `inputs` | A role name, then `{in: path, query or body, name}` | When at least one input is mapped. It must not be empty |
| `idempotencyKey` | `required` | Required when `completion: deferred`. Optional on another POST or PATCH. Otherwise refused |
| `ifMatch` | `required` | Optional on PUT, PATCH, DELETE or POST, and only where the same path has a GET bound to a `read` |
| `monitor` | An `operationId` | When `completion: deferred`. Otherwise refused |

1. An OPTIONS operation has the other form, `x-action: {protocol: options}`, and only OPTIONS has it. No other key is allowed in either form.
2. The text of the path has no meaning here. `:renew` and `/renew` both work.
3. Many operations may bind one action, for example on `/v1` and `/v2`. Each must meet every rule with that action. One path must not bind the same action twice, except that HEAD repeats GET.
4. Every required input must be mapped to a required parameter or body property. If it is in the body, `requestBody.required` must also be `true`. An optional input may be mapped, and then its parameter or property must exist. Each mapped input must have a field of its own: two inputs must not name the same `in` and `name`, and no input may name the `target` parameter. The same `name` in two places is two fields.
5. In an operation with an action id, every required parameter and body property must be the target, a mapped input, `Idempotency-Key` or `If-Match`.
6. An `Idempotency-Key` or `If-Match` header parameter must be present and required when the binding has its field. Without the field, the parameter must be absent, even as an optional one. This holds for OPTIONS too.
7. When the action has permissions, the operation must have a `security` requirement that does not allow an anonymous call.
8. Action ids do not go into `semantics.concepts`, which holds measures.

### 8.4 HTTP methods

Section numbers are from RFC 9110 unless the table says otherwise.

| Method | HTTP says | `effect` | The action and the operation must also have |
|---|---|---|---|
| GET | Safe and idempotent (§9.2.1, §9.2.2) | `read`, `compute` | No request body (§9.3.1) |
| HEAD | GET without content (§9.3.2) | As its GET | A GET on the path, the same `x-action`, the same statuses, no `content` |
| OPTIONS | Asks about communication options and implies no action on the resource (§9.3.7) | None | No request body |
| POST | The resource processes the content in its own way (§9.3.3) | Any | |
| PUT | Creates or replaces, idempotent (§9.3.4) | `replace` | `scope: one`, `same_effect`, a request body |
| PATCH | Neither safe nor idempotent by default ([RFC 5789](https://www.rfc-editor.org/rfc/rfc5789.html) §2) | `modify`, `transition` | `scope: one`, a request body with a patch media type |
| DELETE | Removes what the URI gives access to. The data may remain (§9.3.5). Idempotent | `retire`, `erase` | `scope: one`, `same_effect`, no request body |
| TRACE | §9.3.8 | Refused | |

1. The URI of a DELETE names what stops being available there: a thing, a use of it or a record of it.
2. Idempotent means the same intended effect, not the same response (§9.2.2).
3. A server must support GET and HEAD (§9.1, proposed). It may answer a HEAD that the contract does not declare, with the meaning of the GET.

### 8.5 Status codes

1. The only success codes on a path are `200`, `201`, `202` and `204`. The range `2XX` is refused. `default` stands for errors only.
2. An `immediate` action must declare at least one of 200, 201 and 204, and no 202.
3. A `deferred` action must declare 202 and no other success code. A 202 does not promise that the server will act on the request (§15.3.3).
4. Only a PUT with `replace`, or a POST with `create`, `modify` or `transition`, may declare 201.
5. A PUT that can create must declare 201 (§9.3.4). It must then also declare 200 or 204, for the case where the instance exists. Its action must have no `from` and its binding no `ifMatch`, since both need an existing instance.
6. A PUT that does not declare 201 must not create (proposed).

### 8.6 Order of checks, retry and idempotency

**Proposed.** These rules are about a running server.

A server must check in this order and answer with the first failure:

1. **Permission.** 403 `permission_denied`, or 404 to hide the resource (§15.5.4). Before this check passes, the server discloses nothing about state, keys or versions.
2. **Key replay.** A known key with the same payload returns the original response, or the original monitor. It skips steps 3 and 4.
3. **State.** 409 `state_conflict`.
4. **Version.** `If-Match` gives 412 when it does not match (§13.1.1), and 428 when it is missing ([RFC 6585](https://www.rfc-editor.org/rfc/rfc6585.html) §3). A version sent as an input gives its domain problem.

`If-Match` tests the current representation of the URI that is called. A path such as `/loans/{loanId}:renew` has none. Such an operation takes the known version as an ordinary input, with a domain problem such as `stale_revision`.

A client can tell from the contract whether it may retry:

| Contract | After a lost response, a client may |
|---|---|
| `repeat: same_effect` | Repeat the call |
| `idempotencyKey: required` | Repeat the call with the same key and payload |
| Neither | Not repeat automatically (§9.2.2) |

When a call has both, the key rule applies. The `Idempotency-Key` header follows [draft 09 of the IETF working group](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/09/), which is not an RFC and may change. Its value is a quoted string. The server must keep the keys of each caller apart, and must publish how long it keeps them.

### 8.7 Problems

A contract must declare each problem that a caller can expect, and the catalog must define it under `problems`:

| Problem | Expected when |
|---|---|
| The ids in `errors` | Always |
| `permission_denied` | `permissions` is not empty |
| `state_conflict` | The action has `from`, or it is `deferred` with `scope: one` |
| `precondition_failed`, `precondition_required` | The binding has `ifMatch` |
| `key_missing`, `key_in_progress`, `key_reused` | The binding has `idempotencyKey` |

The operation must declare the status of each one, with the media type `application/problem+json` ([RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html)). The `enum` must hold exactly the expected `type` URIs for that status. Other fields are allowed. HEAD declares the status without `content`.

```yaml
schema:
  type: object
  required: [type]
  properties:
    type: {type: string, enum: ["https://example.org/problems/state-conflict"]}
```

### 8.8 Accepted and effective

Accepted means that the server took the request. Effective means that the effect has happened. A `deferred` action answers 202 and names a monitor that tells the client which of the two is true.

```yaml
# The 202 body
type: object
required: [status, monitor]
properties:
  status: {type: string, enum: [accepted]}
  monitor: {type: string, format: uri-reference}
---
# The 200 body of the monitor
type: object
required: [status]
properties:
  status: {type: string, enum: [pending, effective, rejected, failed]}
  effectiveAt: {type: string, format: date-time}
  problem: {type: object, properties: {type: {type: string}}}
```

Both bodies must have these fields and may have more. The schema of the monitor must not list `effectiveAt` or `problem` as required, because each is sent only with some statuses. Rule 3 of section 8.9 says where the fields must stand.

**Proposed** are rules 3 to 7, except that a success code must agree with `completion` (section 8.5).

1. `monitor` in the binding must name a GET bound to a `read` action. The states of its target must be exactly `pending`, `effective`, `rejected` and `failed`.
2. A caller who may start the action must be able to watch it. The monitor action must need no permission that the starting action does not need, and must allow all of its actors.
3. `effectiveAt` must be present exactly when the status is `effective`. `problem` must be present for `rejected` and `failed`. `rejected` means that nothing changed. For `failed`, the problem says what changed.
4. A success code other than 202 means that the effect has happened. The `definition` of the action says what "effective" means.
5. While the action is pending, the target keeps its earlier state. For `scope: one`, the server must refuse a second run on the same target instance with `state_conflict`. A key replay is not a second run. For `scope: set`, runs do not block each other.
6. The server must publish how long an action may stay pending, and must end it within that time.
7. A client must treat an unknown status as not effective.

### 8.9 Actions available now

A response can tell a caller what it may do next. The **home read** of an entity is a `read` action with `scope: one` and that entity as `target`. Its `result` is one instance of the same entity.

1. When the contract binds a `scope: one` action other than `read`, its target must have a home read bound to a GET.
2. The 200 response of that GET must declare `availableActions`. No other response may declare it, not even one that returns the same entity. The `enum` must hold exactly the ids of the actions from rule 1.
3. The field must be in the top-level `properties` of the 200 schema, inline or in a component that the schema names directly. An `allOf` may stand beside it, but must not declare the same name. A top-level `oneOf` is refused.
4. The schema of an entry must not list `reason` or `href` as required, because each entry has only one of them.

```yaml
availableActions:
  type: array
  items:
    type: object
    required: [action, available]
    properties:
      action: {type: string, enum: [library.loan.renew]}
      available: {type: boolean}
      reason: {type: string, enum: [state, unspecified]}
      href: {type: string, format: uri-reference}
```

A server must also follow these rules. They are **proposed**:

1. List only actions that the caller has permission for. Give no entry and no reason for the others.
2. Send `href` with `available: true`. It names the call to use when several operations bind the action. Send `reason` with `available: false`.
3. Send `reason: state` when the current state is not in `from`. Otherwise send `unspecified`. If the block itself is sensitive, such as another member's hold, leave the entry out.
4. Check every call again, in the order of section 8.6. The list is advice.
5. Make the list for one caller. A shared cache must not serve it to another.

A client must not conclude anything from an entry that is absent. The header `Allow` (§10.2.1) is different: it lists the methods of one URI, not permitted actions.

### 8.10 What a linter can check

**A linter cannot detect a mislabelled effect.** An operation that publishes can declare `compute`, and a DELETE that destroys data can declare `retire`. Both contracts are consistent, and both are false. Only tests against a running server can show it.

| A linter can check (implemented) | Only a running server can show (proposed) |
|---|---|
| Each action entry has the fields, values and references of 8.2 | The effect and the side effects are true. `erase` destroys what it lists and no more. After `retire`, the data stays readable |
| Each binding follows 8.3 | `repeat` and key replay behave as stated, and keys last as long as published |
| The method and the success codes agree with the action (8.4, 8.5) | A PUT without 201 never creates, and one that creates answers 201 |
| Each expected problem is declared (8.7) | The order of checks in 8.6 holds on every call |
| The 202 body, the monitor, its permissions and its actors follow 8.8 | 202 and `effective` are true, a second run is refused, and every pending action ends in time |
| The home read exists, and `availableActions` has the right form and ids (8.9) | The list holds only permitted actions, reveals no sensitive block and reaches only its caller |
| A released action keeps the fields of 8.11 | A changed effect under unchanged fields |

A linter may read fewer forms than these rules allow, such as only one patch media type. That is a limit of the linter, not a rule of this profile. It must refuse what it cannot read. The [README](../README.md#action-checks) lists the checks of the linter in this repository, and its limits.

### 8.11 Compatibility of actions

The rules of section 7 apply to action ids too. For an action, these changes need a new id:

- a change to `target`, `scope`, `effect`, `to`, `erases`, `result`, `sideEffects`, `completion` or `repeat`;
- a new input, or an input that becomes required;
- an action that becomes an entity, or an entity that becomes an action.

Any other change raises `revision` and keeps the id.

<!-- normative:end -->

## Not decided yet

- The rules for actions do not cover webhooks, callbacks, batches or workflows. They do not cover required headers other than the two named in section 8.3, such as a tenant header.
- No rule covers a problem whose `type` URI changes after release.

[The hotel example](example-rms.md) has the rules and open points that belong to the hotel catalog only.
