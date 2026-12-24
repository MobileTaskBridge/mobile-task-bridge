"""Connect GMA's locked WebView to an instance-local Docker backend over adb reverse."""

from contextlib import ExitStack, contextmanager
import shlex
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
from tempfile import TemporaryDirectory
import zipfile

from .android import Device, wait_for
from .assets import note, atomic_bytes, digest, run_command, verify_asset
from .webbuild import sdk_paths, sdk_executable
from .gma_stack import GmaStack, gma_blocks, gma_extract, _stack_local
from tempfile import NamedTemporaryFile
from .meituan import meituan_preflight, meituan_state, prepare_meituan, start_meituan, meituan_port, stop_meituan


_GMA_PORTS = dict(meituan=8050, travel=8060, hmdp=8070, mall=8040, xiaoshiliu=8030)


def is_gma_driver(driver):
    return driver == "meituan" or driver.startswith("gma_")


def _gma_plans(spec):
    return {p["id"].split("/")[1]: p for p in spec.get("apps", []) if is_gma_driver(p["driver"])}


# fmt: off
# Each driver marker retains only the selected adapters in a standalone pair.
def _gma_handlers(key):
    if key == 'xiaoshiliu':  # gma_xiaoshiliu
        from .gma_xiaoshiliu import xiaoshiliu_prepare,xiaoshiliu_start,xiaoshiliu_state,xiaoshiliu_pair
        return xiaoshiliu_prepare,xiaoshiliu_start,xiaoshiliu_state,xiaoshiliu_pair  # gma_xiaoshiliu
    if key == 'travel':  # gma_travel
        from .gma_travel import travel_prepare,travel_start,travel_state,travel_pair
        return travel_prepare,travel_start,travel_state,travel_pair  # gma_travel
    if key == 'mall':  # gma_mall
        from .gma_mall import mall_prepare,mall_start,mall_state,mall_pair
        return mall_prepare,mall_start,mall_state,mall_pair  # gma_mall
    if key == 'hmdp':  # gma_hmdp
        from .gma_hmdp import hmdp_start,hmdp_state,hmdp_pair
        return None,hmdp_start,hmdp_state,hmdp_pair  # gma_hmdp
    raise ValueError('Unknown GMA service '+key)


# fmt: on
def _gma_archive(plan, cache, offline):
    info = plan["deployment"]
    target = cache / "blobs" / info["sha256"]
    if target.exists():
        return verify_asset(target, info)
    if offline:
        raise FileNotFoundError("Offline cache miss for " + plan["id"] + ". Run setup.py prepare.")
    note("Fetching " + plan["id"] + " from the pinned GMA layer")
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=target.parent, delete=False) as output:
        tmp = Path(output.name)
        try:
            span = (*info["range"], 30662655174)
            gma_extract(gma_blocks(span), output, span, info["offset"], info["member"], info["size"])
            output.close()
            verify_asset(tmp, info)
            os.replace(tmp, target)
        finally:
            output.close()
            tmp.unlink(missing_ok=True)
    return target


