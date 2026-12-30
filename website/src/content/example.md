# Which nights count?

Revenue per available room (RevPAR) divides room revenue by room capacity over a period. The word *available* hides a decision. Which nights belong in the denominator?

## One hotel, two answers

A 100-room hotel has $12,000 in accommodation revenue on Friday. Saturday has no booking row in the group we queried. Both nights have 100 rooms of physical capacity. These figures are synthetic.

| Measure | Revenue | Room nights counted | RevPAR |
| --- | ---: | ---: | ---: |
| Every night | $12,000 | 200 | $60 |
| Only nights with bookings | $12,000 | 100 | $120 |

If an agent reports a 100% increase between those results, it has mistaken a change in definition for a change in performance.

## Look up the concept

The [catalog](../../../catalog/revpar.yaml) gives each formula its own permanent identifier. For the all-nights measure, the relevant part of the catalog reads

```yaml
hotel.bookings.revpar:
  aggregation:
    kind: ratio
    numerator: hotel.bookings.accommodation_revenue
    denominator: hotel.bookings.capacity_all_nights
```

For the second measure the denominator is `hotel.bookings.capacity_nights_with_bookings`. Keep both IDs in the response alongside their definitions when showing the two measures together.

## Check the arithmetic

Here is a different pair of nights, taken from the [test fixture](../../../tests/fixtures/openapi.yaml). The first night has $9,000 in revenue on 100 room nights. The second has $1,000 on 50. The simple average of $90 and $20 gives $55. Adding the parts first gives $10,000 divided by 150, or **$66.67**.

The [reconciliation test](../../../tests/test_rollup.py) also checks whether the summary revenue and capacity match the daily totals. A summary can divide two wrong inputs perfectly.

## Before you combine results

Check that the population, period, currency basis and snapshot agree. Check that both parts can be summed over the grouping you need. If capacity repeats across market segments, ask for a total without that grouping.

Read the [profile](../../../docs/profile.md) for the rules and [run the checks](../../../README.md#test) against the synthetic examples.
