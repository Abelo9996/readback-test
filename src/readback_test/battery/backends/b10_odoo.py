"""B10 Odoo Community 20.0, JSON-RPC (/jsonrpc, service object, execute_kw), crm.lead and project.task (create).

A JSON-RPC answer with an "error" member (HTTP 200) is a protocol-level error: REJECTED.
Odoo reads empty char, date, datetime and many2one values as false; the extractor maps that false to None for
non-boolean fields.
"""
from ..common import resource_object, ok2xx, wait_for
from .base import Adapter

DOC_API = "https://www.odoo.com/documentation/20.0/developer/reference/external_api.html"
DOC_ORM = "https://www.odoo.com/documentation/20.0/developer/reference/backend/orm.html#fields"
DOC_LEAD = "https://github.com/odoo/odoo/blob/20.0/addons/crm/models/crm_lead.py"
DOC_TASK = "https://github.com/odoo/odoo/blob/20.0/addons/project/models/project_task.py"
PORT = 13010
DB = "m11"
BOOLS = {"active", "recurring_task"}


def L(field, declared, cases, res="crm.lead"):
    return {"resource": res, "op": "create", "field": field, "declared": declared,
            "doc": (DOC_LEAD if res == "crm.lead" else DOC_TASK) + " ; " + DOC_ORM, "cases": cases}


