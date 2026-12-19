package com.nightvoyage.worldbook;

import android.app.Activity;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.provider.MediaStore;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.SocketTimeoutException;
import java.net.URL;
import java.net.UnknownHostException;
import java.nio.charset.StandardCharsets;
import java.util.Locale;

/**
 * Native bridge for the bundled offline web app.
 * Only the local asset page (www/index.html) is ever loaded into the WebView.
 */
public class NightNative {
    private static final int CONNECT_TIMEOUT_MS = 15000;
    private static final int READ_TIMEOUT_MS = 120000;
    private static final int MAX_API_BODY_CHARS = 4 * 1024 * 1024;

    private final Activity activity;
    private final WebView webView;
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private volatile boolean alive = true;

    public NightNative(Activity activity, WebView webView) {
        this.activity = activity;
        this.webView = webView;
    }

    public void shutdown() {
        alive = false;
    }

    /* ---------- Streaming chat via the DeepSeek-compatible API ---------- */

    @JavascriptInterface
    public void chat(final String apiKey, final String baseUrl, final String model,
                     final String system, final String user, final String id) {
        if (!alive) return;
        final String safeId = id == null ? "" : id;
        if (apiKey == null || apiKey.trim().isEmpty()) {
            finish(safeId, false, "", "在线叙事失败：缺少 API Key");
            return;
        }
        Thread thread = new Thread(() -> {
            try {
                requestChat(apiKey, baseUrl, model, system, user, safeId);
            } catch (Exception e) {
                finish(safeId, false, "", describeError(e));
            }
        }, "nv-chat");
        thread.setDaemon(true);
        thread.start();
    }

    private void requestChat(String apiKey, String baseUrl, String model,
                             String system, String user, String id) throws Exception {
        String endpoint = chatEndpoint(baseUrl);
        String payload = buildPayload(model, system, user);

        HttpURLConnection conn = null;
        try {
            URL url = new URL(endpoint);
            if (!"http".equalsIgnoreCase(url.getProtocol()) && !"https".equalsIgnoreCase(url.getProtocol())) {
                finish(id, false, "", "在线叙事失败：Base URL 只支持 http/https");
                return;
            }
            conn = (HttpURLConnection) url.openConnection();
            conn.setRequestMethod("POST");
            conn.setConnectTimeout(CONNECT_TIMEOUT_MS);
            conn.setReadTimeout(READ_TIMEOUT_MS);
            conn.setDoOutput(true);
            conn.setRequestProperty("Authorization", "Bearer " + apiKey.trim());
            conn.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            conn.setRequestProperty("Accept", "text/event-stream, application/json");
            conn.setRequestProperty("User-Agent", "NightVoyageWorldbook/1.0 (Android)");
            byte[] body = payload.getBytes(StandardCharsets.UTF_8);
            conn.setFixedLengthStreamingMode(body.length);
            OutputStream os = conn.getOutputStream();
            try {
                os.write(body);
                os.flush();
            } finally {
                os.close();
            }

            int code = conn.getResponseCode();
            if (code < 200 || code >= 300) {
                String detail = readText(conn.getErrorStream(), 4096);
                finish(id, false, "", describeHttpError(code, detail));
                return;
            }

            String contentType = conn.getContentType();
            if (contentType != null
                    && contentType.toLowerCase(Locale.ROOT).contains("text/event-stream")) {
                readEventStream(conn, id);
            } else {
                String text = readText(conn.getInputStream(), MAX_API_BODY_CHARS);
                String content = extractMessageContent(text);
                if (content == null) content = "";
                if (!content.isEmpty()) emitDelta(id, content);
                finish(id, true, content, null);
            }
        } finally {
            if (conn != null) conn.disconnect();
        }
    }

    private static String chatEndpoint(String baseUrl) {
        String base = baseUrl == null ? "" : baseUrl.trim();
        if (base.isEmpty()) base = "https://api.deepseek.com";
        while (base.endsWith("/")) {
            base = base.substring(0, base.length() - 1);
        }
        if (base.endsWith("/chat/completions")) return base;
        return base + "/chat/completions";
    }

