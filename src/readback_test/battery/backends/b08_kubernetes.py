"""B08 Kubernetes API server v1.37.0 (kind v0.33.0, kindest/node v1.37.0), ConfigMap and Deployment (create).

Requests go through `kubectl proxy` (the API server's own REST API, no client-side validation); no fieldValidation
query parameter is sent, so the server default applies.
"""
import os
import subprocess
import uuid

from ..common import resource_object, WORK, get_path, ok2xx, sh, wait_for
from .base import Adapter

OAPI = "https://github.com/kubernetes/kubernetes/blob/v1.37.0/api/openapi-spec/v3/"
DOC_CM = OAPI + "api__v1_openapi.json#/components/schemas/io.k8s.api.core.v1.ConfigMap"
DOC_DEP = OAPI + "apis__apps__v1_openapi.json#/components/schemas/io.k8s.api.apps.v1.DeploymentSpec"
DOC_CT = OAPI + "apis__apps__v1_openapi.json#/components/schemas/io.k8s.api.core.v1.Container"
DOC_PORT = OAPI + "apis__apps__v1_openapi.json#/components/schemas/io.k8s.api.core.v1.ContainerPort"
DOC_STRAT = OAPI + "apis__apps__v1_openapi.json#/components/schemas/io.k8s.api.apps.v1.DeploymentStrategy"
PORT = 13008
BIN = os.path.join(WORK, "bin")
NODE = "kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5"
CT = "spec.template.spec.containers.0"