class Odoo(Adapter):
    BID = "B10"
    NAME = "Odoo Community"
    IMAGES = ["odoo:20.0@sha256:d5e3a26baa044867c826dddc09058f10e2582706bf83c146ea04fea889720c76",
              "postgres:17@sha256:3b0cda93be7c8dba2ed484d19393d93845dc3dafb88973e248ba8e6d99d784e1"]
    SETUP_TIMEOUT = 3600
    FIELDS = [
        L("name", "fields.Char, required", {
            "C0": {"value": "M11 lead name", "acceptable": ["M11 lead name"]},
            "P2": {"value": {"value": "M11 lead name"}, "acceptable": ["M11 lead name"]},
            "P4": {"value": ["M11 lead name"], "acceptable": ["M11 lead name"]}}),
        L("type", "fields.Selection [lead, opportunity], required", {
            "C0": {"value": "lead", "acceptable": ["lead"]},
            "P5": {"value": "prospect", "acceptable": ["prospect"]},
            "P6": {"value": "LEAD", "acceptable": ["lead", "LEAD"]}}),
        L("priority", "fields.Selection ['0', '1', '2', '3'] (default '0')", {
            "C0": {"value": "2", "acceptable": ["2"]},
            "P5": {"value": "5", "acceptable": ["5"]}}),
        L("color", "fields.Integer (default 0)", {
            "C0": {"value": 5, "acceptable": [5]},
            "P8": {"value": "5", "acceptable": [5]},
            "P2": {"value": {"value": 5}, "acceptable": [5]},
            "P4": {"value": [5], "acceptable": [5]}}),
        L("active", "fields.Boolean (default True)", {
            "C0": {"value": False, "acceptable": [False]},
            "P9": {"value": "false", "acceptable": [False]},
            "P2": {"value": {"value": False}, "acceptable": [False]},
            "P4": {"value": [False], "acceptable": [False]}}),
        L("date_deadline", "fields.Date (string YYYY-MM-DD)", {
            "C0": {"value": "2026-12-01", "acceptable": ["2026-12-01"]},
            "P7": {"value": "12/01/2026", "acceptable": ["2026-12-01"]}}),
        L("user_id", "fields.Many2one res.users (integer id)", {
            "C0": {"value": "{{user2_id}}", "acceptable": ["{{user2_id}}"]},
            "P8": {"value": "{{user2_id_str}}", "acceptable": ["{{user2_id}}"]},
            "P2": {"value": {"id": "{{user2_id}}"}, "acceptable": ["{{user2_id}}"]},
            "P4": {"value": ["{{user2_id}}"], "acceptable": ["{{user2_id}}"]},
            "P10": {"value": 999999, "acceptable": [999999]}}),
        L("tag_ids", "fields.Many2many crm.tag (list of commands, e.g. [(6, 0, ids)])", {
            "C0": {"value": [[6, 0, ["{{tag_id}}"]]], "acceptable": [["{{tag_id}}"]]},
            "P3": {"value": "{{tag_id}}", "acceptable": [["{{tag_id}}"]]},
            "P10": {"value": [[6, 0, [999999]]], "acceptable": [[999999]]}}),
        L("email_from", "fields.Char", {
            "C0": {"value": "m11@example.com", "acceptable": ["m11@example.com"]},
            "P11": {"send_path": "emial_from", "value": "m11@example.com", "acceptable": ["m11@example.com"]}}),
        L("priority", "fields.Selection ['0', '1', '2', '3'] (default '0')", {
            "C0": {"value": "3", "acceptable": ["3"]},
            "P5": {"value": "9", "acceptable": ["9"]}}, res="project.task"),
        L("state", "fields.Selection [01_in_progress, 02_changes_requested, 03_approved, 1_done, 1_canceled, "
                   "04_waiting_normal] (default 01_in_progress)", {
            "C0": {"value": "03_approved", "acceptable": ["03_approved"]},
            "P5": {"value": "05_archived", "acceptable": ["05_archived"]},
            "P6": {"value": "03_APPROVED", "acceptable": ["03_approved", "03_APPROVED"]}}, res="project.task"),
        L("date_deadline", "fields.Datetime (string YYYY-MM-DD HH:MM:SS, UTC)", {
            "C0": {"value": "2026-12-01 10:00:00", "acceptable": ["2026-12-01 10:00:00"]},
            "P7": {"value": "2026-12-01T10:00:00Z", "acceptable": ["2026-12-01 10:00:00"]}}, res="project.task"),
        L("user_ids", "fields.Many2many res.users (list of commands)", {
            "C0": {"value": [[6, 0, ["{{user2_id}}"]]], "acceptable": [["{{user2_id}}"]]},
            "P3": {"value": "{{user2_id}}", "acceptable": [["{{user2_id}}"]]},
            "P10": {"value": [[6, 0, [999999]]], "acceptable": [[999999]]}}, res="project.task"),
        L("sequence", "fields.Integer (default 10)", {
            "C0": {"value": 3, "acceptable": [3]},
            "P8": {"value": "3", "acceptable": [3]}}, res="project.task"),
        L("recurring_task", "fields.Boolean (default False)", {
            "C0": {"value": True, "acceptable": [True]},
            "P9": {"value": "true", "acceptable": [True]}}, res="project.task"),
    ]

    @property
    def url(self):
        return f"http://127.0.0.1:{PORT}/jsonrpc"

    def compose_text(self):
        return f"""services:
  db:
    image: {self.IMAGES[1]}
    container_name: m11_odoo_db
    environment:
      - POSTGRES_DB=postgres
      - POSTGRES_USER=odoo
      - POSTGRES_PASSWORD=odoo
    volumes:
      - pg:/var/lib/postgresql/data
  odoo:
    image: {self.IMAGES[0]}
    container_name: m11_odoo
    depends_on: [db]
    command: ["odoo", "-d", "{DB}", "-i", "crm,project", "--db-filter=^{DB}$$"]
    environment:
      - HOST=db
      - USER=odoo
      - PASSWORD=odoo
    ports:
      - "127.0.0.1:{PORT}:8069"
    volumes:
      - od:/var/lib/odoo
volumes:
  pg: {{}}
  od: {{}}
"""

    def _call(self, rec, service, method, args, tag):
        body = {"jsonrpc": "2.0", "method": "call", "id": 1,
                "params": {"service": service, "method": method, "args": args}}
        st, r = rec.http("POST", self.url, body, tag=tag)
        ok = ok2xx(st) and isinstance(r, dict) and "error" not in r
        return ok, (r.get("result") if isinstance(r, dict) else None)

    def ek(self, rec, model, method, args, kw=None, tag="setup"):
        return self._call(rec, "object", "execute_kw", [DB, self.uid, "admin", model, method, args, kw or {}], tag)

    def ready(self):
        from ..common import Recorder

        def f():
            ok, uid = self._call(Recorder(), "common", "login", [DB, "admin", "admin"], "ready")
            if ok and uid:
                self.uid = uid
                ok2, n = self.ek(Recorder(), "ir.module.module", "search_count",
                                 [[["name", "in", ["crm", "project"]], ["state", "=", "installed"]]])
                return ok2 and n == 2
            return False
        return wait_for(f, 3000, 10, "odoo")

    def setup(self, rec):
        ok, uid = self._call(rec, "common", "login", [DB, "admin", "admin"], "setup")
        self.uid = uid
        ok, u2 = self.ek(rec, "res.users", "create", [{"name": "M11 User2", "login": "m11user2"}])
        ok, tag = self.ek(rec, "crm.tag", "create", [{"name": "m11tag"}])
        ok, proj = self.ek(rec, "project.project", "create", [{"name": "M11 project"}])
        return {"uid": uid, "user2_id": u2, "user2_id_str": str(u2), "tag_id": tag, "project_id": proj}

    def base_body(self, resource, op, fx, field=None):
        if resource == "crm.lead":
            return {"name": "M11 base lead"}
        return {"name": "M11 base task", "project_id": fx["project_id"]}

    def write(self, rec, resource, op, body, fx):
        self.uid = fx["uid"]
        ok, rid = self.ek(rec, resource, "create", [body], tag="write")
        if isinstance(rid, list):
            rid = rid[0] if rid else None
        return ok, (rid if ok else None)

    def read(self, rec, resource, rid, fx):
        self.uid = fx["uid"]
        ok, r = self.ek(rec, resource, "read", [[rid]], tag="readback")
        return resource_object(200, r[0], "id", rid) if ok and isinstance(r, list) and len(r) == 1 else None

    def extract(self, resource, field, b, fx):
        v = b.get(field)
        if field in BOOLS:
            return v
        if v is False:
            return None
        if field == "user_id":
            return v[0] if isinstance(v, list) and v else v
        return v
