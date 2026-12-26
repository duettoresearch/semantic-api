# Semantic API interoperability profile for AI applications · 0.1

**Draft for review.** This Duetto profile combines existing standards and local conformance rules. See the [prior-art review](briefs/2026-12-25-semantic-api-prior-art.md) for overlap and limits. An implementation should name its level, catalog version and tested operations. Passing the example linter alone does not establish a level.

The goal is to let an agent, web client or script interpret a measure from the response and check it against other operations. The executable tests cover catalog relationships, contract examples and one cross-operation comparison. The same rules apply whether a client calls HTTP directly or uses an MCP adapter. The reasons and the research are in [assessment.md](assessment.md). The first catalog is [revpar.yaml](../catalog/revpar.yaml).

"Must" marks a rule. An API conforms to a level when it meets that level and every level below it. **P2 is the floor.**

## 1. Terms

- **Concept**: one meaning with a permanent id, for example `hotel.bookings.revpar`.
- **Catalog**: the one file that holds the concepts.
- **Measure**: a concept with a unit and an aggregation. A concept without them is a group.
- **Qualifier**: a choice that changes the number and that the caller must know, such as net or gross.

## 2. Levels

| Level | The API must |
|---|---|
| P0 Shape | Publish OpenAPI 3.1 with JSON Schema, a stable `operationId` per operation, and a `description` on every field |
| P1 Concepts | Keep a catalog, put `x-concept` on every field that carries a concept, and serve `GET /concepts/{id}` |
| **P2 Definitions with data (floor)** | Send `semantics` and `qualifiers` in every response that carries a measure |
| P3 State and provenance | Send each value with a `state`, and send the source, snapshot and as-of time |
| P4 Drift gate | Run the linter in CI against the last released catalog, and block a merge on any fault. The [README](../README.md) lists what the linter checks |

## 3. The catalog

Every concept has an `id`, a `revision`, a `label` and a `definition`. Every measure also has these attributes:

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
4. A variant of a well-known measure must have its own id, and its label must name the difference. Example: `RevPAR (nights with bookings only)`.
5. When the limit of a sum depends on the dataset, use `sumOverByDataset` in place of `sumOver`. On a dataset that is not listed, or when the caller does not know the dataset, do not re-aggregate. `onlyIf` names the qualifier value that a dimension needs. `neverTogether` names dimensions that must not be combined in one query. All dimension names come from the `dimensions` list of the catalog, and all dataset names from its `datasets` list.

```yaml
aggregation:
  kind: sum
  sumOverByDataset: {flagship: [property, night, segment], duetto: [night, segment, room_type_name]}
  onlyIf: {property: {currencyBasis: group_default}}
  neverTogether: {duetto: [[room_type_name, segment]]}
```

### Identity and relationships

Resolve IDs within the producer's catalog. The key under `concepts` is the ID. A label, a translated label or a shared spelling across two producers does not establish equivalence. Consumers must use the same ID for a measure across requests and responses within a catalog. Producers must document each operation's bindings. A dynamic query must bind each returned measure column to its concept ID, since a generic column name alone cannot do that.

The following relationships have separate rules. These are local constraints on the vocabulary.

| Relationship | Rule |
|---|---|
| `broader` | A measure must name a parent group. A group may name a parent group. Following parents must terminate at a root. |
| `replacedBy` | A group may point to a successor group and a measure to a successor measure. Replacement must terminate. It does not authorize automatic substitution in historical results. |
| `aggregation.numerator`, `aggregation.denominator` | Both must name measures. A calculation must never depend on itself, even indirectly through a different operand. |

A consumer must never infer that siblings can be summed. For instance, group membership says nothing about whether two measures count the same room nights.

## 4. How a field binds to a concept

A measure field names its concept beside its type:

```yaml
bookingsRevpar:
  $ref: "#/components/schemas/MetricValue"
  x-concept: hotel.bookings.revpar
```

1. Every measure field must have `x-concept`, and the id must be in the catalog.
2. One field name must mean one concept in the whole contract.
3. Two fields in one object must not carry the same concept.

## 5. How a response carries semantics (P2)

