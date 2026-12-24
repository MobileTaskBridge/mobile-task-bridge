"""GMA Travel. Run the packaged Next.js application with its catalog and demo owner."""

import gzip
import json
import re
import secrets
import shutil
import tarfile
import urllib.request

from .assets import get_asset, note
from .gma_stack import gma_native_image


_TRAVEL_UPSTREAM = "https://raw.githubusercontent.com/Tongyi-Zhiwen/GMA/a590450a2c0cecac7fd8fa90b2dc7f05842f42db/src/gma/apps/"
_TRAVEL_ASSETS = (
    dict(
        url=_TRAVEL_UPSTREAM + "offline_webapps.py",
        size=213075,
        sha256="3a323b0bd0529c1a4eddd4a603d579dd9d6706564c5046566534fada435038dd",
    ),
    dict(
        url=_TRAVEL_UPSTREAM + "travel.py",
        size=41197,
        sha256="6ad93c60937efd6f4eb0f0a041e250d713384f1fcb80802bc44351193bc0c477",
    ),
)
_TRAVEL_IMAGES = {
    "mongo-7.tar.gz": "mongo",
    "nginx-alpine.tar.gz": "nginx",
    "travel-app.tar.gz": "app",
}
_TRAVEL_OWNER = "e81b19c24125bc1a563ca06c"
_TRAVEL_URL = "http://127.0.0.1:8060"


# The migration pack's MongoDB 7.0.32 binary requires AVX under amd64 emulation.
# ARM Docker hosts use the same release's official, digest-locked native build.
_TRAVEL_MONGO_DIGEST = (
    "sha256:63086e2725774d66403e40258d4c89e1093e22f4c9bde1a3a44be4c475494512"
)
_TRAVEL_MONGO_CONFIG = (
    "sha256:ea4936cb3de74f2295ee048c67f4cda0882298eb0b8af79ca73543ed19ceb679"
)


def _travel_native_mongo(offline):
    return gma_native_image(
        "mongo", _TRAVEL_MONGO_DIGEST, _TRAVEL_MONGO_CONFIG, offline
    )


def travel_prepare(cache, offline):
    for asset in _TRAVEL_ASSETS:
        get_asset(asset, cache, offline)
    _travel_native_mongo(offline)


def _travel_assets(cache):
    # Only the named JS blocks run, inside isolated containers. No GMA host scripts are executed.
    scripts, accounts = (
        get_asset(a, cache, True).read_text(encoding="utf-8") for a in _TRAVEL_ASSETS
    )
    references = scripts.split("cat >/tmp/gma_travel_reference.js <<'JS'\n", 1)[
        1
    ].split("\nJS\n", 1)[0]
    reset = scripts.split("cat >/tmp/gma_travel_clear_task_state.js <<'JS'\n", 1)[
        1
    ].split("\nJS\n", 1)[0]
    travel = scripts.split("def _patch_travel_runtime(", 1)[1].split(
        "docker restart travel-app", 1
    )[0]
    patches = re.findall(
        r"docker exec [^\n]+ travel-app node - <<'NODE'\n(.*?)\nNODE\n", travel, re.S
    )
    (password,) = re.findall(
        r'^TRAVEL_PASSWORD_HASH_123456 = "([^"]+)"', accounts, re.M
    )
    if len(patches) != 23 or "Travel credentials auth patch" not in patches[17]:
        raise ValueError("Unexpected GMA Travel patch set")
    # The original app accepts the demo account's bcrypt hash. Keep that check unchanged.
    del patches[17]
    populate = (
        references
        + "\n"
        + reset
        + "\n"
        + _TRAVEL_OWNER_SCRIPT.replace("OWNER_HASH", json.dumps(password))
    )
    client = (
        _TRAVEL_LOCAL_ORIGIN
        + "\n"
        + "\n".join("(() => {\n" + src + "\n})();" for src in patches)
    )
    return populate, client


