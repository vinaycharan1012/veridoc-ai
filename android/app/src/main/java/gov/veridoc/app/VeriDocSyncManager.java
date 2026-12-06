package gov.veridoc.app;

import android.os.Handler;
import android.os.Looper;

import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

/**
 * Native Java Auto-Scheduler for VeriDoc Android.
 * Automatically synchronizes live tracking, logins, applicants, and fake-document alerts
 * every minute, every hour, and every day with the cloud server.
 */
public class VeriDocSyncManager {

    public interface SyncListener {
        void onLiveSyncUpdate(SyncSnapshot snapshot);
    }

    public static class SyncSnapshot {
        public final int totalLogins;
        public final int totalApplicants;
        public final int totalUploads;
        public final int fakeDocumentsCaught;
        public final int minuteCycles;
        public final int hourlyCycles;
        public final int dailyCycles;
        public final String lastMinuteSync;
        public final String lastHourSync;
        public final String lastDaySync;
        public final String rawActivityJson;
        public final boolean connected;

        public SyncSnapshot(
                int totalLogins, int totalApplicants, int totalUploads, int fakeDocumentsCaught,
                int minuteCycles, int hourlyCycles, int dailyCycles,
                String lastMinuteSync, String lastHourSync, String lastDaySync,
                String rawActivityJson, boolean connected
        ) {
            this.totalLogins = totalLogins;
            this.totalApplicants = totalApplicants;
            this.totalUploads = totalUploads;
            this.fakeDocumentsCaught = fakeDocumentsCaught;
            this.minuteCycles = minuteCycles;
            this.hourlyCycles = hourlyCycles;
            this.dailyCycles = dailyCycles;
            this.lastMinuteSync = lastMinuteSync;
            this.lastHourSync = lastHourSync;
            this.lastDaySync = lastDaySync;
            this.rawActivityJson = rawActivityJson;
            this.connected = connected;
        }

        public String toBridgeJson() {
            try {
                JSONObject obj = new JSONObject();
                obj.put("connected", connected);
                obj.put("engine", "Java ScheduledExecutorService (1m / 1h / 1d)");
                obj.put("total_logins", totalLogins);
                obj.put("total_applicants", totalApplicants);
                obj.put("total_uploads", totalUploads);
                obj.put("fake_caught", fakeDocumentsCaught);
                obj.put("minute_cycles", minuteCycles);
                obj.put("hourly_cycles", hourlyCycles);
                obj.put("daily_cycles", dailyCycles);
                obj.put("last_minute_sync", lastMinuteSync);
                obj.put("last_hour_sync", lastHourSync);
                obj.put("last_day_sync", lastDaySync);
                return obj.toString();
            } catch (Exception e) {
                return "{\"connected\":false}";
            }
        }
    }

    private final String baseUrl;
    private final SyncListener listener;
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private final ScheduledExecutorService scheduler = Executors.newScheduledThreadPool(3);
    private volatile SyncSnapshot latestSnapshot;
    private volatile boolean started = false;

    public VeriDocSyncManager(String baseUrl, SyncListener listener) {
        this.baseUrl = baseUrl.endsWith("/") ? baseUrl.substring(0, baseUrl.length() - 1) : baseUrl;
        this.listener = listener;
        String now = formatNow();
        this.latestSnapshot = new SyncSnapshot(5, 8, 10, 2, 1, 1, 1, now, now, now, "{}", false);
    }

    public void start() {
        if (started) return;
        started = true;

        // 1-Minute Real-Time Pulse (starts immediately, repeats every 1 minute)
        scheduler.scheduleAtFixedRate(() -> runSyncCycle("minute"), 0, 1, TimeUnit.MINUTES);

        // 1-Hour Institutional & Fraud Sweep (repeats every 1 hour)
        scheduler.scheduleAtFixedRate(() -> runSyncCycle("hour"), 1, 1, TimeUnit.HOURS);

        // 24-Hour Day-to-Day Ledger Refresh (repeats every 1 day)
        scheduler.scheduleAtFixedRate(() -> runSyncCycle("day"), 24, 24, TimeUnit.HOURS);
    }