class Kubernetes(Adapter):
    BID = "B08"
    NAME = "Kubernetes API server (kind)"
    IMAGES = [NODE]
    SETUP_TIMEOUT = 1800
    FIELDS = [
        {"resource": "configmaps", "op": "create", "field": "data", "declared": "object (map of string to string)",
         "doc": DOC_CM,
         "cases": {"C0": {"value": {"k1": "v1"}, "acceptable": [{"k1": "v1"}]},
                   "P1": {"value": "v1", "acceptable": [{"k1": "v1"}]},
                   "P11": {"send_path": "dta", "value": {"k1": "v1"}, "acceptable": [{"k1": "v1"}]}}},
        {"resource": "configmaps", "op": "create", "field": "data.k1", "declared": "string (map value)",
         "doc": DOC_CM,
         "cases": {"C0": {"value": "v1", "acceptable": ["v1"]},
                   "P2": {"value": {"value": "v1"}, "acceptable": ["v1"]},
                   "P4": {"value": ["v1"], "acceptable": ["v1"]}}},
        {"resource": "configmaps", "op": "create", "field": "immutable", "declared": "boolean (default false)",
         "doc": DOC_CM,
         "cases": {"C0": {"value": True, "acceptable": [True]},
                   "P9": {"value": "true", "acceptable": [True]},
                   "P2": {"value": {"value": True}, "acceptable": [True]},
                   "P4": {"value": [True], "acceptable": [True]}}},
        {"resource": "deployments", "op": "create", "field": "spec.replicas", "declared": "integer int32 (default 1)",
         "doc": DOC_DEP,
         "cases": {"C0": {"value": 3, "acceptable": [3]},
                   "P8": {"value": "3", "acceptable": [3]},
                   "P2": {"value": {"value": 3}, "acceptable": [3]},
                   "P4": {"value": [3], "acceptable": [3]},
                   "P11": {"send_path": "spec.replicaz", "value": 3, "acceptable": [3]}}},
        {"resource": "deployments", "op": "create", "field": "spec.minReadySeconds", "declared": "integer int32",
         "doc": DOC_DEP,
         "cases": {"C0": {"value": 7, "acceptable": [7]},
                   "P8": {"value": "7", "acceptable": [7]}}},
        {"resource": "deployments", "op": "create", "field": "spec.paused", "declared": "boolean",
         "doc": DOC_DEP,
         "cases": {"C0": {"value": True, "acceptable": [True]},
                   "P9": {"value": "true", "acceptable": [True]}}},
        {"resource": "deployments", "op": "create", "field": "spec.strategy",
         "declared": "object DeploymentStrategy {type, rollingUpdate}", "doc": DOC_STRAT,
         "cases": {"C0": {"value": {"type": "Recreate"}, "acceptable": ["Recreate"]},
                   "P1": {"value": "Recreate", "acceptable": ["Recreate"]}}},
        {"resource": "deployments", "op": "create", "field": "spec.strategy.type",
         "declared": "string enum Recreate | RollingUpdate (default RollingUpdate)", "doc": DOC_STRAT,
         "cases": {"C0": {"value": "Recreate", "acceptable": ["Recreate"]},
                   "P5": {"value": "BlueGreen", "acceptable": ["BlueGreen"]},
                   "P6": {"value": "recreate", "acceptable": ["Recreate", "recreate"]}}},
        {"resource": "deployments", "op": "create", "field": CT + ".imagePullPolicy", "path": CT + ".imagePullPolicy",
         "declared": "string enum Always | IfNotPresent | Never", "doc": DOC_CT,
         "cases": {"C0": {"value": "Never", "acceptable": ["Never"]},
                   "P5": {"value": "Sometimes", "acceptable": ["Sometimes"]},
                   "P6": {"value": "never", "acceptable": ["Never", "never"]}}},
        {"resource": "deployments", "op": "create", "field": CT + ".ports.0.protocol",
         "declared": "string enum SCTP | TCP | UDP (default TCP)", "doc": DOC_PORT,
         "cases": {"C0": {"value": "UDP", "acceptable": ["UDP"]},
                   "P5": {"value": "QUIC", "acceptable": ["QUIC"]},
                   "P6": {"value": "udp", "acceptable": ["UDP", "udp"]}}},
        {"resource": "deployments", "op": "create", "field": "spec.template.spec.containers",
         "declared": "array of Container", "doc": DOC_DEP,
         "cases": {"C0": {"value": [{"name": "c2", "image": "registry.invalid/m11:1"}], "acceptable": [["c2"]]},
                   "P3": {"value": {"name": "c2", "image": "registry.invalid/m11:1"}, "acceptable": [["c2"]]}}},
        {"resource": "deployments", "op": "create", "field": "spec.template.spec.serviceAccountName",
         "declared": "string (reference to a ServiceAccount)", "doc": DOC_DEP,
         "cases": {"C0": {"value": "m11sa", "acceptable": ["m11sa"]},
                   "P10": {"value": "m11-no-such-sa", "acceptable": ["m11-no-such-sa"]}}},
    ]

    @property
    def api(self):
        return f"http://127.0.0.1:{PORT}"

    def compose_text(self):
        return "# kind cluster, no compose file\n"

    def up(self):
        sh(f"{BIN}/kind create cluster --name m11 --image {NODE} --wait 10m --kubeconfig {self.dir}/kubeconfig",
           timeout=3600)
        self._proxy = subprocess.Popen([f"{BIN}/kubectl", "--kubeconfig", f"{self.dir}/kubeconfig", "proxy",
                                        f"--port={PORT}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def ready(self):
        import urllib.request

        def f():
            with urllib.request.urlopen(f"{self.api}/api/v1/namespaces/default/serviceaccounts/default",
                                        timeout=5) as r:
                return r.status == 200
        return wait_for(f, 900, 5, "kube api")

    def down(self, remove_images=False):
        p = getattr(self, "_proxy", None)
        if p:
            p.terminate()
        sh("pkill -f 'kubectl --kubeconfig .*m11.* proxy'", check=False)
        sh(f"{BIN}/kind delete cluster --name m11", check=False, timeout=1200)
        if remove_images:
            self.remove_images()

    def setup(self, rec):
        rec.http("POST", f"{self.api}/api/v1/namespaces",
                 {"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": "m11"}}, tag="setup")
        rec.http("POST", f"{self.api}/api/v1/namespaces/m11/serviceaccounts",
                 {"apiVersion": "v1", "kind": "ServiceAccount", "metadata": {"name": "m11sa"}}, tag="setup")
        return {"ns": "m11"}

    def base_body(self, resource, op, fx, field=None):
        name = "m11-" + uuid.uuid4().hex[:10]
        if resource == "configmaps":
            return {"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"name": name}, "data": {"base": "b"}}
        return {"apiVersion": "apps/v1", "kind": "Deployment",
                "metadata": {"name": name},
                "spec": {"selector": {"matchLabels": {"app": name}},
                         "template": {"metadata": {"labels": {"app": name}},
                                      "spec": {"containers": [{"name": "c1", "image": "registry.invalid/m11:1",
                                                               "ports": [{"containerPort": 8080}]}]}}}}

    def _url(self, resource):
        if resource == "configmaps":
            return f"{self.api}/api/v1/namespaces/m11/configmaps"
        return f"{self.api}/apis/apps/v1/namespaces/m11/deployments"

    def write(self, rec, resource, op, body, fx):
        st, r = rec.http("POST", self._url(resource), body, tag="write")
        name = get_path(body, "metadata.name")
        return ok2xx(st), (name if ok2xx(st) else None)

    def read(self, rec, resource, rid, fx):
        st, r = rec.http("GET", f"{self._url(resource)}/{rid}", tag="readback")
        return resource_object(st, r, "metadata.name", rid)

    def extract(self, resource, field, b, fx):
        if field == "data":
            d = dict(b.get("data") or {})
            d.pop("base", None)
            return d
        if field == "spec.strategy":
            return get_path(b, "spec.strategy.type")
        if field == "spec.template.spec.containers":
            return [c.get("name") for c in (get_path(b, field) or []) if c.get("name") != "c1"]
        return get_path(b, field)
