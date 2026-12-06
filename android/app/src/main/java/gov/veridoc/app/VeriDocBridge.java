package gov.veridoc.app;

import android.content.Context;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.webkit.JavascriptInterface;
import android.widget.Toast;

import org.json.JSONObject;

/**
 * Java-to-WebView JavascriptInterface Bridge for VERIDOC.
 * Lets the React UX query Java's native 1m/1h/1d auto-sync engine and device telemetry.
 */
public class VeriDocBridge {

    private final Context context;
    private final VeriDocSyncManager syncManager;
    private final Handler mainHandler = new Handler(Looper.getMainLooper());

    public VeriDocBridge(Context context, VeriDocSyncManager syncManager) {
        this.context = context;
        this.syncManager = syncManager;
    }

    @JavascriptInterface
    public String getJavaSyncStatus() {
        if (syncManager == null || syncManager.getLatestSnapshot() == null) {
            return "{\"connected\":false,\"engine\":\"Java Native Engine\"}";
        }
        return syncManager.getLatestSnapshot().toBridgeJson();
    }

    @JavascriptInterface
    public void triggerJavaSyncNow(String scope) {
        if (syncManager != null) {
            syncManager.triggerImmediateSync(scope);
        }
    }

    @JavascriptInterface
    public String getDeviceLoginInfo() {
        try {
            JSONObject obj = new JSONObject();
            obj.put("platform", "Android Java Native");
            obj.put("device", Build.MANUFACTURER + " " + Build.MODEL);
            obj.put("android_version", "Android " + Build.VERSION.RELEASE);
            return obj.toString();
        } catch (Exception e) {
            return "{\"platform\":\"Android Java Native\"}";
        }
    }

    @JavascriptInterface
    public void showNativeBannerToast(final String message) {
        mainHandler.post(() -> Toast.makeText(context, message, Toast.LENGTH_SHORT).show());
    }
}
