package org.mtb.probe;

import android.app.Activity;
import android.os.Bundle;
import android.content.*;
import android.webkit.*;
import android.view.*;
import java.io.*;
import java.nio.charset.StandardCharsets;

public final class Sample extends Activity {
    private WebView web;
    private String query;
    private final String epoch = java.util.UUID.randomUUID().toString();
    private static final String ORIGIN = "https://appassets.androidplatform.net";
    private boolean scaleWeb() {
        return getPackageName().startsWith("org.mtb.scale.");
    }

    private String readScript() throws IOException {
        try (BufferedReader r = new BufferedReader(new InputStreamReader(
                 getAssets().open("probe.txt"), StandardCharsets.UTF_8))) {
            StringBuilder s = new StringBuilder();
            String line;
            while ((line = r.readLine()) != null) s.append(line).append('\n');
            return s.toString();
        }
    }

    // The host only accepts a read or a structured MAI reset from the test harness.
    private final BroadcastReceiver reader = new BroadcastReceiver() {
        @Override public void onReceive(Context c, Intent request) {
            String id = request.getStringExtra("request");
            if (id == null || !id.matches("[0-9a-f]{16}")) return;
            String url = web.getUrl();
            if (url == null || !(ORIGIN + "/index.html?bare=1").equals(
                    scaleWeb() ? url.split("#", 2)[0] : url)) return;
            String script = query;
            if (scaleWeb()) {
                String reads = request.getStringExtra("fields");
                if (reads == null || reads.length() > 520 ||
                        !reads.matches("\\[(?:(?:0|[1-9][0-9]{0,2})(?:,(?:0|[1-9][0-9]{0,2}))*)?\\]")) return;
                script = script.replace("__SCALE_READS__", reads);
            }
            String init = request.getStringExtra("initial");
            if (init != null) {
                if (!getPackageName().startsWith("org.mtb.mai.") ||
                        !init.matches("[A-Za-z0-9+/=]{1,65536}")) return;
                String raw = new String(android.util.Base64.decode(init, android.util.Base64.DEFAULT),
                                        StandardCharsets.UTF_8);
                script = "window.__ENV__.reset(JSON.parse(" + org.json.JSONObject.quote(raw) + "));" + query;
            }
            web.evaluateJavascript(script, new ValueCallback<String>() {
                @Override public void onReceiveValue(String json) {
                    File dst = new File(getFilesDir(), "state.json");
                    File tmp = new File(getFilesDir(), "state.tmp");
                    try (FileOutputStream out = new FileOutputStream(tmp)) {
                        String result = "{\"epoch\":\"" + epoch + "\",\"request\":\"" + id + "\",\"value\":" + json + "}";
                        out.write(result.getBytes(StandardCharsets.UTF_8));
                    } catch (IOException ex) {
                        android.util.Log.e("MobileTaskBridge", "State write failed", ex);
                        return;
                    }
                    if (!tmp.renameTo(dst)) android.util.Log.e("MobileTaskBridge", "Rename failed");
                }
            });
        }
    };

    @Override public void onCreate(Bundle bundle) {
        super.onCreate(bundle);
        try { query = readScript(); } catch (IOException e) { throw new IllegalStateException(e); }
        WindowManager.LayoutParams p = getWindow().getAttributes();
        p.layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS;
        getWindow().setAttributes(p);
        web = new WebView(this);
        setContentView(web);
        getWindow().setDecorFitsSystemWindows(false);
        getWindow().getInsetsController().hide(WindowInsets.Type.systemBars());
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        web.setWebViewClient(new WebViewClient() {
            @Override public void onPageFinished(WebView v, String url) {
                if (getPackageName().startsWith("org.mtb.mai.")) {
                    v.evaluateJavascript("(() => { const e = document.getElementById('device');" +
                        "if (!e) return; const fit = () => { e.style.transform = 'scale(' +" +
                        " Math.min(innerWidth/390, innerHeight/844) + ')'; };" +
                        "fit(); window.addEventListener('resize', fit); })()", null);
                }
            }
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
                return !r.getUrl().toString().startsWith(ORIGIN + "/");
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
                String path = r.getUrl().getPath();
                if (scaleWeb() && "GET".equals(r.getMethod()) && path != null &&
                        r.getUrl().toString().startsWith("https://images.unsplash.com/") &&
                        path.matches("/photo-[0-9]+-[a-fA-F0-9]+")) {
                    try {
                        return new WebResourceResponse("image/jpeg", null,
                            getAssets().open("site/photos" + path + ".jpg"));
                    } catch (IOException ignore) {}
                }
                if (path != null && r.getUrl().toString().startsWith(ORIGIN + "/") &&
                        path.startsWith("/") && !path.contains("..")) {
                    String mime = path.endsWith(".js") ? "application/javascript"
                        : path.endsWith(".css") ? "text/css"
                        : path.endsWith(".html") ? "text/html"
                        : path.endsWith(".svg") ? "image/svg+xml"
                        : path.endsWith(".json") ? "application/json"
                        : path.endsWith(".webp") ? "image/webp"
                        : path.endsWith(".woff2") ? "font/woff2"
                        : path.endsWith(".wasm") ? "application/wasm"
                        : java.net.URLConnection.guessContentTypeFromName(path);
                    if (mime == null) mime = "application/octet-stream";
                    try {
                        return new WebResourceResponse(mime,"utf-8",getAssets().open("site"+path));
                    } catch (IOException ignore) {}
                }
                return new WebResourceResponse("text/plain","utf-8",404,"Not Found",null,
                    new ByteArrayInputStream(new byte[0]));
            }
        });
        registerReceiver(reader, new IntentFilter(getPackageName()+".READ"),
                         "android.permission.DUMP", null, Context.RECEIVER_EXPORTED);
        web.loadUrl(ORIGIN + "/index.html?bare=1");
    }

    @Override protected void onDestroy() {
        unregisterReceiver(reader);
        web.destroy();
        super.onDestroy();
    }
}
