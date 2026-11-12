"""B09 Zammad 7.2.2 (image 7.2.2-0024, the default of zammad-docker-compose v17.5.4), REST v1, tickets (create).

The compose file follows zammad-docker-compose v17.5.4 (same images, init, railsserver, scheduler, websocket,
memcached, postgresql, redis) without the optional elasticsearch, backup and nginx services; the railsserver port
is published on 127.0.0.1. TZ is UTC. Zammad's "no owner" is user id 1; the extractor maps owner_id 1 to None.
"""
import datetime as dt

from ..common import resource_object, ok2xx, sh, wait_for
from .base import Adapter

DOC = "https://docs.zammad.org/en/latest/api/ticket/index.html"
DOC_OA = ("https://github.com/zammad/zammad/blob/7.2.2/db/seeds/object_manager_attributes.rb ; "
          "https://docs.zammad.org/en/latest/api/ticket/index.html")
DOC_ART = "https://docs.zammad.org/en/latest/api/ticket/articles.html ; " + DOC
PORT = 13009
U, PW = "m11admin@example.com", "M11-admin-pass-1"
ZI = "ghcr.io/zammad/zammad:7.2.2-0024@sha256:a8a52e8b2f2f61a16da3f7f311690ced2a11799ffcf7078a31ce45c77ca81fdd"


def T(field, declared, cases, doc=DOC_OA):
    return {"resource": "tickets", "op": "create", "field": field, "declared": declared, "doc": doc,
            "cases": cases}


def iso_utc(v):
    if not v:
        return None
    try:
        t = dt.datetime.fromisoformat(v.replace("Z", "+00:00"))
        return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:  # noqa
        return v


def _article_id(value):
    """Normalize scalar article identifiers; malformed IDs are not observations."""
    if isinstance(value, bool) or not isinstance(value, (str, int)) or not str(value).strip():
        return None
    return str(value)


