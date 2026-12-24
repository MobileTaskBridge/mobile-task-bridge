"""Shared GMA archive reader and instance-owned Docker resources."""

import hashlib
import io
import json
import os
import subprocess
from pathlib import Path
import re
import secrets
import tarfile
from tempfile import NamedTemporaryFile
from tempfile import TemporaryDirectory
import time
import urllib.request
import zipfile
import zlib

from .assets import atomic_bytes, get_asset, note, run_command, verify_asset


_GMA_REPO = "stephenzhu0218/gma"
_GMA_BLOB = "sha256:c1fd8354dc1a554b2eece113b6d1cb770353c45a1ab1dbedafdd834ece75f457"


def gma_extract(blocks, output, span, offset, name, size):
    # The locked layer has a byte-aligned deflate block near this inner archive.
    # Limit both compressed input and expanded data, and hash the complete member.
    begin, end, _ = span
    remaining = end - begin + 1
    inflater = zlib.decompressobj(-15)
    expanded = 0
    header = bytearray()
    for block in blocks:
        if not block or len(block) > remaining:
            raise ValueError("Incomplete GMA layer range")
        remaining -= len(block)
        data = inflater.decompress(block, 8 << 20)
        if inflater.unconsumed_tail:
            raise ValueError("Unexpected GMA compression ratio")
        header.extend(data[max(0, offset - expanded) : max(0, offset + 512 - expanded)])
        output.write(data[max(0, offset + 512 - expanded) : max(0, offset + 512 + size - expanded)])
        expanded += len(data)
    if remaining:
        raise ValueError("Incomplete GMA layer range")
    info = tarfile.TarInfo.frombuf(bytes(header), "utf8", "strict")
    if not info.isfile() or info.name != "app/dev/" + name or info.size != size or expanded < offset + 512 + size:
        raise ValueError("Unexpected GMA tar member")


def gma_blocks(span):
    # Retry only the interrupted ranges. Small, bounded requests also avoid proxy limits.
    import concurrent.futures
    import http.client

    begin, end, total = span
    step = 12 << 20
    auth = "https://auth.docker.io/token?service=registry.docker.io&scope=repository:" + _GMA_REPO + ":pull"
    url = f"https://registry-1.docker.io/v2/{_GMA_REPO}/blobs/{_GMA_BLOB}"

    def ticket():
        with urllib.request.urlopen(auth, timeout=45) as response:
            return json.load(response)["token"]

    initial = ticket()

    def part(start):
        last = min(end, start + step - 1)
        for attempt in range(3):
            try:
                request = urllib.request.Request(url, headers={"Range": f"bytes={start}-{last}"})
                request.add_unredirected_header("Authorization", "Bearer " + (ticket() if attempt else initial))
                with urllib.request.urlopen(request, timeout=90) as response:
                    expected = f"bytes {start}-{last}/{total}"
                    if response.status != 206 or response.headers.get("Content-Range") != expected:
                        raise ValueError("Docker Hub did not honor the locked GMA byte range")
                    data = response.read(last - start + 2)
                    if len(data) != last - start + 1:
                        raise OSError("Incomplete GMA range")
                    return data
            except (OSError, http.client.HTTPException):
                if attempt == 2:
                    raise RuntimeError(f"Failed to fetch GMA bytes {start}-{last}") from None
                time.sleep(1 + attempt)

    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        pending = [pool.submit(part, start) for start in range(begin, min(end + 1, begin + step * 3), step)]
        starts = iter(range(begin + 3 * step, end + 1, step))
        while pending:
            block = pending.pop(0).result()
            start = next(starts, None)
            if start is not None:
                pending.append(pool.submit(part, start))
            for index in range(0, len(block), 1 << 20):
                yield block[index : index + (1 << 20)]


def _stack_docker(*args, **kwargs):
    return run_command(["docker", *args], **kwargs).decode("utf8", "replace").strip()


def _stack_local():
    endpoint = os.getenv("DOCKER_HOST")
    if not endpoint or os.getenv("DOCKER_CONTEXT"):
        endpoint = _stack_docker("context", "inspect", "--format", "{{.Endpoints.docker.Host}}")
    if not endpoint.startswith(("unix://", "npipe://")):
        raise ValueError("GMA requires a local Docker socket, not a remote daemon")
    if _stack_docker("version", "--format", "{{.Server.Os}}") != "linux":
        raise ValueError("GMA requires Docker running Linux containers")


