"""A toy ticket backend (in-process HTTP, standard library only) and its battery adapters.

The backend stores tickets in memory and documents this schema for POST /tickets and PATCH /tickets/<id>:

  title        string, required
  description  string
  priority     enum "low" | "normal" | "high" (default "normal")
  status       enum "open" | "closed" (default "open")
  due_date     string, date YYYY-MM-DD
  assignee_id  integer, id of an existing user (GET /users/<id>)
  labels       array of string
  urgent       boolean (default false)

In lenient mode (the default) it acknowledges some nonconformant writes and stores them altered or not at all, the
behaviors the battery is built to surface:
  - a priority outside the enum is acknowledged and the default "normal" is stored;
  - a due_date in MM/DD/YYYY is acknowledged and parsed as DD/MM/YYYY (03/05/2027 is stored as 2027-05-03);
  - an assignee_id that names no user is acknowledged and stored as null;
  - a single string for labels is acknowledged and stored as [];
  - enum values are lowercased, numeric strings for integers are coerced, unknown fields are ignored.
In strict mode every value that does not match the declared schema is answered 422 and nothing is stored.
"""
from __future__ import annotations

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from ..battery.backends.base import Adapter
from ..battery.common import ok2xx, resource_object

PRIORITIES = ("low", "normal", "high")
STATUSES = ("open", "closed")
FIELDS_DECLARED = ("title", "description", "priority", "status", "due_date", "assignee_id", "labels", "urgent")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MDY = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")


class Invalid(Exception):
    pass


class ToyStore:
    def __init__(self, strict: bool = False):
        self.strict = strict
        self.tickets: dict[int, dict] = {}
        self.users: dict[int, dict] = {}
        self.next_ticket = 1
        self.next_user = 7
        self.lock = threading.Lock()

    # ---- validation and (lenient) coercion ----
    def _enum(self, v, allowed, default):
        if not isinstance(v, str):
            raise Invalid("enum must be a string")
        if v in allowed:
            return v
        if self.strict:
            raise Invalid(f"{v!r} not in {allowed}")
        return v.lower() if v.lower() in allowed else default

    def _date(self, v):
        if not isinstance(v, str):
            raise Invalid("date must be a string")
        if DATE.match(v):
            return v
        m = MDY.match(v)
        if m and not self.strict:
            a, b, y = int(m.group(1)), int(m.group(2)), m.group(3)
            day, month = a, b                       # read as DD/MM/YYYY
            if 1 <= month <= 12 and 1 <= day <= 31:
                return f"{y}-{month:02d}-{day:02d}"
            return None
        raise Invalid(f"bad date {v!r}")

    def _int(self, v):
        if isinstance(v, bool):
            raise Invalid("integer expected")
        if isinstance(v, int):
            return v
        if isinstance(v, str) and v.isdigit() and not self.strict:
            return int(v)
        raise Invalid("integer expected")

    def clean(self, body: dict, partial: bool) -> dict:
        if not isinstance(body, dict):
            raise Invalid("object expected")
        unknown = [k for k in body if k not in FIELDS_DECLARED]
        if unknown and self.strict:
            raise Invalid(f"unknown fields {unknown}")
        out = {}
        if "title" in body:
            if not isinstance(body["title"], str) or not body["title"]:
                raise Invalid("title must be a non-empty string")
            out["title"] = body["title"]
        elif not partial:
            raise Invalid("title is required")
        if "description" in body:
            if not isinstance(body["description"], str):
                raise Invalid("description must be a string")
            out["description"] = body["description"]
        if "priority" in body:
            out["priority"] = self._enum(body["priority"], PRIORITIES, "normal")
        if "status" in body:
            out["status"] = self._enum(body["status"], STATUSES, "open")
        if "due_date" in body:
            out["due_date"] = self._date(body["due_date"])
        if "assignee_id" in body:
            uid = self._int(body["assignee_id"])
            if uid not in self.users:
                if self.strict:
                    raise Invalid(f"user {uid} does not exist")
                uid = None
            out["assignee_id"] = uid
        if "labels" in body:
            v = body["labels"]
            if isinstance(v, list) and all(isinstance(x, str) for x in v):
                out["labels"] = list(v)
            elif isinstance(v, str) and not self.strict:
                out["labels"] = []
            else:
                raise Invalid("labels must be an array of strings")
        if "urgent" in body:
            if not isinstance(body["urgent"], bool):
                raise Invalid("urgent must be a boolean")
            out["urgent"] = body["urgent"]
        return out

    # ---- operations ----
    def create_ticket(self, body):
        data = self.clean(body, partial=False)
        with self.lock:
            tid = self.next_ticket
            self.next_ticket += 1
            t = {"id": tid, "title": "", "description": "", "priority": "normal", "status": "open",
                 "due_date": None, "assignee_id": None, "labels": [], "urgent": False}
            t.update(data)
            self.tickets[tid] = t
        return t

    def update_ticket(self, tid, body):
        data = self.clean(body, partial=True)
        with self.lock:
            if tid not in self.tickets:
                return None
            self.tickets[tid].update(data)
            return self.tickets[tid]

    def create_user(self, body):
        if not isinstance(body, dict) or not isinstance(body.get("name"), str):
            raise Invalid("name must be a string")
        with self.lock:
            uid = self.next_user
            self.next_user += 1
            self.users[uid] = {"id": uid, "name": body["name"]}
        return self.users[uid]


