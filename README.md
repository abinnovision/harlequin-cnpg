# harlequin-cnpg

A [Harlequin](https://harlequin.sh) adapter for [CloudNativePG](https://cloudnative-pg.io) clusters. Point it at a CNPG `Cluster` by name: it reads the credentials from the cluster's secret, opens a `kubectl port-forward` to the cluster service and connects through the Postgres adapter. The port-forward stops when Harlequin quits.

## Install

Install from a release tag of this repository; uv builds the package from the source at that tag.

```bash
uv tool install harlequin --with git+https://github.com/abinnovision/harlequin-cnpg@v0.1.0
```

With [mise](https://mise.jdx.dev):

```toml
[tools]
"pipx:harlequin" = { version = "2.18.0", uvx_args = "--with git+https://github.com/abinnovision/harlequin-cnpg@v0.1.0" }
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

It reads `<cluster>-<secret>` for `username` (or `user`), `password` and `dbname`, and forwards `svc/<cluster>-<service>`.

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

Releases are cut by [tallyrelease](https://github.com/abinnovision/tallyrelease) from conventional commits. Merging the release PR bumps the version in `pyproject.toml`, tags it as `v<version>` and creates the GitHub release. The package is not published to PyPI; install it from a tag as shown above.

## License

[Apache-2.0](LICENSE)