```yaml
semantics:
  catalogVersion: 0.1.0
  concepts:
    hotel.bookings.revpar:
      revision: 1
      label: Bookings RevPAR
      definition: Accommodation revenue on the books ...
      broader: hotel.rooms_performance
      unit: {kind: money, currencyFrom: qualifiers.currency, per: physical_room_night}
      aggregation: {kind: ratio, numerator: ..., denominator: ...}
      href: /concepts/hotel.bookings.revpar
qualifiers: {currency: USD, currencyBasis: group_default, revenueBasis: net}
```

1. `semantics.concepts` must define every concept the response uses, and no others.
2. Each entry must equal the catalog entry. It leaves out `qualifiers` and `source`, and adds `href`.
3. `qualifiers` must hold a value for each qualifier that a concept in the response declares, and no others.
4. The qualifiers apply to every value in the response. Measures that need different values go in different responses.
5. A ratio must travel with its numerator and denominator in the same object, so that the caller can check it and aggregate it under rule 6 of section 7.

### Currency

1. A currency is never inferred. Do not derive it from the hotel, the country, the caller or the size of the number.
2. `currency` is an ISO 4217 code only when the producer can prove it. Otherwise it is `null`. The key is always present.
3. `currencyBasis` is always stated: `group_default` (converted to the group currency) or `property_local`. It is stated also when `currency` is `null`.
4. One catalog source, adjusted capacity, states no basis. Its only value is `not_stated`. No other concept may use that value.

## 6. State and provenance (P3)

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

Provenance has `source`, `snapshotId` and `asOf`. For bookings, `asOf` is the date for which reservations count as on the books.

A plain number that becomes an object is a change of row shape. An existing API needs a new major version for it. Until then it can stay at P2 and add the state as a new field beside the number.

## 7. Compatibility

1. A concept id is permanent from its first release and is never reused.
2. A change to the computed value, unit, aggregation, population or qualifiers needs a new id. The old concept stays, with `replacedBy`, for a stated period.
3. A wording fix raises `revision` and keeps the id. So does any other change that rule 2 does not cover.
4. Fields may be added within a major API version. To remove a field, or to change its type or concept, make a new major version.
5. Clients must ignore unknown fields, and must treat an unknown `state` as not usable.
6. A ratio is aggregated from the sums of its parts, and is never averaged. Each part may be summed only over the dimensions it adds up across. For a total over any other dimension, query again without that grouping. Example: bookings capacity adds up across properties and nights, not across segments.
7. A `sum` without a limit is unstated, and `not_defined` is undefined. Both mean: do not re-aggregate. Query again at the grain you need. Each part of a ratio must state its limit or be `not_defined`.

### Reconciliation across operations (R1)

An optional test for producers claiming that one operation summarizes another. Before comparing results, establish a common population, filter scope, source snapshot, as-of time, concept revisions, units and qualifiers. The detail rows must partition the requested period without overlap or gaps. Verify that both operands allow summing over the relevant dimension for the dataset. When evidence is missing, report that the comparison cannot be made. A mismatch between comparable results is a failure.

For the [synthetic fixture](../tests/fixtures/openapi.yaml), use the matched bookings dataset and the same property on March 1 and 2, 2030. The test fixes these conditions externally. Sum revenue (9,000 + 1,000) and capacity (100 + 50). Check each sum against the summary before dividing and rounding the final result to cents. A summary returning 12,000 / 150 = 80 fails even though the division is correct. See [the executable example](../tests/test_rollup.py).

R1 tests one agreed pair of operations. Generic support for proving that two arbitrary queries describe the same population remains open.

## 8. Settled and open

Settled for the pilot (ar-Tkz@1223):

- The pilot uses the label RevPAR for four meanings, so there are four ids: `hotel.bookings.revpar`, `hotel.bookings.revpar_nights_with_bookings`, `hotel.market.revpar` and `hotel.adjusted.revpar`.
- The two bookings ids stay separate because their denominators differ. One counts every night in the period, the other only nights with a booking row in the queried group.
- A move from `not_defined` to a defined `sumOver` needs a new id.

Open:

- The market and adjusted sources do not state net or gross. When the owner states it, reword the definitions and raise the revisions.
- The adjusted source does not state its currency basis. A proven basis changes a qualifier, so after release it needs a new id.
- One response cannot hold two currencies or two bases. A list of properties with different local currencies needs a rule before it can conform.
