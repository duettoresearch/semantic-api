# Example: a hotel revenue management system

This page shows the [profile](profile.md) in one domain. A revenue management system (RMS) helps a hotel set its room prices. It forecasts demand, recommends prices and measures results.

**This page is an example and not normative, with one exception:** the section [Rules of the hotel catalog](#rules-of-the-hotel-catalog) binds the [hotel catalog](../catalog/revpar.yaml). Those rules are not part of the profile, and other catalogs need not follow them.

All data here is synthetic. The page uses two pairs of files, and the linter checks both:

| Part | Catalog | Contract |
|---|---|---|
| Actions on recommendations and forecasts | [catalog/rms.yaml](../catalog/rms.yaml) | [tests/fixtures/rms-openapi.yaml](../tests/fixtures/rms-openapi.yaml) |
| RevPAR | [catalog/revpar.yaml](../catalog/revpar.yaml), the hotel catalog | [tests/fixtures/openapi.yaml](../tests/fixtures/openapi.yaml) |

No server stands behind these contracts. What this page says about the behaviour of a server is an illustration.

| Term | Meaning |
|---|---|
| Room night | One room for one night. Two rooms for three nights are six room nights |
| Capacity | The room nights that a hotel can sell in a period |
| RevPAR | Revenue per available room: room revenue divided by capacity |
| On the books | Reserved, as known on a given date |
| Property | One hotel in a group |
| Segment | A kind of guest or booking, such as business or leisure |
| Market data provider | A company that collects results from hotels, for comparison with a market |

## What the HTTP method leaves open

A client that sees only `POST` or `DELETE` cannot tell these pairs apart. The action in the catalog tells it.

| Two calls | Same method | What the action says |
|---|---|---|
| Simulate a price, publish a price | POST | `compute` keeps nothing. `transition` changes the state and updates an external system |
| Withdraw a forecast, erase its history | DELETE | `retire` destroys nothing. `erase` destroys the entities that it lists |
| A call that is done, a call that is only accepted | POST | `immediate` is done when it answers. `deferred` has a monitor to follow |

The client can also tell whether it may retry, which permissions it needs, and which problems to expect. The contract states these facts. Only tests against the running server show that they are true.

## Actions and their operations

The [catalog of actions](../catalog/rms.yaml) has five entities:

| Entity | States |
|---|---|
| `hotel.pricing.rate_recommendation` | `proposed`, `published` |
| `hotel.pricing.rate_check` | None listed |
| `hotel.demand.forecast` | `draft`, `published`, `withdrawn` |
| `hotel.demand.forecast_history` | None listed |
| `hotel.system.job` | `pending`, `effective`, `rejected`, `failed` |

The actors are `analyst` and `manager`, and every action allows both. The permissions decide which caller may do what. All ids below start with `hotel.`.

| Method and path | Action | Effect | Permissions |
|---|---|---|---|
| GET `/rate-recommendations/{id}` | `pricing.rate_recommendation.read` | `read` | `pricing.read` |
| HEAD, same path | The same as GET | `read` | `pricing.read` |
| OPTIONS, same path | None. It uses `{protocol: options}` | None | None |
| POST `/rate-recommendations/{id}:simulate` | `pricing.rate_recommendation.simulate` | `compute` | `pricing.read` |
| POST `/rate-recommendations/{id}:publish` | `pricing.rate_recommendation.publish` | `transition`, proposed to published | `pricing.publish`, `job.read` |
| GET `/jobs/{id}` (`getJob`) | `system.job.read` | `read` | `job.read` |
| GET `/forecasts/{id}` | `demand.forecast.read` | `read` | `forecast.read` |
| PUT, same path | `demand.forecast.replace` | `replace`, from draft | `forecast.write` |
| PATCH, same path | `demand.forecast.annotate` | `modify` | `forecast.write` |
| POST `/forecasts/{id}:publish` | `demand.forecast.publish` | `transition`, draft to published | `forecast.publish`, `job.read` |
| GET `/forecasts/{id}/history` | `demand.forecast.read_history` | `read` | `forecast.read` |
| DELETE, same path | `demand.forecast.erase_history` | `erase` | `forecast.erase` |
| DELETE `/forecasts/{id}/publication` | `demand.forecast.withdraw` | `retire`, published to withdrawn | `forecast.publish` |

- **PUT** sets all values of a draft forecast. It declares 200 and no 201, so it never creates a forecast. It needs `If-Match`, so a client cannot overwrite a version that it has not seen.
- **PATCH** changes only the note of a forecast. It takes a JSON merge patch, and it also needs `If-Match`.
- **HEAD** gives the status and headers of the GET, without content.
- **OPTIONS** says what the server supports at the URI. It is not a business action.

## Simulate against publish

Both calls are a POST. Both need a price and the revision of the recommendation that the client read.

| | Simulate | Publish |
|---|---|---|
| `effect` | `compute` | `transition` |
| `from`, `to` | None | `proposed`, `published` |
| `sideEffects` | None | `external_system_updated` |
| `result` | One `hotel.pricing.rate_check`, in the 200 body | One `hotel.pricing.rate_recommendation`, when effective |
| `completion` | `immediate`, 200 | `deferred`, 202 |
| `repeat` | `same_effect` | `same_effect` |
| `Idempotency-Key` | None | Required |
| Domain problem | `stale_revision`, 409 | `stale_revision`, 409 |

An agent may simulate as often as it needs. Before it publishes, it can see that the call changes a system outside the RMS, and it can ask a person first.

The [contract](../tests/fixtures/rms-openapi.yaml) binds the publish operation to its action like this:

```yaml
/rate-recommendations/{id}:publish:
  post:
    x-action:
      id: hotel.pricing.rate_recommendation.publish
      target: id
      inputs: {rate: {in: body, name: rate}, revision: {in: body, name: revision}}
      idempotencyKey: required
      monitor: getJob
```

The revision is an input here, not an `If-Match` header. The path ending in `:publish` has no representation that a header could test.

## Accepted against effective

The client publishes a price. The bodies on this page are shortened. For example, the currency of the price is left out.

```http
POST /rate-recommendations/rec-17:publish
Idempotency-Key: "first-try"
Content-Type: application/json

{"rate": 180, "revision": 4}
```

The server accepts the request:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"status": "accepted", "monitor": "/jobs/job-42"}
```

The price is not published yet. The recommendation is still `proposed`, and a second publish with a new key gets 409 `state_conflict`. The client reads `/jobs/job-42`:

| Answer | What the client knows |
|---|---|
| `{"status": "pending"}` | Accepted. Not effective yet |
| `{"status": "effective", "effectiveAt": "2030-03-08T09:15:00Z"}` | The price is published |
| `{"status": "rejected", "problem": {"type": "..."}}` | Nothing changed |
| `{"status": "failed", "problem": {"type": "..."}}` | Something may have changed. The problem says what |

If the 202 gets lost, the client sends the same request again with the same key. It gets the same monitor, and the price is published once.

## Withdraw against erase

Both calls are a DELETE. The path names what stops being available there, and the action says what happens to the data.

| | Withdraw | Erase history |
|---|---|---|
| Path | `/forecasts/{id}/publication` | `/forecasts/{id}/history` |
| `effect` | `retire` | `erase` |
| `target` | `hotel.demand.forecast` | `hotel.demand.forecast` |
| `from`, `to` | `published`, `withdrawn` | None |
| `erases` | None | `hotel.demand.forecast_history` |
| Afterwards | The forecast and its history stay readable | The history is gone for good. The forecast stays |

## Actions available now

A caller reads a published forecast. The caller has `forecast.read`, `forecast.write`, `forecast.publish` and `job.read`, but not `forecast.erase`. The response shows, among other fields:

```yaml
id: fc-2030-03
state: published
availableActions:
  - {action: hotel.demand.forecast.replace, available: false, reason: state}
  - {action: hotel.demand.forecast.annotate, available: true, href: /forecasts/fc-2030-03}
  - {action: hotel.demand.forecast.publish, available: false, reason: state}
  - {action: hotel.demand.forecast.withdraw, available: true, href: /forecasts/fc-2030-03/publication}