_TRAVEL_OWNER_SCRIPT = r"""
const ownerId = ObjectId('e81b19c24125bc1a563ca06c');
const email = 'owner@example.com';
const stamp = new Date();
db.users.insertOne({_id:ownerId,firstName:'owner',lastName:'',email,username:'owner',phone:null,
  emailVerifiedAt:stamp,createdAt:stamp,updatedAt:stamp,emails:[],avatar:null,
  coverImage:'/images/static/pexels-1287145.jpg',customerId:null,profileImage:null});
db.accounts.insertOne({_id:ObjectId('3f97e2418be061b24be7c0d0'),provider:'credentials',providerAccountId:email,
  type:'credentials',userId:ownerId,password:OWNER_HASH,createdAt:stamp,updatedAt:stamp});
"""

_TRAVEL_LOCAL_ORIGIN = r"""
(() => {
  const fs = require('fs');
  function rewrite(path) {
    const stat = fs.lstatSync(path);
    if (stat.isDirectory()) {
      for (const name of fs.readdirSync(path)) rewrite(path + '/' + name);
    } else if (stat.isFile() && /\.(js|json|html)$/.test(path)) {
      const original = fs.readFileSync(path, 'utf8');
      const text = original.replaceAll('10.0.2.2:8060','127.0.0.1:8060');
      if (text !== original) fs.writeFileSync(path, text);
    }
  }
  rewrite('/app/.next');
  rewrite('/app/server.js');
})();
"""


def _travel_dump(stream, folder):
    # The 600 MB seat collection is never materialized uncompressed on the host.
    folder.mkdir()
    names = set()
    with tarfile.open(fileobj=stream, mode="r|gz") as source:
        for item in source:
            if not item.name.endswith(".bson"):
                continue
            match = re.fullmatch(r"travel-dump/travel/([a-z_]+)\.bson", item.name)
            if (
                not match
                or not item.isfile()
                or item.size > 610_000_000
                or item.name in names
            ):
                raise ValueError("Invalid Travel database entry")
            names.add(item.name)
            target = folder / (match[1] + ".bson.gz")
            with gzip.open(target, "wb", compresslevel=1) as dest:
                shutil.copyfileobj(source.extractfile(item), dest, 1 << 20)
    if len(names) != 33 or not all(
        (folder / (name + ".bson.gz")).exists()
        for name in (
            "flightitineraries",
            "flightseats",
            "hotels",
            "attractions",
            "accounts",
            "users",
        )
    ):
        raise ValueError("Incomplete Travel catalog")


def _travel_images(s, archive, dump, native=None):
    images = {}
    nginx = None
    prefix = "travel-app-migration-pack/"
    with tarfile.open(archive, mode="r|gz") as pack:
        for member in pack:
            if not member.isfile():
                continue
            if member.name == prefix + "nginx.conf":
                nginx = pack.extractfile(member).read().decode("utf-8")
            elif member.name == prefix + "db-backup/travel-db-dump.tar.gz":
                _travel_dump(pack.extractfile(member), dump)
                break
            elif member.name.startswith(prefix + "docker-images/"):
                role = _TRAVEL_IMAGES[member.name.rsplit("/", 1)[-1]]
                if role == "mongo" and native:
                    images[role] = native
                else:
                    images[role] = s.image(role, pack.extractfile(member))
    if not dump.is_dir() or not nginx or set(images) != set(_TRAVEL_IMAGES.values()):
        raise ValueError("Incomplete Travel archive")
    # Keep the port in the forwarded Host header for Next.js Server Actions.
    return images, nginx.replace(" $host;", " $http_host;").replace(
        "travel-app:3000", "travel-app:8060"
    )


def _travel_mongo(s, script, timeout=60):
    return s.exec(
        "mongo", "mongosh", "--quiet", "travel", "--eval", script, timeout=timeout
    )


def _travel_ready(s):
    req = urllib.request.Request(
        s.url + "/trip/api/auth/csrf", headers={"Host": "127.0.0.1:8060"}
    )
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
        req, timeout=7
    ) as response:
        return bool(json.loads(response.read(8192)).get("csrfToken"))