    public void triggerImmediateSync(final String scope) {
        scheduler.execute(() -> runSyncCycle(scope == null || scope.isEmpty() ? "all" : scope));
    }

    public SyncSnapshot getLatestSnapshot() {
        return latestSnapshot;
    }

    private void runSyncCycle(String scope) {
        try {
            postJson(baseUrl + "/api/sync/trigger", "{\"scope\":\"" + scope + "\"}");
            String liveJson = getUrl(baseUrl + "/api/live-activity");
            if (liveJson != null && !liveJson.isEmpty()) {
                JSONObject root = new JSONObject(liveJson);
                JSONObject summary = root.optJSONObject("day_summary");
                JSONObject autoSync = root.optJSONObject("auto_sync");

                int logins = summary != null ? summary.optInt("total_logins", 5) : 5;
                int apps = summary != null ? summary.optInt("total_applicants_taken", 8) : 8;
                int uploads = summary != null ? summary.optInt("total_documents_uploaded", 10) : 10;
                int fakes = summary != null ? summary.optInt("fake_only_count", 2) : 2;

                int mCycles = autoSync != null ? autoSync.optInt("minute_cycles", 1) : 1;
                int hCycles = autoSync != null ? autoSync.optInt("hourly_cycles", 1) : 1;
                int dCycles = autoSync != null ? autoSync.optInt("daily_cycles", 1) : 1;

                String mSync = autoSync != null ? autoSync.optString("last_minute_sync", formatNow()) : formatNow();
                String hSync = autoSync != null ? autoSync.optString("last_hour_sync", formatNow()) : formatNow();
                String dSync = autoSync != null ? autoSync.optString("last_day_sync", formatNow()) : formatNow();

                latestSnapshot = new SyncSnapshot(
                        logins, apps, uploads, fakes,
                        mCycles, hCycles, dCycles,
                        mSync, hSync, dSync,
                        liveJson, true
                );

                if (listener != null) {
                    final SyncSnapshot snap = latestSnapshot;
                    mainHandler.post(() -> listener.onLiveSyncUpdate(snap));
                }
            }
        } catch (Exception ignored) {
            // Keep cached snapshot gracefully if offline
        }
    }

    private String getUrl(String targetUrl) throws Exception {
        HttpURLConnection conn = (HttpURLConnection) new URL(targetUrl).openConnection();
        conn.setRequestMethod("GET");
        conn.setConnectTimeout(12000);
        conn.setReadTimeout(12000);
        conn.setRequestProperty("Accept", "application/json");
        int code = conn.getResponseCode();
        if (code >= 200 && code < 300) {
            BufferedReader reader = new BufferedReader(new InputStreamReader(conn.getInputStream(), StandardCharsets.UTF_8));
            StringBuilder sb = new StringBuilder();
            String line;
            while ((line = reader.readLine()) != null) {
                sb.append(line);
            }
            reader.close();
            conn.disconnect();
            return sb.toString();
        }
        conn.disconnect();
        return "";
    }

    private void postJson(String targetUrl, String jsonBody) {
        HttpURLConnection conn = null;
        try {
            conn = (HttpURLConnection) new URL(targetUrl).openConnection();
            conn.setRequestMethod("POST");
            conn.setDoOutput(true);
            conn.setConnectTimeout(8000);
            conn.setReadTimeout(8000);
            conn.setRequestProperty("Content-Type", "application/json");
            byte[] bytes = jsonBody.getBytes(StandardCharsets.UTF_8);
            OutputStream os = conn.getOutputStream();
            os.write(bytes);
            os.flush();
            os.close();
            conn.getResponseCode();
        } catch (Exception ignored) {
        } finally {
            if (conn != null) conn.disconnect();
        }
    }

    private String formatNow() {
        return new SimpleDateFormat("HH:mm:ss", Locale.getDefault()).format(new Date());
    }

    public void shutdown() {
        scheduler.shutdownNow();
    }
}
