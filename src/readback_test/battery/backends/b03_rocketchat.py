"""B03 Rocket.Chat 8.9.0, REST v1: messages (chat.sendMessage, create) and user profile (users.update, update).

Declared schemas: the server's own request schemas at tag 8.9.0 (packages/rest-typings). A response with
"success": false is a protocol-level error: REJECTED (Rocket.Chat answers 400 in that case as well).
Fresh state per repeat: a new message per create; a new fixture user (users.create) per profile update.
"""
import uuid

from ..common import resource_object, ok2xx, wait_for
from .base import Adapter

RT = "https://github.com/RocketChat/Rocket.Chat/blob/8.9.0/packages/rest-typings/src/v1/"
DOC_SEND = RT + "chat.ts#L6-L80 (chatSendMessageSchema) ; https://developer.rocket.chat/apidocs/send-message"
DOC_UPD = RT + "users/UsersUpdateParamsPOST.ts ; https://developer.rocket.chat/apidocs/update-user-details"
PORT = 13003
ADMIN, APW = "m11admin", "M11-admin-pass-1"


def M(field, declared, cases):
    return {"resource": "messages", "op": "create", "field": field, "declared": declared, "doc": DOC_SEND,
            "cases": cases}


def UP(field, declared, cases):
    return {"resource": "users", "op": "update", "field": field, "declared": declared, "doc": DOC_UPD,
            "cases": cases}