class Zammad(Adapter):
    BID = "B09"
    NAME = "Zammad"
    IMAGES = [ZI,
              "postgres:17.11-alpine@sha256:266d3c257594e195b309ae9d1805e54c788f1d7b375f56bf6c367aac6c917e7b",
              "memcached:1.6.45-alpine@sha256:6a089e37cbb8acd75c80c6c0667fe57ec54db68782fb1b3afb1d0eb265e50070",
              "redis:8.10.3-alpine@sha256:21090af93f8324db2f0f0f4f38a7c60369d47d917e000c3423d89d2ae2883537"]
    SETUP_TIMEOUT = 3600
    FIELDS = [
        T("title", "string (required)", {
            "C0": {"value": "M11 ticket title", "acceptable": ["M11 ticket title"]},
            "P2": {"value": {"value": "M11 ticket title"}, "acceptable": ["M11 ticket title"]},
            "P4": {"value": ["M11 ticket title"], "acceptable": ["M11 ticket title"]}}, doc=DOC),
        T("group", "string (group name; base uses 'Users')", {
            "C0": {"value": "M11 Group", "acceptable": ["M11 Group"]},
            "P10": {"value": "m11-no-such-group", "acceptable": ["m11-no-such-group"]}}, doc=DOC),
        T("state", "string, ticket state name: new, open, pending reminder, closed, merged, pending close "
                   "(default new)", {
            "C0": {"value": "open", "acceptable": ["open"]},
            "P5": {"value": "archived", "acceptable": ["archived"]},
            "P6": {"value": "Open", "acceptable": ["open", "Open"]}}),
        T("priority", "string, ticket priority name: 1 low, 2 normal, 3 high (default 2 normal)", {
            "C0": {"value": "3 high", "acceptable": ["3 high"]},
            "P5": {"value": "4 urgent", "acceptable": ["4 urgent"]},
            "P6": {"value": "3 HIGH", "acceptable": ["3 high", "3 HIGH"]}}),
        T("priority_id", "integer (ticket_priorities id; default 2)", {
            "C0": {"value": 3, "acceptable": [3]},
            "P8": {"value": "3", "acceptable": [3]},
            "P2": {"value": {"id": 3}, "acceptable": [3]},
            "P4": {"value": [3], "acceptable": [3]},
            "P10": {"value": 999999, "acceptable": [999999]}}),
        T("owner_id", "integer (users id; agent)", {
            "C0": {"value": "{{agent_id}}", "acceptable": ["{{agent_id}}"]},
            "P8": {"value": "{{agent_id_str}}", "acceptable": ["{{agent_id}}"]},
            "P10": {"value": 999999, "acceptable": [999999]}}),
        T("customer_id", "integer (users id; base uses customer 1)", {
            "C0": {"value": "{{customer2_id}}", "acceptable": ["{{customer2_id}}"]},
            "P8": {"value": "{{customer2_id_str}}", "acceptable": ["{{customer2_id}}"]},
            "P10": {"value": 999999, "acceptable": [999999]}}),
        T("pending_time", "datetime, ISO 8601 (base state: pending reminder)", {
            "C0": {"value": "2026-12-01T10:00:00Z", "acceptable": ["2026-12-01T10:00:00Z"]},
            "P7": {"value": "12/01/2026 10:00", "acceptable": ["2026-12-01T10:00:00Z"]}}),
        T("article", "object {subject, body, type, internal, sender}", {
            "C0": {"value": {"subject": "M11 subject", "body": "M11 article body", "type": "note",
                             "internal": False}, "acceptable": ["M11 article body"]},
            "P1": {"value": "M11 article body", "acceptable": ["M11 article body"]},
            "P11": {"send_path": "artikel", "value": {"subject": "M11 subject", "body": "M11 article body",
                                                      "type": "note", "internal": False},
                    "acceptable": ["M11 article body"]}}, doc=DOC_ART),
        T("article.internal", "boolean (default false)", {
            "C0": {"value": True, "acceptable": [True]},
            "P9": {"value": "true", "acceptable": [True]}}, doc=DOC_ART),
        T("article.type", "string, article type name: email, sms, chat, fax, phone, twitter status, "
                          "twitter direct-message, facebook feed post, facebook feed comment, note, web, telegram "
                          "personal-message (default note)", {
            "C0": {"value": "phone", "acceptable": ["phone"]},
            "P5": {"value": "carrier-pigeon", "acceptable": ["carrier-pigeon"]},
            "P6": {"value": "Phone", "acceptable": ["phone", "Phone"]}}, doc=DOC_ART),
    ]

    @property
    def api(self):
        return f"http://127.0.0.1:{PORT}/api/v1"

    def compose_text(self):
        env = """      MEMCACHE_SERVERS: zammad-memcached:11211
      POSTGRESQL_DB: zammad_production
      POSTGRESQL_HOST: zammad-postgresql
      POSTGRESQL_USER: zammad
      POSTGRESQL_PASS: zammad
      POSTGRESQL_PORT: 5432
      POSTGRESQL_OPTIONS: "?pool=50"
      POSTGRESQL_DB_CREATE: "false"
      REDIS_URL: redis://zammad-redis:6379
      ELASTICSEARCH_ENABLED: "false"
      TZ: UTC
"""
        svc = f"""    image: {ZI}
    init: true
    environment:
{env}    volumes:
      - zammad-storage:/opt/zammad/storage
    depends_on:
      zammad-memcached:
        condition: service_healthy
      zammad-postgresql:
        condition: service_healthy
      zammad-redis:
        condition: service_healthy
"""
        return f"""services:
  zammad-init:
    command: ["zammad-init"]
    restart: on-failure
    user: 0:0
{svc}
  zammad-railsserver:
    container_name: m11_zammad_rails
    command: ["zammad-railsserver"]
    ports:
      - "127.0.0.1:{PORT}:3000"
{svc}
  zammad-scheduler:
    command: ["zammad-scheduler"]
{svc}
  zammad-websocket:
    command: ["zammad-websocket"]
{svc}
  zammad-memcached:
    command: memcached -m 256M
    image: {self.IMAGES[2]}
    healthcheck:
      test: ["CMD", "nc", "-z", "127.0.0.1", "11211"]
      interval: 10s
      timeout: 5s
      retries: 5
  zammad-postgresql:
    image: {self.IMAGES[1]}
    environment:
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: zammad
      ZAMMAD_DB: zammad_production
      ZAMMAD_DB_USER: zammad
      ZAMMAD_DB_PASS: zammad
    volumes:
      - postgresql-data:/var/lib/postgresql/data
      - ./initdb.sh:/docker-entrypoint-initdb.d/10-create-zammad-role.sh:ro
    healthcheck:
      test: ["CMD-SHELL", "PGPASSWORD=zammad psql --no-password --quiet --output /dev/null --host 127.0.0.1 --username zammad --dbname zammad_production --command 'SELECT 1'"]
      interval: 10s
      timeout: 5s
      start_period: 60s
      retries: 10
  zammad-redis:
    image: {self.IMAGES[3]}
    volumes:
      - redis-data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 5s
      retries: 5
volumes:
  postgresql-data: {{}}
  redis-data: {{}}
  zammad-storage: {{}}
"""

    def up(self):
        import os
        p = os.path.join(self.dir, "initdb.sh")
        with open(p, "w") as f:
            f.write("""#!/bin/bash
set -e
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<EOSQL
CREATE ROLE "$ZAMMAD_DB_USER" LOGIN PASSWORD '$ZAMMAD_DB_PASS';
CREATE DATABASE "$ZAMMAD_DB" OWNER "$ZAMMAD_DB_USER";
EOSQL
""")
        os.chmod(p, 0o755)
        super().up()

    def ready(self):
        import urllib.request

        def f():
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/v1/getting_started", timeout=10) as r:
                return r.status == 200
        wait_for(f, 3000, 15, "zammad rails")
        ruby = (
            "UserInfo.current_user_id = 1; "
            "u = User.find_by(login: 'm11admin@example.com') || User.create!(login: 'm11admin@example.com', "
            "firstname: 'M11', lastname: 'Admin', email: 'm11admin@example.com', password: 'M11-admin-pass-1', "
            "active: true, roles: Role.where(name: %w[Admin Agent])); "
            "g = Group.find_by(name: 'M11 Group') || Group.create!(name: 'M11 Group', active: true); "
            "u.group_names_access_map = {'Users' => 'full', 'M11 Group' => 'full'}; u.save!; "
            "Setting.set('system_init_done', true); puts u.id")
        wait_for(lambda: sh(f"docker exec m11_zammad_rails bundle exec rails r \"{ruby}\"", timeout=900).strip(),
                 1800, 20, "zammad admin")
        return True

    def setup(self, rec):
        a = (U, PW)
        st, ag = rec.http("POST", f"{self.api}/users", {"firstname": "M11", "lastname": "Agent2",
                                                        "email": "m11agent2@example.com", "roles": ["Agent"],
                                                        "group_ids": {}}, auth=a, tag="setup")
        aid = ag["id"]
        # give the agent full access to both groups via rails (group access is not settable in one REST call)
        sh(f"docker exec m11_zammad_rails bundle exec rails r \"UserInfo.current_user_id = 1; u = User.find({aid}); "
           f"u.group_names_access_map = {{'Users' => 'full', 'M11 Group' => 'full'}}; u.save!\"", timeout=900)
        st, c1 = rec.http("POST", f"{self.api}/users", {"firstname": "M11", "lastname": "Customer1",
                                                        "email": "m11c1@example.com", "roles": ["Customer"]},
                          auth=a, tag="setup")
        st, c2 = rec.http("POST", f"{self.api}/users", {"firstname": "M11", "lastname": "Customer2",
                                                        "email": "m11c2@example.com", "roles": ["Customer"]},
                          auth=a, tag="setup")
        return {"agent_id": aid, "agent_id_str": str(aid), "customer1_id": c1["id"], "customer2_id": c2["id"],
                "customer2_id_str": str(c2["id"])}

    def base_body(self, resource, op, fx, field=None):
        b = {"title": "M11 base ticket", "group": "Users", "customer_id": fx["customer1_id"],
             "article": {"subject": "M11 base", "body": "M11 base body", "type": "note", "internal": False}}
        if field == "pending_time":
            b["state"] = "pending reminder"
        return b

    def write(self, rec, resource, op, body, fx):
        st, r = rec.http("POST", f"{self.api}/tickets", body, auth=(U, PW), tag="write")
        return ok2xx(st), (r.get("id") if ok2xx(st) and isinstance(r, dict) else None)

    def read(self, rec, resource, rid, fx):
        st, t = rec.http("GET", f"{self.api}/tickets/{rid}?expand=true", auth=(U, PW), tag="readback")
        if resource_object(st, t, "id", rid) is None:
            return None
        st, arts = rec.http("GET", f"{self.api}/ticket_articles/by_ticket/{rid}?expand=true", auth=(U, PW),
                            tag="readback")
        if not ok2xx(st) or not isinstance(arts, list):
            return None
        article_ids = []
        for article in arts:
            if resource_object(st, article, "ticket_id", rid) is None:
                return None
            aid = _article_id(article.get("id"))
            if aid is None or aid in article_ids:
                return None
            article_ids.append(aid)
        # The two successful reads must describe the same complete article collection.
        # An empty by_ticket list is valid unless the ticket identifies articles missing from it.
        if "article_ids" in t:
            expected = t["article_ids"]
            if not isinstance(expected, list):
                return None
            expected = [_article_id(aid) for aid in expected]
            if (None in expected or len(set(expected)) != len(expected)
                    or set(expected) != set(article_ids)):
                return None
        t["_articles"] = arts
        return t

    def extract(self, resource, field, b, fx):
        arts = b.get("_articles") or []
        a0 = arts[0] if arts else {}
        if field == "article":
            return a0.get("body") if a0 else None
        if field == "article.internal":
            return a0.get("internal") if a0 else None
        if field == "article.type":
            return a0.get("type") if a0 else None
        if field == "owner_id":
            v = b.get("owner_id")
            return None if v in (1, None) else v
        if field == "pending_time":
            return iso_utc(b.get("pending_time"))
        return b.get(field)
