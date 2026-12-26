<!-- for-owner -->
# What can Duetto claim about semantic APIs?

25 December 2026 · [Canonical review](https://github.com/duettoresearch/semantic-api/blob/codex/profile-review/docs/briefs/2026-12-25-semantic-api-prior-art.md) · [Specification](https://github.com/duettoresearch/semantic-api/blob/codex/profile-review/docs/profile.md)

**Recommendation.** Describe this as a Duetto implementation profile for verifiable hotel metrics. Drop any claim to have invented semantic APIs, self-describing responses, metric catalogs or generating MCP tools. Each has substantial precedent. The sources below did not establish a single standard requiring this particular combination. That leaves priority unproven.

## The test that matters

Two nights produce $9,000 on 100 available room nights and $1,000 on 50. The daily RevPAR figures are $90 and $20. A caller averaging them gets $55. The correct period result is $10,000 divided by 150, or $66.67.

Now suppose the summary says $12,000 on 150 room nights and reports $80. All three values agree with each other. A calculation check on the summary passes. Only a comparison against the daily results reveals the extra $2,000. That comparison requires evidence that the two calls used the same snapshot, currency basis, population and period, and that the days cover the period exactly once.

The [R1 test](https://github.com/duettoresearch/semantic-api/blob/codex/profile-review/tests/test_rollup.py) demonstrates that failure using synthetic data. The fixture stipulates the population and dates. General clients still need explicit query context to establish those facts. A test passing against examples provides no evidence about the accuracy of a live query.

## Closest precedents

| Existing work | Overlap with our proposal | Decision |
|---|---|---|
| [W3C SAWSDL](https://www.w3.org/TR/sawsdl/) and [RESTdesc](https://ruben.verborgh.org/publications/verborgh_afms_2011/) | Attaching model references to interface elements and machine discovery of service behavior both have long histories. | Credit the prior work. Keep the public capability contract independent of the calling agent. |
| [Orbital and Taxi](https://docs.orbitalhq.com/docs/describing-data-sources/open-api/) and [REST API Linked Data Keywords](https://datatracker.ietf.org/doc/draft-polli-restapi-ld-keywords/) | Taxi already binds OpenAPI elements to named taxonomy types. The Internet-Draft proposes JSON-LD type and context keywords. | Treat `x-concept` as a local binding. Document mappings before asking other producers to implement it. |
| [SKOS](https://www.w3.org/TR/skos-reference/), [JSON-LD](https://www.w3.org/TR/json-ld11/) and [SHACL](https://www.w3.org/TR/shacl/) | Hierarchy, term identity and graph constraints have standard representations. | Preserve a mapping from local IDs to globally scoped terms. Keep broader, replacement and formula dependency relationships distinct. Our acyclicity rule is local. |
| [SDMX-JSON](https://github.com/sdmx-twg/sdmx-json/blob/master/data-message/docs/1-sdmx-json-field-guide.md), [JSON-stat](https://json-stat.org/full/) and [RDF Data Cube](https://www.w3.org/TR/vocab-data-cube/) | These are strong counterexamples to broad novelty claims about structured observations, attached metadata, status, dimensions and integrity constraints. | Evaluate a statistical format first when exchanging whole cubes. Our narrower target is an incremental change to existing operation responses. |
| [OData Measures](https://github.com/oasis-tcs/odata-vocabularies/blob/main/vocabularies/Org.OData.Measures.V1.md) and [OData JSON](https://docs.oasis-open.org/odata/odata-json-format/v4.01/os/odata-json-format-v4.01-os.pdf) | Standard currency and unit terms, plus annotations in JSON. | Prefer established units and currencies. Separately describe the conversion basis and what happens when it is unknown. |
| [Apache Ossie](https://github.com/apache/ossie/blob/main/core-spec/spec.md), [dbt measures](https://docs.getdbt.com/docs/build/measures?version=2) and [Strata](https://github.com/strata-spec/spec/blob/main/SPEC.md) | Metric expressions, restrictions on aggregation, additivity declarations and validation already exist across these projects. | Reuse existing models where possible. Test whether aggregation limits survive export, especially a denominator repeated across segments. |
| [FastMCP](https://gofastmcp.com/integrations/openapi) and the [agent-friendly HTTP API draft](https://datatracker.ietf.org/doc/draft-gaikwad-agent-friendly-http-api-profile/) | OpenAPI tool generation already works in software. HTTP design guidance for agents is also under discussion. | Test the same operation through HTTP and MCP. Compare returned evidence, identity, errors and access limits. Count tool generation as integration work. |

## What the project adds

The proposed contract requires a producer to identify the precise business measure, carry the relevant definitions and qualifiers with the result, expose a ratio's operands, describe where they can be summed and preserve the meaning of released IDs. The conformance examples make those choices testable against other operations. The useful question is how often this prevents a wrong business answer, and at what cost in bytes, calls and maintenance.

The catalog is a small domain vocabulary with typed relationships. It currently lacks a generally reusable identity scheme across publishers, full dimension code lists and a standard way to express equivalent filters across operations. Treat its scope as one producer until those gaps are addressed. The Agentic BI pilot in [PR 582](https://github.com/bob-duetto/agentic-bi/pull/582) can return only IDs for ratio components. That falls short of the profile's requirement to supply both values and definitions. Web, HTTP and OAuth MCP parity remains to be demonstrated.

## Scope of the search

This review covers public standards, drafts, research papers, product documentation and open-source implementations. A limited patent publication search also found [intent-based API organization](https://patents.google.com/patent/US10725836B2/en) and [typed BI result sets](https://patents.google.com/patent/US20180173750A1/en). These are adjacent leads. No claims analysis, exhaustive novelty search or freedom-to-operate opinion was performed. Recheck evolving drafts and product documentation before an external publication.
