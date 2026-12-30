import base64
import json
import os
import stat
from unittest.mock import Mock

import pytest
from harlequin.exception import HarlequinConnectionError
from harlequin.plugins import load_adapter
from harlequin_postgres import HarlequinPostgresAdapter

from harlequin_cnpg import HarlequinCnpgAdapter

SECRET = {
    k: base64.b64encode(v.encode()).decode()
    for k, v in {"username": "app", "password": "secret", "dbname": "app"}.items()
}
USER_SECRET = {
    "user": SECRET["username"],
    "password": SECRET["password"],
    "dbname": SECRET["dbname"],
}


@pytest.fixture
def fake_kubectl(tmp_path, monkeypatch):
    """A kubectl that serves the app secret and fails every port-forward."""
    log = tmp_path / "calls"
    script = tmp_path / "kubectl"
    script.write_text(
        "#!/bin/sh\n"
        f'echo "$@" >> {log}\n'
        'case "$*" in\n'
        f"  *'get secret pg-app'*) echo '{json.dumps({'data': SECRET})}' ;;\n"
        f"  *'get secret pg-user'*) echo '{json.dumps({'data': USER_SECRET})}' ;;\n"
        "  *'get secret'*) echo 'secrets not found' >&2; exit 1 ;;\n"
        "  *port-forward*) echo 'service not found' >&2; exit 1 ;;\n"
        "esac\n"
    )
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ['PATH']}")
    return log


def test_registered_as_harlequin_adapter():
    assert load_adapter("cnpg") is HarlequinCnpgAdapter


def test_requires_cluster():
    with pytest.raises(HarlequinConnectionError) as err:
        HarlequinCnpgAdapter(conn_str=[]).connect()
    assert err.value.title == "No CNPG cluster given"


def test_missing_secret(fake_kubectl):
    adapter = HarlequinCnpgAdapter(conn_str=["other"], namespace="db")
    with pytest.raises(HarlequinConnectionError) as err:
        adapter.connect()
    assert err.value.title == "Could not read secret other-app"


def test_reads_secret_then_forwards_service(fake_kubectl):
    adapter = HarlequinCnpgAdapter(
        conn_str=[], cluster="pg", namespace="db", context="ctx", service="ro"
    )
    with pytest.raises(HarlequinConnectionError) as err:
        adapter.connect()
    assert err.value.title == "kubectl port-forward svc/pg-ro failed"
    calls = fake_kubectl.read_text().splitlines()
    assert calls[0] == "--context ctx --namespace db get secret pg-app -o json"
    assert calls[1].startswith("--context ctx --namespace db port-forward svc/pg-ro ")


@pytest.mark.parametrize("secret", ["app", "user"])
def test_reads_user_from_username_or_user_key(fake_kubectl, monkeypatch, secret):
    monkeypatch.setattr(HarlequinCnpgAdapter, "_start_forward", lambda self: 5432)
    monkeypatch.setattr(HarlequinPostgresAdapter, "connect", lambda self: Mock())
    adapter = HarlequinCnpgAdapter(conn_str=["pg"], secret=secret)
    adapter.connect()
    assert adapter.options["user"] == "app"
