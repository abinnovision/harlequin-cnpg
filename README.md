# harlequin-cnpg

A [Harlequin](https://harlequin.sh) adapter for [CloudNativePG](https://cloudnative-pg.io) clusters. Point it at a CNPG `Cluster` by name: it reads the credentials from the cluster's secret, opens a `kubectl port-forward` to the cluster service and connects through the Postgres adapter. The port-forward stops when Harlequin quits.

## Install

```bash
uv tool install harlequin --with harlequin-cnpg
```

With [mise](https://mise.jdx.dev):

```toml
[tools]
"pipx:harlequin" = { version = "latest", uvx_args = "--with harlequin-cnpg" }
```

`kubectl` must be on your `PATH` and able to read secrets and port-forward services in the cluster's namespace.

## Usage

```bash
harlequin -a cnpg --cluster pg-main --namespace db
```

The cluster name can also be passed as the connection string: `harlequin -a cnpg pg-main --namespace db`.

| Option        | Default                  | Description                                            |
| ------------- | ------------------------ | ------------------------------------------------------ |
| `--cluster`   |                          | Name of the CNPG `Cluster` resource.                   |
| `--namespace` | kubeconfig namespace     | Namespace of the cluster.                              |
| `--context`   | current kubeconfig context | kubeconfig context to use.                           |
| `--service`   | `rw`                     | CNPG service: `rw` (primary), `ro` (replicas) or `r`.  |
| `--secret`    | `app`                    | Credentials secret suffix: `app` or `superuser`.       |

It reads `<cluster>-<secret>` for `username`, `password` and `dbname`, and forwards `svc/<cluster>-<service>`.

### Profiles

Save clusters as profiles in `harlequin.toml`:

```toml
[profiles.orders-prod]
adapter = "cnpg"
cluster = "orders"
namespace = "orders-production"
context = "gke_my-project_europe-west4-a_prod"
service = "ro"
read_only = true
```

```bash
harlequin --profile orders-prod
```

### Read-only

`--read-only` (`-r`) or `read_only = true` sets `default_transaction_read_only` for the session, and Harlequin refuses to start if that fails. For production, combine it with `service = "ro"`, so writes are rejected by the replica as well.

## Development

Tools are pinned in `.config/mise.toml`.

```bash
mise install
make install
yarn test-unit   # uv run pytest
yarn check       # ruff format --check and ruff check
```

The `package.json` only exists for the shared CI stack, which runs `yarn build`, `yarn check` and `yarn test-unit`. The package itself is defined in `pyproject.toml`.

## Releases

Releases are cut by [tallyrelease](https://github.com/abinnovision/tallyrelease) from conventional commits. Merging the release PR tags the version and creates the GitHub release; the `Publish PyPI` job in `.github/workflows/ci.yaml` then builds that commit and uploads it to PyPI with Trusted Publishing.

## License

[Apache-2.0](LICENSE)
