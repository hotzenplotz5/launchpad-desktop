package org.kivy.android;

import android.content.Context;
import android.content.pm.PackageManager;
import android.util.Log;
import java.io.File;
import java.io.FileInputStream;
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import org.json.JSONObject;

/** Reconcile p4a's extracted program assets with the installed package. */
public final class LpdPayload {
    private LpdPayload() {}

    public static long version(Context context) {
        try {
            return context.getPackageManager().getPackageInfo(context.getPackageName(), 0).getLongVersionCode();
        } catch (PackageManager.NameNotFoundException e) {
            return -1;
        }
    }

    private static boolean matches(File root, long version) {
        if (version < 0) return false;
        if (version <= 100000) return true;
        try (FileInputStream in = new FileInputStream(new File(root, "build-info.json"));
             ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] buf = new byte[1024];
            int count;
            while ((count = in.read(buf)) != -1) {
                if (out.size() + count > 16384) return false;
                out.write(buf, 0, count);
            }
            JSONObject info = new JSONObject(new String(out.toByteArray(), StandardCharsets.UTF_8));
            return info.getLong("run_number") + 100000 == version
                    && info.getString("commit").matches("[a-f0-9]{40}")
                    && qmlDigest(new File(root, "Main.qml")).equals(info.getString("qml_sha256"));
        } catch (Exception e) {
            return false;
        }
    }

    private static String qmlDigest(File file) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (FileInputStream in = new FileInputStream(file)) {
            byte[] buf = new byte[8192];
            int count;
            while ((count = in.read(buf)) != -1) digest.update(buf, 0, count);
        }
        StringBuilder hex = new StringBuilder(64);
        for (byte value : digest.digest()) hex.append(String.format(java.util.Locale.ROOT, "%02x", value & 0xff));
        return hex.toString();
    }

    private static boolean markerMatches(Context context, File root, String marker) {
        try (FileInputStream in = new FileInputStream(new File(root, marker))) {
            byte[] buf = new byte[65];
            int count = 0, n;
            while (count < buf.length && (n = in.read(buf, count, buf.length - count)) != -1) count += n;
            return count < buf.length && PythonUtil.getResourceString(context, "private_version")
                    .equals(new String(buf, 0, count, StandardCharsets.UTF_8));
        } catch (Exception e) {
            return false;
        }
    }

    public static boolean isCurrent(Context context, File root) {
        return matches(root, version(context)) && markerMatches(context, root, "private.version")
                && markerMatches(context, root, "libpybundle.version");
    }

    public static void unpack(Context context, File root) {
        long version = version(context);
        if (!isCurrent(context, root)) {
            // Invalidate only p4a's existing program extraction marker.
            // unpackAsset already replaces the program directory on version change.
            File marker = new File(root, "private.version");
            if (marker.exists() && !marker.delete())
                Log.w("LPDPayload", "LPD_ANDROID_PAYLOAD_MARKER_NOT_REMOVED");
        }
        PythonUtil.unpackAsset(context, "private", root, true);
        PythonUtil.unpackPyBundle(context, context.getApplicationInfo().nativeLibraryDir
                + "/libpybundle", root, false);
        boolean current = isCurrent(context, root);
        Log.i("LPDPayload", "LPD_ANDROID_PACKAGE " + version + " PAYLOAD "
                + (current ? "MATCH" : "MISMATCH"));
        // Do not execute a partly replaced program. A later launch retries
        // extraction; app-private user data is outside this program directory.
        if (!current) throw new IllegalStateException("Application program extraction incomplete");
    }
}