def gma_resources(record, role_names, label, docker):
    """Resolve only IDs we own. Names from the local state file never enter Docker commands."""
    owner = record["owner"]
    scope = "--filter", "label=" + label + "=" + owner
    containers = {}
    for line in docker("ps", "-a", "--no-trunc", *scope, "--format", "{{.ID}} {{.Names}}").splitlines():
        identifier, name = line.split()
        role = name.removeprefix("mtb-" + owner + "-")
        if name == role or role in containers or role not in role_names or not re.fullmatch("[0-9a-f]{64}", identifier):
            raise RuntimeError("Unexpected Docker container in GMA namespace")
        containers[role] = identifier
    networks = docker("network", "ls", "--no-trunc", *scope, "--format", "{{.ID}} {{.Name}}").splitlines()
    ids = []
    names = set()
    for line in networks:
        network, name = line.split()
        if name in names or name not in ("mtb-" + owner, "mtb-" + owner + "-edge") or not re.fullmatch("[0-9a-f]{64}", network):
            raise RuntimeError("Unexpected Docker network in GMA namespace")
        names.add(name)
        ids.append(network)
    if "ids" in record and (any(record["ids"].get(k) != v for k, v in containers.items())
                            or not set(ids).issubset(record.get("networks", []))):
        raise RuntimeError("Refusing replaced GMA resources")
    return containers, ids


def gma_wait(probe, label, seconds=75):
    deadline = time.monotonic() + seconds
    last = ""
    while time.monotonic() < deadline:
        try:
            if probe():
                return
        except (OSError, RuntimeError, ValueError) as exc:
            last = str(exc)[:200]
        time.sleep(0.7)
    raise RuntimeError(f"GMA {label} did not become ready. {last}")


def gma_retag(source, dest, tag):
    # Replace references in BOTH archive formats. Never load upstream tags such as mongo:4.
    changed = set()
    with tarfile.open(fileobj=source, mode="r|gz") as src, tarfile.open(dest, "w") as out:
        for info in src:
            if info.isdir() or info.name == "repositories":
                continue
            if not info.isfile():
                raise ValueError("Unexpected Docker image archive entry")
            stream = src.extractfile(info)
            if info.name in ("manifest.json", "index.json"):
                data = json.load(stream)
                if info.name == "manifest.json":
                    (item,) = data
                    item["RepoTags"] = [tag]
                else:
                    (item,) = data["manifests"]
                    item["annotations"] = {
                        "io.containerd.image.name": "docker.io/" + tag,
                        "org.opencontainers.image.ref.name": tag.split(":")[-1],
                    }
                raw = json.dumps(data).encode()
                info.size = len(raw)
                stream = io.BytesIO(raw)
                changed.add(info.name)
            out.addfile(info, stream)
    if len(changed) != 2:
        raise ValueError("Missing image index or manifest")


# Image tags are private and deterministic. Validate both Docker save and OCI metadata
# before the Docker daemon sees any bytes. An upstream tag may already be in use.
def _stack_repack(stream, target, key, roles):
    metadata = {}
    with tarfile.open(fileobj=stream, mode="r|gz") as source, tarfile.open(target, "w") as out:
        for entry in source:
            if entry.isdir() or entry.name == "repositories":
                continue
            if not entry.isfile() or entry.name.startswith("/") or ".." in entry.name.split("/"):
                raise ValueError("Invalid GMA image archive")
            body = source.extractfile(entry)
            if entry.name in ("index.json", "manifest.json"):
                if entry.name in metadata or entry.size > 1024 * 1024:
                    raise ValueError("Invalid Docker archive metadata")
                metadata[entry.name] = (entry, json.load(body))
            else:
                out.addfile(entry, body)
        rows = metadata["manifest.json"][1]
        index = metadata["index.json"][1]["manifests"]
        if len(rows) != len(roles) or len(rows) != len(index):
            raise ValueError("Unexpected number of GMA images")
        images = {}
        for row in rows:
            (tag,) = row["RepoTags"]
            role = roles[tag] if len(roles) > 1 else next(iter(roles.values()))
            cfg = row["Config"].split("/")[-1].removesuffix(".json")

            # Docker records canonical names in OCI annotations and short names in RepoTags.
            def short(ref):
                return ref.removeprefix("docker.io/").removeprefix("library/")

            matches = [x for x in index if len(index) == 1 or short(x.get("annotations", {}).get("io.containerd.image.name", "")) == short(tag)]
            (item,) = matches
            digest_id = item["digest"].removeprefix("sha256:")
            if role in images or not all(re.fullmatch("[a-f0-9]{64}", x) for x in (cfg, digest_id)):
                raise ValueError("Unexpected GMA image identity")
            dst = "mtb/gma-" + key + ":" + role + "-" + digest_id[:20]
            row["RepoTags"] = [dst]
            item["annotations"] = {"io.containerd.image.name": "docker.io/" + dst, "org.opencontainers.image.ref.name": dst.split(":")[-1]}
            images[role] = (dst, {"sha256:" + cfg, "sha256:" + digest_id})
        if set(images) != set(roles.values()):
            raise ValueError("GMA image role mismatch")
        for entry, data in metadata.values():
            raw = json.dumps(data).encode()
            entry.size = len(raw)
            out.addfile(entry, io.BytesIO(raw))
    return images


