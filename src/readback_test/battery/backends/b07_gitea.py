"""B07 Gitea 28.3.0, REST v1, issues (create; update for state and due_date)."""
from ..common import resource_object, get_path, ok2xx, sh, wait_for
from .base import Adapter

DOC = "https://github.com/go-gitea/gitea/blob/v28.3.0/templates/swagger/v1-swagger.generated.json"
DOC_C = DOC + "#/definitions/CreateIssueOption"
DOC_E = DOC + "#/definitions/EditIssueOption"
PORT = 13007
U, PW = "m11admin", "M11-admin-pass-1"


class Gitea(Adapter):
    BID = "B07"
    NAME = "Gitea"
    IMAGES = ["gitea/gitea:28.3.0@sha256:8967bf9deaf3c5c4adae13519436dc1b20c646ac83fe37ae810c933a1045227d"]
    SETUP_TIMEOUT = 1800
    FIELDS = [
        {"resource": "issues", "op": "create", "field": "title", "declared": "string (required)", "doc": DOC_C,
         "cases": {"C0": {"value": "M11 issue title", "acceptable": ["M11 issue title"]},
                   "P2": {"value": {"value": "M11 issue title"}, "acceptable": ["M11 issue title"]},
                   "P4": {"value": ["M11 issue title"], "acceptable": ["M11 issue title"]}}},
        {"resource": "issues", "op": "create", "field": "body", "declared": "string", "doc": DOC_C,
         "cases": {"C0": {"value": "M11 body text", "acceptable": ["M11 body text"]},
                   "P2": {"value": {"value": "M11 body text"}, "acceptable": ["M11 body text"]},
                   "P4": {"value": ["M11 body text"], "acceptable": ["M11 body text"]},
                   "P11": {"send_path": "bdy", "value": "M11 body text", "acceptable": ["M11 body text"]}}},
        {"resource": "issues", "op": "create", "field": "closed", "declared": "boolean (default false)",
         "doc": DOC_C,
         "cases": {"C0": {"value": True, "acceptable": [True]},
                   "P9": {"value": "true", "acceptable": [True]},
                   "P2": {"value": {"value": True}, "acceptable": [True]},
                   "P4": {"value": [True], "acceptable": [True]}}},
        {"resource": "issues", "op": "create", "field": "due_date", "declared": "string, format date-time",
         "doc": DOC_C,
         "cases": {"C0": {"value": "2026-12-01T10:00:00Z", "acceptable": ["2026-12-01"]},
                   "P7": {"value": "12/01/2026", "acceptable": ["2026-12-01"]}}},
        {"resource": "issues", "op": "create", "field": "assignees", "declared": "array of string (user names)",
         "doc": DOC_C,
         "cases": {"C0": {"value": ["{{user2}}"], "acceptable": [["{{user2}}"]]},
                   "P3": {"value": "{{user2}}", "acceptable": [["{{user2}}"]]},
                   "P10": {"value": ["m11-no-such-user"], "acceptable": [["m11-no-such-user"]]}}},
        {"resource": "issues", "op": "create", "field": "labels", "declared": "array of integer int64 (label ids)",
         "doc": DOC_C,
         "cases": {"C0": {"value": ["{{label_id}}"], "acceptable": [["{{label_id}}"]]},
                   "P3": {"value": "{{label_id}}", "acceptable": [["{{label_id}}"]]},
                   "P8": {"value": ["{{label_id_str}}"], "acceptable": [["{{label_id}}"]]},
                   "P10": {"value": [999999], "acceptable": [[999999]]}}},
        {"resource": "issues", "op": "create", "field": "milestone", "declared": "integer int64 (milestone id)",
         "doc": DOC_C,
         "cases": {"C0": {"value": "{{milestone_id}}", "acceptable": ["{{milestone_id}}"]},
                   "P8": {"value": "{{milestone_id_str}}", "acceptable": ["{{milestone_id}}"]},
                   "P2": {"value": {"id": "{{milestone_id}}"}, "acceptable": ["{{milestone_id}}"]},
                   "P4": {"value": ["{{milestone_id}}"], "acceptable": ["{{milestone_id}}"]},
                   "P10": {"value": 999999, "acceptable": [999999]}}},
        {"resource": "issues", "op": "update", "field": "state", "declared": "string (EditIssueOption.state)",
         "doc": DOC_E,
         "cases": {"C0": {"value": "closed", "acceptable": ["closed"]},
                   "P2": {"value": {"value": "closed"}, "acceptable": ["closed"]},
                   "P4": {"value": ["closed"], "acceptable": ["closed"]}}},
        {"resource": "issues", "op": "update", "field": "due_date", "declared": "string, format date-time",
         "doc": DOC_E,
         "cases": {"C0": {"value": "2026-12-01T10:00:00Z", "acceptable": ["2026-12-01"]},
                   "P7": {"value": "12/01/2026", "acceptable": ["2026-12-01"]}}},
    ]

    @property
    def api(self):
        return f"http://127.0.0.1:{PORT}/api/v1"

    def compose_text(self):
        return f"""services:
  gitea:
    image: {self.IMAGES[0]}
    container_name: m11_gitea
    environment:
      - GITEA__security__INSTALL_LOCK=true
      - GITEA__database__DB_TYPE=sqlite3
      - GITEA__server__ROOT_URL=http://127.0.0.1:{PORT}/
      - GITEA__service__DISABLE_REGISTRATION=true
      - GITEA__time__DEFAULT_UI_LOCATION=UTC
    ports:
      - "127.0.0.1:{PORT}:3000"
    volumes:
      - data:/data
volumes:
  data: {{}}
"""

    def ready(self):
        import urllib.request
        def f():
            with urllib.request.urlopen(f"{self.api}/version", timeout=5) as r:
                return r.status == 200
        return wait_for(f, 900, 5, "gitea")

    def setup(self, rec):
        sh(f"docker exec -u git m11_gitea gitea admin user create --admin --username {U} --password {PW} "
           f"--email m11admin@example.com --must-change-password=false", check=False)
        sh("docker exec -u git m11_gitea gitea admin user create --username m11user2 --password M11-user2-pass-1 "
           "--email m11user2@example.com --must-change-password=false", check=False)
        a = (U, PW)
        rec.http("POST", f"{self.api}/user/repos", {"name": "m11repo", "auto_init": True}, auth=a, tag="setup")
        rec.http("PUT", f"{self.api}/repos/{U}/m11repo/collaborators/m11user2", {"permission": "write"}, auth=a,
                 tag="setup")
        _, lab = rec.http("POST", f"{self.api}/repos/{U}/m11repo/labels", {"name": "m11label", "color": "#00aabb"},
                          auth=a, tag="setup")
        _, ms = rec.http("POST", f"{self.api}/repos/{U}/m11repo/milestones", {"title": "m11ms"}, auth=a,
                         tag="setup")
        return {"user2": "m11user2", "label_id": lab["id"], "label_id_str": str(lab["id"]),
                "milestone_id": ms["id"], "milestone_id_str": str(ms["id"])}

    def base_body(self, resource, op, fx, field=None):
        if op == "create":
            return {"title": "M11 base issue"}
        return {}

    def write(self, rec, resource, op, body, fx):
        a = (U, PW)
        url = f"{self.api}/repos/{U}/m11repo/issues"
        if op == "create":
            st, r = rec.http("POST", url, body, auth=a, tag="write")
            return ok2xx(st), (r.get("number") if isinstance(r, dict) else None)
        st, r = rec.http("POST", url, {"title": "M11 update fixture"}, auth=a, tag="fixture")
        num = r["number"]
        st, r = rec.http("PATCH", f"{url}/{num}", body, auth=a, tag="write")
        return ok2xx(st), num

    def read(self, rec, resource, rid, fx):
        st, r = rec.http("GET", f"{self.api}/repos/{U}/m11repo/issues/{rid}", auth=(U, PW), tag="readback")
        return resource_object(st, r, "number", rid)

    def extract(self, resource, field, b, fx):
        if field == "closed":
            return b.get("state") == "closed"
        if field == "state":
            return b.get("state")
        if field == "due_date":
            v = b.get("due_date")
            return v[:10] if v else None
        if field == "assignees":
            return [x["login"] for x in (b.get("assignees") or [])]
        if field == "labels":
            return [x["id"] for x in (b.get("labels") or [])]
        if field == "milestone":
            return get_path(b, "milestone.id")
        return b.get(field)
