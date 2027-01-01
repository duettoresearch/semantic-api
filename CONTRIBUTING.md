# How to contribute

Semantic API is a draft, and reports from other domains and other APIs help to test it. You take part through [issues](https://github.com/duettoresearch/semantic-api/issues) and [pull requests](https://github.com/duettoresearch/semantic-api/pulls) on GitHub.

## Before you start

- **Who decides.** Duetto maintains the draft and decides what is merged.
- **Licence.** This project uses the [Apache License 2.0](LICENSE). A contribution that you send is under the same licence, as section 5 of it says.
- **Synthetic data only.** Invent every name, id and number. Do not post data, contracts or credentials of a real company, customer or person.
- **Security.** Report a vulnerability through GitHub private vulnerability reporting: select **Report a vulnerability** under the Security tab. Do not open a public issue or pull request for it. See [the security policy](https://github.com/duettoresearch/semantic-api/blob/main/SECURITY.md).

## What to report

Open an issue when you find one of these:

- a rule in the [profile](docs/profile.md) that is unclear, wrong or impossible to follow;
- a rule that does not fit your domain;
- a contract that the linter accepts although it breaks a rule, or refuses although it follows the rules;
- an error in an example or on the site.

Check the [known gaps](README.md#known-gaps) of the linter first. For a linter fault, add the smallest contract and catalog that show it, the command, and its output.

## Propose a rule

Open an issue before you write a pull request. Say these three things:

1. **The problem.** What does a client get wrong today, or what can it not find out?
2. **An example contract.** Show a short, synthetic part of an OpenAPI contract that has the problem. Then show the same part with your rule applied.
3. **The effect on existing contracts.** Which contracts that conform today would no longer conform? Does the rule need a new id, a new revision or a new major version?

Say also whether a linter can check the rule, or only a test against a running server. The rules of the profile must fit any domain. A rule for one domain belongs to the catalog of that domain.

## Propose a concept

This repository has two hotel catalogs, one for [measures](catalog/revpar.yaml) and one for [actions](catalog/rms.yaml). To propose a concept for one of them, say the same three things, and add:

- the id, the label and the definition;
- for a measure, its unit, its qualifiers and the dimensions it adds up across;
- for an action, its target, its effect, its permissions and its side effects;
- the closest existing concept, and why its id does not fit.

A concept from another domain is useful as an example of a problem. Its catalog belongs with the API that uses it.

## Send a pull request

1. Keep to one change, and link the issue.
2. Add a test for a change to the linter. Show that the test fails without the change.
3. Raise the `revision` of a concept when its text changes. A change of meaning needs a new id. See [the compatibility rules](docs/profile.md#7-compatibility).
4. Run the checks below, and put the result in the pull request.

## Run the checks

[Install](README.md#install) the tools first. Then run the linter on [the three example pairs](README.md#lint), and run its tests from the root of the repository:

```sh
uv run --locked pytest
```

If you change a document or the site, build and test the site too. It needs Node 24 or newer and pnpm 11.

```sh
cd website
pnpm install --frozen-lockfile
pnpm build
pnpm test
```