def _gma_generic(source, key):
    blocks = re.findall(r'cat > "\$work/([^"]+)" <<[\\\']*(JAVA|XML)\'?\n(.*?)\n\2\n', source, re.DOTALL)
    entries = [shlex.split(line) for line in re.findall(r"^install_simple_webview_wrapper (.+)$", source, re.MULTILINE)]
    (params,) = [row for row in entries if row[0] == "gma.webapp." + key]
    pkg, label, url, accent, mode, *version = params
    origin = "http://127.0.0.1:" + str(_GMA_PORTS[key]) + "/"
    start = url.replace("10.0.2.2", "127.0.0.1")
    if key == "xiaoshiliu":
        start = origin + "mtb-session.html"
    attrs = f' android:versionCode="{version[0]}" android:versionName="{version[1]}"' if version else ""
    replacements = {
        "$package": pkg,
        "$version_attrs": attrs,
        "$accent": accent,
        "$label": label,
        "__GMA_PACKAGE__": pkg,
        "__GMA_URL__": start,
        "__GMA_LOGIN_MODE__": mode,
        "10.0.2.2:": "127.0.0.1:",
        "<application ": '<application android:debuggable="true" ',
        "setWebContentsDebuggingEnabled(true)": "setWebContentsDebuggingEnabled(false)",
    }
    inputs = {}
    for name, lang, text in blocks[4:]:
        for token, value in replacements.items():
            text = text.replace(token, value)
        inputs["MainActivity.java" if lang == "JAVA" else name] = text + "\n"
    if set(inputs) != {"MainActivity.java", "AndroidManifest.xml", "res/values/styles.xml", "res/drawable/ic_launcher.xml"}:
        raise ValueError("Review GMA Android template names")
    ready = {
        "travel": "localStorage.getItem('GMA-Travel-Seed-User')==='owner@example.com' && location.pathname.includes('/user/profile')",
        "hmdp": "localStorage.getItem('GMA-HMDP-Seed-Phone') && JSON.parse(localStorage.getItem('Hmdp-User')||'{}').token",
        "xiaoshiliu": "localStorage.getItem('GMA-XSL-Seed-User')==='xsl_user_000' && localStorage.getItem('token') && !location.pathname.includes('mtb-session')",
        "mall": "localStorage.getItem('GMA-Mall-Seed-User') && localStorage.getItem('token')",
    }[key]
    js = "!!(" + ready + " && document.body && document.body.innerText.length>12)"
    client = "webView.setWebViewClient(new WebViewClient() {"
    java = inputs["MainActivity.java"]
    hook = """
            @Override public android.webkit.WebResourceResponse shouldInterceptRequest(
                    WebView view, android.webkit.WebResourceRequest request) {
                String url = request.getUrl().toString();
                if (url.startsWith("__ORIGIN__") || url.startsWith("data:") || url.startsWith("blob:"))
                    return null;
                return new android.webkit.WebResourceResponse("text/plain", "UTF-8", null);
            }
            @Override public boolean shouldOverrideUrlLoading(WebView view, String url) {
                return !url.startsWith("__ORIGIN__");
            }
            private void signalReady(final WebView view, final int left) {
                if (left <= 0 || view.getUrl() == null || !view.getUrl().startsWith("__ORIGIN__")) return;
                if (getFileStreamPath("mtb-ready").exists()) return;
                view.evaluateJavascript(__CHECK__, new android.webkit.ValueCallback<String>() {
                  @Override public void onReceiveValue(String value) {
                    if ("true".equals(value)) {
                        try (java.io.FileOutputStream f = openFileOutput("mtb-ready", MODE_PRIVATE)) {
                            f.write(49);
                        } catch (java.io.IOException e) { throw new IllegalStateException(e); }
                    } else view.postDelayed(new Runnable() { public void run() { signalReady(view, left-1); } }, 500);
                  }
                });
            }""".replace("__ORIGIN__", origin).replace("__CHECK__", json.dumps(js))
    finished = "super.onPageFinished(view, url);"
    if java.count(finished) != 1 or java.count(client) != 1 or mode != key or not start.startswith(origin):
        raise ValueError("Review GMA host login hooks")
    if key == "travel":
        java = java.replace(
            "fetch('/trip/api/auth/callback/credentials',{method:'POST',headers:",
            "fetch('/trip/api/auth/callback/credentials',{method:'POST',redirect:'manual',headers:",
        )
    inputs["MainActivity.java"] = java.replace(client, client + hook).replace(finished, finished + " signalReady(view,100);")
    return inputs


def gma_preflight(device, args, directory):
    plans = getattr(args, "_gma_plans", None)
    if not plans:
        return _mt_preflight(device, args, directory)
    for key in plans:
        if key == "meituan":
            _mt_preflight(device, args, directory)
            continue
        _stack_local()
        prior = GmaStack(key, directory).record()
        port = _GMA_PORTS[key]
        actual = _gma_reverse(device, port)
        if actual and (not prior or actual != "tcp:" + str(prior.get("port"))):
            raise ValueError(f"Device tcp:{port} is already forwarded. Use a different AVD.")
        if prior and not args.reset:
            raise ValueError("A GMA backend exists. Use --reset or stop.")


def gma_connect(device, args, directory, run):
    plans = getattr(args, "_gma_plans", None)
    if not plans:
        return _mt_connect(device, args, directory, run)
    gma_preflight(device, args, directory)
    cache = args.cache.expanduser().resolve()
    for key, plan in plans.items():
        note("Starting " + plan["id"])
        if key == "meituan":
            _mt_connect(device, args, directory, run)
            continue
        port = _GMA_PORTS[key]
        with TemporaryDirectory() as tmp:
            stack = GmaStack(key, directory, Path(tmp), cache)
            prior = stack.record()
            if prior:
                _gma_detach(device, prior.get("port"), port)
            args._gma_cleanup.callback(stack.stop, run)
            stack.begin(run)
            _gma_handlers(key)[1](stack, _gma_archive(plan, cache, True))
            stack.commit()
            device.adb("reverse", "--no-rebind", "tcp:" + str(port), "tcp:" + str(stack.port))
            args._gma_cleanup.callback(_gma_detach, device, stack.port, port)
            if _gma_reverse(device, port) != "tcp:" + str(stack.port):
                raise RuntimeError("ADB forwarding failed for " + key)


