"""GMA Mall consumer storefront and its private data services."""

import json
import gzip
import re
import secrets
import urllib.request
import zipfile

from .assets import get_asset
from .gma_media import gma_media
from .gma_stack import gma_native_image

_MALL_SEED = dict(
    url="https://raw.githubusercontent.com/Tongyi-Zhiwen/GMA/a590450a2c0cecac7fd8fa90b2dc7f05842f42db/src/gma/apps/seed_data/mall_meituan/mall_seed.sql",
    size=75924,
    sha256="1f64e8bac43701f9c0d43e898f0949a26de84f50b281475d0d4bb3de5e18c3b5",
)


def _mall_native(offline):
    return gma_native_image(
        "rabbitmq",
        "sha256:15cd67a27ea15aff38fb1de977ed60980dac591cb52118f28b53c7f87269e7b1",
        "sha256:262c77e83a6bd9fe625d437f52dd9e43806733ccb3db8c5f354a6d37d8a4a55e",
        offline,
    )


def mall_prepare(cache, offline):
    _mall_native(offline)
    return get_asset(_MALL_SEED, cache, offline), gma_media(cache, "mall", offline)


def _mall_sql(s, query, timeout=60):
    return s.exec(
        "mysql",
        "sh",
        "-ec",
        'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" exec mysql -h127.0.0.1 -uroot --batch --skip-column-names --raw '
        "--binary-mode --local-infile=0 --connect-timeout=3 --default-character-set=utf8mb4",
        stdin=query if isinstance(query, bytes) else query.encode("utf8"),
        timeout=timeout,
    )


def _mall_ready(s):
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
        s.url + "/mall/app/api/home/content", timeout=6
    ) as response:
        return json.load(response)["code"] == 200


def mall_start(s, archive):
    seed, pictures = mall_prepare(s.cache, True)
    roles = {
        "mysql": "mysql-5.7",
        "redis": "redis-7-alpine",
        "mongo": "mongo-4",
        "rabbit": "rabbitmq-3.9",
        "portal": "mall-portal",
        "frontend": "mall-app-web",
    }
    native = _mall_native(True)
    images = {}
    if native:
        del roles["rabbit"]
        images["rabbit"] = native
    with zipfile.ZipFile(archive) as z:
        for role, name in roles.items():
            with z.open("mall/docker-images/" + name + ".tar.gz") as stream:
                images[role] = s.image(role, stream)
        database = z.read("mall/data-dumps/mall-full-dump.sql")
        backup = z.read("mall/data-dumps/mall-port-mongo.archive.gz")
    key = secrets.token_hex(20)
    s.create(
        "mysql",
        images["mysql"],
        "-e",
        "MYSQL_ROOT_PASSWORD=" + key,
        "--tmpfs",
        "/var/lib/mysql:rw,size=512m",
        alias="db",
        command=(
            "mysqld",
            "--character-set-server=utf8mb4",
            "--collation-server=utf8mb4_unicode_ci",
        ),
    )
    s.create("redis", images["redis"], alias="redis")
    s.create("mongo", images["mongo"], alias="mongo")
    s.create(
        "rabbit",
        images["rabbit"],
        "-e",
        "RABBITMQ_DEFAULT_USER=mall",
        "-e",
        "RABBITMQ_DEFAULT_VHOST=/mall",
        "-e",
        "RABBITMQ_DEFAULT_PASS=" + key,
        "-e",
        "RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS=+S 2:2",
        alias="rabbit",
        platform="linux/arm64" if native else "linux/amd64",
    )
    s.start("mysql", "redis", "mongo", "rabbit")
    s.wait(lambda: _mall_sql(s, "SELECT 1") == "1", "Mall MySQL")
    # stderr from the upstream backup command became line one of the SQL dump.
    if database.startswith(b"mysqldump: [Warning]"):
        database = database.split(b"\n", 1)[1]
    if not database.startswith(b"-- MySQL dump"):
        raise ValueError("Unexpected Mall SQL dump")
    _mall_sql(s, database, timeout=120)
    # Use the same public mock owner and login fixture as upstream gma/apps/mall.py.
    owner = (
        """USE mall;
INSERT INTO ums_member(username,password,nickname,status,create_time) VALUES
('owner','$2a$10$NZ5o7r2E.ayT2ZoxgjlI.eJ6OEYqjH7INR/F.mXDbjZJi9HF0YCVG','owner',1,NOW());
CREATE USER 'mtbmall'@'%' IDENTIFIED BY '"""
        + key
        + """';
GRANT ALL ON mall.* TO 'mtbmall'@'%';
"""
    )
    _mall_sql(
        s,
        owner.encode() + seed.read_bytes().replace(b"10.0.2.2:8040", b"127.0.0.1:8040"),
    )
    # Six console lines were interleaved after the gzip header by the upstream exporter.
    backup, n = re.subn(
        rb"2026-04-28T01:49:42\.\d{3}\+0000\t(?:writing|done dumping) mall-port\.[^\n]+\n",
        b"",
        backup,
    )
    if n != 6 or not gzip.decompress(backup).startswith(b"\x6d\xe2\x99\x81"):
        raise ValueError("Invalid Mall Mongo archive or unexpected dump logs")
    s.exec("mongo", "mongorestore", "--gzip", "--archive", stdin=backup, timeout=180)
    env = [
        "SPRING_PROFILES_ACTIVE=prod",
        "TZ=UTC",
        "SPRING_DATASOURCE_URL=jdbc:mysql://db:3306/mall?useUnicode=true&characterEncoding=utf-8&serverTimezone=UTC&useSSL=false",
        "SPRING_DATASOURCE_USERNAME=mtbmall",
        "SPRING_DATASOURCE_PASSWORD=" + key,
        "SPRING_REDIS_HOST=redis",
        "SPRING_RABBITMQ_HOST=rabbit",
        "SPRING_RABBITMQ_USERNAME=mall",
        "SPRING_RABBITMQ_PASSWORD=" + key,
        "SPRING_DATA_MONGODB_HOST=mongo",
        "JAVA_TOOL_OPTIONS=-XX:ActiveProcessorCount=2 -Xms128m -Xmx448m",
    ]
    s.create("portal", images["portal"], *(v for kv in env for v in ("--env", kv)))
    s.create("frontend", images["frontend"], port=80)
    s.start("portal", "frontend")
    s.exec("frontend", "mkdir", "-p", "/usr/share/nginx/html/gma-cached-assets")
    s.copy("frontend", pictures, "/usr/share/nginx/html/gma-cached-assets/mall")
    s.exec("frontend", "chmod", "-R", "a+rX", "/usr/share/nginx/html/gma-cached-assets")
    s.wait(lambda: _mall_ready(s), "Mall storefront", seconds=240)


