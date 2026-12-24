"""Run the pinned GMA XiaoShiLiu services without the GMA virtual machine."""
import json
import secrets
import tarfile
import urllib.request

from .assets import get_asset
from .gma_media import gma_media

_XSL_REV = "a590450a2c0cecac7fd8fa90b2dc7f05842f42db"
_XSL_SQL = {
    "url": "https://raw.githubusercontent.com/Tongyi-Zhiwen/GMA/" + _XSL_REV +
           "/src/gma/apps/seed_data/xiaoshiliu/xiaoshiliu_seed.sql",
    "size": 322854,
    "sha256": "b3993e18837d19980bdaaee28ba5a6bfedeb4f7c1ee196525a3912e5484dff21",
}

def xiaoshiliu_prepare(cache, offline=False):
    return get_asset(_XSL_SQL, cache, offline), gma_media(cache, "xiaoshiliu", offline)


# Restore the same demo user as GMA's login_xiaoshiliu_app. No state or task answers are
# written by this page. All actions go through the unmodified SPA and its normal backend.
_XSL_SESSION = """<!doctype html><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>XiaoShiLiu</title><p>Opening XiaoShiLiu…</p>
<script>
(async()=>{
  const owner='xsl_user_000';
  if(localStorage.getItem('GMA-XSL-Seed-User')!==owner || !localStorage.getItem('token')){
    const result=await fetch('/api/auth/login',{
      method:'POST',credentials:'include',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({user_id:owner,password:'123456'})
    });
    const {code,data}=await result.json();
    if(code!==200||data?.user?.user_id!==owner||!data.tokens?.access_token)throw Error('Login failed');
    localStorage.setItem('token',data.tokens.access_token);
    localStorage.setItem('refreshToken',data.tokens.refresh_token);
    localStorage.setItem('userInfo',JSON.stringify(data.user));
    localStorage.setItem('GMA-XSL-Seed-User',owner);
  }
  location.replace('/');
})().catch(()=>document.querySelector('p').textContent='XiaoShiLiu login failed. Restart the session.');
</script>"""


def _xsl_mysql(s, query, *, load=False):
    return s.exec("mysql", "mysql", "--protocol=TCP", "-h127.0.0.1", "-uxiaoshiliu_user",
                  "-p123456", "--default-character-set=utf8mb4", "--batch", "--raw",
                  "--skip-column-names", "xiaoshiliu",
                  stdin=query if load else query.encode("utf8"), timeout=90 if load else 15)


def _xsl_read(s):
    # One statement gives a single owner snapshot. Do not read logins or user session tokens.
    query = """
SELECT JSON_OBJECT(
  'user_id', u.user_id, 'owner_id', u.id,
  'posts', (SELECT COUNT(*) FROM posts WHERE status=0),
  'likes', COALESCE((SELECT JSON_ARRAYAGG(target_id) FROM likes
                       WHERE target_type=1 AND user_id=u.id),JSON_ARRAY()),
  'collections', COALESCE((SELECT JSON_ARRAYAGG(post_id) FROM collections
                       WHERE user_id=u.id),JSON_ARRAY()),
  'follows', COALESCE((SELECT JSON_ARRAYAGG(following_id) FROM follows
                       WHERE follower_id=u.id),JSON_ARRAY())
) FROM users u WHERE u.user_id='xsl_user_000' AND u.is_active=1;
"""
    obj = json.loads(_xsl_mysql(s, query))
    for name in ("likes", "collections", "follows"):
        if isinstance(obj.get(name), str):
            obj[name] = json.loads(obj[name])
        if not isinstance(obj.get(name), list) or any(type(v) is not int for v in obj[name]):
            raise ValueError("Malformed XiaoShiLiu interaction data")
        obj[name].sort()
    return obj


def _xsl_validate(row, initial=False):
    if (not isinstance(row, dict) or row.get("user_id") != "xsl_user_000" or row.get("owner_id") != 69
            or type(row.get("posts")) is not int or row["posts"] < 0):
        raise ValueError("Missing XiaoShiLiu owner or posts")
    for name in ("likes", "collections", "follows"):
        ids = row.get(name)
        if (not isinstance(ids, list) or any(type(i) is not int or i <= 0 for i in ids)
                or sorted(set(ids)) != ids):
            raise ValueError("Invalid XiaoShiLiu " + name)
        if initial and (ids or row["posts"] != 200):
            raise ValueError("Unexpected XiaoShiLiu seed")


