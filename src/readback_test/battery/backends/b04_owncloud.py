"""B04 ownCloud Server 11.0.1: OCS Share API v1 (shares, create) and WebDAV PROPPATCH (file properties, update).

The OCS Share API is documented with form arguments; the body is sent form-encoded as documented (a dict value is
encoded as key[sub]=v and a list as key[]=v, which is how PHP receives an object or an array). In form encoding
every scalar is a string, so P8 (integer as numeric string) and P9 (boolean as string) are not applicable here.
OCS v1 answers HTTP 200 with ocs.meta.statuscode; a statuscode other than 100 is a protocol-level error: REJECTED.
WebDAV PROPPATCH answers 207 with per-property status; a property status outside 2xx is REJECTED.
Fresh state per repeat: a new file (or folder) is uploaded for every share and every PROPPATCH.
"""
import re
import uuid
from urllib.parse import quote, unquote, urlsplit
from xml.etree import ElementTree as ET

from ..common import resource_object, ok2xx, wait_for
from .base import Adapter

DOC = "https://doc.owncloud.com/server/11.0/developer_manual/core/apis/ocs-share-api.html#create-a-new-share"
DOC_DAV = "https://doc.owncloud.com/server/11.0/developer_manual/webdav_api/tags.html ; " \
          "https://doc.owncloud.com/server/11.0/developer_manual/webdav_api/search.html (oc:favorite 0 or 1)"
PORT = 13004
A = ("admin", "M11-admin-pass-1")


def S(field, declared, cases):
    return {"resource": "shares", "op": "create", "field": field, "declared": declared, "doc": DOC, "cases": cases}


def phpform(body):
    out = []
    for k, v in body.items():
        if isinstance(v, dict):
            for k2, v2 in v.items():
                out.append((f"{k}[{k2}]", _s(v2)))
        elif isinstance(v, list):
            for v2 in v:
                out.append((f"{k}[]", _s(v2)))
        else:
            out.append((k, _s(v)))
    return out