def travel_start(s, archive):
    populate, client = _travel_assets(s.cache)
    dump = s.root / "travel-dump"
    native = _travel_native_mongo(True)
    images, config = _travel_images(s, archive, dump, native)
    # Only Nginx has a host binding. MongoDB's internal address is private to this run.
    s.create(
        "mongo",
        images["mongo"],
        platform="linux/arm64" if native else "linux/amd64",
        command=(
            "mongod",
            "--bind_ip_all",
            "--wiredTigerCacheSizeGB",
            "0.4",
            "--setParameter",
            "ttlMonitorEnabled=false",
        ),
    )
    s.start("mongo")
    s.wait(
        lambda: _travel_mongo(s, "print(db.adminCommand({ping:1}).ok)") == "1",
        "Travel MongoDB",
    )
    note("Restoring Travel catalog, including flight seats and schedules...")
    s.copy("mongo", dump, "/tmp/mtb-travel")
    s.exec(
        "mongo",
        "mongorestore",
        "--gzip",
        "--db",
        "travel",
        "--noIndexRestore",
        "--stopOnError",
        "--quiet",
        "/tmp/mtb-travel",
        timeout=600,
    )
    _travel_mongo(s, populate, timeout=600)
    s.create(
        "app",
        images["app"],
        "-e",
        "MONGODB_URI=mongodb://travel-mongo:27017/travel",
        "-e",
        "PORT=8060",
        "-e",
        "HOSTNAME=0.0.0.0",
        "-e",
        "AUTH_TRUST_HOST=true",
        "-e",
        "NEXT_PUBLIC_BASE_URL=" + _TRAVEL_URL + "/trip",
        "-e",
        "NEXT_PUBLIC_REVALIDATION_TIME=600",
        "-e",
        "AUTH_URL=" + _TRAVEL_URL,
        "-e",
        "AUTH_SECRET=" + secrets.token_hex(32),
        "-e",
        "CRON_SECRET=" + secrets.token_hex(32),
        "-e",
        "API_SECRET_TOKEN=" + secrets.token_hex(32),
    )
    s.start("app")
    s.docker(
        "exec", "-u", "0", "-w", "/app", s.id("app"), "node", "-e", client, timeout=180
    )
    s.docker("restart", s.id("app"), timeout=60)
    conf = s.root / "travel-nginx.conf"
    conf.write_text(config, encoding="utf-8")
    s.create("nginx", images["nginx"], port=80)
    s.copy("nginx", conf, "/etc/nginx/conf.d/default.conf")
    s.start("nginx")
    s.wait(lambda: _travel_ready(s), "Travel login")


_TRAVEL_QUERY = r"""
const u = db.users.findOne({_id:ObjectId('e81b19c24125bc1a563ca06c')});
const count = name => db.getCollection(name).countDocuments({});
print(JSON.stringify({
  user_id:u._id.toHexString(), username:u.username, email:u.email, first_name:u.firstName, last_name:u.lastName,
  hotels:count('hotels'), attractions:count('attractions'), airports:count('airports'),
  bookings:['hotelbookings','attractionbookings','flightbookings'].map(count),
  bookmarks:['hotels','attractions','flights'].map(k => (u[k]?.bookmarked || []).map(String))
}));
"""


def travel_state(s):
    return json.loads(_travel_mongo(s, _TRAVEL_QUERY))


def travel_pair(before, after):
    for row in (before, after):
        if (
            not isinstance(row, dict)
            or row.get("user_id") != _TRAVEL_OWNER
            or (row.get("hotels"), row.get("attractions"), row.get("airports"))
            != (250, 200, 25)
        ):
            raise ValueError("Unexpected Travel seed or owner")
        for k in ("first_name", "last_name", "username", "email"):
            if not isinstance(row.get(k), str):
                raise ValueError("Invalid Travel owner profile")
        counts = row.get("bookings")
        bookmarks = row.get("bookmarks")
        if (
            not isinstance(counts, list)
            or len(counts) != 3
            or any(type(n) is not int or n < 0 for n in counts)
        ):
            raise ValueError("Invalid Travel booking counts")
        if (
            not isinstance(bookmarks, list)
            or len(bookmarks) != 3
            or not all(
                isinstance(items, list) and all(isinstance(k, str) for k in items)
                for items in bookmarks
            )
        ):
            raise ValueError("Invalid Travel bookmarks")
    if (
        (before["first_name"], before["last_name"], before["email"], before["username"])
        != ("owner", "", "owner@example.com", "owner")
        or any(before["bookings"])
        or any(before["bookmarks"])
    ):
        raise ValueError("Unexpected Travel initial state")