def xiaoshiliu_state(s):
    data = _xsl_read(s)
    _xsl_validate(data)
    return data


def xiaoshiliu_pair(before, after):
    _xsl_validate(before, initial=True)
    _xsl_validate(after)


def _xsl_health(s):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(s.url + "/api/health", timeout=4) as response:
        return response.status == 200 and bool(json.loads(response.read(4096)))


def xiaoshiliu_start(s, archive):
    sql, pictures = xiaoshiliu_prepare(s.cache, offline=True)
    roles = {"mysql:8.0": "mysql", "xiaoshiliu-backend:latest": "backend", "xiaoshiliu-frontend:latest": "frontend"}
    with tarfile.open(archive, "r|gz", bufsize=262144) as bundle:
        for member in bundle:
            if member.name == "xiaoshiliu/xiaoshiliu-images.tar.gz":
                if not member.isfile() or member.size != 324820265:
                    raise ValueError("Unexpected XiaoShiLiu Docker archive")
                images = s.images(bundle.extractfile(member), roles)
                break
        else:
            raise ValueError("Missing XiaoShiLiu Docker archive")
    s.create("mysql", images["mysql"], "--tmpfs", "/var/lib/mysql:rw,size=384m",
             "-e", "MYSQL_RANDOM_ROOT_PASSWORD=yes", "-e", "MYSQL_DATABASE=xiaoshiliu",
             "-e", "MYSQL_USER=xiaoshiliu_user", "-e", "MYSQL_PASSWORD=123456", alias="mysql",
             command=("--character-set-server=utf8mb4", "--collation-server=utf8mb4_unicode_ci",
                      "--innodb-buffer-pool-size=64M", "--innodb-redo-log-capacity=32M",
                      "--performance-schema=OFF", "--skip-log-bin"))
    s.start("mysql")
    s.wait(lambda: _xsl_mysql(s, "SELECT 1;") == "1", "MySQL", seconds=160)
    _xsl_mysql(s, sql.read_bytes() + b"\nDELETE FROM user_sessions;\n", load=True)
    _xsl_validate(xiaoshiliu_state(s), initial=True)

    s.create("backend", images["backend"], "-e", "NODE_ENV=production", "-e", "PORT=3001",
             "-e", "DB_HOST=mysql", "-e", "DB_PORT=3306", "-e", "DB_NAME=xiaoshiliu",
             "-e", "DB_USER=xiaoshiliu_user", "-e", "DB_PASSWORD=123456", "-e",
             "JWT_SECRET=" + secrets.token_hex(32), "-e", "IMAGE_UPLOAD_STRATEGY=local",
             "-e", "VIDEO_UPLOAD_STRATEGY=local", "-e", "LOCAL_UPLOAD_DIR=uploads",
             "-e", "CORS_ORIGIN=http://127.0.0.1:8030", alias="backend")
    s.start("backend")
    s.docker("exec", "-u", "0", s.id("backend"), "sh", "-ec",
             "mkdir -p /app/uploads/images /app/uploads/videos /app/uploads/avatars; "
             "chown -R 1001:65533 /app/uploads; chmod -R u+rwX,g+rwX /app/uploads")
    s.create("frontend", images["frontend"], port=80)
    s.start("frontend")
    web = "/usr/share/nginx/html"
    login = s.root / "mtb-session.html"
    login.write_text(_XSL_SESSION, encoding="utf8")
    login.chmod(0o644)
    s.copy("frontend", login, web + "/mtb-session.html")
    s.exec("frontend", "mkdir", "-p", web + "/gma-cached-assets")
    s.copy("frontend", pictures, web + "/gma-cached-assets/xiaoshiliu")
    # Match GMA's route precedence for API paths ending in an image extension.
    s.exec("frontend", "sh", "-ec",
           "sed -i 's#location /api/#location ^~ /api/#' /etc/nginx/conf.d/default.conf; "
           "chmod -R a+rX /usr/share/nginx/html/gma-cached-assets; nginx -t; nginx -s reload")
    s.wait(lambda: _xsl_health(s), "XiaoShiLiu API", seconds=60)