    private static String buildPayload(String model, String system, String user) throws JSONException {
        JSONObject payload = new JSONObject();
        payload.put("model", (model == null || model.trim().isEmpty())
                ? "deepseek-chat" : model.trim());
        payload.put("stream", true);
        payload.put("temperature", 0.85);
        JSONArray messages = new JSONArray();
        JSONObject sys = new JSONObject();
        sys.put("role", "system");
        sys.put("content", system == null ? "" : system);
        messages.put(sys);
        JSONObject usr = new JSONObject();
        usr.put("role", "user");
        usr.put("content", user == null ? "" : user);
        messages.put(usr);
        payload.put("messages", messages);
        return payload.toString();
    }

    private void readEventStream(HttpURLConnection conn, String id) throws IOException {
        StringBuilder full = new StringBuilder();
        BufferedReader reader = new BufferedReader(
                new InputStreamReader(conn.getInputStream(), StandardCharsets.UTF_8));
        try {
            String line;
            while (alive && (line = reader.readLine()) != null) {
                line = line.trim();
                if (!line.startsWith("data:")) continue;
                String data = line.substring(5).trim();
                if (data.isEmpty()) continue;
                if ("[DONE]".equals(data)) break;
                String piece = extractDeltaContent(data);
                if (piece != null && !piece.isEmpty()) {
                    full.append(piece);
                    emitDelta(id, piece);
                }
            }
        } finally {
            reader.close();
        }
        if (alive) finish(id, true, full.toString(), null);
    }

    private static String extractDeltaContent(String data) {
        if (data.isEmpty()) return null;
        try {
            JSONObject obj = new JSONObject(data);
            JSONArray choices = obj.optJSONArray("choices");
            if (choices == null || choices.length() == 0) return null;
            JSONObject choice = choices.optJSONObject(0);
            if (choice == null) return null;
            JSONObject delta = choice.optJSONObject("delta");
            if (delta == null || delta.isNull("content")) return null;
            return delta.optString("content", "");
        } catch (JSONException e) {
            return null;
        }
    }

    private static String extractMessageContent(String body) {
        if (body == null || body.isEmpty()) return null;
        try {
            JSONObject obj = new JSONObject(body);
            JSONArray choices = obj.optJSONArray("choices");
            if (choices == null || choices.length() == 0) return null;
            JSONObject choice = choices.optJSONObject(0);
            if (choice == null) return null;
            JSONObject message = choice.optJSONObject("message");
            if (message != null) return message.optString("content", "");
            return choice.optString("text", "");
        } catch (JSONException e) {
            return null;
        }
    }

    private void emitDelta(final String id, final String piece) {
        if (!alive || piece == null || piece.isEmpty()) return;
        mainHandler.post(() -> {
            if (!alive || webView == null) return;
            String js = "window.__nvDelta(" + JSONObject.quote(id) + ","
                    + JSONObject.quote(piece) + ")";
            webView.evaluateJavascript(js, null);
        });
    }

    private void finish(final String id, final boolean ok, final String text, final String error) {
        mainHandler.post(() -> {
            if (!alive) return;
            if (!ok && error != null && !error.isEmpty()) {
                try {
                    Toast.makeText(activity, error, Toast.LENGTH_SHORT).show();
                } catch (Exception ignored) {
                    // Activity may already be finishing.
                }
            }
            if (webView == null) return;
            String js = "window.__nvDone(" + JSONObject.quote(id) + "," + ok + ","
                    + JSONObject.quote(text == null ? "" : text) + ")";
            webView.evaluateJavascript(js, null);
        });
    }