def _gma_other_release(args, directory, key):
    stack = GmaStack(key, directory)
    prior = stack.record()
    if prior and prior.get("port"):
        try:
            _gma_detach(Device(args.serial, args.test_device), prior["port"], _GMA_PORTS[key])
        except (RuntimeError, ValueError) as exc:
            note("Unable to check the ADB reverse rule: " + str(exc))
    stack.stop()


def _gma_sources(source):
    # Read text blocks from the upstream setup file without executing its VM setup commands.
    blocks = re.findall(r'cat > "\$work/([^"]+)" <<[\\\']*(JAVA|XML)\'?\n(.*?)\n\2\n', source, re.DOTALL)
    expected = ["AndroidManifest.xml", "res/values/styles.xml", "res/drawable/ic_launcher.xml", "src/gma/webapp/meituan/MainActivity.java"]
    if [path for path, _, _ in blocks[:4]] != expected or len(blocks) != 8:
        raise ValueError("Unrecognized GMA templates")
    inputs = {path: text + "\n" for path, _, text in blocks[:4]}
    manifest = inputs[expected[0]]
    if 'package="gma.webapp.meituan"' not in manifest:
        raise ValueError("Unexpected Android package")
    inputs[expected[0]] = manifest.replace("<application ", '<application android:debuggable="true" ', 1)
    java = inputs.pop(expected[-1])
    replacements = {
        "webView.loadUrl(URL);": 'webView.loadUrl(URL + "#/index");',
        "http://10.0.2.2:8050/meituan/": "http://127.0.0.1:8050/meituan/",
        "WebView.setWebContentsDebuggingEnabled(true);": "WebView.setWebContentsDebuggingEnabled(false);",
        "webView.setWebViewClient(new WebViewClient() {": """webView.setWebViewClient(new WebViewClient() {
            @Override public android.webkit.WebResourceResponse shouldInterceptRequest(
                    WebView view, android.webkit.WebResourceRequest request) {
                String url = request.getUrl().toString();
                if (url.startsWith("http://127.0.0.1:8050/") || url.startsWith("data:") || url.startsWith("blob:"))
                    return null;
                return new android.webkit.WebResourceResponse("text/plain", "UTF-8", null);
            }
            @Override public boolean shouldOverrideUrlLoading(WebView view, String url) {
                return !url.startsWith(URL);
            }
            private void signalReady(final WebView view, final int left) {
                if (left <= 0 || view.getUrl() == null || !view.getUrl().startsWith(URL)) return;
                if (getFileStreamPath("mtb-ready").exists()) return;
                view.evaluateJavascript("if(location.hash!=='#/index') location.hash='#/index';" +
                    "localStorage.getItem('mt-username')==='owner' && " +
                    "localStorage.getItem('cartList')!==null && document.body.innerText.includes('Nearby Restaurants') && document.body.innerText.length>160",
                    new android.webkit.ValueCallback<String>() {
                      public void onReceiveValue(String value) {
                        if ("true".equals(value)) {
                            try (java.io.FileOutputStream f = openFileOutput("mtb-ready", MODE_PRIVATE)) {
                                f.write(49);
                            } catch (java.io.IOException e) { throw new IllegalStateException(e); }
                        } else view.postDelayed(new Runnable() {
                            public void run() { signalReady(view, left-1); }
                        }, 500);
                      }
                    });
            }""",
        "super.onPageFinished(view, url);": "super.onPageFinished(view, url);\n                signalReady(view, 50);",
    }
    for old, new in replacements.items():
        if java.count(old) != 1:
            raise ValueError("Review the GMA login and WebView hooks")
        java = java.replace(old, new)
    # The isolated service restores the authoritative cart once per document in _MT_BOOT.
    # Repeating the upstream asynchronous hydration on resume can undo a newer user edit.
    start = java.index("    private void hydrateCart()")
    end = java.index("    @Override", start)
    java = (
        java[:start]
        + """    private void hydrateCart() {
        if (webView == null || webView.getUrl() == null || !webView.getUrl().startsWith(URL)) return;
        webView.evaluateJavascript("if (!location.hash || location.hash==='#/login') location.hash='#/index';", null);
    }

"""
        + java[end:]
    )
    return {**inputs, "MainActivity.java": java}


