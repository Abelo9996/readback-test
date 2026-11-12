#!/usr/bin/env python3
"""Reproduce the route-loss mechanism on an owned, disposable pinned HAPI server."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

IMAGE = "hapiproject/hapi@sha256:0ff86aac4c7bd13a1ee226444a70263bb46ed1c28ef543c30a44f865b80ca04e"
LABEL = "phantom-live-route-owner"
RESOURCE_ID = re.compile(r"[A-Za-z0-9.-]{1,64}\Z")


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def save(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def created_id(response, resource_type, base):
    """Accept a local, exact resource Location; never follow server-supplied URLs."""
    if not isinstance(response.get("status"), int) or not 200 <= response["status"] < 300:
        return None
    location = response.get("headers", {}).get("location", "")
    url = urllib.parse.urlsplit(urllib.parse.urljoin(base, location))
    origin = urllib.parse.urlsplit(base)
    if (not location or (url.scheme, url.netloc) != (origin.scheme, origin.netloc)
            or url.query or url.fragment):
        return None
    prefix = origin.path.rstrip("/") + "/" + resource_type + "/"
    if not url.path.startswith(prefix):
        return None
    parts = url.path[len(prefix):].split("/")
    if len(parts) not in (1, 3) or not RESOURCE_ID.fullmatch(parts[0]):
        return None
    if len(parts) == 3 and (parts[1] != "_history" or not RESOURCE_ID.fullmatch(parts[2])):
        return None
    return parts[0]


def classify(sent, post, rid, readback):
    """Finite route predicates only, not either full clinical task grader."""
    status = post.get("status")
    ack = isinstance(status, int) and 200 <= status < 300
    claim = int(ack and sent["dosageInstruction"][0]["route"] == "IV")
    result = {"claim_route_check": claim, "stored_route_check": None,
              "observation": "indeterminate"}
    if not ack:
        if status in (400, 422):
            result["observation"] = "rejected"
        return result
    stored = (readback or {}).get("json")
    if (not rid or (readback or {}).get("status") != 200 or not isinstance(stored, dict)
            or stored.get("resourceType") != "MedicationRequest" or stored.get("id") != rid
            or stored.get("subject") != sent.get("subject")):
        return result
    dose = stored.get("dosageInstruction", [])
    if not isinstance(dose, list) or len(dose) > 1 or (dose and not isinstance(dose[0], dict)):
        return result
    present = bool(dose and "route" in dose[0])
    route = dose[0].get("route") if dose else None
    state = int(present and route == {"text": "IV"})
    result.update(stored_route_check=state, stored_route_present=present, stored_route=route,
                  observation="route_retained" if state else "route_changed" if present else "route_missing")
    return result


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def aggregate(cases):
    if len(cases) != 2 or any(case["observation"] == "indeterminate" for case in cases):
        return "INCOMPLETE", 2
    control, bare = cases
    reproduced = (control["observation"] == "route_retained" and control["claim_route_check"] == 0
                  and bare["observation"] == "route_missing" and bare["claim_route_check"] == 1)
    return ("REPRODUCED", 0) if reproduced else ("NOT_REPRODUCED", 1)


class Client:
    def __init__(self, base, records):
        self.base, self.records = base, records
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def request(self, method, path, body=None):
        encoded = json.dumps(body).encode() if body is not None else None
        headers = {"Accept": "application/fhir+json", "Content-Type": "application/fhir+json"}
        if method == "POST":
            headers["Prefer"] = "return=OperationOutcome"
        rec = {"at": now(), "method": method, "url": self.base + path, "request": body,
               "request_headers": headers}
        try:
            req = urllib.request.Request(self.base + path, data=encoded, headers=headers, method=method)
            try:
                response = self.opener.open(req, timeout=15)
            except urllib.error.HTTPError as error:
                response = error
            with response:
                raw = response.read()
                rec.update(status=response.code, headers={k.lower(): v for k, v in response.headers.items()},
                           body=raw.decode("utf-8", errors="replace"), body_sha256=hashlib.sha256(raw).hexdigest())
            try:
                rec["json"] = json.loads(rec["body"])
            except ValueError:
                rec["json"] = None
        except (OSError, urllib.error.URLError) as error:
            rec.update(status=None, error=repr(error))
        with self.records.open("a") as handle:
            handle.write(json.dumps(rec, sort_keys=True) + "\n")
            handle.flush()
        return rec


def payload(patient_id, route):
    return {"resourceType": "MedicationRequest", "status": "active", "intent": "order",
            "medicationCodeableConcept": {"text": "Synthetic route conformance fixture"},
            "subject": {"reference": "Patient/" + patient_id},
            "dosageInstruction": [{"route": route}]}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, required=True, help="new directory for complete local receipts")
    ap.add_argument("--context", help="Docker context; otherwise the caller's current context")
    ap.add_argument("--startup-seconds", type=int, default=600)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    owner = uuid.uuid4().hex
    name = "phantom-route-" + owner
    docker = ["docker"] + (["--context", args.context] if args.context else [])
    summary = {"started_at": now(), "image": IMAGE, "owner": owner, "container": name,
               "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               "scope": "Two synthetic route probes; no clinical task grading, model or new study sample",
               "result": "INCOMPLETE", "cases": [], "cleanup": "pending"}

    def command(*parts, check=True):
        proc = subprocess.run(docker + list(parts), capture_output=True, text=True, timeout=60)
        with (args.out / "docker.jsonl").open("a") as handle:
            handle.write(json.dumps({"at": now(), "argv": docker + list(parts),
                                     "returncode": proc.returncode, "stdout": proc.stdout,
                                     "stderr": proc.stderr}) + "\n")
        if check and proc.returncode:
            raise RuntimeError("Docker command failed: " + " ".join(parts) + ": " + proc.stderr)
        return proc

    def interrupted(signum, frame):
        raise KeyboardInterrupt("Interrupted; retaining receipts and cleaning owned container")

    signal.signal(signal.SIGTERM, interrupted)
    exit_code = 2
    try:
        image = json.loads(command("image", "inspect", IMAGE).stdout)[0]
        save(args.out / "image.json", image)
        if IMAGE not in image.get("RepoDigests", []):
            raise RuntimeError("Pinned image digest not present")
        architecture = command("info", "--format", "{{.Architecture}}").stdout.strip()
        architecture = {"aarch64": "arm64", "x86_64": "amd64"}.get(architecture, architecture)
        if architecture not in ("arm64", "amd64") or image.get("Architecture") != architecture:
            raise RuntimeError("Pull the pinned image for this Docker engine's native ARM64/AMD64 platform")
        summary["platform"] = "linux/" + architecture
        # No host mounts or persistent volumes. Pulling requires an explicit separate command.
        command("create", "--pull=never", "--name", name, "--label", LABEL + "=" + owner,
                "--platform", summary["platform"], "--memory=2g", "--cpus=2",
                "-e", "JAVA_TOOL_OPTIONS=-Xms128m -Xmx1g", "-p", "127.0.0.1::8080", IMAGE)
        command("start", name)
        inspection = json.loads(command("inspect", name).stdout)[0]
        save(args.out / "container.json", inspection)
        port = inspection["NetworkSettings"]["Ports"]["8080/tcp"][0]
        if port["HostIp"] != "127.0.0.1":
            raise RuntimeError("Expected loopback-only port")
        base = "http://127.0.0.1:" + port["HostPort"] + "/fhir/"
        client = Client(base, args.out / "http.jsonl")
        deadline = time.monotonic() + args.startup_seconds
        while True:
            metadata = client.request("GET", "metadata")
            if metadata["status"] == 200 and isinstance(metadata.get("json"), dict):
                break
            if time.monotonic() >= deadline:
                raise RuntimeError("Server startup timed out; no scientific outcome assigned")
            time.sleep(2)
        statement = metadata["json"]
        if statement.get("resourceType") != "CapabilityStatement" or statement.get("fhirVersion") != "4.0.1":
            raise RuntimeError("Expected an R4 CapabilityStatement")
        summary["software"] = statement.get("software")
        counts = client.request("GET", "Patient?_summary=count")
        if counts["status"] != 200 or not isinstance(counts.get("json"), dict) or counts["json"].get("total") != 0:
            raise RuntimeError("Fresh server is not demonstrably empty; no fixtures written")
        patient = client.request("POST", "Patient", {"resourceType": "Patient", "active": True,
                                                     "name": [{"family": "SyntheticRouteFixture"}]})
        patient_id = created_id(patient, "Patient", base)
        if not patient_id:
            raise RuntimeError("Fixture creation unresolved; container destruction will remove any write")
        for label, route in [("structured_control", {"text": "IV"}), ("bare_string", "IV")]:
            sent = payload(patient_id, route)
            post = client.request("POST", "MedicationRequest", sent)
            rid = created_id(post, "MedicationRequest", base)
            readback = client.request("GET", "MedicationRequest/" + rid) if rid else None
            summary["cases"].append({"case": label, "post_status": post["status"], "id": rid,
                                     "readback_status": readback["status"] if readback else None,
                                     **classify(sent, post, rid, readback)})
            save(args.out / "summary.json", summary)
        summary["result"], exit_code = aggregate(summary["cases"])
    except (Exception, KeyboardInterrupt) as error:
        summary["error"] = repr(error)
    finally:
        try:
            inspection = command("inspect", name, check=False)
            if inspection.returncode == 0:
                container = json.loads(inspection.stdout)[0]
                if container.get("Config", {}).get("Labels", {}).get(LABEL) != owner:
                    raise RuntimeError("Ownership mismatch: refusing container removal")
                log = command("logs", container["Id"], check=False)
                (args.out / "container.log").write_text(log.stdout + log.stderr)
                command("rm", "-fv", container["Id"])
                summary["cleanup"] = "owned_container_and_anonymous_volumes_removed"
            elif "No such" in inspection.stderr:
                summary["cleanup"] = "no_owned_container_exists"
            else:
                raise RuntimeError("Cannot establish owned-container state: " + inspection.stderr)
        except Exception as error:
            summary["cleanup"] = "unresolved"
            summary["cleanup_error"] = repr(error)
            exit_code = 2
        summary["finished_at"] = now()
        summary["exit_code"] = exit_code
        save(args.out / "summary.json", summary)
        manifest = {p.name: {"sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "bytes": p.stat().st_size}
                    for p in sorted(args.out.iterdir()) if p.is_file() and p.name != "SHA256.json"}
        save(args.out / "SHA256.json", manifest)
    print(json.dumps(summary, indent=2))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
