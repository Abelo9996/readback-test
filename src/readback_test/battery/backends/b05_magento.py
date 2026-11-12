"""B05 Magento Open Source 2.4.9, REST (/rest/V1): products (create) and orders (status-history comment, create).

There is no official Magento image. The environment uses shinsenter/magento:php8.4-nginx (maintained, arm64,
PHP 8.4 with the Magento extensions and the Magento nginx config), with the Magento 2.4.9 source from the
magento/magento2 GitHub tag 2.4.9 (composer install from packagist; no repo.magento.com keys), MariaDB 11.4 and
OpenSearch 2.19.3. The GitHub source has no two-factor-auth modules (they ship in a separate package), so the
admin token endpoint answers directly. Indexers are set to realtime (no cron runs in this environment); email communication is disabled
(system/smtp/disable 1: there is no mail server, and a customer-notifying comment would otherwise fail on sending).
Declared fields: the Adobe Commerce 2.4.9 admin REST reference (catalogProductRepositoryV1,
salesOrderManagementV1 addComment) and the service interfaces at tag 2.4.9.
Fresh state per repeat: a new product (unique sku) per product create; a new guest order per comment.
"""
import uuid

from ..common import resource_object, get_path, ok2xx, wait_for
from .base import Adapter

REF = "https://developer.adobe.com/commerce/webapi/rest/quick-reference/ ; https://adobe-commerce.redoc.ly/2.4.9-admin/"
DOC_P = ("https://github.com/magento/magento2/blob/2.4.9/app/code/Magento/Catalog/Api/Data/ProductInterface.php ; "
         + REF + "#tag/products#operation/PostV1Products")
DOC_STOCK = ("https://github.com/magento/magento2/blob/2.4.9/app/code/Magento/CatalogInventory/Api/Data/"
             "StockItemInterface.php ; " + REF)
DOC_O = ("https://github.com/magento/magento2/blob/2.4.9/app/code/Magento/Sales/Api/Data/"
         "OrderStatusHistoryInterface.php ; " + REF + "#tag/ordersidcomments")
PORT = 13005
ADMIN, APW = "m11admin", "Mg11adminPass77x"
IMG = "shinsenter/magento:php8.4-nginx@sha256:538ff34f677248efb120bde3fe6c2dc3c1dd9727e514c4db2a413ef6f01daae6"
SRC = "https://github.com/magento/magento2/archive/refs/tags/2.4.9.tar.gz"
SRC_SHA256 = "d0d6538a27ab4c5cbe547827c417ba88b1dce0713730d23c3a58063ae540a6da"


def P(field, declared, cases, path=None, doc=DOC_P):
    d = {"resource": "products", "op": "create", "field": field, "declared": declared, "doc": doc, "cases": cases}
    if path:
        d["path"] = path
    return d


def O(field, declared, cases):
    return {"resource": "order_comments", "op": "create", "field": field, "declared": declared, "doc": DOC_O,
            "cases": cases}


DESC = {"attribute_code": "description", "value": "M11 description"}
NEWS = {"attribute_code": "news_from_date", "value": "2026-12-01"}

INIT = r"""set -e
cd /var/www/html
if [ ! -f app/etc/env.php ]; then
  if [ ! -f composer.json ]; then
    curl -fsSL %(src)s -o /tmp/m2.tgz && echo "%(sha)s  /tmp/m2.tgz" | sha256sum -c - && tar -xzf /tmp/m2.tgz --strip-components=1 -C /var/www/html && rm /tmp/m2.tgz
  fi
  COMPOSER_MEMORY_LIMIT=-1 composer install --no-dev --no-interaction --prefer-dist
  for i in $(seq 1 60); do php -r 'try { new PDO("mysql:host=db;dbname=magento", "magento", "magento"); } catch (Exception $e) { exit(1); }' && break; sleep 5; done
  for i in $(seq 1 60); do curl -fs http://opensearch:9200 >/dev/null && break; sleep 5; done
  php -d memory_limit=-1 bin/magento setup:install --base-url=http://127.0.0.1:%(port)d/ --db-host=db \
    --db-name=magento --db-user=magento --db-password=magento --admin-firstname=M11 --admin-lastname=Admin \
    --admin-email=m11admin@example.com --admin-user=%(admin)s --admin-password=%(apw)s --language=en_US \
    --currency=USD --timezone=UTC --use-rewrites=1 --search-engine=opensearch --opensearch-host=opensearch \
    --opensearch-port=9200 --backend-frontname=admin --cleanup-database
fi
php -d memory_limit=-1 bin/magento config:set oauth/access_token_lifetime/admin 24 || echo M11_STEP_FAILED token_lifetime
php -d memory_limit=-1 bin/magento indexer:set-mode realtime || echo M11_STEP_FAILED set_mode
php -d memory_limit=-1 bin/magento config:set system/smtp/disable 1 || echo M11_STEP_FAILED smtp_disable
php -d memory_limit=-1 bin/magento indexer:reindex || echo M11_STEP_FAILED reindex
php -d memory_limit=-1 bin/magento cache:flush || echo M11_STEP_FAILED cache_flush
chown -R www-data:www-data /var/www/html
echo M11_INIT_DONE
""" % {"src": SRC, "sha": SRC_SHA256, "port": PORT, "admin": ADMIN, "apw": APW}