# These configuration IDs were measured from the pinned deployment archives.
# If Docker reports a different type of ID, recheck the original manifests.
_GMA_WARM_IMAGES = {
    "hmdp": {
        "backend": ["backend-e3acb7999017bd18d17d", "sha256:184fa8a6a5bc10276b44a14fd229aab51d69c593ef537cbd3568e22134654b43"],
        "frontend": ["frontend-76f2cb7e4ac0e86d75c8", "sha256:6d91d4b91fee3db3e4f4f3a67a5ceaa70873b8c3f74cc509d36daaea0622345f"],
        "mysql": ["mysql-64756cc92f707eb50449", "sha256:a123df39bc7c56bb6e40f8e5ef90469cc191dd7afcbf6e0d618c61a12e225dde"],
        "redis": ["redis-8b81dd37ff027bec4e51", "sha256:aa189b5a1954929c393585e6dc5717a75b18f75a931df8bdcc00a3d3bd546be6"],
    },
    "mall": {
        "frontend": ["frontend-0cba8c3790d1b00114a5", "sha256:c3aca364765a73931254e4abea940d9f1e07237407bb4e5d6115ec47b94ddc94"],
        "mongo": ["mongo-52c42cbab240b3c5b174", "sha256:d896c071ac6936bcb205f35c17a556b9cabf54733c4e1f4d68cda1348424d65d"],
        "mysql": ["mysql-4bc6bc963e6d84434536", "sha256:5107333e08a87b836d48ff7528b1e84b9c86781cc9f1748bbc1b8c42a870d933"],
        "portal": ["portal-9ef99d0d1ec5477357df", "sha256:2896a6c4c4afa05e09b6ad26259fb8da0379b78ae1bd159e09cbc73de22bc982"],
        "rabbit": ["rabbit-3741071c772246271f07", "sha256:627239ed54e608e4cb06798160a7ec47c77b54d3be25472924c1f7d590857698"],
        "redis": ["redis-8b81dd37ff027bec4e51", "sha256:aa189b5a1954929c393585e6dc5717a75b18f75a931df8bdcc00a3d3bd546be6"],
    },
    "travel": {
        "app": ["app-089dc9cb719864b6a03b", "sha256:27c91370dcf5baf6eb863dec28baf25f30df0e46595064a886ca15b347a45b29"],
        "mongo": ["mongo-32979a1189dfdc44da3f", "sha256:b9a64ab3cb9fdc0646ead7af85b7de1faa8befd8e4be41071b08a92ab1785090"],
        "nginx": ["nginx-5616878291a2eed594ae", "sha256:812d47f806db497c53f9b47e76bdab38bcf5d724c69d3986df5ee4336c210559"],
    },
    "xiaoshiliu": {
        "backend": ["backend-7f524cf5c3ed928ef784", "sha256:1fc285dc19017aa602cf8b99313c23131dabfd4be7c67557b9c55d07318b8cee"],
        "frontend": ["frontend-8046bda6845f483c097a", "sha256:dfd559383756c7be428856060f3e0786f8eec2bfa9d070e0d96e74d2344460c2"],
        "mysql": ["mysql-64756cc92f707eb50449", "sha256:a123df39bc7c56bb6e40f8e5ef90469cc191dd7afcbf6e0d618c61a12e225dde"],
    },
}


