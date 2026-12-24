"""Heima Dianping, using GMA's packaged Vue frontend and Spring Boot service."""

import json
import re
import urllib.request
import zipfile

# GMA's fixed emulator account. Identity checks cover both user and phone-index shards.
_HMDP_PHONE = "13810246820"
_HMDP_OWNER = 70220001


def _hmdp_sql(s, statement, *, timeout=60):
    data = statement if isinstance(statement, bytes) else statement.encode("utf8")
    return s.exec(
        "mysql",
        "sh",
        "-c",
        'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" exec mysql --protocol=tcp -h127.0.0.1 -uroot '
        "--batch --raw --skip-column-names --default-character-set=utf8mb4 "
        "--binary-mode --local-infile=0 --connect-timeout=3",
        stdin=data,
        timeout=timeout,
    ).strip()


def _hmdp_seed(s, z):
    # A single import for each database. Running the deployment's init script *and*
    # putting the SQL in docker-entrypoint-initdb.d would reapply both dumps.
    for shard in (0, 1):
        path = f"hmdp-export/data/db/hmdp_{shard}_full.sql"
        if not 0 < z.getinfo(path).file_size < 4 << 20:
            raise ValueError("Unexpected size for a GMA HMDP database")
        prefix = (
            f"CREATE DATABASE hmdp_{shard} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci; "
            f"USE hmdp_{shard};\n"
        )
        _hmdp_sql(s, prefix.encode("ascii") + z.read(path), timeout=130)
    # Use a reproducible, JavaScript-safe ID and the phone shard of the upstream login account.
    # User IDs map to (id % 2, (id // 2) % 2). The Java phone hash is 1091750665.
    _hmdp_sql(
        s,
        f"""
        INSERT INTO hmdp_1.tb_user_0 (id, phone, nick_name, icon)
        VALUES ({_HMDP_OWNER}, '{_HMDP_PHONE}', 'owner', '/hmdp/src/assets/imgs/icons/default-icon.png');
        INSERT INTO hmdp_1.tb_user_phone_0 (id, phone, user_id)
        VALUES ({_HMDP_OWNER}, '{_HMDP_PHONE}', {_HMDP_OWNER});
        INSERT INTO hmdp_1.tb_user_info_0 (id, user_id, city, level)
        VALUES ({_HMDP_OWNER}, {_HMDP_OWNER}, 'Hangzhou', 1);
    """,
    )


def _hmdp_media(s, archive):
    # Seed the same upload tree as the original deployment without attaching any host path.
    folder = s.root / "hmdp-uploads"
    prefix = "hmdp-export/data/uploads/"
    count = 0
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            if not info.filename.startswith(prefix) or info.is_dir():
                continue
            name = info.filename[len(prefix) :]
            if (
                not re.fullmatch(
                    r"(?:blogs/)?(?:blog1|[0-9]{1,2}/[0-9]{1,2}/[0-9a-f-]{36})\.(?:jpg|png)",
                    name,
                )
                or not 0 < info.file_size <= 500000
                or count >= 91
            ):
                raise ValueError("Unexpected GMA HMDP upload")
            target = folder / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as out:
                out.write(z.read(info))
            count += 1
    if count != 91:
        raise ValueError("Incomplete GMA HMDP uploads")
    for role, dest in (
        ("frontend", "/usr/share/nginx/html/src/assets/imgs/blogs"),
        ("backend", "/app/uploads"),
    ):
        s.exec(role, "mkdir", "-p", dest)
        s.copy(role, str(folder) + "/.", dest)


def _hmdp_alive(s):
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
        s.url + "/hmdp/api/shop-type/list", timeout=5
    ) as resp:
        result = json.loads(resp.read(65536))
    return (
        result.get("success") is True
        and isinstance(result.get("data"), list)
        and bool(result["data"])
    )


