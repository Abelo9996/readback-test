"""Adapter interface for one conformance-battery backend.

A subclass defines:
  BID, NAME, IMAGES (pinned refs it pulls), FIELDS (the battery source for this backend; see readback_test.battery.payloads),
  compose_text() / up() / ready() / setup(rec) -> fixtures, base_body(resource, op, fx),
  write(rec, resource, op, body, fx) -> (acked, rid), read(rec, resource, rid, fx) -> validated resource body or None,
  extract(resource, field, body, fx) -> reading, down().

read() must validate HTTP/protocol success, decoding and the requested resource identity. Return None
(or raise) for denied, unavailable, malformed or mismatched observations. None means indeterminate,
not proof that no resource exists. extract() may return None for an absent field only after read()
validated the enclosing resource. In-process adapters must enforce the same contract without HTTP.
"""
import os

from ..common import WORK, sh, write_json


class Adapter:
    BID = ""
    NAME = ""
    IMAGES = []          # pinned image refs, "repo:tag@sha256:..."
    FIELDS = []          # battery source (see readback_test/battery/payloads.py)
    SETUP_TIMEOUT = 3600

    def __init__(self):
        self.dir = os.path.join(WORK, self.BID)
        os.makedirs(self.dir, exist_ok=True)

    # ----- environment -----
    def compose_text(self):
        raise NotImplementedError

    def write_compose(self):
        p = os.path.join(self.dir, "docker-compose.yml")
        with open(p, "w") as f:
            f.write(self.compose_text())
        return p

    def compose(self, args, timeout=7200, check=True):
        # READBACK_COMPOSE overrides the compose command (for example "docker compose").
        cmd = os.environ.get("READBACK_COMPOSE", "docker-compose")
        return sh(f"{cmd} -p m11{self.BID.lower()} -f docker-compose.yml {args}", cwd=self.dir,
                  timeout=timeout, check=check)

    def up(self):
        self.write_compose()
        self.compose("up -d", timeout=self.SETUP_TIMEOUT)

    def ready(self):
        raise NotImplementedError

    def down(self, remove_images=False):
        """Stop containers and remove volumes; with remove_images, also the images this backend pulled (never other
        images)."""
        if os.path.exists(os.path.join(self.dir, "docker-compose.yml")):
            self.compose("down -v --remove-orphans", check=False, timeout=1200)
        if remove_images:
            self.remove_images()

    def remove_images(self):
        for im in self.IMAGES + getattr(self, "BUILT_IMAGES", []):
            ref = im.split("@")[0]
            sh(f"docker rmi -f {ref} {im if '@' in im else ''}", check=False)
        sh("docker image prune -f --filter label=m11=1", check=False)

    # ----- protocol -----
    def setup(self, rec):
        raise NotImplementedError

    def base_body(self, resource, op, fx, field=None):
        raise NotImplementedError

    def write(self, rec, resource, op, body, fx):
        raise NotImplementedError

    def read(self, rec, resource, rid, fx):
        raise NotImplementedError

    def extract(self, resource, field, body, fx):
        raise NotImplementedError

    def save_fixtures(self, fx, path):
        write_json(path, fx)