def mall_state(s):
    lines = _mall_sql(
        s,
        """USE mall;
SET @uid=(SELECT id FROM ums_member WHERE username='owner' AND status=1);
SELECT JSON_OBJECT('owner_id',@uid,'products',(SELECT count(*) FROM pms_product),
 'orders',(SELECT count(*) FROM oms_order WHERE member_id=@uid));
SELECT JSON_OBJECT('product',product_id,'sku',product_sku_id,'name',product_name,'quantity',quantity)
 FROM oms_cart_item WHERE member_id=@uid AND delete_status=0 ORDER BY product_id,product_sku_id;
SELECT JSON_OBJECT('name',name,'phone',phone_number,'default',default_status,'province',province,
 'city',city,'region',region,'detail',detail_address)
 FROM ums_member_receive_address WHERE member_id=@uid ORDER BY id;""",
    ).splitlines()
    data = json.loads(lines[0])
    rows = list(map(json.loads, lines[1:]))
    data.update(
        cart=[r for r in rows if "product" in r],
        addresses=[r for r in rows if "phone" in r],
    )
    return data


def mall_pair(before, after):
    for row in (before, after):
        if (
            row.get("owner_id") != 22
            or row.get("products") != 84
            or type(row.get("orders")) is not int
            or row["orders"] < 0
            or not isinstance(row.get("addresses"), list)
            or not isinstance(row.get("cart"), list)
        ):
            raise ValueError("Invalid Mall owner or storefront")
        for address in row["addresses"]:
            if (
                not isinstance(address, dict)
                or type(address.get("default")) is not int
                or address["default"] not in (0, 1)
                or any(
                    not isinstance(address.get(k), str)
                    for k in ("name", "phone", "city", "province", "region", "detail")
                )
            ):
                raise ValueError("Invalid Mall address")
        for item in row["cart"]:
            if (
                not isinstance(item, dict)
                or not isinstance(item.get("name"), str)
                or any(
                    type(item.get(k)) is not int or item[k] <= 0
                    for k in ("product", "sku", "quantity")
                )
            ):
                raise ValueError("Invalid Mall cart")
    if (
        before["cart"]
        or before["addresses"]
        or before["orders"]
        or before["owner_id"] != after["owner_id"]
        or before["products"] != after["products"]
    ):
        raise ValueError("Unexpected Mall initial state or identity")
