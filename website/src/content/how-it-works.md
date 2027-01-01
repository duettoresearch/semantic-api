# How a semantic API works

Ask an agent for revenue per available room. It finds two fields called `revpar`. Both are numbers, both are in dollars, and both come from the same hotel. How does it know which one to use?

The question a client needs to answer is **what did the producer count?** A semantic API makes that answer part of the contract. This page is about numbers. [What a call does](operations.md) is about operations.

## Give the calculation an identity

In the [RevPAR example](example.md), counting every night gives $60. Counting only nights with a booking gives $120. The catalog assigns different IDs to these two concepts. It groups both under rooms performance. That grouping is the taxonomy. The relationships between revenue, capacity and the ratio tell a client how the measures depend on each other.

## Bind the field once

The OpenAPI field keeps its schema and points to the concept that gives it meaning.

```yaml
bookingsRevpar:
  $ref: "#/components/schemas/MetricValue"
  x-concept: hotel.bookings.revpar
```

A daily report and a period summary can use that same ID. A change to the calculation requires a new ID. A wording correction can keep the ID and advance the revision.

## Put the evidence in the answer

A response at the profile’s P2 level carries the definitions, units, qualifiers and both parts of the ratio. At P3 it also identifies the source snapshot and distinguishes missing values from zero. These two snippets show what that distinction looks like for a single field.

```json
{"state":"present","value":0}
```

```json
{"state":"not_captured","value":null}
```

A dashboard can plot the first value and leave a gap for the second. An agent can explain why the gap exists. See the [complete response examples](../../../tests/fixtures/openapi.yaml).

## Use the same meaning through MCP

An agent with HTTP access can read the contract directly. A client that requires MCP can use an adapter generated from the same operations. The adapter should carry through the definitions, evidence and access restrictions. The demo here uses synthetic data and makes no calls to the pilot implementation.

## Check two operations together

Run the [conformance tests](../../../README.md#test) to see what a schema alone can miss. A summary may divide revenue by capacity correctly while disagreeing with the daily reports about total revenue. The reconciliation test checks both totals before comparing the ratio.
