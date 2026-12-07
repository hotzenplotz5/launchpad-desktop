package org.kivy.android;

import android.content.Context;
import android.content.pm.PackageManager;
import android.util.Log;
import java.io.File;
import java.io.FileInputStream;
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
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
                    && new File(root, "Main.qml").isFile();
        } catch (Exception e) {
            return false;
        }
    }

    public static boolean isCurrent(Context context, File root) {
        return matches(root, version(context));
    }

    public static void unpack(Context context, File root) {
        long version = version(context);
        if (!matches(root, version)) {
            // Invalidate only p4a's existing program extraction marker.
            // unpackAsset already replaces the program directory on version change.
            File marker = new File(root, "private.version");
            if (marker.exists() && !marker.delete())
                Log.w("LPDPayload", "LPD_ANDROID_PAYLOAD_MARKER_NOT_REMOVED");
        }
        PythonUtil.unpackAsset(context, "private", root, true);
        PythonUtil.unpackPyBundle(context, context.getApplicationInfo().nativeLibraryDir
                + "/libpybundle", root, false);
        Log.i("LPDPayload", "LPD_ANDROID_PACKAGE " + version + " PAYLOAD "
                + (matches(root, version) ? "MATCH" : "MISMATCH"));
    }
}
