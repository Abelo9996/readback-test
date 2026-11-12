"""B02 Plane CE v1.4.3, REST /api/v1, work items (create) at
/api/v1/workspaces/{slug}/projects/{project_id}/issues/.

Services from deployments/cli/community/docker-compose.yml at v1.4.3 needed by the REST API: api, worker,
migrator, plane-db, plane-redis, plane-mq, plane-minio (create_bucket runs at api start). The web, space, admin,
live, beat-worker and proxy services are not started; the api port is published on 127.0.0.1. The API key rate
limit is raised (API_KEY_RATE_LIMIT and the token's allowed_rate_limit) so that the battery is not throttled.
Declared fields: the Plane API reference (work item create) and IssueSerializer / Issue model at v1.4.3.
"""
from ..common import resource_object, ok2xx, sh, wait_for
from .base import Adapter

DOC = ("https://developers.plane.so/api-reference/issue/add-issue ; "
       "https://github.com/makeplane/plane/blob/v1.4.3/apps/api/plane/api/serializers/issue.py ; "
       "https://github.com/makeplane/plane/blob/v1.4.3/apps/api/plane/db/models/issue.py")
PORT = 13002
TOKEN = "plane_api_m11battery00000000000000000001"
NOID = "00000000-0000-4000-8000-000000000b11"
BE = "makeplane/plane-backend:v1.4.3@sha256:9b75bf46cf4ffa94272a337450ab96a4577f2b81ceff00def11f5c71eb8dd743"


def W(field, declared, cases):
    return {"resource": "work_items", "op": "create", "field": field, "declared": declared, "doc": DOC,
            "cases": cases}


