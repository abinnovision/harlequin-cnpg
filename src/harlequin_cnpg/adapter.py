from __future__ import annotations

import atexit
import base64
import json
import socket
import subprocess
import time
from collections.abc import Sequence
from typing import Any

from harlequin.exception import HarlequinConnectionError
from harlequin.options import SelectOption, TextOption
from harlequin_postgres import HarlequinPostgresAdapter
from harlequin_postgres.adapter import HarlequinPostgresConnection

CNPG_OPTIONS = [
    TextOption(name="cluster", description="Name of the CNPG Cluster resource."),
    TextOption(
        name="namespace",
        description="Namespace of the cluster. Defaults to the kubeconfig namespace.",
    ),
    TextOption(name="context", description="kubeconfig context to use."),
    SelectOption(
        name="service",
        description="CNPG service to connect to.",
        choices=["rw", "ro", "r"],
        default="rw",
    ),
    TextOption(
        name="secret",
        description="Credentials secret suffix: app or superuser.",
        default="app",
    ),
]


class HarlequinCnpgAdapter(HarlequinPostgresAdapter):
    ADAPTER_OPTIONS = CNPG_OPTIONS

    def __init__(
        self,
        conn_str: Sequence[str],
        read_only: bool = False,
        cluster: str | None = None,
        namespace: str | None = None,
        context: str | None = None,
        service: str | None = None,
        secret: str | None = None,
        **_: Any,
    ) -> None:
        super().__init__(conn_str=[], read_only=read_only)
        # The CLI does not pass option defaults, so apply them here.
        self.cluster = cluster or (conn_str[0] if conn_str else None)
        self.namespace = namespace
        self.context = context
        self.service = service or "rw"
        self.secret = secret or "app"
        self._forward: subprocess.Popen[bytes] | None = None

    @property
    def connection_id(self) -> str | None:
        return f"cnpg:{self.context or ''}/{self.namespace or ''}/{self.cluster}"

    def _kubectl(self) -> list[str]:
        cmd = ["kubectl"]
        if self.context:
            cmd += ["--context", self.context]
        if self.namespace:
            cmd += ["--namespace", self.namespace]
        return cmd

    def _read_secret(self) -> dict[str, str]:
        name = f"{self.cluster}-{self.secret}"
        try:
            out = subprocess.run(
                [*self._kubectl(), "get", "secret", name, "-o", "json"],
                capture_output=True,
                check=True,
                text=True,
            ).stdout
        except subprocess.CalledProcessError as e:
            raise HarlequinConnectionError(
                msg=e.stderr.strip(), title=f"Could not read secret {name}"
            ) from e
        data = json.loads(out)["data"]
        return {k: base64.b64decode(v).decode() for k, v in data.items()}

    def _start_forward(self) -> int:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        target = f"svc/{self.cluster}-{self.service}"
        self._forward = subprocess.Popen(
            [*self._kubectl(), "port-forward", target, f"{port}:5432"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        # shortcut: atexit misses SIGKILL, so kubectl can outlive a killed
        # Harlequin; add signal handling if that becomes a problem.
        atexit.register(self._stop_forward)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if self._forward.poll() is not None:
                err = self._forward.stderr.read().decode().strip()  # type: ignore[union-attr]
                raise HarlequinConnectionError(
                    msg=err, title=f"kubectl port-forward {target} failed"
                )
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
                return port
            except OSError:
                time.sleep(0.2)
        self._stop_forward()
        raise HarlequinConnectionError(
            msg="Timed out after 15s.", title=f"kubectl port-forward {target} failed"
        )

    def _stop_forward(self) -> None:
        if self._forward and self._forward.poll() is None:
            self._forward.terminate()
            try:
                self._forward.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self._forward.kill()

    def connect(self) -> HarlequinPostgresConnection:
        if not self.cluster:
            raise HarlequinConnectionError(
                msg="Pass --cluster or the cluster name as the connection string.",
                title="No CNPG cluster given",
            )
        creds = self._read_secret()
        port = self._start_forward()
        self.options.update(
            host="127.0.0.1",
            port=str(port),
            dbname=creds.get("dbname", "postgres"),
            user=creds.get("username") or creds["user"],
            password=creds["password"],
        )
        conn = super().connect()
        close = conn.close

        def close_and_stop() -> None:
            close()
            self._stop_forward()

        conn.close = close_and_stop  # type: ignore[method-assign]
        return conn
