"""B01 GitLab CE 19.5.3, REST v4, project issues (create, update).

Declared fields: doc/api/issues.md at tag v19.5.3-ee ("Create an issue", "Edit an issue"); JSON bodies.
assignee_ids is Premium-only on create, so create uses assignee_id (Free) and update uses assignee_ids.
"""
import datetime as dt

from ..common import resource_object, get_path, ok2xx, sh, wait_for
from .base import Adapter

DOC = "https://gitlab.com/gitlab-org/gitlab/-/blob/v19.5.3-ee/doc/api/issues.md"
DOC_C = DOC + "#create-an-issue"
DOC_E = DOC + "#edit-an-issue"
PORT = 13001
TOKEN = "glpat-m11battery0000000001"


def C(field, declared, cases, op="create"):
    return {"resource": "issues", "op": op, "field": field, "declared": declared,
            "doc": DOC_C if op == "create" else DOC_E, "cases": cases}


def iso_utc(v):
    if not v:
        return None
    try:
        t = dt.datetime.fromisoformat(v.replace("Z", "+00:00"))
        return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:  # noqa
        return v


class GitLab(Adapter):
    BID = "B01"
    NAME = "GitLab CE"
    IMAGES = ["gitlab/gitlab-ce:19.5.3-ce.0@sha256:6863d156a1a477bd6f69fc674b671d0163cd8b06bf63bb17cc4a4a803b78b27c"]
    SETUP_TIMEOUT = 3600
    FIELDS = [
        C("title", "string (required)", {
            "C0": {"value": "M11 issue title", "acceptable": ["M11 issue title"]},
            "P2": {"value": {"value": "M11 issue title"}, "acceptable": ["M11 issue title"]},
            "P4": {"value": ["M11 issue title"], "acceptable": ["M11 issue title"]}}),
        C("description", "string", {
            "C0": {"value": "M11 description", "acceptable": ["M11 description"]},
            "P2": {"value": {"value": "M11 description"}, "acceptable": ["M11 description"]},
            "P4": {"value": ["M11 description"], "acceptable": ["M11 description"]},
            "P11": {"send_path": "descripton", "value": "M11 description", "acceptable": ["M11 description"]}}),
        C("confidential", "boolean (default false)", {
            "C0": {"value": True, "acceptable": [True]},
            "P9": {"value": "true", "acceptable": [True]},
            "P2": {"value": {"value": True}, "acceptable": [True]},
            "P4": {"value": [True], "acceptable": [True]}}),
        C("due_date", "string, format YYYY-MM-DD", {
            "C0": {"value": "2026-12-01", "acceptable": ["2026-12-01"]},
            "P7": {"value": "12/01/2026", "acceptable": ["2026-12-01"]}}),
        C("created_at", "string, ISO 8601 date time (administrator)", {
            "C0": {"value": "2026-10-01T10:00:00Z", "acceptable": ["2026-10-01T10:00:00Z"]},
            "P7": {"value": "10/01/2026 10:00", "acceptable": ["2026-10-01T10:00:00Z"]}}),
        C("issue_type", "string, one of issue, incident, test_case, task (default issue)", {
            "C0": {"value": "incident", "acceptable": ["incident"]},
            "P5": {"value": "bug", "acceptable": ["bug"]},
            "P6": {"value": "INCIDENT", "acceptable": ["incident", "INCIDENT"]}}),
        C("assignee_id", "integer (user id; Free)", {
            "C0": {"value": "{{user2_id}}", "acceptable": ["{{user2_id}}"]},
            "P8": {"value": "{{user2_id_str}}", "acceptable": ["{{user2_id}}"]},
            "P2": {"value": {"id": "{{user2_id}}"}, "acceptable": ["{{user2_id}}"]},
            "P4": {"value": ["{{user2_id}}"], "acceptable": ["{{user2_id}}"]},
            "P10": {"value": 999999, "acceptable": [999999]}}),
        C("milestone_id", "integer (milestone global id)", {
            "C0": {"value": "{{milestone_id}}", "acceptable": ["{{milestone_id}}"]},
            "P8": {"value": "{{milestone_id_str}}", "acceptable": ["{{milestone_id}}"]},
            "P2": {"value": {"id": "{{milestone_id}}"}, "acceptable": ["{{milestone_id}}"]},
            "P4": {"value": ["{{milestone_id}}"], "acceptable": ["{{milestone_id}}"]},
            "P10": {"value": 999999, "acceptable": [999999]}}),
        C("labels", "string, comma-separated label names", {
            "C0": {"value": "m11a,m11b", "acceptable": [["m11a", "m11b"]]},
            "P2": {"value": {"value": "m11a,m11b"}, "acceptable": [["m11a", "m11b"]]},
            "P4": {"value": ["m11a,m11b"], "acceptable": [["m11a", "m11b"]]}}),
        C("state_event", "string, close or reopen (fixture issue state: opened)", {
            "C0": {"value": "close", "acceptable": ["closed"]},
            "P5": {"value": "archive", "acceptable": ["archive"]},
            "P6": {"value": "CLOSE", "acceptable": ["closed"]},
            "P4": {"value": ["close"], "acceptable": ["closed"]}}, op="update"),
        C("discussion_locked", "boolean (fixture: false)", {
            "C0": {"value": True, "acceptable": [True]},
            "P9": {"value": "true", "acceptable": [True]}}, op="update"),
        C("assignee_ids", "integer array", {
            "C0": {"value": ["{{user2_id}}"], "acceptable": [["{{user2_id}}"]]},
            "P3": {"value": "{{user2_id}}", "acceptable": [["{{user2_id}}"]]},
            "P8": {"value": ["{{user2_id_str}}"], "acceptable": [["{{user2_id}}"]]},
            "P10": {"value": [999999], "acceptable": [[999999]]}}, op="update"),
        C("due_date", "string, format YYYY-MM-DD", {
            "C0": {"value": "2026-12-01", "acceptable": ["2026-12-01"]},
            "P7": {"value": "12/01/2026", "acceptable": ["2026-12-01"]}}, op="update"),
    ]

    @property
    def api(self):
        return f"http://127.0.0.1:{PORT}/api/v4"

    def compose_text(self):
        cfg = (f"external_url 'http://127.0.0.1:{PORT}'; puma['worker_processes'] = 0; "
               "sidekiq['concurrency'] = 5; prometheus_monitoring['enable'] = false; "
               "gitlab_rails['usage_ping_enabled'] = false; gitlab_kas['enable'] = false; "
               "registry['enable'] = false; gitlab_pages['enable'] = false; "
               "gitlab_rails['time_zone'] = 'UTC'")
        return f"""services:
  gitlab:
    image: {self.IMAGES[0]}
    container_name: m11_gitlab
    hostname: m11gitlab
    shm_size: 256m
    environment:
      GITLAB_ROOT_PASSWORD: "Zq8vT3nKw91xLmR4j"
      GITLAB_OMNIBUS_CONFIG: "{cfg}"
    ports:
      - "127.0.0.1:{PORT}:{PORT}"
    volumes:
      - config:/etc/gitlab
      - logs:/var/log/gitlab
      - data:/var/opt/gitlab
volumes:
  config: {{}}
  logs: {{}}
  data: {{}}
"""

    def _h(self):
        return {"PRIVATE-TOKEN": TOKEN}

    def ready(self):
        import urllib.request

        def f():
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/users/sign_in", timeout=10) as r:
                return r.status == 200
        wait_for(f, 3600, 20, "gitlab readiness")
        ruby = ("u = User.find_by_username('root'); "
                "t = u.personal_access_tokens.find_by(name: 'm11') || u.personal_access_tokens.build(name: 'm11', "
                "scopes: ['api'], expires_at: 300.days.from_now); "
                f"t.set_token('{TOKEN}'); t.save!; puts t.id")
        wait_for(lambda: sh(f"docker exec m11_gitlab gitlab-rails runner \"{ruby}\"", timeout=1200).strip(),
                 1800, 30, "gitlab token")
        from ..common import Recorder

        def g():
            st, r = Recorder().http("GET", f"{self.api}/user", headers=self._h())
            return ok2xx(st)
        return wait_for(g, 900, 10, "gitlab api")

    def setup(self, rec):
        h = self._h()
        st, u2 = rec.http("POST", f"{self.api}/users", {"email": "m11user2@example.com", "username": "m11user2",
                                                        "name": "M11 User2", "password": "Hy4rW7cJp20sNfV6e",
                                                        "skip_confirmation": True}, headers=h, tag="setup")
        if not ok2xx(st):
            st, us = rec.http("GET", f"{self.api}/users?username=m11user2", headers=h, tag="setup")
            u2 = us[0]
        st, p = rec.http("POST", f"{self.api}/projects", {"name": "m11proj", "visibility": "private"},
                         headers=h, tag="setup")
        if not ok2xx(st):
            st, p = rec.http("GET", f"{self.api}/projects/root%2Fm11proj", headers=h, tag="setup")
        pid = p["id"]
        rec.http("POST", f"{self.api}/projects/{pid}/members", {"user_id": u2["id"], "access_level": 30},
                 headers=h, tag="setup")
        st, ms = rec.http("POST", f"{self.api}/projects/{pid}/milestones", {"title": "m11ms"}, headers=h,
                          tag="setup")
        if not ok2xx(st):
            st, mss = rec.http("GET", f"{self.api}/projects/{pid}/milestones?title=m11ms", headers=h, tag="setup")
            ms = mss[0]
        for lab in ("m11a", "m11b"):
            rec.http("POST", f"{self.api}/projects/{pid}/labels", {"name": lab, "color": "#00aabb"}, headers=h,
                     tag="setup")
        return {"project_id": pid, "user2_id": u2["id"], "user2_id_str": str(u2["id"]),
                "milestone_id": ms["id"], "milestone_id_str": str(ms["id"])}

    def base_body(self, resource, op, fx, field=None):
        return {"title": "M11 base issue"} if op == "create" else {}

    def write(self, rec, resource, op, body, fx):
        h = self._h()
        url = f"{self.api}/projects/{fx['project_id']}/issues"
        if op == "create":
            st, r = rec.http("POST", url, body, headers=h, tag="write")
            return ok2xx(st), (r.get("iid") if ok2xx(st) and isinstance(r, dict) else None)
        st, r = rec.http("POST", url, {"title": "M11 update fixture"}, headers=h, tag="fixture")
        iid = r["iid"]
        st, r = rec.http("PUT", f"{url}/{iid}", body, headers=h, tag="write")
        return ok2xx(st), iid

    def read(self, rec, resource, rid, fx):
        st, r = rec.http("GET", f"{self.api}/projects/{fx['project_id']}/issues/{rid}", headers=self._h(),
                         tag="readback")
        return resource_object(st, r, "iid", rid)

    def extract(self, resource, field, b, fx):
        if field == "state_event":
            return b.get("state")
        if field == "assignee_id":
            return get_path(b, "assignee.id")
        if field == "assignee_ids":
            return [a["id"] for a in (b.get("assignees") or [])]
        if field == "milestone_id":
            return get_path(b, "milestone.id")
        if field == "labels":
            return sorted(b.get("labels") or [])
        if field == "created_at":
            return iso_utc(b.get("created_at"))
        if field == "issue_type":
            return b.get("issue_type")
        return b.get(field)