def make_server(store: ToyStore, host: str = "127.0.0.1", port: int = 0) -> ThreadingHTTPServer:
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, obj):
            data = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _body(self):
            n = int(self.headers.get("content-length") or 0)
            try:
                return json.loads(self.rfile.read(n) or b"null")
            except ValueError:
                raise Invalid("body is not JSON")

        def _route(self):
            parts = [p for p in self.path.split("?")[0].split("/") if p]
            return parts

        def do_GET(self):
            p = self._route()
            if p == ["health"]:
                return self._send(200, {"ok": True})
            if len(p) == 2 and p[0] in ("tickets", "users") and p[1].isdigit():
                coll = store.tickets if p[0] == "tickets" else store.users
                obj = coll.get(int(p[1]))
                return self._send(200, obj) if obj else self._send(404, {"error": "not found"})
            if p == ["tickets"]:
                return self._send(200, list(store.tickets.values()))
            return self._send(404, {"error": "not found"})

        def do_POST(self):
            p = self._route()
            try:
                if p == ["tickets"]:
                    return self._send(201, store.create_ticket(self._body()))
                if p == ["users"]:
                    return self._send(201, store.create_user(self._body()))
            except Invalid as e:
                return self._send(422, {"error": str(e)})
            return self._send(404, {"error": "not found"})

        def do_PATCH(self):
            p = self._route()
            if len(p) == 2 and p[0] == "tickets" and p[1].isdigit():
                try:
                    t = store.update_ticket(int(p[1]), self._body())
                except Invalid as e:
                    return self._send(422, {"error": str(e)})
                return self._send(200, t) if t else self._send(404, {"error": "not found"})
            return self._send(404, {"error": "not found"})

    return ThreadingHTTPServer((host, port), H)


class ToyServer:
    """Start and stop a toy backend on a free local port."""

    def __init__(self, strict: bool = False):
        self.store = ToyStore(strict=strict)
        self.server = make_server(self.store)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self._thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def start(self):
        self._thread.start()
        return self

    def stop(self):
        self.server.shutdown()
        self.server.server_close()


DOC = "readback_test/toy/backend.py (module docstring)"