def _s(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


class OwnCloud(Adapter):
    BID = "B04"
    NAME = "ownCloud Server"
    IMAGES = ["owncloud/server:11.0.1@sha256:a342670ff85964419c33ed5400b8644f977854c6736248a11bf9f63e70539312"]
    SETUP_TIMEOUT = 1800
    FIELDS = [
        S("permissions", "int, bitmask 1 read, 2 update, 4 create, 8 delete, 16 share (1 to 31)", {
            "C0": {"value": 1, "acceptable": [1]},
            "P5": {"value": 64, "acceptable": [64]},
            "P2": {"value": {"value": 1}, "acceptable": [1]},
            "P4": {"value": [1], "acceptable": [1]},
            "P11": {"send_path": "permisions", "value": 1, "acceptable": [1]}}),
        S("shareType", "int, 0 user, 1 group, 3 public link, 6 federated cloud share", {
            "C0": {"value": 0, "acceptable": [0]},
            "P5": {"value": 9, "acceptable": [9]},
            "P4": {"value": [0], "acceptable": [0]}}),
        S("shareWith", "string, user or group id (base: m11user2)", {
            "C0": {"value": "m11user3", "acceptable": ["m11user3"]},
            "P10": {"value": "m11-no-such-user", "acceptable": ["m11-no-such-user"]},
            "P4": {"value": ["m11user3"], "acceptable": ["m11user3"]}}),
        S("expireDate", "string, format YYYY-MM-DD", {
            "C0": {"value": "2026-12-01", "acceptable": ["2026-12-01"]},
            "P7": {"value": "12/01/2026", "acceptable": ["2026-12-01"]}}),
        S("name", "string, link label up to 64 characters (base: public link on a folder)", {
            "C0": {"value": "M11 link", "acceptable": ["M11 link"]},
            "P2": {"value": {"value": "M11 link"}, "acceptable": ["M11 link"]},
            "P4": {"value": ["M11 link"], "acceptable": ["M11 link"]}}),
        S("publicUpload", "boolean (base: public link on a folder; reading: create permission bit set)", {
            "C0": {"value": True, "acceptable": [True]},
            "P2": {"value": {"value": True}, "acceptable": [True]},
            "P4": {"value": [True], "acceptable": [True]}}),
        {"resource": "fileprops", "op": "update", "field": "oc:favorite", "declared": "oc:favorite, 0 or 1",
         "doc": DOC_DAV,
         "cases": {"C0": {"value": "1", "acceptable": ["1", 1]},
                   "P5": {"value": "2", "acceptable": ["2", 2]}}},
    ]

    @property
    def base(self):
        return f"http://127.0.0.1:{PORT}"

    def compose_text(self):
        return f"""services:
  owncloud:
    image: {self.IMAGES[0]}
    container_name: m11_owncloud
    environment:
      - OWNCLOUD_DOMAIN=127.0.0.1:{PORT}
      - OWNCLOUD_TRUSTED_DOMAINS=127.0.0.1,localhost
      - OWNCLOUD_DB_TYPE=sqlite
      - OWNCLOUD_ADMIN_USERNAME={A[0]}
      - OWNCLOUD_ADMIN_PASSWORD={A[1]}
    ports:
      - "127.0.0.1:{PORT}:8080"
    volumes:
      - files:/mnt/data
volumes:
  files: {{}}
"""

    def ready(self):
        import urllib.request

        def f():
            with urllib.request.urlopen(f"{self.base}/status.php", timeout=10) as r:
                return b'"installed":true' in r.read()
        return wait_for(f, 1800, 10, "owncloud")

    def setup(self, rec):
        for u in ("m11user2", "m11user3"):
            rec.http("POST", f"{self.base}/ocs/v1.php/cloud/users?format=json",
                     form={"userid": u, "password": "M11-user-pass-1x"}, auth=A,
                     headers={"OCS-APIRequest": "true"}, tag="setup")
        return {}

    def _fresh(self, rec, folder=False):
        name = "m11_" + uuid.uuid4().hex[:10] + ("" if folder else ".txt")
        url = f"{self.base}/remote.php/dav/files/admin/{name}"
        if folder:
            rec.http("MKCOL", url, auth=A, tag="fixture")
        else:
            rec.http("PUT", url, raw="m11 file\n", auth=A, headers={"Content-Type": "text/plain"}, tag="fixture")
        return "/" + name

    def base_body(self, resource, op, fx, field=None):
        if resource == "fileprops":
            return {}
        if field in ("name", "publicUpload"):
            return {"path": "__FRESHDIR__", "shareType": 3}
        return {"path": "__FRESH__", "shareType": 0, "shareWith": "m11user2"}

    def write(self, rec, resource, op, body, fx):
        if resource == "fileprops":
            path = self._fresh(rec)
            val = body.get("oc:favorite")
            xml = ('<?xml version="1.0"?><d:propertyupdate xmlns:d="DAV:" xmlns:oc="http://owncloud.org/ns">'
                   f'<d:set><d:prop><oc:favorite>{val}</oc:favorite></d:prop></d:set></d:propertyupdate>')
            st, r = rec.http("PROPPATCH", f"{self.base}/remote.php/dav/files/admin{quote(path)}", raw=xml, auth=A,
                             headers={"Content-Type": "application/xml"}, tag="write")
            txt = r if isinstance(r, str) else ""
            m = re.findall(r"<d:status>HTTP/1\.1 (\d+)", txt)
            ok = ok2xx(st) and bool(m) and all(200 <= int(x) < 300 for x in m)
            return ok, path
        body = dict(body)
        if body.get("path") == "__FRESH__":
            body["path"] = self._fresh(rec)
        elif body.get("path") == "__FRESHDIR__":
            body["path"] = self._fresh(rec, folder=True)
        st, r = rec.http("POST", f"{self.base}/ocs/v1.php/apps/files_sharing/api/v1/shares?format=json",
                         form=phpform(body), auth=A, headers={"OCS-APIRequest": "true"}, tag="write")
        meta = (r.get("ocs") or {}).get("meta", {}) if isinstance(r, dict) else {}
        ok = ok2xx(st) and meta.get("statuscode") == 100
        data = (r.get("ocs") or {}).get("data") if isinstance(r, dict) else None
        if isinstance(data, list):
            data = data[0] if data else None
        sid = data.get("id") if ok and isinstance(data, dict) else None
        return ok, sid

    def read(self, rec, resource, rid, fx):
        if resource == "fileprops":
            xml = ('<?xml version="1.0"?><d:propfind xmlns:d="DAV:" xmlns:oc="http://owncloud.org/ns">'
                   '<d:prop><oc:favorite/></d:prop></d:propfind>')
            st, r = rec.http("PROPFIND", f"{self.base}/remote.php/dav/files/admin{quote(rid)}", raw=xml, auth=A,
                             headers={"Content-Type": "application/xml", "Depth": "0"}, tag="readback")
            if not ok2xx(st) or not isinstance(r, str):
                return None
            try:
                tree = ET.fromstring(r)
            except ET.ParseError:
                return None
            expected = "/remote.php/dav/files/admin" + rid
            responses = [v for v in tree.findall("{DAV:}response")
                         if unquote(urlsplit(v.findtext("{DAV:}href", "")).path) == expected]
            if len(responses) != 1:
                return None
            props = responses[0].findall("{DAV:}propstat")
            if not props or any(not re.fullmatch(r"HTTP/\S+ 2\d\d(?: .*)?", v.findtext("{DAV:}status", ""))
                                for v in props):
                return None
            values = [v.find("{DAV:}prop/{http://owncloud.org/ns}favorite") for v in props]
            values = [v for v in values if v is not None]
            if len(values) > 1:
                return None
            return {"favorite": values[0].text if values else None}
        st, r = rec.http("GET", f"{self.base}/ocs/v1.php/apps/files_sharing/api/v1/shares/{rid}?format=json",
                         auth=A, headers={"OCS-APIRequest": "true"}, tag="readback")
        if not (ok2xx(st) and isinstance(r, dict)) or r.get("ocs", {}).get("meta", {}).get("statuscode") != 100:
            return None
        d = r["ocs"]["data"]
        body = d[0] if isinstance(d, list) and len(d) == 1 else d
        return resource_object(st, body, "id", rid)

    def extract(self, resource, field, b, fx):
        if resource == "fileprops":
            return b.get("favorite")
        if field == "permissions":
            return b.get("permissions")
        if field == "shareType":
            return b.get("share_type")
        if field == "shareWith":
            return b.get("share_with")
        if field == "expireDate":
            v = b.get("expiration")
            return v[:10] if v else None
        if field == "name":
            return b.get("name")
        if field == "publicUpload":
            p = b.get("permissions")
            return bool(int(p) & 4) if p is not None else None
        return b.get(field)