def _gma_compile(root, sources):
    jar, tools = sdk_paths()
    for name, content in sources.items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf8")
    for folder in ["classes", "dex", "gen"]:
        (root / folder).mkdir()

    def invoke(name, *args):
        tool = name if name in ("javac", "keytool") else sdk_executable(tools, name)
        run_command([tool, *args], cwd=root)

    invoke("aapt", "package", "-m", "-J", "gen", "-M", "AndroidManifest.xml", "-S", "res", "-I", jar, "-F", "unsigned.apk")
    invoke(
        "javac",
        "-proc:none",
        "-encoding",
        "UTF-8",
        "-source",
        "8",
        "-target",
        "8",
        "-bootclasspath",
        jar,
        "-d",
        "classes",
        "MainActivity.java",
        *(root / "gen").rglob("*.java"),
    )
    invoke("d8", "--min-api", "23", "--lib", jar, "--output", "dex", *(root / "classes").rglob("*.class"))
    with zipfile.ZipFile(root / "unsigned.apk", "a") as apk:
        apk.write(root / "dex/classes.dex", "classes.dex")
    invoke("zipalign", "4", "unsigned.apk", "aligned.apk")
    password = secrets.token_hex(16)
    invoke(
        "keytool",
        "-genkeypair",
        "-keystore",
        "temp.p12",
        "-storepass",
        password,
        "-alias",
        "test",
        "-dname",
        "CN=MTB Disposable",
        "-keyalg",
        "RSA",
        "-validity",
        "3650",
    )
    invoke("apksigner", "sign", "--ks", "temp.p12", "--ks-pass", "pass:" + password, "--out", "client.apk", "aligned.apk")
    invoke("apksigner", "verify", "client.apk")
    return root / "client.apk"


def gma_build(plan, cache, wrapper, offline):
    source = verify_asset(wrapper, plan["files"]["wrapper"]).read_text(encoding="utf8")
    key_name = plan["id"].split("/")[1]
    inputs = _gma_sources(source) if key_name == "meituan" else _gma_generic(source, key_name)
    key = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    out = cache / "built" / key
    out.mkdir(parents=True, exist_ok=True)
    marker, target = out / "sha256", out / "local.apk"
    if marker.exists():
        if not target.is_file() or digest(target) != marker.read_text(encoding="ascii"):
            raise ValueError("GMA client cache mismatch")
    else:
        with TemporaryDirectory(dir=out) as base:
            os.replace(_gma_compile(Path(base), inputs), target)
            atomic_bytes(marker, digest(target).encode("ascii"))
    if key_name == "meituan":
        prepare_meituan(cache, offline)
    else:
        _gma_archive(plan, cache, offline)
        prepare = _gma_handlers(key_name)[0]
        if prepare:
            prepare(cache, offline)
    return target


def _gma_reverse(device, port=8050):
    for line in device.adb("reverse", "--list").decode().splitlines():
        fields = line.split()
        if len(fields) >= 2 and fields[-2] == "tcp:" + str(port):
            return fields[-1]
    return None


def _gma_detach(device, host_port, port=8050):
    if host_port and _gma_reverse(device, port) == "tcp:" + str(host_port):
        device.adb("reverse", "--remove", "tcp:" + str(port))


@contextmanager
def _gma_lease(directory):
    # Use an OS lock so an interrupted init cannot leave a permanent lockfile.
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (directory / "meituan.lock").open("a+b") as lock:
        try:
            if os.name == "nt":
                import msvcrt

                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError("The Meituan instance is already being changed") from exc
        yield


def gma_backend_init(initialize, args, identifier, spec, templates, directory):
    with _gma_lease(directory), ExitStack() as cleanup:
        request = copy.copy(args)
        request._gma_cleanup = cleanup
        request._gma_plans = _gma_plans(spec)
        result = initialize(request, identifier, spec, templates)
        cleanup.pop_all()
        return result