    private static String describeHttpError(int code, String detail) {
        String msg = "";
        if (detail != null && !detail.isEmpty()) {
            try {
                JSONObject obj = new JSONObject(detail);
                JSONObject err = obj.optJSONObject("error");
                if (err != null) {
                    msg = err.optString("message", "");
                } else {
                    msg = obj.optString("message", "");
                }
            } catch (JSONException ignored) {
                // Not JSON; keep the HTTP status only.
            }
        }
        msg = msg == null ? "" : msg.trim().replaceAll("\\s+", " ");
        if (msg.length() > 80) msg = msg.substring(0, 80) + "…";
        return "在线叙事失败：HTTP " + code + (msg.isEmpty() ? "" : "（" + msg + "）");
    }

    private static String describeError(Throwable e) {
        if (e instanceof UnknownHostException) return "在线叙事失败：网络不可用";
        if (e instanceof SocketTimeoutException) return "在线叙事失败：请求超时";
        if (e instanceof javax.net.ssl.SSLException) return "在线叙事失败：安全连接失败";
        String msg = e.getMessage();
        if (msg == null) msg = "";
        msg = msg.trim();
        if (msg.length() > 80) msg = msg.substring(0, 80) + "…";
        return "在线叙事失败" + (msg.isEmpty() ? "" : "：" + msg);
    }

    private static String readText(InputStream in, int maxBytes) throws IOException {
        if (in == null) return "";
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buf = new byte[4096];
        int total = 0;
        int n;
        try {
            while ((n = in.read(buf)) != -1) {
                int allow = Math.min(n, maxBytes - total);
                if (allow > 0) {
                    out.write(buf, 0, allow);
                    total += allow;
                }
                if (total >= maxBytes) break;
            }
        } finally {
            in.close();
        }
        return new String(out.toByteArray(), StandardCharsets.UTF_8);
    }

    /* ---------- Save backup JSON to Downloads ---------- */

    @JavascriptInterface
    public String saveBackup(String json, String filename) {
        String safe = safeFilename(filename);
        byte[] bytes = (json == null ? "{}" : json).getBytes(StandardCharsets.UTF_8);

        if (Build.VERSION.SDK_INT >= 29) {
            Uri uri = null;
            try {
                ContentResolver resolver = activity.getContentResolver();
                ContentValues values = new ContentValues();
                values.put(MediaStore.MediaColumns.DISPLAY_NAME, safe);
                values.put(MediaStore.MediaColumns.MIME_TYPE, "application/json");
                values.put(MediaStore.MediaColumns.RELATIVE_PATH,
                        Environment.DIRECTORY_DOWNLOADS + "/夜航世界书");
                uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values);
                if (uri != null) {
                    OutputStream os = resolver.openOutputStream(uri);
                    if (os != null) {
                        try {
                            os.write(bytes);
                            os.flush();
                        } finally {
                            os.close();
                        }
                        return "下载/夜航世界书/" + safe;
                    }
                }
            } catch (Exception e) {
                if (uri != null) {
                    try {
                        activity.getContentResolver().delete(uri, null, null);
                    } catch (Exception ignored) {
                        // Best effort cleanup.
                    }
                }
            }
        }

        File dir = activity.getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS);
        if (dir == null) dir = new File(activity.getFilesDir(), "backups");
        if (!dir.exists()) dir.mkdirs();
        File out = new File(dir, safe);
        try (FileOutputStream fos = new FileOutputStream(out)) {
            fos.write(bytes);
            fos.flush();
            return out.getAbsolutePath();
        } catch (IOException e) {
            return "";
        }
    }

    private static String safeFilename(String filename) {
        String safe = filename == null ? "" : filename.trim();
        safe = safe.replaceAll("[\\\\/:*?\"<>|\\p{Cntrl}]", "_");
        if (safe.isEmpty()) safe = "夜航世界书-备份.json";
        if (!safe.toLowerCase(Locale.ROOT).endsWith(".json")) safe += ".json";
        if (safe.length() > 80) {
            safe = safe.substring(0, 75) + ".json";
        }
        return safe;
    }
}
