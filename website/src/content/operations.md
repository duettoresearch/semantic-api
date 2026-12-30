# What a call does

An agent finds two operations in a hotel API. Both are a POST on the same price recommendation. One calculates what a new price would do. The other sends that price to the systems that sell the rooms. How does the agent know which one is safe to try?

The method does not tell it. A name or a description may help, but software cannot rely on free text. A semantic API gives the call an **action**: a concept in the catalog with a permanent id and a stated effect.

**The profile is a draft and can still change.** The linter in this repository checks a contract against the rules for actions. Nothing here tests a running server, so the rules for how a server behaves are only proposed. The hotel, the paths and the data on this page are invented.

## The contract names the action

The operation points to its action in the catalog:

```yaml
/rate-recommendations/{id}:simulate:
  post:
    x-action:
      id: hotel.pricing.rate_recommendation.simulate
      target: id
      inputs: {rate: {in: body, name: rate}, revision: {in: body, name: revision}}
```

The catalog says what the action works on, what it changes, who may use it, which permissions it needs, and whether a repeat is safe. Two versions of an API can point to the same action, so its meaning stays the same when the path changes.

## Simulate or publish

Both calls are a POST and take the same inputs.

| Question | Simulate | Publish |
|---|---|---|
| What does it do? | Calculates a result and keeps nothing (`compute`) | Moves the recommendation from proposed to published (`transition`) |
| Does it reach another system? | No | Yes |
| Is it done when it answers? | Yes | No, it is only accepted |
| How can a client repeat it safely? | Send it again | Send it again with the same key |

An agent can simulate freely. Before it publishes, it can see that the call has an effect elsewhere, and ask a person.

## Withdraw or erase

Both calls are a DELETE. HTTP says that something stops being available at that address. It does not say whether the data is gone.

| Question | Withdraw a forecast | Erase its history |
|---|---|---|
| What does it do? | Takes the forecast out of use (`retire`) | Destroys the history (`erase`) |
| Can you still read the data? | Yes, the forecast and its history | The forecast yes, the history no |
| Can it be undone? | The data is still there | No |

## Accepted is not effective

Some calls take time. The server first answers that it has **accepted** the request. The change is **effective** only later, or never.

A publish call gets this answer:

```json
{"status": "accepted", "monitor": "/jobs/job-42"}
```

The price is not published yet. The client reads the monitor until it knows the outcome:

| Status | Meaning |
|---|---|
| `pending` | Accepted, and not effective yet |
| `effective` | The change has happened |
| `rejected` | Nothing changed |
| `failed` | It went wrong. The answer says what changed |

A client that treats "accepted" as "done" reports a price that nobody can book yet.

## What can I do now?

A response can list the actions that are open to this caller at this moment. Here is part of the response for a published forecast:

```yaml
state: published
availableActions:
  - {action: hotel.demand.forecast.publish, available: false, reason: state}
  - {action: hotel.demand.forecast.withdraw, available: true, href: /forecasts/fc-2030-03/publication}
```

The forecast is already published, so it cannot be published again. It can be withdrawn. An action that the caller has no permission for is not in the list. The list is advice: the server checks every call again.

## What a check can and cannot prove

The linter checks that the contract is consistent. For example, it reports a DELETE whose action only reads.

**A linter cannot detect a mislabelled effect.** If an operation publishes a price and its action says `compute`, the contract looks correct and is false. Only a test against the running server can show it.

## Read more

- [Section 8 of the profile](../../../docs/profile.md#8-operation-semantics-actions) has the rules.
- [The hotel example](../../../docs/example-rms.md) shows all methods, from GET to OPTIONS.
- [How to contribute](../../../CONTRIBUTING.md) says how to comment on this proposal.