class Plane(Adapter):
    BID = "B02"
    NAME = "Plane CE"
    IMAGES = [BE,
              "postgres:15.7-alpine@sha256:468d34fefd6338031787c7b8e94078975b3aaf4d66c7ead25c39cd3ba46a15c6",
              "valkey/valkey:7.2.11-alpine@sha256:10328d00120dc14fbc87b2ed61b7677ddbb0d011e705361b4788329a0ec69a93",
              "rabbitmq:3.13.6-management-alpine@sha256:611107e29cce05c2acd968325d5dcbde7e2fee404970f1ead75fdb22be2821b3",
              "pgsty/silo:RELEASE.2026-09-16T00-00-00Z@sha256:635197cb9f36d01bee221d34d1c7d7960f6a95c48b0b6c01d99cd13bdae51a46"]
    SETUP_TIMEOUT = 3600
    FIELDS = [
        W("name", "string, max 255 (required)", {
            "C0": {"value": "M11 work item", "acceptable": ["M11 work item"]},
            "P2": {"value": {"value": "M11 work item"}, "acceptable": ["M11 work item"]},
            "P4": {"value": ["M11 work item"], "acceptable": ["M11 work item"]}}),
        W("description_html", "string (HTML)", {
            "C0": {"value": "<p>M11 description</p>", "acceptable": ["<p>M11 description</p>"]},
            "P2": {"value": {"value": "<p>M11 description</p>"}, "acceptable": ["<p>M11 description</p>"]},
            "P11": {"send_path": "description_htm", "value": "<p>M11 description</p>",
                    "acceptable": ["<p>M11 description</p>"]}}),
        W("priority", "string enum urgent, high, medium, low, none (default none)", {
            "C0": {"value": "high", "acceptable": ["high"]},
            "P5": {"value": "critical", "acceptable": ["critical"]},
            "P6": {"value": "HIGH", "acceptable": ["high", "HIGH"]}}),
        W("start_date", "string, date YYYY-MM-DD", {
            "C0": {"value": "2026-11-20", "acceptable": ["2026-11-20"]},
            "P7": {"value": "11/20/2026", "acceptable": ["2026-11-20"]}}),
        W("target_date", "string, date YYYY-MM-DD", {
            "C0": {"value": "2026-12-01", "acceptable": ["2026-12-01"]},
            "P7": {"value": "12/01/2026", "acceptable": ["2026-12-01"]}}),
        W("point", "integer 0 to 12", {
            "C0": {"value": 5, "acceptable": [5]},
            "P8": {"value": "5", "acceptable": [5]},
            "P4": {"value": [5], "acceptable": [5]}}),
        W("state", "uuid (state id of the project; default: the project's default state)", {
            "C0": {"value": "{{state_started}}", "acceptable": ["{{state_started}}"]},
            "P2": {"value": {"id": "{{state_started}}"}, "acceptable": ["{{state_started}}"]},
            "P4": {"value": ["{{state_started}}"], "acceptable": ["{{state_started}}"]},
            "P10": {"value": NOID, "acceptable": [NOID]}}),
        W("assignees", "array of uuid (user ids, project members)", {
            "C0": {"value": ["{{user_id}}"], "acceptable": [["{{user_id}}"]]},
            "P3": {"value": "{{user_id}}", "acceptable": [["{{user_id}}"]]},
            "P10": {"value": [NOID], "acceptable": [[NOID]]}}),
        W("labels", "array of uuid (label ids of the project)", {
            "C0": {"value": ["{{label_id}}"], "acceptable": [["{{label_id}}"]]},
            "P3": {"value": "{{label_id}}", "acceptable": [["{{label_id}}"]]},
            "P10": {"value": [NOID], "acceptable": [[NOID]]}}),
        W("parent", "uuid (work item id)", {
            "C0": {"value": "{{parent_id}}", "acceptable": ["{{parent_id}}"]},
            "P10": {"value": NOID, "acceptable": [NOID]}}),
    ]

    @property
    def api(self):
        return f"http://127.0.0.1:{PORT}/api/v1"

    def compose_text(self):
        env = f"""      PGHOST: plane-db
      PGDATABASE: plane
      POSTGRES_USER: plane
      POSTGRES_PASSWORD: plane
      POSTGRES_DB: plane
      POSTGRES_PORT: "5432"
      REDIS_HOST: plane-redis
      REDIS_PORT: "6379"
      REDIS_URL: redis://plane-redis:6379/
      MINIO_ROOT_USER: access-key
      MINIO_ROOT_PASSWORD: secret-key
      AWS_REGION: ""
      AWS_ACCESS_KEY_ID: access-key
      AWS_SECRET_ACCESS_KEY: secret-key
      AWS_S3_ENDPOINT_URL: http://plane-minio:9000
      AWS_S3_BUCKET_NAME: uploads
      WEB_URL: http://127.0.0.1:{PORT}
      DEBUG: "0"
      CORS_ALLOWED_ORIGINS: http://127.0.0.1:{PORT}
      GUNICORN_WORKERS: "1"
      USE_MINIO: "1"
      DATABASE_URL: postgresql://plane:plane@plane-db/plane
      SECRET_KEY: m11-plane-secret-key-0123456789abcdef0123456789
      AMQP_URL: amqp://plane:plane@plane-mq:5672/plane
      API_KEY_RATE_LIMIT: 100000/minute
      MINIO_ENDPOINT_SSL: "0"
      LIVE_SERVER_SECRET_KEY: m11-live-secret
      APP_DOMAIN: 127.0.0.1
      FILE_SIZE_LIMIT: "5242880"
"""
        return f"""services:
  api:
    image: {BE}
    container_name: m11_plane_api
    command: ./bin/docker-entrypoint-api.sh
    environment:
{env}    ports:
      - "127.0.0.1:{PORT}:8000"
    depends_on: [plane-db, plane-redis, plane-mq, plane-minio]
  worker:
    image: {BE}
    command: ./bin/docker-entrypoint-worker.sh
    environment:
{env}    depends_on: [api]
  migrator:
    image: {BE}
    command: ./bin/docker-entrypoint-migrator.sh
    restart: on-failure
    environment:
{env}    depends_on: [plane-db, plane-redis]
  plane-db:
    image: {self.IMAGES[1]}
    command: postgres -c 'max_connections=1000'
    environment:
      POSTGRES_USER: plane
      POSTGRES_PASSWORD: plane
      POSTGRES_DB: plane
    volumes:
      - pgdata:/var/lib/postgresql/data
  plane-redis:
    image: {self.IMAGES[2]}
    volumes:
      - redisdata:/data
  plane-mq:
    image: {self.IMAGES[3]}
    environment:
      RABBITMQ_DEFAULT_USER: plane
      RABBITMQ_DEFAULT_PASS: plane
      RABBITMQ_DEFAULT_VHOST: plane
    volumes:
      - rabbitmq_data:/var/lib/rabbitmq
  plane-minio:
    image: {self.IMAGES[4]}
    command: server /export --console-address ":9090"
    environment:
      MINIO_ROOT_USER: access-key
      MINIO_ROOT_PASSWORD: secret-key
    volumes:
      - uploads:/export
volumes:
  pgdata: {{}}
  redisdata: {{}}
  rabbitmq_data: {{}}
  uploads: {{}}
"""

    def _h(self):
        return {"X-API-Key": TOKEN}

    def ready(self):
        import urllib.request

        def f():
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/", timeout=10) as r:
                return r.status < 500
        wait_for(f, 3000, 15, "plane api")
        py = (
            "from plane.db.models import User, Workspace, WorkspaceMember, APIToken; "
            "u = User.objects.filter(email='m11admin@example.com').first(); "
            "u = u or User.objects.create(email='m11admin@example.com', username='m11admin', first_name='M11', "
            "is_active=True, is_email_verified=True, is_password_autoset=False); "
            "u.set_password('Kd8wQ2mZr61tVb3n'); u.save(); "
            "w = Workspace.objects.filter(slug='m11ws').first() or Workspace.objects.create(name='M11 WS', "
            "slug='m11ws', owner=u); "
            "WorkspaceMember.objects.get_or_create(workspace=w, member=u, defaults={'role': 20}); "
            f"t = APIToken.objects.filter(token='{TOKEN}').first() or APIToken.objects.create(token='{TOKEN}', "
            "user=u, workspace=w, label='m11', allowed_rate_limit='100000/min'); print(u.id)")
        wait_for(lambda: sh(f"docker exec m11_plane_api python manage.py shell -c \"{py}\"", timeout=600).strip(),
                 1200, 20, "plane fixtures")
        return True

    def setup(self, rec):
        h = self._h()
        st, me = rec.http("GET", f"{self.api}/users/me/", headers=h, tag="setup")
        st, p = rec.http("POST", f"{self.api}/workspaces/m11ws/projects/",
                         {"name": "M11 Project", "identifier": "MEL"}, headers=h, tag="setup")
        if not ok2xx(st):
            st, ps = rec.http("GET", f"{self.api}/workspaces/m11ws/projects/", headers=h, tag="setup")
            p = [x for x in ps["results"] if x["identifier"] == "MEL"][0]
        pid = p["id"]
        base = f"{self.api}/workspaces/m11ws/projects/{pid}"
        st, states = rec.http("GET", f"{base}/states/", headers=h, tag="setup")
        res = states.get("results", states) if isinstance(states, dict) else states
        started = [s for s in res if s.get("group") == "started"][0]["id"]
        st, lab = rec.http("POST", f"{base}/labels/", {"name": "m11label", "color": "#00aabb"}, headers=h,
                           tag="setup")
        if not ok2xx(st):
            st, ls = rec.http("GET", f"{base}/labels/", headers=h, tag="setup")
            lab = [x for x in ls.get("results", ls) if x["name"] == "m11label"][0]
        st, parent = rec.http("POST", f"{base}/issues/", {"name": "M11 parent"}, headers=h, tag="setup")
        return {"project_id": pid, "user_id": me["id"], "state_started": started, "label_id": lab["id"],
                "parent_id": parent["id"]}

    def base_body(self, resource, op, fx, field=None):
        return {"name": "M11 base work item"}

    def _base(self, fx):
        return f"{self.api}/workspaces/m11ws/projects/{fx['project_id']}/issues/"

    def write(self, rec, resource, op, body, fx):
        st, r = rec.http("POST", self._base(fx), body, headers=self._h(), tag="write")
        return ok2xx(st), (r.get("id") if ok2xx(st) and isinstance(r, dict) else None)

    def read(self, rec, resource, rid, fx):
        st, r = rec.http("GET", f"{self._base(fx)}{rid}/", headers=self._h(), tag="readback")
        return resource_object(st, r, "id", rid)

    def extract(self, resource, field, b, fx):
        v = b.get(field)
        if field in ("assignees", "labels"):
            return [x["id"] if isinstance(x, dict) else x for x in (v or [])]
        if field in ("state", "parent") and isinstance(v, dict):
            return v.get("id")
        return v
