package org.kivy.android;

import android.app.Activity;
import android.content.Intent;
import android.content.Context;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import android.net.Uri;
import android.provider.Settings;
import android.widget.Toast;
import java.io.File;
import java.util.Arrays;
import java.util.HashSet;

public final class LpdUpdateInstaller {
    private LpdUpdateInstaller() {}

    public static String directory(Context context) {
        return new File(context.getCacheDir(), "lpd-update").getAbsolutePath();
    }

    private static HashSet<Signature> signers(PackageInfo info) {
        if (info == null || info.signingInfo == null) return new HashSet<>();
        Signature[] values = info.signingInfo.getApkContentsSigners();
        return values == null ? new HashSet<>() : new HashSet<>(Arrays.asList(values));
    }

    public static boolean validate(Context context, String path, int expectedCode) throws Exception {
        File file = new File(path);
        if (!file.getCanonicalPath().startsWith(new File(directory(context)).getCanonicalPath() + File.separator)
                || !file.isFile()) return false;
        PackageManager manager = context.getPackageManager();
        PackageInfo installed = manager.getPackageInfo(context.getPackageName(), PackageManager.GET_SIGNING_CERTIFICATES);
        PackageInfo candidate = manager.getPackageArchiveInfo(file.getAbsolutePath(), PackageManager.GET_SIGNING_CERTIFICATES);
        HashSet<Signature> trusted = signers(installed);
        return candidate != null && context.getPackageName().equals(candidate.packageName)
                && candidate.getLongVersionCode() == expectedCode
                && candidate.getLongVersionCode() > installed.getLongVersionCode()
                && !trusted.isEmpty() && trusted.equals(signers(candidate));
    }

    public static void openSettings(Activity activity) {
        activity.runOnUiThread(() -> activity.startActivity(new Intent(
                Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + activity.getPackageName()))));
    }

    public static String install(Activity activity, int expectedCode) throws Exception {
        if (!validate(activity, new File(directory(activity), "ready.apk").getAbsolutePath(), expectedCode))
            throw new SecurityException("Update no longer valid");
        if (!activity.getPackageManager().canRequestPackageInstalls()) return "permission";
        Uri uri = Uri.parse("content://" + activity.getPackageName() + ".lpd-update/ready.apk");
        activity.runOnUiThread(() -> {
            try {
                Intent intent = new Intent(Intent.ACTION_VIEW);
                intent.setDataAndType(uri, "application/vnd.android.package-archive");
                intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                intent.setClipData(android.content.ClipData.newRawUri("APK", uri));
                activity.startActivity(intent);
            } catch (RuntimeException unavailable) {
                Toast.makeText(activity, "Android package installer unavailable", Toast.LENGTH_LONG).show();
            }
        });
        // Only a handoff request; Android owns signature enforcement and confirmation.
        return "installer-requested";
    }
}
