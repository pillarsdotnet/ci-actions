# `ci-actions`

Composite actions shared by a `Forgejo` account's workflows, so changing how a
credential is obtained is one commit rather than one per repository.

## `mint-github-token`

Hands a workflow a GitHub token that may push to its mirror, asking OpenBao
first and falling back to a long-lived secret while OpenBao cannot answer.

```yaml
jobs:
  mirror:
    runs-on: docker
    enable-openid-connect: true
    steps:
      - name: Mint a token for the GitHub mirror
        id: mirror-token
        uses: https://forge.example.org/OWNER/ci-actions/mint-github-token@main
        with:
          fallback-token: ${{ secrets.MIRROR_TOKEN }}
          bao-addr: https://openbao.example.org:8200
      - name: Push
        env:
          MIRROR_TOKEN: ${{ steps.mirror-token.outputs.token }}
        run: |
          git push --force \
            "https://x-access-token:${MIRROR_TOKEN}@github.com/$GITHUB_REPOSITORY.git" \
            "HEAD:refs/heads/main"
```

### Inputs

| input            | default   | meaning                                                    |
| ---------------- | --------- | ---------------------------------------------------------- |
| `fallback-token` | `""`      | Long-lived secret to use while OpenBao cannot answer.      |
| `bao-addr`       | `""`      | OpenBao address. Empty disables the OpenBao path entirely. |
| `bao-role`       | `mirror`  | The `jwt` auth role the job logs in as.                    |
| `permission-set` | `mirror`  | Named set read under `github/token/`.                      |
| `audience`       | `openbao` | Audience claim requested in the id token.                  |

### Outputs

| output   | meaning                                           |
| -------- | ------------------------------------------------- |
| `token`  | A token that may push to the repository's mirror. |
| `source` | `openbao` or `fallback`.                          |

### `enable-openid-connect` is required

Without it the forge mints no id token, the action finds nothing to
authenticate with, and every run quietly takes the fallback. It is a job-level
key, not a step-level one.

### Why this exists

A fine-grained GitHub token expires on a fixed date, and every mirror that
uses one stops pushing that day. Moving its bytes into a secrets manager does
not change that: a credential expires where it was issued. What removes the
date is a GitHub App, whose installation tokens are minted per run and last
about an hour.

Routing the request through an action makes that swap a single-file change.
The workflow-facing contract is one input and two outputs; whether the token
comes from a secrets engine holding the App key, or from `transit` signing the
App `JWT` client-side, sits behind the contract.

It is also why the OpenBao path needs no bootstrap secret. The forge signs a
claim about the run, OpenBao's `jwt` auth verifies it, and nothing has to be
stored anywhere for the workflow to prove who it is.

### The OpenBao side is not included

`bao-addr` defaults to empty, so the action falls back and says why until an
operator configures the other half: an engine mounted at `github/`, a `jwt`
auth role that accepts the forge's id tokens, and a permission set. Two
candidate engines:

| plugin                                                                                                      | note                                                         |
| ----------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------ |
| [`rknightion/openbao-plugin-secrets-github`](https://github.com/rknightion/openbao-plugin-secrets-github)   | `OpenBao`-native, fork of the one below                      |
| [`martinbaillie/vault-plugin-secrets-github`](https://github.com/martinbaillie/vault-plugin-secrets-github) | Mature, built for Vault; loading it on `OpenBao` is untested |

Both expose the same `github/token/<set>` read, so the action works against
either without edits. Signing the App `JWT` with `transit` needs no plugin at
all and is the third option.

### Watching a migration

Every run prints the path it took, and `source` says the same as an output:

- `credential: minted by OpenBao, expires with this run`
- `credential: the long-lived secret, because <reason>`

The secret can be deleted once no workflow reports the second. Until then the
fallback is what keeps the mirrors working.

### Why no `jq`

On `Forgejo`, the `docker` label resolves to the Node image, which carries `curl` and
no `jq`, and installing one would add an apt fetch to every run. All three
responses are fixed-shape single-string fields, so a scoped `grep` reads them
without a dependency.

### Fetching this action requires a public repository

A `Forgejo` runner clones an action over HTTPS with no credentials:

```text
☁️  git clone 'https://forge.example.org/OWNER/ci-actions' # ref=main
```

Against a private repository that fails with `unable to probe object format`
before any step runs, so a workflow referencing it cannot even reach its own
fallback. Keep this repository public, and keep anything site-specific in the
workflows that call it rather than here.

## Licence

GPLv3. See `LICENSE`.
