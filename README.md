# `ci-actions`

Composite actions shared by this account's workflows, so a change to how a
credential is obtained is one commit rather than thirty.

## This repository stays private, and carries no licence

It names this LAN and its servers - the forge's own hostname, the shape of
the estate's secrets, which hosts hold what. That is why there is no
`LICENSE` here and why publishing it is not a tidying job somebody can do
later: the contents would have to be generalised first, and then GPLv3 would
be welcome.

`mint-github-token/action.yml` is already generic - every address it uses is
an input, defaulting to empty - so generalising means rewriting what is
around it, not the action.

## `mint-github-token`

Hands a workflow a GitHub token that may push to its mirror, asking OpenBao
first and falling back to a long-lived secret while OpenBao cannot answer.

```yaml
    enable-openid-connect: true
    steps:
      - name: Mint a token for the GitHub mirror
        id: mirror-token
        uses: https://forgejo.bobbalisa.org/pillarsdotnet/ci-actions/mint-github-token@main
        with:
          fallback-token: ${{ secrets.MIRROR_TOKEN }}
      - name: Push
        env:
          MIRROR_TOKEN: ${{ steps.mirror-token.outputs.token }}
```

`enable-openid-connect: true` is required. Without it the forge mints no id
token, the action finds nothing to authenticate with, and every run quietly
takes the fallback.

### Why it exists

`MIRROR_TOKEN` expires 2027-03-10 and all thirty mirrors stop pushing that
day. Moving its bytes into OpenBao would not change that: a credential expires
where it was issued. What removes the date is a GitHub App whose installation
tokens are minted per run, and this action is the seam that makes swapping to
one a single-file change.

It also decides nothing it does not have to. The workflow-facing contract is
an input and two outputs; whether the token comes from a secrets engine
holding the App key or from `transit` signing the App `JWT` is a detail behind
that contract, and changing it later touches this file alone.

### What is not built yet

**The OpenBao side.** No GitHub secrets engine is mounted, no `jwt` auth role
exists, and `bao-addr` defaults to empty, so every call falls back to the
secret and says why. Adding the action to a workflow changes nothing it does
today.

Finishing it means mounting an engine at `github/`, configuring a `jwt` auth
role that accepts this forge's id tokens, writing a permission set named
`mirror`, and setting `bao-addr`. Two candidates for the engine:

| plugin | note |
| ------ | ---- |
| [`rknightion/openbao-plugin-secrets-github`](https://github.com/rknightion/openbao-plugin-secrets-github) | `OpenBao`-native, 4 stars, `v0.2.0`, one maintainer |
| [`martinbaillie/vault-plugin-secrets-github`](https://github.com/martinbaillie/vault-plugin-secrets-github) | 331 stars, `v2.4.0`, built for Vault; loading it on `OpenBao` is untested |

Both expose the same `github/token/<set>` read, so the action works against
either without edits.

### Watching the migration

Every run prints which path it took, and `source` says the same as an output:

- `credential: minted by OpenBao, expires with this run`
- `credential: the long-lived secret, because <reason>`

The secret can be deleted when no mirror reports the second. Until then the
fallback is what keeps thirty mirrors working, so leave it in place.

### Why no `jq`

The `docker` label resolves to the Node image, which carries `curl` and no
`jq`, and installing one would add an apt fetch to every mirror run. All
three responses are fixed-shape single-string fields, so a scoped `grep`
reads them without a dependency.