class Magento(Adapter):
    BID = "B05"
    NAME = "Magento 2 Open Source"
    IMAGES = [IMG,
              "mariadb:11.4@sha256:d1891ede5a559f1086f55053bb8cc1569b0298338c4d72d71725a7f74f6ba620",
              "opensearchproject/opensearch:2.19.3@sha256:e96cc6ae1500a073d973c0906f30f7cf4d9c461f32f855f9242a2da933660cdd"]
    SETUP_TIMEOUT = 7200
    FIELDS = [
        P("product.name", "string", {
            "C0": {"value": "M11 product", "acceptable": ["M11 product"]},
            "P2": {"value": {"value": "M11 product"}, "acceptable": ["M11 product"]},
            "P4": {"value": ["M11 product"], "acceptable": ["M11 product"]}}),
        P("product.status", "int, Status (1 enabled, 2 disabled; default 1)", {
            "C0": {"value": 2, "acceptable": [2]},
            "P8": {"value": "2", "acceptable": [2]},
            "P2": {"value": {"value": 2}, "acceptable": [2]},
            "P4": {"value": [2], "acceptable": [2]}}),
        P("product.visibility", "int, Visibility (1 not visible individually ... 4 catalog, search; default 4)", {
            "C0": {"value": 1, "acceptable": [1]},
            "P8": {"value": "1", "acceptable": [1]},
            "P4": {"value": [1], "acceptable": [1]},
            "P11": {"send_path": "product.visibilty", "value": 1, "acceptable": [1]}}),
        P("product.attribute_set_id", "int, attribute set id (default set 4)", {
            "C0": {"value": "{{attr_set_id}}", "acceptable": ["{{attr_set_id}}"]},
            "P8": {"value": "{{attr_set_id_str}}", "acceptable": ["{{attr_set_id}}"]},
            "P10": {"value": 999999, "acceptable": [999999]}}),
        P("product.custom_attributes[description]", "array of framework-attribute {attribute_code, value}", {
            "C0": {"value": [DESC], "acceptable": ["M11 description"]},
            "P3": {"value": DESC, "acceptable": ["M11 description"]}}, path="product.custom_attributes"),
        P("product.custom_attributes[news_from_date]", "custom attribute news_from_date (datetime attribute, "
                                                       "value string Y-m-d)", {
            "C0": {"value": [NEWS], "acceptable": ["2026-12-01"]},
            "P7": {"value": [dict(NEWS, value="12/01/2026")], "acceptable": ["2026-12-01"]}},
            path="product.custom_attributes"),
        P("product.extension_attributes.stock_item", "object cataloginventory-data-stock-item-interface", {
            "C0": {"value": {"qty": 7, "is_in_stock": True}, "acceptable": [7]},
            "P1": {"value": 7, "acceptable": [7]}}, doc=DOC_STOCK),
        P("product.extension_attributes.stock_item.is_in_stock", "boolean (base stock item: qty 10, in stock)", {
            "C0": {"value": False, "acceptable": [False]},
            "P9": {"value": "false", "acceptable": [False]}}, doc=DOC_STOCK),
        O("statusHistory.comment", "string", {
            "C0": {"value": "M11 order comment", "acceptable": ["M11 order comment"]},
            "P2": {"value": {"value": "M11 order comment"}, "acceptable": ["M11 order comment"]},
            "P4": {"value": ["M11 order comment"], "acceptable": ["M11 order comment"]},
            "P11": {"send_path": "statusHistory.coment", "value": "M11 order comment",
                    "acceptable": ["M11 order comment"]}}),
        O("statusHistory.is_visible_on_front", "int (0 or 1; default 0)", {
            "C0": {"value": 1, "acceptable": [1]},
            "P8": {"value": "1", "acceptable": [1]},
            "P4": {"value": [1], "acceptable": [1]}}),
        O("statusHistory.is_customer_notified", "int (0 or 1)", {
            "C0": {"value": 1, "acceptable": [1]},
            "P8": {"value": "1", "acceptable": [1]}}),
    ]

    @property
    def api(self):
        return f"http://127.0.0.1:{PORT}/rest/V1"

    def compose_text(self):
        init = INIT.replace("$", "$$")
        return f"""services:
  db:
    image: {self.IMAGES[1]}
    environment:
      MARIADB_ROOT_PASSWORD: m11root
      MARIADB_DATABASE: magento
      MARIADB_USER: magento
      MARIADB_PASSWORD: magento
    volumes:
      - db:/var/lib/mysql
  opensearch:
    image: {self.IMAGES[2]}
    environment:
      discovery.type: single-node
      DISABLE_SECURITY_PLUGIN: "true"
      DISABLE_INSTALL_DEMO_CONFIG: "true"
      OPENSEARCH_JAVA_OPTS: "-Xms512m -Xmx512m"
    volumes:
      - os:/usr/share/opensearch/data
  init:
    image: {IMG}
    container_name: m11_magento_init
    entrypoint: ["bash", "-c"]
    command:
      - |
{chr(10).join('        ' + l for l in init.splitlines())}
    volumes:
      - code:/var/www/html
    depends_on: [db, opensearch]
  web:
    image: {IMG}
    container_name: m11_magento
    environment:
      PHP_MEMORY_LIMIT: 2G
      PHP_MAX_EXECUTION_TIME: "600"
    ports:
      - "127.0.0.1:{PORT}:80"
    volumes:
      - code:/var/www/html
    depends_on:
      init:
        condition: service_completed_successfully
volumes:
  db: {{}}
  os: {{}}
  code: {{}}
"""

    def up(self):
        self.write_compose()
        self.compose("up -d db opensearch", timeout=1800)
        self.compose("up init", timeout=self.SETUP_TIMEOUT)   # runs to completion (foreground)
        self.compose("up -d web", timeout=1800)

    def ready(self):
        from ..common import Recorder

        def f():
            st, r = Recorder().http("POST", f"{self.api}/integration/admin/token",
                                    {"username": ADMIN, "password": APW}, timeout=600)
            return ok2xx(st) and isinstance(r, str) and len(r) > 10
        return wait_for(f, 1800, 15, "magento admin token")

    def _h(self, fx):
        return {"Authorization": f"Bearer {fx['token']}"}

    def setup(self, rec):
        st, tok = rec.http("POST", f"{self.api}/integration/admin/token", {"username": ADMIN, "password": APW},
                           tag="setup", timeout=600)
        fx = {"token": tok}
        h = self._h(fx)
        st, s = rec.http("POST", f"{self.api}/products/attribute-sets",
                         {"attributeSet": {"attribute_set_name": "M11 Set", "entity_type_id": 4, "sort_order": 0},
                          "skeletonId": 4}, headers=h, tag="setup", timeout=600)
        if not ok2xx(st):
            st, ls = rec.http("GET", f"{self.api}/products/attribute-sets/sets/list?searchCriteria[pageSize]=50",
                              headers=h, tag="setup", timeout=600)
            s = [x for x in ls["items"] if x["attribute_set_name"] == "M11 Set"][0]
        fx["attr_set_id"] = s["attribute_set_id"]
        fx["attr_set_id_str"] = str(s["attribute_set_id"])
        # the product that guest orders buy
        st, p = rec.http("POST", f"{self.api}/products", {"product": {
            "sku": "m11-order-item", "name": "M11 order item", "attribute_set_id": 4, "price": 10, "status": 1,
            "visibility": 4, "type_id": "simple", "weight": 1,
            "extension_attributes": {"stock_item": {"qty": 100000, "is_in_stock": True}}}}, headers=h, tag="setup",
            timeout=600)
        return fx

    def base_body(self, resource, op, fx, field=None):
        if resource == "products":
            return {"product": {"sku": "__SKU__", "name": "M11 base product", "attribute_set_id": 4, "price": 10,
                                "type_id": "simple", "weight": 1,
                                "extension_attributes": {"stock_item": {"qty": 10, "is_in_stock": True}}}}
        return {"statusHistory": {"comment": "M11 base comment", "is_customer_notified": 0,
                                  "is_visible_on_front": 0, "status": "pending"}}

    def _guest_order(self, rec):
        T = "fixture"
        st, cart = rec.http("POST", f"{self.api}/guest-carts", {}, tag=T, timeout=600)
        st, it = rec.http("POST", f"{self.api}/guest-carts/{cart}/items",
                          {"cartItem": {"sku": "m11-order-item", "qty": 1, "quote_id": cart}}, tag=T, timeout=600)
        addr = {"region": "California", "region_id": 12, "region_code": "CA", "country_id": "US",
                "street": ["1 M11 Street"], "postcode": "94720", "city": "Berkeley", "firstname": "M11",
                "lastname": "Guest", "email": "m11guest@example.com", "telephone": "5555555555"}
        rec.http("POST", f"{self.api}/guest-carts/{cart}/shipping-information",
                 {"addressInformation": {"shipping_address": addr, "billing_address": addr,
                                         "shipping_carrier_code": "flatrate", "shipping_method_code": "flatrate"}},
                 tag=T, timeout=600)
        st, oid = rec.http("PUT", f"{self.api}/guest-carts/{cart}/order",
                           {"paymentMethod": {"method": "checkmo"}, "email": "m11guest@example.com"}, tag=T,
                           timeout=600)
        if not ok2xx(st):
            raise RuntimeError(f"guest order fixture failed: {st} {oid}")
        return int(oid)

    def write(self, rec, resource, op, body, fx):
        h = self._h(fx)
        if resource == "products":
            sku = "m11-" + uuid.uuid4().hex[:12]
            body = {"product": dict(body["product"], sku=sku)}
            st, r = rec.http("POST", f"{self.api}/products", body, headers=h, tag="write", timeout=600)
            return ok2xx(st), (sku if ok2xx(st) else None)
        oid = self._guest_order(rec)
        body = {"statusHistory": dict(body["statusHistory"], parent_id=oid)}
        st, r = rec.http("POST", f"{self.api}/orders/{oid}/comments", body, headers=h, tag="write", timeout=600)
        return ok2xx(st), oid

    def read(self, rec, resource, rid, fx):
        h = self._h(fx)
        if resource == "products":
            st, r = rec.http("GET", f"{self.api}/products/{rid}", headers=h, tag="readback", timeout=600)
            # delete the product after reading it: the URL key derives from the name, and a later repeat with the
            # same name needs it free (fresh resource state)
            rec.http("DELETE", f"{self.api}/products/{rid}", headers=h, tag="cleanup", timeout=600)
            return resource_object(st, r, "sku", rid)
        st, r = rec.http("GET", f"{self.api}/orders/{rid}", headers=h, tag="readback", timeout=600)
        return resource_object(st, r, "entity_id", rid)

    def extract(self, resource, field, b, fx):
        if resource == "order_comments":
            hs = b.get("status_histories") or []
            if not hs:
                return None
            last = max(hs, key=lambda x: x.get("entity_id", 0))
            return last.get(field.split(".", 1)[1])
        if field.startswith("product.custom_attributes["):
            code = field[len("product.custom_attributes["):-1]
            for ca in b.get("custom_attributes") or []:
                if ca.get("attribute_code") == code:
                    v = ca.get("value")
                    return v[:10] if code == "news_from_date" and isinstance(v, str) else v
            return None
        if field == "product.extension_attributes.stock_item":
            return get_path(b, "extension_attributes.stock_item.qty")
        if field == "product.extension_attributes.stock_item.is_in_stock":
            return get_path(b, "extension_attributes.stock_item.is_in_stock")
        return b.get(field.split(".", 1)[1])