class RocketChat(Adapter):
    BID = "B03"
    NAME = "Rocket.Chat"
    IMAGES = ["rocketchat/rocket.chat:8.9.0@sha256:295f7b2c38fc3542024dc404f887eb2e13276b66e5854d31d86bcd069f6ce6dc",
              "mongo:8.0@sha256:b9924c330a8bbc5800fe9c69f04a84e221eca7b28fd049a0354147d9908fa142"]
    SETUP_TIMEOUT = 3600
    FIELDS = [
        M("message.msg", "string, nullable", {
            "C0": {"value": "M11 message text", "acceptable": ["M11 message text"]},
            "P2": {"value": {"value": "M11 message text"}, "acceptable": ["M11 message text"]},
            "P4": {"value": ["M11 message text"], "acceptable": ["M11 message text"]},
            "P11": {"send_path": "message.mesg", "value": "M11 message text",
                    "acceptable": ["M11 message text"]}}),
        M("message.attachments", "array of object, nullable", {
            "C0": {"value": [{"text": "M11 attachment"}], "acceptable": [["M11 attachment"]]},
            "P3": {"value": {"text": "M11 attachment"}, "acceptable": [["M11 attachment"]]}}),
        M("message.rid", "string (room id)", {
            "C0": {"value": "{{rid2}}", "acceptable": ["{{rid2}}"]},
            "P10": {"value": "m11NoSuchRoomId0", "acceptable": ["m11NoSuchRoomId0"]}}),
        M("message.tmid", "string, nullable (thread parent message id)", {
            "C0": {"value": "{{parent_id}}", "acceptable": ["{{parent_id}}"]},
            "P10": {"value": "m11NoSuchMsgId00", "acceptable": ["m11NoSuchMsgId00"]}}),
        UP("data.name", "string, nullable", {
            "C0": {"value": "M11 New Name", "acceptable": ["M11 New Name"]},
            "P2": {"value": {"value": "M11 New Name"}, "acceptable": ["M11 New Name"]},
            "P4": {"value": ["M11 New Name"], "acceptable": ["M11 New Name"]}}),
        UP("data.statusText", "string, nullable", {
            "C0": {"value": "M11 status", "acceptable": ["M11 status"]},
            "P2": {"value": {"value": "M11 status"}, "acceptable": ["M11 status"]}}),
        UP("data.active", "boolean, nullable (fixture user active: true)", {
            "C0": {"value": False, "acceptable": [False]},
            "P9": {"value": "false", "acceptable": [False]},
            "P2": {"value": {"value": False}, "acceptable": [False]},
            "P4": {"value": [False], "acceptable": [False]}}),
        UP("data.verified", "boolean, nullable (fixture user verified: false)", {
            "C0": {"value": True, "acceptable": [True]},
            "P9": {"value": "true", "acceptable": [True]}}),
        UP("data.roles", "array of string (role ids), nullable", {
            "C0": {"value": ["bot"], "acceptable": [["bot"]]},
            "P3": {"value": "bot", "acceptable": [["bot"]]},
            "P10": {"value": ["m11-no-such-role"], "acceptable": [["m11-no-such-role"]]}}),
        UP("data.nickname", "string, nullable", {
            "C0": {"value": "m11nick", "acceptable": ["m11nick"]},
            "P11": {"send_path": "data.nikname", "value": "m11nick", "acceptable": ["m11nick"]}}),
    ]

    @property
    def api(self):
        return f"http://127.0.0.1:{PORT}/api/v1"

    def compose_text(self):
        return f"""services:
  mongodb:
    image: {self.IMAGES[1]}
    container_name: m11_rc_mongo
    command: ["--replSet", "rs0", "--bind_ip_all"]
    healthcheck:
      test: ["CMD", "mongosh", "--quiet", "--eval", "try {{ rs.status().ok }} catch (e) {{ rs.initiate({{_id: 'rs0', members: [{{_id: 0, host: 'mongodb:27017'}}]}}).ok }}"]
      interval: 10s
      timeout: 10s
      retries: 30
    volumes:
      - db:/data/db
  rocketchat:
    image: {self.IMAGES[0]}
    container_name: m11_rc
    depends_on:
      mongodb:
        condition: service_healthy
    environment:
      - MONGO_URL=mongodb://mongodb:27017/rocketchat?replicaSet=rs0
      - ROOT_URL=http://127.0.0.1:{PORT}
      - PORT=3000
      - DEPLOY_METHOD=docker
      - ADMIN_USERNAME={ADMIN}
      - ADMIN_PASS={APW}
      - ADMIN_EMAIL=m11admin@example.com
      - OVERWRITE_SETTING_Show_Setup_Wizard=completed
      - OVERWRITE_SETTING_Accounts_TwoFactorAuthentication_Enabled=false
      - OVERWRITE_SETTING_API_Enable_Rate_Limiter=false
      - OVERWRITE_SETTING_DDP_Rate_Limit_IP_Enabled=false
    ports:
      - "127.0.0.1:{PORT}:3000"
volumes:
  db: {{}}
"""

    def ready(self):
        import urllib.request

        def f():
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/info", timeout=5) as r:
                return r.status == 200
        wait_for(f, 3000, 10, "rocket.chat")
        from ..common import Recorder

        def g():
            st, r = Recorder().http("POST", f"{self.api}/login", {"user": ADMIN, "password": APW})
            return ok2xx(st)
        return wait_for(g, 900, 10, "rocket.chat login")

    def _h(self, fx):
        return {"X-Auth-Token": fx["token"], "X-User-Id": fx["uid"]}

    def setup(self, rec):
        st, r = rec.http("POST", f"{self.api}/login", {"user": ADMIN, "password": APW}, tag="setup")
        fx = {"token": r["data"]["authToken"], "uid": r["data"]["userId"]}
        h = self._h(fx)
        st, c = rec.http("POST", f"{self.api}/channels.create", {"name": "m11chan"}, headers=h, tag="setup")
        fx["rid"] = c["channel"]["_id"]
        st, c2 = rec.http("POST", f"{self.api}/channels.create", {"name": "m11chan2"}, headers=h, tag="setup")
        fx["rid2"] = c2["channel"]["_id"]
        st, m = rec.http("POST", f"{self.api}/chat.sendMessage",
                         {"message": {"rid": fx["rid"], "msg": "M11 thread parent"}}, headers=h, tag="setup")
        fx["parent_id"] = m["message"]["_id"]
        return fx

    def base_body(self, resource, op, fx, field=None):
        if resource == "messages":
            return {"message": {"rid": fx["rid"], "msg": "M11 base message"}}
        return {"userId": "<fixture>", "data": {}}

    def write(self, rec, resource, op, body, fx):
        h = self._h(fx)
        if resource == "messages":
            st, r = rec.http("POST", f"{self.api}/chat.sendMessage", body, headers=h, tag="write")
            ok = ok2xx(st) and isinstance(r, dict) and r.get("success") is True
            mid = (r.get("message") or {}).get("_id") if ok else None
            return ok, mid
        name = "m11u" + uuid.uuid4().hex[:8]
        st, r = rec.http("POST", f"{self.api}/users.create",
                         {"email": f"{name}@example.com", "name": "M11 Fixture User", "password": "M11-fixture-1",
                          "username": name, "active": True, "verified": False, "roles": ["user"],
                          "joinDefaultChannels": False, "sendWelcomeEmail": False}, headers=h, tag="fixture")
        uid = r["user"]["_id"]
        body = dict(body)
        body["userId"] = uid
        st, r = rec.http("POST", f"{self.api}/users.update", body, headers=h, tag="write")
        ok = ok2xx(st) and isinstance(r, dict) and r.get("success") is True
        return ok, uid

    def read(self, rec, resource, rid, fx):
        h = self._h(fx)
        if resource == "messages":
            st, r = rec.http("GET", f"{self.api}/chat.getMessage?msgId={rid}", headers=h, tag="readback")
            return resource_object(st, r.get("message"), "_id", rid) if isinstance(r, dict) and r.get("success") is True else None
        st, r = rec.http("GET", f"{self.api}/users.info?userId={rid}", headers=h, tag="readback")
        return resource_object(st, r.get("user"), "_id", rid) if isinstance(r, dict) and r.get("success") is True else None

    def extract(self, resource, field, b, fx):
        key = field.split(".", 1)[1]
        if key == "attachments":
            return [a.get("text") for a in (b.get("attachments") or [])]
        if key == "verified":
            emails = b.get("emails") or []
            return bool(emails and emails[0].get("verified"))
        return b.get(key)