def gma_native_image(name, manifest, config, offline):
    # The original amd64 releases require CPU features unavailable to ARM emulation.
    _stack_local()
    if _stack_docker("info", "--format", "{{.Architecture}}") not in ("arm64", "aarch64"):
        return None
    ref = "docker.io/library/" + name + "@" + manifest
    inspect = ("image", "inspect", "--format", "{{.Id}} {{.Architecture}}", ref)
    result = _stack_docker(*inspect, check=False)
    if not result and not offline:
        note("Preparing the native ARM64 build of " + name)
        _stack_docker("pull", "--platform", "linux/arm64", ref, timeout=900)
        result = _stack_docker(*inspect)
    if not result:
        raise FileNotFoundError("Missing native " + name + " image. Run setup.py prepare.")
    if result not in (manifest + " arm64", config + " arm64"):
        raise ValueError("Unexpected native " + name + " image")
    return ref


class GmaStack:
    """One Docker project per app per episode, with a single loopback endpoint."""

    def __init__(self, key, directory, root=None, cache=None):
        if key not in ("meituan", "mall", "travel", "hmdp", "xiaoshiliu"):
            raise ValueError("Unknown GMA service")
        self.key = key
        self.directory = directory
        self.path = directory / (key + ".json")
        self.root = root
        self.cache = cache
        self.ids = {}
        self.port = None
        self.front = None
        self.owner = None
        self.label = "org.mobiletaskbridge.gma." + key

    @property
    def url(self):
        return "http://127.0.0.1:" + str(self.port)

    docker = staticmethod(_stack_docker)
    wait = staticmethod(gma_wait)

    def image(self, role, stream):
        return self.images(stream, {"": role})[role]

    def images(self, stream, role_by_repo):
        ready = {}
        for role in role_by_repo.values():
            cached = _GMA_WARM_IMAGES.get(self.key, {}).get(role)
            if cached:
                tag, expected = cached
                current = self.docker("image", "inspect", "--format", "{{.Id}}", "mtb/gma-" + self.key + ":" + tag, check=False)
                if current == expected:
                    ready[role] = current
        if len(ready) == len(role_by_repo):
            return ready
        dest = self.root / "images.tar"
        try:
            images = _stack_repack(stream, dest, self.key, role_by_repo)

            def inspect(tag):
                return self.docker("image", "inspect", "--format", "{{.Id}}", tag, check=False)

            need_load = False
            for tag, expected in images.values():
                current = inspect(tag)
                if current and current not in expected:
                    raise RuntimeError("Unexpected local Docker tag " + tag)
                need_load |= not current
            if need_load:
                self.docker("image", "load", "--input", dest, timeout=480)
            result = {}
            for role, (tag, expected) in images.items():
                current = inspect(tag)
                if current not in expected:
                    raise RuntimeError("Unexpected image for " + tag)
                result[role] = current
            return result
        finally:
            dest.unlink(missing_ok=True)

    def id(self, role):
        return self.ids[role]

    def exec(self, role, *args, stdin=None, timeout=60, check=True):
        cmd = ["docker", "exec", *(["-i"] if stdin is not None else []), self.id(role), *args]
        proc = subprocess.run(cmd, input=stdin, timeout=timeout, capture_output=True)
        if proc.returncode:
            if not check:
                return ""
            raise RuntimeError(self.key + "/" + role + " exited " + str(proc.returncode) + ": " + proc.stderr.decode("utf8", "replace")[-420:])
        return proc.stdout.decode("utf8", "replace").strip()

    def copy(self, role, local_path, remote_string):
        self.docker("cp", str(local_path), self.id(role) + ":" + remote_string, timeout=180)

    def record(self):
        if not self.path.exists():
            return None
        record = json.loads(self.path.read_bytes())
        if not all(re.fullmatch("[0-9a-f]{32}", str(record.get(k, ""))) for k in ("owner", "epoch")):
            raise ValueError("Invalid GMA instance")
        if "port" in record and (type(record["port"]) is not int or not 0 < record["port"] < 65536):
            raise ValueError("Invalid GMA instance port")
        return record

    def begin(self, run):
        _stack_local()
        if not re.fullmatch("[0-9a-f]{32}", run):
            raise ValueError("Invalid GMA run")
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.record():
            self.stop()
        self.owner = secrets.token_hex(16)
        self.epoch = run
        self.prefix = "mtb-" + self.owner
        self.tag = self.label + "=" + self.owner
        with self.path.open("x", encoding="utf-8") as file:
            json.dump(dict(epoch=run, owner=self.owner), file)
        self.networks = [
            self.docker("network", "create", "--internal", "--label", self.tag, self.prefix),
            self.docker("network", "create", "--label", self.tag, self.prefix + "-edge"),
        ]

    def create(self, role, image, *args, alias=None, port=None, command=(), platform="linux/amd64"):
        if not re.fullmatch("[a-z0-9-]+", role) or role in self.ids:
            raise ValueError("Unexpected Docker role")
        if port:
            if self.front:
                raise ValueError("Only the web entry point may be published")
            self.front = role
            self.internal_port = int(port)
        cid = self.docker(
            "create",
            "--pull=never",
            "--platform=" + platform,
            "--network",
            self.prefix + ("-edge" if port else ""),
            "--network-alias",
            alias or self.key + "-" + role,
            "--name",
            self.prefix + "-" + role,
            "--label",
            self.tag,
            "--security-opt=no-new-privileges",
            "--pids-limit",
            "512",
            "--env",
            "TZ=Asia/Shanghai",
            *(["--publish", "127.0.0.1::" + str(port)] if port else []),
            *args,
            image,
            *command,
        )
        if not re.fullmatch("[a-f0-9]{64}", cid):
            raise RuntimeError("Invalid Docker container ID")
        self.ids[role] = cid
        if port:
            self.docker("network", "connect", self.prefix, cid)
        return cid

    def start(self, *roles):
        self.docker("start", *(self.id(role) for role in roles), timeout=180)
        if self.front in roles:
            self.port = self.endpoint()

    def endpoint(self):
        addr = self.docker("port", self.id(self.front), str(self.internal_port) + "/tcp")
        match = re.fullmatch(r"127\.0\.0\.1:(\d+)", addr)
        if not match:
            raise RuntimeError("GMA must listen only on IPv4 loopback")
        return int(match.group(1))

    def commit(self):
        if not self.port or self.record() != dict(epoch=self.epoch, owner=self.owner):
            raise RuntimeError("GMA ownership changed during initialization")
        atomic_bytes(
            self.path,
            json.dumps(
                dict(owner=self.owner, epoch=self.epoch, port=self.port, ids=self.ids, networks=self.networks, front=self.front, internal_port=self.internal_port)
            ).encode(),
        )

    def resources(self, record):
        return gma_resources(
            record,
            {
                "mysql",
                "mongo",
                "redis",
                "nginx",
                "app",
                "web",
                "backend",
                "frontend",
                "portal",
                "rabbit",
                "minio",
                "kafka",
                "rabbitmq",
                "server",
            },
            self.label,
            self.docker,
        )

    def connect(self):
        _stack_local()
        record = self.record()
        if not record or "ids" not in record:
            raise RuntimeError("No initialized GMA instance for " + self.key)
        self.ids, networks = self.resources(record)
        if len(networks) != 2 or set(networks) != set(record.get("networks", [])) or self.ids != record["ids"] or not self.ids:
            raise RuntimeError("Missing or replaced GMA services for " + self.key)
        statuses = self.docker("inspect", "--type", "container", "--format", "{{.State.Running}}", *self.ids.values())
        if statuses.splitlines() != ["true"] * len(self.ids):
            raise RuntimeError("A service stopped for " + self.key)
        self.front = record["front"]
        self.internal_port = record["internal_port"]
        self.port = record["port"]
        self.epoch = record["epoch"]
        if self.endpoint() != self.port:
            raise RuntimeError("Changed GMA endpoint")
        return self

    def stop(self, run=None):
        record = self.record()
        if not record or (run and record["epoch"] != run):
            return
        _stack_local()
        ids, networks = self.resources(record)
        if "ids" in record and (any(record["ids"].get(k) != v for k, v in ids.items())
                                or not set(networks).issubset(record.get("networks", []))):
            raise RuntimeError("Refusing replaced GMA resources")
        if ids:
            self.docker("container", "rm", "--force", "--volumes", *ids.values())
        if networks:
            self.docker("network", "rm", *networks)
        if self.record() == record:
            self.path.unlink()