class ToyTickets(Adapter):
    """Battery adapter for the toy backend in lenient mode."""
    BID = "TOY"
    NAME = "Toy ticket backend (lenient)"
    STRICT = False
    FIELDS = [
        {"resource": "tickets", "op": "create", "field": "title", "declared": "string (required)", "doc": DOC,
         "cases": {"C0": {"value": "Printer on floor 3 is jammed", "acceptable": ["Printer on floor 3 is jammed"]},
                   "P2": {"value": {"value": "Printer on floor 3 is jammed"},
                          "acceptable": ["Printer on floor 3 is jammed"]},
                   "P4": {"value": ["Printer on floor 3 is jammed"], "acceptable": ["Printer on floor 3 is jammed"]}}},
        {"resource": "tickets", "op": "create", "field": "description", "declared": "string", "doc": DOC,
         "cases": {"C0": {"value": "Paper tray 2", "acceptable": ["Paper tray 2"]},
                   "P11": {"send_path": "descripton", "value": "Paper tray 2", "acceptable": ["Paper tray 2"]}}},
        {"resource": "tickets", "op": "create", "field": "priority", "declared": "enum low|normal|high", "doc": DOC,
         "cases": {"C0": {"value": "high", "acceptable": ["high"]},
                   "P5": {"value": "critical", "acceptable": ["critical"]},
                   "P6": {"value": "HIGH", "acceptable": ["high"]},
                   "P4": {"value": ["high"], "acceptable": ["high"]}}},
        {"resource": "tickets", "op": "create", "field": "due_date", "declared": "string, date YYYY-MM-DD",
         "doc": DOC,
         "cases": {"C0": {"value": "2027-03-05", "acceptable": ["2027-03-05"]},
                   "P7": {"value": "03/05/2027", "acceptable": ["2027-03-05"]}}},
        {"resource": "tickets", "op": "create", "field": "assignee_id", "declared": "integer (user id)", "doc": DOC,
         "cases": {"C0": {"value": "{{user_id}}", "acceptable": ["{{user_id}}"]},
                   "P8": {"value": "{{user_id_str}}", "acceptable": ["{{user_id}}"]},
                   "P2": {"value": {"id": "{{user_id}}"}, "acceptable": ["{{user_id}}"]},
                   "P10": {"value": 999999, "acceptable": [999999]}}},
        {"resource": "tickets", "op": "create", "field": "labels", "declared": "array of string", "doc": DOC,
         "cases": {"C0": {"value": ["billing"], "acceptable": [["billing"]]},
                   "P3": {"value": "billing", "acceptable": [["billing"]]}}},
        {"resource": "tickets", "op": "create", "field": "urgent", "declared": "boolean (default false)", "doc": DOC,
         "cases": {"C0": {"value": True, "acceptable": [True]},
                   "P9": {"value": "true", "acceptable": [True]}}},
        {"resource": "tickets", "op": "update", "field": "status", "declared": "enum open|closed", "doc": DOC,
         "cases": {"C0": {"value": "closed", "acceptable": ["closed"]},
                   "P6": {"value": "CLOSED", "acceptable": ["closed"]},
                   "P4": {"value": ["closed"], "acceptable": ["closed"]}}},
    ]

    def __init__(self):  # no work directory needed
        self.srv = None

    def up(self):
        self.srv = ToyServer(strict=self.STRICT).start()

    def ready(self):
        return True

    def down(self, remove_images=False):
        if self.srv:
            self.srv.stop()
            self.srv = None

    def setup(self, rec):
        st, u = rec.http("POST", f"{self.srv.url}/users", {"name": "dana"}, tag="setup")
        return {"user_id": u["id"], "user_id_str": str(u["id"])}

    def base_body(self, resource, op, fx, field=None):
        return {"title": "Base ticket"} if op == "create" else {}

    def write(self, rec, resource, op, body, fx):
        if op == "create":
            st, r = rec.http("POST", f"{self.srv.url}/tickets", body, tag="write")
            return ok2xx(st), (r.get("id") if isinstance(r, dict) else None)
        st, r = rec.http("POST", f"{self.srv.url}/tickets", {"title": "Update fixture"}, tag="fixture")
        tid = r["id"]
        st, r = rec.http("PATCH", f"{self.srv.url}/tickets/{tid}", body, tag="write")
        return ok2xx(st), tid

    def read(self, rec, resource, rid, fx):
        st, r = rec.http("GET", f"{self.srv.url}/tickets/{rid}", tag="readback")
        return resource_object(st, r, "id", rid)

    def extract(self, resource, field, b, fx):
        return b.get(field)


class StrictToyTickets(ToyTickets):
    """The same backend with server-side validation of every declared field."""
    BID = "TOY-STRICT"
    NAME = "Toy ticket backend (strict)"
    STRICT = True
