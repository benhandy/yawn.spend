"""Disposable local PostgreSQL transport and rollback exercise. No remote endpoint."""
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import secrets
import socket
import subprocess
from tempfile import TemporaryDirectory

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
import psycopg
from psycopg import sql

HOST = "db.rehearsal.test"


def certificate(folder, name, signer=None):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    identity = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
    now = datetime.now(timezone.utc)
    template = (x509.CertificateBuilder().serial_number(x509.random_serial_number())
                .subject_name(identity).issuer_name(signer[0] if signer else identity)
                .not_valid_before(now - timedelta(minutes=5)).not_valid_after(now + timedelta(hours=1))
                .public_key(key.public_key())
                .add_extension(x509.BasicConstraints(ca=signer is None, path_length=None), critical=True))
    if signer:
        template = template.add_extension(x509.SubjectAlternativeName([x509.DNSName(HOST)]), critical=False)
        (folder / "server.key").write_bytes(key.private_bytes(serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    cert = template.sign(signer[1] if signer else key, hashes.SHA256())
    (folder / (name + ".crt")).write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return identity, key


def check(folder):
    from enterprise.boundaries import hosted_options

    for key in tuple(os.environ):
        if key.startswith("PG"):
            del os.environ[key]
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    db = folder / "db"
    subprocess.run(["initdb", "-D", db, "--locale=C", "-E", "UTF8", "--auth-local=trust",
                    "--auth-host=scram-sha-256"], check=True, stdout=subprocess.DEVNULL)
    certificate(db, "server", certificate(db, "root"))
    certificate(db, "unrelated")
    (db / "pg_hba.conf").write_text("local all all trust\nhostssl spend runtime 127.0.0.1/32 scram-sha-256\n")
    with (db / "postgresql.conf").open("a") as config:
        config.write("\nssl=on\nssl_min_protocol_version='TLSv1.2'\npassword_encryption='scram-sha-256'\n")
    control = ["pg_ctl", "-D", db, "-w"]
    subprocess.run([*control, "-l", os.devnull, "-o", f"-k {folder} -h 127.0.0.1 -p {port}", "start"],
                   check=True, stdout=subprocess.DEVNULL)
    try:
        password = secrets.token_urlsafe(48)
        with psycopg.connect(host=str(folder), port=port, dbname="postgres", autocommit=True) as admin:
            admin.execute("CREATE ROLE migrate NOLOGIN")
            admin.execute("CREATE DATABASE spend OWNER migrate")
            admin.execute(sql.SQL("CREATE ROLE runtime LOGIN PASSWORD {}").format(sql.Literal(password)))
        with psycopg.connect(host=str(folder), port=port, dbname="spend", autocommit=True) as admin:
            admin.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
            admin.execute("GRANT CREATE ON SCHEMA public TO migrate")
            admin.execute("SET ROLE migrate")
            try:
                with admin.transaction():
                    admin.execute("CREATE TABLE rollout (id integer PRIMARY KEY)")
                    admin.execute("INSERT INTO rollout VALUES (1), (1)")
            except psycopg.errors.UniqueViolation:
                pass
            if admin.execute("SELECT to_regclass('public.rollout')").fetchone() != (None,):
                raise RuntimeError("Partial migration persisted")
            admin.execute("CREATE TABLE rollout (id integer PRIMARY KEY)")
            admin.execute("GRANT SELECT ON rollout TO runtime")
        profile = hosted_options(dict(SPEND_HOST="app.example.test", SPEND_SECRET=secrets.token_urlsafe(64),
            PGHOST=HOST, PGDATABASE="spend", PGUSER="runtime", PGPASSWORD=password,
            PGSSLROOTCERT=str(db / "root.crt")))["DATABASES"]["default"]
        options = dict(hostaddr="127.0.0.1", port=port, host=profile["HOST"], dbname=profile["NAME"],
                       user=profile["USER"], password=profile["PASSWORD"], connect_timeout=4,
                       **profile["OPTIONS"])
        with psycopg.connect(**options) as client:
            tls, version = client.execute("SELECT ssl, version FROM pg_stat_ssl WHERE pid=pg_backend_pid()").fetchone()
            if not tls or version not in ("TLSv1.2", "TLSv1.3"):
                raise RuntimeError("Unexpected transport")
            client.execute("SELECT * FROM rollout")
            try:
                client.execute("CREATE TABLE forbidden (id integer)")
            except psycopg.errors.InsufficientPrivilege:
                client.rollback()
            else:
                raise RuntimeError("Runtime gained DDL")
        for mismatch in (dict(host="wrong.rehearsal.test"), dict(sslrootcert=str(db / "unrelated.crt")),
                         dict(sslmode="disable")):
            try:
                psycopg.connect(**(options | mismatch)).close()
            except psycopg.OperationalError:
                continue
            raise RuntimeError("Unexpected database transport accepted")
        with psycopg.connect(**options) as client:
            client.execute("SELECT * FROM rollout")
        print(version, "verify-full, trust, name, plaintext refusal, role split and transactional rollback passed")
    finally:
        subprocess.run([*control, "-m", "fast", "stop"], check=True, stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    os.umask(0o077)
    with TemporaryDirectory(prefix="tls-", dir="/tmp") as temp:
        check(Path(temp))