def hmdp_start(s, archive):
    with zipfile.ZipFile(archive) as z:
        images = {}
        for role, item in (
            ("mysql", "mysql8"),
            ("redis", "redis7"),
            ("backend", "backend"),
            ("frontend", "frontend"),
        ):
            with z.open("hmdp-export/docker-images/" + item + ".tar.gz") as stream:
                images[role] = s.image(role, stream)
        # ShardingSphere in the prebuilt JAR fixes the connection string. Read only
        # its matching demo DB value from this pinned ZIP. Never source the file.
        setting = re.findall(
            r"(?m)^DB_ROOT_PASSWORD=([A-Za-z0-9_-]{8,64})$",
            z.read("hmdp-export/.env").decode(),
        )
        if len(setting) != 1:
            raise ValueError("Unexpected HMDP deployment settings")
        db_key = setting[0]
        s.create(
            "mysql",
            images["mysql"],
            "--network-alias",
            "mysql",
            "-e",
            "MYSQL_ROOT_HOST=%",
            "-e",
            "MYSQL_ROOT_PASSWORD=" + db_key,
            "--tmpfs",
            "/var/lib/mysql:rw,size=512m",
            alias="hmdp-mysql",
            command=(
                "--default-authentication-plugin=mysql_native_password",
                "--innodb-use-native-aio=0",
                "--character-set-server=utf8mb4",
                "--collation-server=utf8mb4_unicode_ci",
                "--innodb-ft-min-token-size=3",
                "--innodb-redo-log-capacity=16M",
                "--innodb-buffer-pool-size=48M",
                "--skip-log-bin",
            ),
        )
        s.create(
            "redis",
            images["redis"],
            "--network-alias",
            "redis",
            alias="hmdp-redis",
            command=("redis-server", "--appendonly", "no"),
        )
        s.start("mysql", "redis")
        s.wait(lambda: _hmdp_sql(s, "SELECT 1;") == "1", "HMDP MySQL", seconds=150)
        _hmdp_seed(s, z)

    # Kafka in the deployment pack is used for asynchronous voucher purchases.
    s.create(
        "backend",
        images["backend"],
        "--user",
        "0",
        "--network-alias",
        "backend",
        "-e",
        "DB_HOST=mysql",
        "-e",
        "DB_PORT=3306",
        "-e",
        "DB_USER=root",
        "-e",
        "DB_PASSWORD=" + db_key,
        "-e",
        "REDIS_HOST=redis",
        "-e",
        "REDIS_PORT=6379",
        "-e",
        "KAFKA_SERVERS=127.0.0.1:9092",
        "-e",
        "SPRING_KAFKA_LISTENER_AUTO_STARTUP=false",
        "-e",
        "JAVA_TOOL_OPTIONS=-XX:ActiveProcessorCount=2 -Xms128m -Xmx512m",
        "-e",
        "JAVA_OPTS=-Xms128m -Xmx512m",
        alias="hmdp-backend",
    )
    s.create(
        "frontend",
        images["frontend"],
        "--network-alias",
        "frontend",
        alias="hmdp-frontend",
        port=80,
    )
    s.start("backend", "frontend")
    _hmdp_media(s, archive)
    s.wait(
        lambda: _hmdp_alive(s),
        "HMDP shop types through the packaged frontend",
        seconds=180,
    )


def hmdp_state(s):
    # ShardingSphere broadcasts favorites to both shards. UNION keeps one copy
    # per owner/shop even when both replicas contain the same association.
    query = f"""
        START TRANSACTION READ ONLY;
        SELECT JSON_OBJECT(
            'user_id', (SELECT id FROM hmdp_1.tb_user_0 WHERE phone='{_HMDP_PHONE}'),
            'index_id', (SELECT user_id FROM hmdp_1.tb_user_phone_0 WHERE phone='{_HMDP_PHONE}'),
            'shops', (SELECT COUNT(*) FROM hmdp_0.tb_shop),
            'favorites', (
                SELECT COALESCE(JSON_ARRAYAGG(JSON_OBJECT(
                    'id', f.shop_id, 'name', t.name, 'area', t.area, 'address', t.address
                )), JSON_ARRAY())
                FROM (
                    SELECT shop_id FROM hmdp_0.tb_shop_favorite WHERE user_id={_HMDP_OWNER}
                    UNION SELECT shop_id FROM hmdp_1.tb_shop_favorite WHERE user_id={_HMDP_OWNER}
                ) f LEFT JOIN hmdp_0.tb_shop t ON t.id=f.shop_id
            )
        );
        COMMIT;
    """
    data = json.loads(_hmdp_sql(s, query))
    _hmdp_validate(data)
    data["favorites"].sort(key=lambda row: row["id"])
    return data


def _hmdp_validate(data):
    if (
        not isinstance(data, dict)
        or type(data.get("user_id")) is not int
        or type(data.get("index_id")) is not int
        or data["user_id"] != _HMDP_OWNER
        or data["index_id"] != _HMDP_OWNER
        or type(data.get("shops")) is not int
        or data["shops"] != 110
        or not isinstance(data.get("favorites"), list)
    ):
        raise ValueError("Invalid GMA HMDP owner or shop catalog")
    seen = set()
    for row in data["favorites"]:
        if (
            not isinstance(row, dict)
            or type(row.get("id")) is not int
            or not 1 <= row["id"] <= data["shops"]
            or row["id"] in seen
            or not all(
                isinstance(row.get(key), str) and row[key]
                for key in ("name", "area", "address")
            )
        ):
            raise ValueError("Invalid HMDP shop favorite")
        seen.add(row["id"])


def hmdp_pair(before, after):
    _hmdp_validate(before)
    _hmdp_validate(after)
    if before["favorites"] or before["shops"] != after["shops"]:
        raise ValueError("Unexpected initial HMDP favorites or changed catalog")