def _mt_preflight(device, args, directory):
    meituan_preflight()
    prior = meituan_port(directory)
    current = _gma_reverse(device)
    if current and (not prior or current != "tcp:" + str(prior)):
        raise ValueError("Device tcp:8050 is already forwarded. Use a different AVD.")
    if prior and not args.reset:
        raise ValueError("A Meituan backend exists. Use --reset or stop.")
    return prior


def _mt_connect(device, args, directory, run):
    prior = _mt_preflight(device, args, directory)
    if prior:
        _gma_detach(device, prior)
    args._gma_cleanup.callback(stop_meituan, directory, run)
    port = start_meituan(args.cache.expanduser().resolve(), directory, run)
    device.adb("reverse", "--no-rebind", "tcp:8050", "tcp:" + str(port))
    args._gma_cleanup.callback(_gma_detach, device, port)
    if _gma_reverse(device) != "tcp:" + str(port):
        raise RuntimeError("ADB reverse for GMA Meituan failed")


def gma_ready(device, plan):
    def ready():
        data = device.adb("exec-out", "run-as", plan["package"], "cat", "files/mtb-ready", check=False)
        return True if data == b"1" else None

    wait_for(ready, 55, plan["id"] + " owner login and rendered content", delay=0.5)


def gma_live_state(device, directory, plan=None):
    if plan and plan["driver"] != "meituan":
        key = plan["id"].split("/")[1]
        stack = GmaStack(key, directory).connect()
        if _gma_reverse(device, _GMA_PORTS[key]) != "tcp:" + str(stack.port):
            raise ValueError("GMA backend disconnected for " + key)
        return {**_gma_handlers(key)[2](stack), "epoch": stack.epoch}
    port = meituan_port(directory)
    if not port or _gma_reverse(device) != "tcp:" + str(port):
        raise ValueError("Meituan backend is disconnected. Reinitialize this episode.")
    return meituan_state(directory)


def gma_stop(args, directory, spec):
    with _gma_lease(directory):
        plans = _gma_plans(spec)
        with ExitStack() as release:
            for key in plans:
                if key == "meituan":
                    release.callback(_gma_release, args, directory)
                else:
                    release.callback(_gma_other_release, args, directory, key)
        return {"status": "stopped", "apps": ["gma/" + k for k in plans], "serial": args.serial}


def _gma_release(args, directory):
    port = meituan_port(directory)
    if port:
        try:
            device = Device(args.serial, args.test_device)
            _gma_detach(device, port)
        except (ValueError, RuntimeError) as exc:
            # The host stack should still be removable after its ephemeral device is gone.
            note("Unable to check the ADB reverse rule: " + str(exc))
    stop_meituan(directory)
    return {"status": "stopped", "app": "gma/meituan", "serial": args.serial}


def gma_pair(before, after, plan=None):
    if plan and plan["driver"] != "meituan":
        if (
            not isinstance(before, dict)
            or not isinstance(after, dict)
            or not re.fullmatch("[a-f0-9]{32}", str(before.get("epoch", "")))
            or before["epoch"] != after.get("epoch")
        ):
            raise ValueError("Stale or invalid GMA service evidence")
        return _gma_handlers(plan["id"].split("/")[1])[3](before, after)
    for row in (before, after):
        if (
            not isinstance(row, dict)
            or not re.fullmatch("[0-9a-f]{32}", str(row.get("epoch", "")))
            or row.get("user_id") != 9901
            or row.get("restaurants") != 70
            or row.get("foods") != 229
            or row.get("categories") != 104
            or type(row.get("orders")) is not int
            or row["orders"] < 0
            or not isinstance(row.get("cart"), list)
        ):
            raise ValueError("Unexpected Meituan seed or owner")
        seen = set()
        for item in row["cart"]:
            if (
                not isinstance(item, dict)
                or item.get("user_id") != 9901
                or any(type(item.get(k)) is not int or item[k] <= 0 for k in ("restaurant_id", "sku_id", "num"))
                or not isinstance(item.get("name"), str)
                or not item["name"]
                or type(item.get("price")) not in (float, int)
                or not math.isfinite(item["price"])
                or item["price"] < 0
            ):
                raise ValueError("Invalid Meituan cart item")
            key = (item["restaurant_id"], item["sku_id"])
            if key in seen:
                raise ValueError("Duplicate Meituan cart item")
            seen.add(key)
    if before["cart"] or before["orders"] or before["epoch"] != after["epoch"]:
        raise ValueError("Stale Meituan evidence or changed backend")
