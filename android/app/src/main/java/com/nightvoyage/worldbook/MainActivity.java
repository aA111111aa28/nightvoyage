package com.nightvoyage.worldbook;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.util.TypedValue;
import android.view.View;
import android.view.Window;
import android.view.WindowManager;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.io.File;
import java.io.FileOutputStream;
import java.io.PrintWriter;
import java.io.StringWriter;
import java.nio.charset.StandardCharsets;
import java.util.Locale;

public class MainActivity extends Activity {
    private static final int REQ_FILE_CHOOSER = 4101;
    private static final int CREAM = Color.parseColor("#F7F1E4");
    private static final int INK = Color.parseColor("#2B2018");

    private WebView webView;
    private NightNative bridge;
    private ValueCallback<Uri[]> filePathCallback;

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        try {
            setupWindow();
            buildContent();
        } catch (Throwable error) {
            showStartupError(error);
        }
    }

    private void buildContent() {
        final FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(CREAM);

        webView = new WebView(this);
        webView.setBackgroundColor(CREAM);
        webView.setOverScrollMode(View.OVER_SCROLL_NEVER);
        root.addView(webView, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT));
        setContentView(root);

        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(true);
        settings.setAllowContentAccess(true);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        settings.setSupportZoom(false);
        settings.setBuiltInZoomControls(false);
        settings.setDisplayZoomControls(false);
        settings.setMediaPlaybackRequiresUserGesture(true);
        settings.setLoadWithOverviewMode(false);
        settings.setUseWideViewPort(false);
        settings.setCacheMode(WebSettings.LOAD_DEFAULT);
        if (Build.VERSION.SDK_INT >= 29 && Build.VERSION.SDK_INT <= 32) {
            settings.setForceDark(WebSettings.FORCE_DARK_OFF);
        }

        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, String url) {
                return handleNavigation(url);
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return handleNavigation(request.getUrl().toString());
            }
        });
        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback,
                                             FileChooserParams params) {
                return openFileChooser(callback, params);
            }
        });

        bridge = new NightNative(this, webView);
        webView.addJavascriptInterface(bridge, "NightNative");
        webView.loadUrl("file:///android_asset/www/index.html");
    }

    /**
     * Keep the window entirely inside the classic (pre edge-to-edge) layout.
     * Avoids OEM-specific WindowInsetsController / edge-to-edge crashes on
     * Android 15/16 foldables while keeping the cream status and nav bars.
     */
    @SuppressWarnings("deprecation")
    private void setupWindow() {
        Window window = getWindow();
        window.setStatusBarColor(CREAM);
        window.setNavigationBarColor(CREAM);
        window.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        View decor = window.getDecorView();
        int flags = decor.getSystemUiVisibility();
        if (Build.VERSION.SDK_INT >= 23) {
            flags |= View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR;
        }
        if (Build.VERSION.SDK_INT >= 26) {
            flags |= View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
        }
        decor.setSystemUiVisibility(flags);
    }

    private boolean handleNavigation(String url) {
        if (url == null || url.isEmpty()) return false;
        if (url.startsWith("file:///android_asset/") || url.startsWith("about:")
                || url.startsWith("javascript:")) {
            return false;
        }
        if (url.startsWith("http://") || url.startsWith("https://")) {
            try {
                startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
            } catch (ActivityNotFoundException ignored) {
                // No browser installed; stay on the current page.
            }
            return true;
        }
        return false;
    }

    private boolean openFileChooser(ValueCallback<Uri[]> callback,
                                    WebChromeClient.FileChooserParams params) {
        if (filePathCallback != null) {
            filePathCallback.onReceiveValue(null);
        }
        filePathCallback = callback;
        Intent intent = new Intent(Intent.ACTION_GET_CONTENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        String[] accepts = params != null ? params.getAcceptTypes() : null;
        boolean imagesOnly = accepts != null && accepts.length > 0;
        if (accepts != null) {
            for (String a : accepts) {
                if (a == null || a.trim().isEmpty()) continue;
                if (!a.toLowerCase(Locale.ROOT).startsWith("image/")) {
                    imagesOnly = false;
                }
            }
        }
        intent.setType(imagesOnly ? "image/*" : "*/*");
        if (params != null && params.getMode() == WebChromeClient.FileChooserParams.MODE_OPEN_MULTIPLE) {
            intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
        }
        try {
            startActivityForResult(intent, REQ_FILE_CHOOSER);
        } catch (ActivityNotFoundException e) {
            filePathCallback = null;
            callback.onReceiveValue(null);
            return false;
        }
        return true;
    }

    private void showStartupError(Throwable error) {
        StringWriter sw = new StringWriter();
        error.printStackTrace(new PrintWriter(sw));
        String details = error.toString() + "\n\n" + sw.toString();
        String message = "夜航 · 世界书 启动失败\n\n" + details;
        try {
            File dir = getExternalFilesDir(null);
            if (dir != null) {
                File out = new File(dir, "crash-startup.txt");
                FileOutputStream fos = new FileOutputStream(out);
                try {
                    fos.write(message.getBytes(StandardCharsets.UTF_8));
                } finally {
                    fos.close();
                }
            }
        } catch (Throwable ignored) {
            // Best effort only; the screen below still shows the trace.
        }
        try {
            ScrollView scroll = new ScrollView(this);
            scroll.setBackgroundColor(CREAM);
            TextView view = new TextView(this);
            view.setText(message + "\n\n请把这页截图发给开发者。");
            view.setTextColor(INK);
            view.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
            view.setTypeface(Typeface.MONOSPACE);
            view.setTextIsSelectable(true);
            int pad = (int) (20 * getResources().getDisplayMetrics().density);
            view.setPadding(pad, pad, pad, pad);
            scroll.addView(view);
            setContentView(scroll);
        } catch (Throwable ignored) {
            // Nothing else we can do; the system will show the crash dialog.
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        if (requestCode == REQ_FILE_CHOOSER) {
            if (filePathCallback == null) return;
            Uri[] results = null;
            if (resultCode == RESULT_OK && data != null) {
                ClipData clip = data.getClipData();
                if (clip != null && clip.getItemCount() > 0) {
                    results = new Uri[clip.getItemCount()];
                    for (int i = 0; i < clip.getItemCount(); i++) {
                        results[i] = clip.getItemAt(i).getUri();
                    }
                } else if (data.getData() != null) {
                    results = new Uri[]{data.getData()};
                }
            }
            filePathCallback.onReceiveValue(results);
            filePathCallback = null;
            return;
        }
        super.onActivityResult(requestCode, resultCode, data);
    }

    @Override
    public void onBackPressed() {
        if (webView != null && webView.canGoBack()) {
            webView.goBack();
        } else {
            super.onBackPressed();
        }
    }

    @Override
    protected void onDestroy() {
        if (bridge != null) bridge.shutdown();
        if (filePathCallback != null) {
            filePathCallback.onReceiveValue(null);
            filePathCallback = null;
        }
        if (webView != null) {
            webView.removeJavascriptInterface("NightNative");
            webView.destroy();
            webView = null;
        }
        super.onDestroy();
    }
}