```

- `replace` and `publish` need a draft, so the state blocks them.
- `erase_history` has no entry, because this caller has no permission for it. The response does not say so.
- The list is advice. The server checks permission, state and version again on each call.

## RevPAR in a response

The hotel catalog defines RevPAR as a ratio of two other measures. A field names its concept beside its type:

```yaml
bookingsRevpar:
  $ref: "#/components/schemas/MetricValue"
  x-concept: hotel.bookings.revpar
```

The response then carries the definition and the qualifiers:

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

A variant has its own id and a label that names the difference, such as `RevPAR (nights with bookings only)`.

Two measures of the group `hotel.rooms_performance` need not count the same room nights, so a client must not add them up. Bookings capacity adds up across properties and nights, not across segments. For a total across segments, query again without that grouping.

Where revenue adds up depends on the dataset. This shortened example shows the form:

```yaml
aggregation:
  kind: sum
  sumOverByDataset: {flagship: [property, night, segment], compact: [night, segment, room_type_name]}
  onlyIf: {property: {currencyBasis: group_default}}
  neverTogether: {compact: [[room_type_name, segment]]}
```

## Compare a daily result with a summary

A summary can divide correctly and still be wrong. The reconciliation test R1 of the profile finds this.

For the [synthetic contract](../tests/fixtures/openapi.yaml), use the matched bookings dataset and the same property on March 1 and 2, 2030. The test fixes these conditions externally.

| Row | Revenue | Capacity | RevPAR |
|---|---:|---:|---:|
| March 1 | 9,000 | 100 | 90 |
| March 2 | 1,000 | 50 | 20 |
| Summary | 10,000 | 150 | 66.67 |

Sum revenue (9,000 + 1,000) and capacity (100 + 50). Check each sum against the summary before dividing and rounding the final result to cents. The average of 90 and 20 is 55, which is not the RevPAR of the two nights.

A summary returning 12,000 / 150 = 80 fails even though the division is correct. See [the executable example](../tests/test_rollup.py).

## Rules of the hotel catalog

These rules bind the [hotel catalog](../catalog/revpar.yaml) and every API that uses it. They apply now, in addition to the profile.

1. The currency rules of the profile also mean: do not derive a currency from the hotel.
2. `currencyBasis` is either `group_default` (converted to the group currency) or `property_local`. Rule 3 has the only exception.
3. One catalog source, adjusted capacity, states no basis. Its only value is `not_stated`. No other concept may use that value.
4. For bookings, `asOf` is the date for which reservations count as on the books.
5. A count with the code `room_night` may add up only across `property` and `night`, on every dataset. It must state this limit with `sumOver`, not with `sumOverByDataset`, `onlyIf` or `neverTogether`. The kind `not_defined` is also allowed.

The linter checks rule 5, because the hotel catalog declares the limit in its map `units`. A catalog that uses `room_night` without `units` is not checked for the limit. The linter also checks that a response uses only the values of `currencyBasis` that the catalog allows for each concept. It does not check that the catalog itself keeps to rules 2 and 3, and it does not check rules 1 and 4.

### Settled for the pilot implementation

- The pilot uses the label RevPAR for four meanings, so there are four ids: `hotel.bookings.revpar`, `hotel.bookings.revpar_nights_with_bookings`, `hotel.market.revpar` and `hotel.adjusted.revpar`.
- The two bookings ids stay separate because their denominators differ. One counts every night in the period, the other only nights with a booking row in the queried group.
- A move from `not_defined` to a defined `sumOver` needs a new id.

### Open

- The market and adjusted sources do not state net or gross. When they do, reword the definitions and raise the revisions.
- The adjusted source does not state its currency basis. A proven basis changes a qualifier, so after release it needs a new id.
- One response cannot hold two currencies or two bases. A list of properties with different local currencies needs a rule before it can conform.
