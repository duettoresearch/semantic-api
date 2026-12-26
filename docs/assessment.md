# Semantic APIs: assessment and plan for the project `semantic-api`

Date: 2026-12-23. **[V]** = I read the source or ran it. **[I]** = inference. Web sources were read on 2026-12-23; the date shown is the source's own.

> **December 25 follow-up.** The [prior-art review](briefs/2026-12-25-semantic-api-prior-art.md) qualifies the initial assessment below. Existing formats already carry meaning with data. The narrower question is whether one specification requires the entire proposed contract for hotel metrics. The review found no basis for a priority claim.

## 1. Has a standard emerged?

**No. HTTP shape (OpenAPI with JSON Schema) and agent interaction (MCP) have dominant specifications, but I found no standard or widely adopted convention by which an HTTP API binds its fields to definitions and a taxonomy that travel with the data. [I]**

**Recommendation:** write a small profile of our own on OpenAPI 3.1 and JSON Schema 2020-12 (a concept catalog, a concept id on every field, definitions in every response, CI drift checks), and generate the MCP server from the same contract.

Evidence:

- The nearest effort is [Apache Ossie](https://github.com/apache/ossie) (incubating, formerly Open Semantic Interchange; last push 2026-12-23). It standardises semantic model files exchanged between data tools. Its [core spec](https://github.com/apache/ossie/blob/main/core-spec/spec.md) is a `0.3.0.dev0` draft, and an HTTP contract is not among its four layers. [V]
- The OpenAPI Initiative names compatibility with AI and agentic use as its [goal for 2027](https://openapis.org/blog/2026/12/23/end-of-year-newsletter/) (2026-12-23). Its [4.0 work](https://github.com/OAI/sig-moonwalk) lists semantics as a principle and has no formal specification yet. [V]
- The new IETF groups cover other things: [DAWN](https://datatracker.ietf.org/wg/dawn/about/) covers agent discovery and [agentproto](https://datatracker.ietf.org/wg/agentproto/about/) covers dialog management. [V for agentproto; DAWN from search summary]
- The closest IETF text is an individual [Internet-Draft on agent-friendly HTTP APIs](https://datatracker.ietf.org/doc/draft-gaikwad-agent-friendly-http-api-profile/) (2026-06-30, expires 2027-01-01). It is a checklist and no working group has adopted it. [V]
- OData has had standard unit and currency annotations for years (below). It is a full protocol, and it has not become the agent default. [V for the vocabulary; I for the second point]

## 2. Comparison

Verdicts: **adopt** (use as is), **extend** (use and add our rules), **leave** (do not use in the API; leave to MCP or to an export).

| Item and date | Covers | Maturity | Adoption evidence | Tooling | Verdict |
|---|---|---|---|---|---|
| [OpenAPI 3.2.1](https://github.com/OAI/OpenAPI-Specification/releases/tag/3.2.1), 2026-09-10 | Operations, schemas, security; 3.2 adds [nested tags](https://spec.openapis.org/oas/latest.html) | Standard [V] | [Salesforce account](https://openapis.org/blog/2026/12/23/end-of-year-newsletter/); industry default [I] | Validator 0.9.0 accepts 3.2.0 [V]; vendor support for 3.2 is partial [I] | **Extend**. Author 3.1 now; move to 3.2 when our tools do |
| [JSON Schema 2020-12](https://www.ietf.org/archive/id/draft-bhutton-json-schema-01.txt), 2022-06-10 | Shape and validation; unknown keywords are annotations | Draft; an [IETF group](https://datatracker.ietf.org/doc/charter-ietf-jsonschema/) chartered 2026-04-30 to make it a stable spec [V] | Used by OpenAPI 3.1+ and by [MCP](https://modelcontextprotocol.io/specification/2026-07-28/basic) as default [V] | Mature; ran `jsonschema` 4.26.0 [V] | **Adopt**, with `x-` keywords for concepts |
| [JSON-LD 1.1](https://www.w3.org/TR/json-ld11/), 2020-07-16 | Maps JSON keys to global identifiers | W3C Recommendation [V] | On web pages: [11.5M sites](https://www.uni-mannheim.de/dws/news/wdc-json-ld-microdata-rdfa-data-corpus-2024-published), Oct 2024 crawl [V]. That is SEO markup and says little about APIs [I] | Mature [I] | **Leave**; export a `@context` if asked |
| [RDF 1.2](https://www.w3.org/TR/rdf12-concepts/) 2026-11-16; [OWL 2](https://www.w3.org/TR/owl2-overview/) 2012-12-11 | Graph data model; formal ontology and reasoning | RDF 1.2 is a Candidate Recommendation draft; OWL 2 a Recommendation [V] | Knowledge-graph and research use; rare in product APIs [I] | Reasoners, triple stores [I] | **Leave** |
| [SKOS](https://www.w3.org/TR/skos-reference/), 2009-08-18 | Concepts, labels, broader and narrower | W3C Recommendation [V] | Library and government vocabularies [I] | Simple to generate [I] | **Extend**: copy its meaning of `broader`; export later |
| SHACL [1.0](https://www.w3.org/TR/shacl/) 2017-07-20; [1.2 draft](https://www.w3.org/TR/shacl12-core/) 2026-12-17 | Constraints on RDF graphs | Recommendation; 1.2 is a Working Draft [V] | Enterprise knowledge graphs [I] | RDF tools only [I] | **Leave**; JSON Schema does this for JSON |
| [Hydra](https://www.hydra-cg.com/spec/latest/core/); repo pushed 2026-05-10 | Hypermedia operations in JSON-LD | Community Group draft, self-described as incomplete [V] | I found little [I] | Sparse [I] | **Leave** |
| OData [4.01](https://docs.oasis-open.org/odata/odata/v4.01/os/part1-protocol/odata-v4.01-os-part1-protocol.html) 2020-04-23; 4.02 CS01 2026-10-20; [unit vocabulary](https://github.com/oasis-tcs/odata-vocabularies/blob/main/vocabularies/Org.OData.Measures.V1.md) | Query protocol with typed annotations for unit, ISO currency, scale | OASIS Standard; 4.02 committee spec [V] | SAP and Microsoft stacks [I] | Mature inside those stacks [I] | **Leave** the protocol; borrow the unit and currency annotations |
| [SDMX 3.1](https://sdmx.org/?page_id=5008), May 2025 | Statistics: concepts, code lists, hierarchies, observation status | Standard [V] | National statistics and central banks [I] | Specialist [I] | **Leave**; it is good prior art for code lists and missing values [I] |
| MCP [2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/changelog) | Tools, resources, prompts, authorization, elicitation; now stateless | Released spec [V] | Maintainers report [close to 500M SDK downloads a month](https://blog.modelcontextprotocol.io/posts/2026-07-28/) [V as their claim] | Official SDKs [V] | **Adopt** as the agent transport, generated from our contract |
| [Arazzo 1.1.0](https://spec.openapis.org/arazzo/latest.html), 2026-05-17 | Multi-call workflows over OpenAPI and AsyncAPI | OAI specification [V] | Early [I] | Limited [I] | **Leave** until a real workflow needs it |
| [Overlay 1.2.0](https://spec.openapis.org/overlay/latest.html), 2026-09-22 | Patches an OpenAPI file | OAI specification [V] | Early [I] | Several tools [I] | **Adopt** only to annotate an API we cannot edit |
| [RFC 9727](https://www.rfc-editor.org/rfc/rfc9727) `api-catalog`, June 2025 | Well-known URL listing a host's APIs | Standards Track [V] | Not measured | Trivial [I] | **Adopt** for discovery |
| [llms.txt v2.1](https://llmstxt.org/) (first 2024-09-03) | Markdown index of a site for agents | Proposal [V] | [28% of 137K sampled domains publish it; 97% of files had no request in May 2026](https://ahrefs.com/blog/llmstxt-study/) (2026-06-15) [V] | Doc platforms [I] | **Leave** |
| A2A [1.0.1](https://github.com/a2aproject/A2A/releases/tag/v1.0.1), 2026-05-28 | Agent-to-agent tasks and agent cards | Released spec [V] | [150+ supporting organisations](https://www.linuxfoundation.org/press/a2a-protocol-surpasses-150-organizations-lands-in-major-cloud-platforms-and-sees-enterprise-production-use-in-first-year), 2026-04-09 [V as their claim] | SDKs [I] | **Leave**; our API is not an agent |
| [ARD 1.0](https://github.com/ards-project/ard-spec/blob/main/spec/ard.md), 2026-12-17 | Catalog and search of MCP servers, agents, APIs | New open spec [V] | Too new to judge [I] | Conformance tool in repo [V] | **Leave**; watch |
| [WebMCP](https://webmachinelearning.github.io/webmcp/), 2026-12-23 | A web page offers tools to a browser agent | Community Group draft, not on the standards track [V] | Not measured | Browser work [I] | **Leave**; watch for the web client |
| [schema.org Actions](https://schema.org/docs/actions.html), April 2014 | Markup for possible actions on a page | Published vocabulary [V] | Narrow [I] | Few [I] | **Leave** |
| [Apache Ossie](https://github.com/apache/ossie) `0.3.0.dev0` | Datasets, metrics, relationships, [ontology with IRIs](https://github.com/apache/ossie/blob/main/ontology/ontology.md) | Incubating draft [V] | 3,039 stars; [converters](https://github.com/apache/ossie-converters) for dbt, Cube, Snowflake, Databricks, OWL and others [V that the folders exist; quality not checked] | Python SDK, validator [V that they exist] | **Leave** for now; keep our catalog mappable to it |

Stable concept identifiers, validation and hierarchies are still open items on the [Ossie roadmap](https://github.com/apache/ossie/blob/main/ROADMAP.md). [V] Do not take it as the source format yet.

## 3. MCP capabilities over plain HTTP

The split: HTTP and OpenAPI describe what a server accepts and returns. Part of MCP is a contract on what the **host application** does with a person and a model. An API cannot impose that second part on a client. [I]

| MCP capability | Plain HTTP can carry | How, or why not |
|---|---|---|
| Discovery | Yes | `/.well-known/api-catalog` (RFC 9727) to the OpenAPI file. A generic model host will not look there by itself [I] |
| Input and output schemas | Yes | Same JSON Schema 2020-12. MCP [forbids auto-fetching network `$ref`](https://modelcontextprotocol.io/specification/2026-07-28/basic), so generated tool schemas must be bundled [V] |
| Tools and actions | Yes | Operations. Read, idempotent and destructive hints map from HTTP methods plus an `x-` flag [I] |
| Resources and templates | Yes | GET URLs and URI templates. `ttlMs`/`cacheScope` map to `Cache-Control` [I] |
| Change notifications, progress, long tasks | Partly | Webhooks, SSE, `202` plus a status URL. Each API invents its own; [MCP Tasks](https://modelcontextprotocol.io/extensions/overview) is an extension [V] |
| Prompts | Text only | An endpoint can serve templates. Nothing makes a host show them as [user-selected commands](https://modelcontextprotocol.io/specification/2026-07-28/server/prompts) [V for the MCP model] |
| Server instructions | Text only | `info.description`. Nothing puts it in front of a model [I] |
| Authorization | Yes | The same OAuth RFCs: [protected resource metadata](https://www.rfc-editor.org/rfc/rfc9728), resource indicators, scope challenges. [MCP authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization) is built from them [V]. Automatic client registration is client behaviour [I] |
| Elicitation (ask the person) | Data only | A typed error can name the missing input and its schema. Only an MCP host owes the person a [review-and-decline step and a URL mode for secrets](https://modelcontextprotocol.io/specification/2026-07-28/client/elicitation) [V]. MCP now does this as [retry with `input_required`](https://modelcontextprotocol.io/specification/2026-07-28/basic/patterns/mrtr), which HTTP can imitate [I] |
| Interactive UI (MCP Apps) | No | The host renders sandboxed UI in the conversation; that is a host contract [I] |
| Model context selection and consent | No | The host decides what the model sees and which calls a person approves [I] |

So "as much of MCP in the API as possible" means: put shape, meaning, safety hints, authorization and missing-input errors in the HTTP contract, and keep a thin generated MCP adapter for the rest. The adapter adds no data rules.

## 4. The profile

"Ontology" here means the typed links between concepts (`broader`, `numerator`, `denominator`, `replacedBy`). "Taxonomy" means the `broader` tree and the code lists of dimension values.

**Simplest form:** one catalog file of concepts, and `x-concept: <id>` on every field that carries one.

| Level | Adds | Cost to run |
|---|---|---|
| P0 Shape | OpenAPI 3.1, JSON Schema, stable `operationId`, a `description` on every field | Writing only |
| P1 Concepts | Catalog file (`id`, `revision`, `label`, `definition`, `broader`, `unit`, `aggregation`, `qualifiers`), `x-concept` on fields, `GET /concepts/{id}` | One file and a lint rule. No runtime cost beyond one static read |
| **P2 Definitions with data (recommended floor)** | Each response carries `semantics` (only the concepts it uses) and `qualifiers` (currency, net or gross) | In the example, 1,050 of 1,421 response bytes for three concepts, about 260 tokens [V bytes; I tokens]. Fixed per response, not per row |
| P3 State and provenance | Each value has `state` (`present`, `not_captured`, `not_applicable`); responses carry source, snapshot, as-of | Data capture must record what it covered. The row shape changes, so existing APIs need a new version. Larger cells |
| P4 Drift gate | Tests of section 6 in CI against the last released contract | Seconds per run [I]; one baseline file to keep |
| P5 Exports (on demand) | SKOS or JSON-LD context, Ossie file, generated from the catalog | A generator and a mapping to maintain. Build only for a named consumer |

P2 is the floor because a model often sees a tool's description and input schema but not its output annotations. [I] Definitions in the response reach every caller.

Code lists use the same concept mechanism. Illustrative, not part of the validated example:

```yaml
hotel.market_segment:
  revision: 1
  definition: Why the guest booked.
  members:
    transient: {label: Transient, definition: Individual bookings.}
    group: {label: Group, definition: Block bookings under one agreement.}
```

A response sends only the members it used.

Compatibility rules:

1. A concept id is permanent and never reused.
2. A change to the computed value, unit, aggregation, population or qualifiers mints a new id. The old one stays, with `replacedBy`, for a stated period.
3. A wording fix raises `revision` and keeps the id.
4. Fields may be added within a major API version. Removing one, or changing its concept, is a new major version.
5. Clients ignore unknown fields and treat an unknown `state` as not usable.
6. Ratios aggregate from their parts and are never averaged.

## 5. Contract example

Appendix A holds one concept, `hotel.revpar` (with its two parts), in three data operations and one catalog operation. All numbers are synthetic. Validator: `openapi-spec-validator` 0.9.0 for the OpenAPI document and `jsonschema` 4.26.0 (Draft 2020-12, format checks) for the three examples. [V]

```
OK: OpenAPI 3.1.2 valid, 3 examples valid, measures bound, ratios recompute
OK: MCP Tool 'getPerformanceSummary' valid against 2026-07-28 schema.json; example valid against outputSchema
bytes: response 1421, of which semantics 1050; tool definition 4036
```

The same file with the version line set to `3.2.0` also passed. [V] The example does not yet define `GET /concepts/{id}` errors, security schemes or paging.

Why this concept: two existing definitions already share the label "RevPAR" in the local demo BI project `agentic-bi` (fictional data). [V]

- `semantic/views/bookings.view.yaml:224` is on-the-books room revenue over physical capacity, with net or gross and group-currency parameters.
- `semantic/views/market.view.yaml:108` is STR-reported revenue over STR capacity; its revenue is in property local currency.
- `/api/v1/query` returns columns with `ref`, `label` and `format`, and no definition, unit or currency (`lib/api/contract.ts:56-66`).
- `lib/semantic/compile.ts:209` turns every sum measure into `COALESCE(SUM(...), 0)`, so a group whose values are all missing or filtered out reads as 0. The code comment says this is intended.

The published AI Power Rankings semantic API (`/api/semantic/v1`, 21 operations, live on 2026-12-23) already states missing-against-zero and versioning rules and publishes a JSON Schema per operation. [V] Its rules are prose strings and I saw no concept ids. [I]

## 6. Drift tests

"Run" means the prototype in Appendix B planted the fault and caught it. [V]

| # | Fault | Check | Status |
|---|---|---|---|
| T1 | One operation sends a different definition | Sent concept equals the catalog entry | Run |
| T2 | A summary reports the mean of daily ratios | Recompute from numerator and denominator | Run |
| T3 | Missing revenue arrives as a present 0 | State follows the states of the parts | Run |
| T4 | `present` with a null value | JSON Schema `oneOf` | Run |
| T5 | One field name bound to two concepts | Name-to-concept map across schemas | Run |
| T6 | A measure with no concept | Every `MetricValue` use has a known `x-concept` | Run |
| T7 | A concept is removed | Compare with the released catalog | Run |
| T8 | Unit or aggregation changes under the same id | Same | Run |
| T9 | Definition reworded without a new revision | Same | Run |
| T10 | A field removed, retyped or newly required | `oasdiff` ([1.46.0](https://github.com/oasdiff/oasdiff), 2026-12-16) | Not run |
| T11 | Live responses differ from the contract or from each other | Call every operation on one fixture; validate; same concept, range and qualifiers give the same figure | Not built |
| T12 | Population changes while the text stays (formula edit) | Golden values on the fixture, keyed by concept id | Not built |

T12 is needed because no check of documents alone sees a changed query.

## 7. Parity test plan

Fixture: one synthetic snapshot with the four cases of the example (value, true zero, not captured, zero denominator), and two identities with different hotel grants. All three callers reach one query function.

| # | Check | Web client | Direct agent (OpenAPI) | MCP client with OAuth | Pass |
|---|---|---|---|---|---|
| Q1 | Finds the operations | Generated types | Reads `api-catalog`, then OpenAPI | `server/discover`, `tools/list` | Same operation set for the same grant |
| Q2 | Same request | `fetch` | HTTP call | `tools/call` | Equal figures, states, qualifiers, snapshot, concept revisions |
| Q3 | Meaning arrives | Tooltip text from `semantics` | Agent answers "what is this number" from the response | Same from `structuredContent` | The definition equals the catalog text |
| Q4 | Four value states | Four distinct renderings | Answer says "not captured", never 0 | Same | No state read as another |
| Q5 | No or expired token | 401 | 401 with resource metadata | 401, then the OAuth flow | No data, no listing of hotels |
| Q6 | Hotel outside the grant | Refusal | Same | Tool error | Same reply as an unknown hotel |
| Q7 | Token for another audience | Refused | Refused | Refused | 401 |
| Q8 | Revoke the grant, then call again | Refused | Refused | Refused | Effective on the next call |
| Q9 | Model reports figures | Not applicable | 20 fixed questions | Same 20 | Every figure appears in a response; misses are listed |

Run Q1-Q8 in CI. Run Q9 on demand, since it costs model calls and varies between runs. Test the MCP column with at least one real client, because a schema-valid tool can still be handled differently by a client. [I]

## 8. First three pieces of work

**W1. Profile 0.1 and catalog for rooms performance.**
1. The profile text defines P1-P3 and the six compatibility rules in under 4 pages.
2. A catalog of RevPAR, ADR, occupancy and their parts validates against a published catalog schema, and every entry names its definition source.
3. The linter fails on each of T1-T9 planted, and passes on the clean file.

**W2. Pilot on one API.**
1. Every measure and dimension in the pilot's query response has a concept id; an unbound one fails CI.
2. A response carries `semantics`, `qualifiers` and provenance, and no view shows two different concepts under one label without a distinguishing name.
3. A period with no captured data returns `not_captured`, and a measured zero returns `present` 0.

**W3. Generated MCP adapter and parity gate.**
1. Tool schemas are generated from the OpenAPI file; a hand edit fails CI.
2. A client completes OAuth against the server and Q1-Q8 pass.
3. A pull request that changes a released unit or aggregation under the same id is blocked (T8), as is a removed field (T10).

The local `agentic-bi` checkout has an MCP **client** OAuth flow and no MCP server route that my search found, so W3 builds the server. [V for the search]

## Decisions for the owner

1. **Source format for definitions.** Recommended: (a) our own small catalog on the OpenAPI contract, mappable to Ossie. Alternatives: (b) author in Ossie now and accept a moving draft; (c) OData.
2. **Pilot API.** Recommended: (a) `agentic-bi` `/api/v1`, which has a semantic layer, generates OpenAPI 3.1 and holds only fictional data. Alternatives: (b) the AI Power Rankings semantic API, public but with no hotel concepts; (c) a new synthetic reference service.
3. **Who approves a definition.** Recommended: (a) one named product owner per domain signs each new or changed concept in the pull request. Alternatives: (b) engineering alone; (c) a committee.

## Not checked

- USALI and HTNG/OpenTravel texts. Reconcile RevPAR, capacity basis (out-of-order rooms) and net or gross with USALI before W1 closes. I saw no hotel metric ontology in one search.
- Any real MCP client against the generated tool; `oasdiff`; Spectral.
- Ossie converter quality, and mapping our catalog to Ossie.
- Which MCP clients support which extensions (the official matrix did not render its marks).
- Any production system, and whether the `agentic-bi` findings show up in a running response.

---

## Appendix A: contract (`openapi.yaml`)

```yaml
openapi: 3.1.2
jsonSchemaDialect: https://json-schema.org/draft/2020-12/schema
info:
  title: Hotel performance API (synthetic example)
  version: 1.2.0
x-concept-catalog:
  version: 1.2.0
  # Served as data by GET /concepts/{conceptId}. An id is never reused.
  concepts:
    hotel.rooms_performance:
      revision: 1
      label: Rooms performance
      definition: Measures of how well a hotel sells its rooms.
    hotel.room_revenue:
      revision: 1
      label: Room revenue
      definition: Revenue from room nights for the stay dates, without food, spa or cancellation fees.
      broader: hotel.rooms_performance
      unit: {kind: money, currencyFrom: qualifiers.currency}
      aggregation: {kind: sum}
    hotel.available_room_nights:
      revision: 1
      label: Available room nights
      definition: Physical rooms multiplied by stay dates.
      broader: hotel.rooms_performance
      unit: {kind: count, code: room_night}
      aggregation: {kind: sum}
    hotel.revpar:
      revision: 2
      label: RevPAR
      definition: Room revenue divided by available room nights for the same stay dates.
      broader: hotel.rooms_performance
      unit: {kind: money, currencyFrom: qualifiers.currency, per: available_room_night}
      aggregation: {kind: ratio, numerator: hotel.room_revenue, denominator: hotel.available_room_nights}
      qualifiers: [currency, revenueBasis]
      synonyms: [revenue per available room]
paths:
  /concepts/{conceptId}:
    get:
      operationId: getConcept
      summary: Read one concept definition
      parameters:
        - {name: conceptId, in: path, required: true, schema: {type: string}}
      responses:
        "200":
          description: The definition in the current catalog
          content:
            application/json:
              schema: {$ref: "#/components/schemas/Concept"}
  /hotels/{hotelId}/daily-performance:
    get:
      operationId: getDailyPerformance
      summary: RevPAR and its parts for each stay date
      parameters:
        - {$ref: "#/components/parameters/HotelId"}
        - {$ref: "#/components/parameters/From"}
        - {$ref: "#/components/parameters/To"}
      responses:
        "200":
          description: One row per stay date
          content:
            application/json:
              schema: {$ref: "#/components/schemas/DailyPerformance"}
              example:
                semantics: &sem
                  catalogVersion: 1.2.0
                  concepts:
                    hotel.revpar:
                      revision: 2
                      label: RevPAR
                      definition: Room revenue divided by available room nights for the same stay dates.
                      broader: hotel.rooms_performance
                      unit: {kind: money, currencyFrom: qualifiers.currency, per: available_room_night}
                      aggregation: {kind: ratio, numerator: hotel.room_revenue, denominator: hotel.available_room_nights}
                      href: /concepts/hotel.revpar
                    hotel.room_revenue:
                      revision: 1
                      label: Room revenue
                      definition: Revenue from room nights for the stay dates, without food, spa or cancellation fees.
                      broader: hotel.rooms_performance
                      unit: {kind: money, currencyFrom: qualifiers.currency}
                      aggregation: {kind: sum}
                      href: /concepts/hotel.room_revenue
                    hotel.available_room_nights:
                      revision: 1
                      label: Available room nights
                      definition: Physical rooms multiplied by stay dates.
                      broader: hotel.rooms_performance
                      unit: {kind: count, code: room_night}
                      aggregation: {kind: sum}
                      href: /concepts/hotel.available_room_nights
                qualifiers: &q {currency: USD, revenueBasis: net}
                provenance: &prov {source: synthetic-pms, snapshotId: snap-0042, asOf: "2030-03-08T00:00:00Z", method: derived}
                rows:
                  - stayDate: "2030-03-01"
                    revpar: {state: present, value: 90}
                    roomRevenue: {state: present, value: 9000}
                    availableRoomNights: {state: present, value: 100}
                  - stayDate: "2030-03-02"   # sold nothing: a measured zero
                    revpar: {state: present, value: 0}
                    roomRevenue: {state: present, value: 0}
                    availableRoomNights: {state: present, value: 100}
                  - stayDate: "2030-03-03"   # revenue never arrived
                    revpar: {state: not_captured, value: null, reason: no_source}
                    roomRevenue: {state: not_captured, value: null, reason: no_source}
                    availableRoomNights: {state: present, value: 100}
                  - stayDate: "2030-03-04"   # closed: nothing to divide by
                    revpar: {state: not_applicable, value: null, reason: zero_denominator}
                    roomRevenue: {state: present, value: 0}
                    availableRoomNights: {state: present, value: 0}
  /hotels/{hotelId}/performance-summary:
    get:
      operationId: getPerformanceSummary
      summary: RevPAR over a date range, as a ratio of sums
      parameters:
        - {$ref: "#/components/parameters/HotelId"}
        - {$ref: "#/components/parameters/From"}
        - {$ref: "#/components/parameters/To"}
      responses:
        "200":
          description: One value for the range
          content:
            application/json:
              schema: {$ref: "#/components/schemas/PerformanceSummary"}
              example:
                semantics: *sem
                qualifiers: *q
                provenance: *prov
                period: {from: "2030-03-01", to: "2030-03-02"}
                revpar: {state: present, value: 45}
                roomRevenue: {state: present, value: 9000}
                availableRoomNights: {state: present, value: 200}
  /hotels/{hotelId}/performance-comparison:
    get:
      operationId: comparePerformance
      summary: RevPAR for a range against a second range
      parameters:
        - {$ref: "#/components/parameters/HotelId"}
        - {$ref: "#/components/parameters/From"}
        - {$ref: "#/components/parameters/To"}
        - {name: compareFrom, in: query, required: true, schema: {type: string, format: date}}
        - {name: compareTo, in: query, required: true, schema: {type: string, format: date}}
      responses:
        "200":
          description: Current, prior and change
          content:
            application/json:
              schema: {$ref: "#/components/schemas/PerformanceComparison"}
              example:
                semantics: *sem
                qualifiers: *q
                provenance: *prov
                current: {period: {from: "2030-03-01", to: "2030-03-02"}, revpar: {state: present, value: 45}}
                prior: {period: {from: "2029-03-02", to: "2029-03-03"}, revpar: {state: present, value: 40}}
                revparChange: {state: present, value: 5}
components:
  parameters:
    HotelId: {name: hotelId, in: path, required: true, schema: {type: string}}
    From: {name: from, in: query, required: true, description: "First stay date, included", schema: {type: string, format: date}}
    To: {name: to, in: query, required: true, description: "Last stay date, included", schema: {type: string, format: date}}
  schemas:
    MetricValue:
      type: object
      required: [state, value]
      properties:
        state: {type: string, enum: [present, not_captured, not_applicable]}
        value: {type: [number, "null"]}
        reason: {type: string}
      oneOf:
        - properties: {state: {const: present}, value: {type: number}}
        - properties: {state: {enum: [not_captured, not_applicable]}, value: {type: "null"}}
    Concept:
      type: object
      required: [revision, label, definition]
      properties:
        revision: {type: integer, minimum: 1}
        label: {type: string}
        definition: {type: string, minLength: 1}
        broader: {type: string}
        unit:
          type: object
          required: [kind]
          properties:
            kind: {enum: [money, count, ratio]}
            code: {type: string}
            currencyFrom: {type: string}
            per: {type: string}
        aggregation:
          type: object
          required: [kind]
          properties:
            kind: {enum: [sum, ratio]}
            numerator: {type: string}
            denominator: {type: string}
        qualifiers: {type: array, items: {type: string}}
        synonyms: {type: array, items: {type: string}}
        replacedBy: {type: string}
        href: {type: string, format: uri-reference}
    Semantics:
      type: object
      required: [catalogVersion, concepts]
      properties:
        catalogVersion: {type: string}
        concepts:
          type: object
          additionalProperties: {$ref: "#/components/schemas/Concept"}
    Qualifiers:
      type: object
      required: [currency, revenueBasis]
      properties:
        currency: {type: string, pattern: "^[A-Z]{3}$", description: ISO 4217 code}
        revenueBasis: {type: string, enum: [net, gross]}
    Provenance:
      type: object
      required: [source, snapshotId, asOf, method]
      properties:
        source: {type: string}
        snapshotId: {type: string}
        asOf: {type: string, format: date-time}
        method: {enum: [observed, derived, forecast]}
    Period:
      type: object
      required: [from, to]
      properties:
        from: {type: string, format: date}
        to: {type: string, format: date}
    Envelope:
      type: object
      required: [semantics, qualifiers, provenance]
      properties:
        semantics: {$ref: "#/components/schemas/Semantics"}
        qualifiers: {$ref: "#/components/schemas/Qualifiers"}
        provenance: {$ref: "#/components/schemas/Provenance"}
    PerformanceValues:
      type: object
      required: [revpar, roomRevenue, availableRoomNights]
      properties:
        revpar: {$ref: "#/components/schemas/MetricValue", x-concept: hotel.revpar}
        roomRevenue: {$ref: "#/components/schemas/MetricValue", x-concept: hotel.room_revenue}
        availableRoomNights: {$ref: "#/components/schemas/MetricValue", x-concept: hotel.available_room_nights}
    DailyPerformance:
      allOf:
        - {$ref: "#/components/schemas/Envelope"}
        - type: object
          required: [rows]
          properties:
            rows:
              type: array
              items:
                allOf:
                  - {$ref: "#/components/schemas/PerformanceValues"}
                  - type: object
                    required: [stayDate]
                    properties:
                      stayDate: {type: string, format: date}
    PerformanceSummary:
      allOf:
        - {$ref: "#/components/schemas/Envelope"}
        - {$ref: "#/components/schemas/PerformanceValues"}
        - type: object
          required: [period]
          properties:
            period: {$ref: "#/components/schemas/Period"}
    PerformanceComparison:
      allOf:
        - {$ref: "#/components/schemas/Envelope"}
        - type: object
          required: [current, prior, revparChange]
          properties:
            current: {$ref: "#/components/schemas/ComparisonSide"}
            prior: {$ref: "#/components/schemas/ComparisonSide"}
            revparChange:
              description: current minus prior; not_captured if either side is not present
              $ref: "#/components/schemas/MetricValue"
              x-concept: hotel.revpar
              x-derivation: difference
    ComparisonSide:
      type: object
      required: [period, revpar]
      properties:
        period: {$ref: "#/components/schemas/Period"}
        revpar: {$ref: "#/components/schemas/MetricValue", x-concept: hotel.revpar}
```

## Appendix B: validator and drift checks

Save the two scripts and the contract in one directory. Fetch `schema.json` from `https://raw.githubusercontent.com/modelcontextprotocol/modelcontextprotocol/main/schema/2026-07-28/schema.json`.

```sh
uv venv .venv
uv pip install --python .venv/bin/python openapi-spec-validator==0.9.0 jsonschema==4.26.0 pyyaml rfc3339-validator rfc3986-validator
.venv/bin/python -I check.py openapi.yaml
.venv/bin/python -I check.py openapi.yaml --plant
.venv/bin/python -I mcp_tool.py openapi.yaml schema.json
```

`check.py`:

```python
# usage: check.py openapi.yaml [released.yaml | --plant]
import sys, copy, yaml, jsonschema, referencing
from openapi_spec_validator import validate
from referencing.jsonschema import DRAFT202012

def load(p): return yaml.safe_load(open(p))

def examples(doc):
    for path, item in doc["paths"].items():
        for op in item.values():
            body = op["responses"]["200"]["content"]["application/json"]
            if "example" in body: yield op["operationId"], body["schema"]["$ref"], body["example"]

def check(doc, base=None):
    errs = []
    try: validate(doc)
    except Exception as e: errs.append(f"openapi: {str(e).splitlines()[0]}")
    reg = referencing.Registry().with_resource("urn:api", DRAFT202012.create_resource(doc))
    cat = doc["x-concept-catalog"]["concepts"]
    for op, ref, ex in examples(doc):
        v = jsonschema.Draft202012Validator({"$ref": "urn:api" + ref}, registry=reg,
              format_checker=jsonschema.FormatChecker())
        errs += [f"{op}: schema: {e.json_path}: {e.message[:70]}" for e in v.iter_errors(ex)]
        for cid, sent in ex["semantics"]["concepts"].items():
            want = {k: x for k, x in cat.get(cid, {}).items() if k not in ("synonyms", "qualifiers")}
            want["href"] = f"/concepts/{cid}"
            if sent != want: errs.append(f"{op}: {cid} definition differs from catalog")
        for row in ex.get("rows", [ex]):
            r, m, d = (row.get(k) for k in ("revpar", "roomRevenue", "availableRoomNights"))
            if not (r and m and d): continue
            if "present" != m["state"] or "present" != d["state"]: want = "not_captured"
            elif d["value"] == 0: want = "not_applicable"
            else: want = "present"
            if r["state"] != want or (want == "present" and (r["value"] is None or abs(r["value"] - m["value"] / d["value"]) > 0.005)):
                errs.append(f"{op}: revpar is not room_revenue / available_room_nights")
    bound = {}
    def walk(n, where):  # every MetricValue use is bound to a known concept, one per field name
        if isinstance(n, dict):
            for name, p in (n.get("properties") or {}).items():
                if "x-concept" in p and bound.setdefault(name, p["x-concept"]) != p["x-concept"]:
                    errs.append(f"field {name} means two concepts")
            if n.get("$ref", "").endswith("/MetricValue") and n.get("x-concept") not in cat:
                errs.append(f"unbound measure at {where}")
            for k, x in n.items(): walk(x, f"{where}/{k}")
        elif isinstance(n, list):
            for i, x in enumerate(n): walk(x, f"{where}/{i}")
    walk(doc["components"]["schemas"], "schemas")
    if base:  # compatibility against the last released document
        old = base["x-concept-catalog"]["concepts"]
        for cid, o in old.items():
            n = cat.get(cid)
            if n is None: errs.append(f"compat: {cid} removed"); continue
            for k in ("unit", "aggregation", "qualifiers"):
                if o.get(k) != n.get(k): errs.append(f"compat: {cid} changed {k}; mint a new id")
            if o["definition"] != n["definition"] and n["revision"] <= o["revision"]:
                errs.append(f"compat: {cid} reworded without a new revision")
    return errs

doc = load(sys.argv[1])
if len(sys.argv) > 2 and sys.argv[2] == "--plant":
    def ex(d, op): return next(e for o, _, e in examples(d) if o == op)
    plants = {
      "definition differs in one operation": lambda d: ex(d, "getPerformanceSummary")["semantics"]["concepts"]["hotel.revpar"].update(definition="Total revenue per room."),
      "mean of daily ratios": lambda d: ex(d, "getPerformanceSummary")["revpar"].update(value=44),
      "null sent as zero state": lambda d: ex(d, "getDailyPerformance")["rows"][2]["revpar"].update(state="present", value=0),
      "present with null": lambda d: ex(d, "getDailyPerformance")["rows"][0]["revpar"].update(value=None),
      "one field, two concepts": lambda d: d["components"]["schemas"]["ComparisonSide"]["properties"]["revpar"].update({"x-concept": "hotel.room_revenue"}),
      "concept removed": lambda d: d["x-concept-catalog"]["concepts"].pop("hotel.rooms_performance"),
      "unbound measure": lambda d: d["components"]["schemas"]["ComparisonSide"]["properties"]["revpar"].pop("x-concept"),
      "unit changed, same id": lambda d: d["x-concept-catalog"]["concepts"]["hotel.revpar"]["unit"].update(per="room_night"),
      "reworded, same revision": lambda d: d["x-concept-catalog"]["concepts"]["hotel.revpar"].update(definition="Other."),
    }
    for name, fn in plants.items():
        d = copy.deepcopy(doc); fn(d); found = check(d, doc)
        print(("CAUGHT " if found else "MISSED ") + name + (": " + found[-1] if found else ""))
else:
    errs = check(doc, load(sys.argv[2]) if len(sys.argv) > 2 else None)
    print("\n".join(errs) or f"OK: OpenAPI {doc['openapi']} valid, {len(list(examples(doc)))} examples valid, measures bound, ratios recompute")
    sys.exit(bool(errs))
```

`mcp_tool.py`:

```python
# usage: mcp_tool.py openapi.yaml mcp-schema-2026-07-28.json
import sys, json, re, yaml, jsonschema
doc, mcp = yaml.safe_load(open(sys.argv[1])), json.load(open(sys.argv[2]))
op = doc["paths"]["/hotels/{hotelId}/performance-summary"]["get"]
body = op["responses"]["200"]["content"]["application/json"]
def resolve(p): return doc["components"]["parameters"][p["$ref"].split("/")[-1]] if "$ref" in p else p
defs = json.loads(json.dumps(doc["components"]["schemas"]).replace("#/components/schemas/", "#/$defs/"))
ps = [resolve(p) for p in op["parameters"]]
tool = {"name": op["operationId"], "description": op["summary"], "annotations": {"readOnlyHint": True},
  "inputSchema": {"type": "object", "properties": {p["name"]: p["schema"] for p in ps},
                  "required": [p["name"] for p in ps if p.get("required")], "additionalProperties": False},
  "outputSchema": {"$ref": "#/$defs/" + body["schema"]["$ref"].split("/")[-1], "$defs": defs}}
jsonschema.validate(tool, {"$ref": "#/$defs/Tool", "$defs": mcp["$defs"]})
jsonschema.Draft202012Validator(tool["outputSchema"]).validate(body["example"])
assert "#/components/" not in json.dumps(tool)
size = lambda x: len(json.dumps(x, separators=(",", ":")))
print(f"OK: MCP Tool '{tool['name']}' valid against 2026-07-28 schema.json; example valid against outputSchema")
print(f"bytes: response {size(body['example'])}, of which semantics {size(body['example']['semantics'])}; tool definition {size(tool)}")
```

Planted-fault run:

```
CAUGHT definition differs in one operation: comparePerformance: hotel.revpar definition differs from catalog
CAUGHT mean of daily ratios: getPerformanceSummary: revpar is not room_revenue / available_room_nights
CAUGHT null sent as zero state: getDailyPerformance: revpar is not room_revenue / available_room_nights
CAUGHT present with null: getDailyPerformance: revpar is not room_revenue / available_room_nights
CAUGHT one field, two concepts: field revpar means two concepts
CAUGHT concept removed: compat: hotel.rooms_performance removed
CAUGHT unbound measure: unbound measure at schemas/ComparisonSide/properties/revpar
CAUGHT unit changed, same id: compat: hotel.revpar changed unit; mint a new id
CAUGHT reworded, same revision: compat: hotel.revpar reworded without a new revision
```
