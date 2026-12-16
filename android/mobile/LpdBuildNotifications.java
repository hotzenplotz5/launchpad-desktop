package org.kivy.android;

import android.Manifest;
import android.app.Activity;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Intent;
import android.content.Context;
import android.content.pm.PackageManager;
import android.os.Build;
import android.provider.Settings;

/** Android-only presentation of the existing Python build transition counts. */
public final class LpdBuildNotifications {
    private static final String CHANNEL = "lpd_build_activity";
    private static final int NOTICE = 27101;
    private static final String PR_CHANNEL = "lpd_pull_activity";
    private static final int PR_NOTICE = 27103;
    private static final int PERMISSION_REQUEST = 27102;

    private LpdBuildNotifications() {}

    private static NotificationManager manager(Context activity) {
        return activity.getSystemService(NotificationManager.class);
    }

    public static boolean available(Context activity) {
        return availableChannel(activity, CHANNEL);
    }

    public static boolean availablePr(Context activity) {
        return availableChannel(activity, PR_CHANNEL);
    }

    private static boolean availableChannel(Context activity, String channel) {
        NotificationManager manager = manager(activity);
        if (manager == null || !manager.areNotificationsEnabled()) return false;
        if (Build.VERSION.SDK_INT >= 33 &&
                activity.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)
                        != PackageManager.PERMISSION_GRANTED) return false;
        NotificationChannel existing = manager.getNotificationChannel(channel);
        return existing == null || existing.getImportance() != NotificationManager.IMPORTANCE_NONE;
    }

    public static void requestPermission(Activity activity) {
        activity.runOnUiThread(() -> {
            if (Build.VERSION.SDK_INT >= 33 &&
                    activity.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)
                            != PackageManager.PERMISSION_GRANTED) {
                activity.requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, PERMISSION_REQUEST);
            }
        });
    }

    public static void openSettings(Activity activity) {
        activity.runOnUiThread(() -> {
            Intent intent = new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS);
            intent.putExtra(Settings.EXTRA_APP_PACKAGE, activity.getPackageName());
            activity.startActivity(intent);
        });
    }

    public static boolean post(Context activity, int succeeded, int failed, boolean german) {
        if (!available(activity)) return false;
        NotificationManager manager = manager(activity);
        String title = german ? "Build-Aktivität" : "Build activity";
        NotificationChannel channel = new NotificationChannel(CHANNEL, title, NotificationManager.IMPORTANCE_DEFAULT);
        manager.createNotificationChannel(channel);
        if (!available(activity)) return false;
        String body = german ? succeeded + " erfolgreich, " + failed + " fehlgeschlagen"
                : succeeded + " successful, " + failed + " failed";
        Notification.Builder builder = new Notification.Builder(activity, CHANNEL)
                .setSmallIcon(android.R.drawable.stat_notify_sync)
                .setContentTitle(title).setContentText(body)
                .setVisibility(Notification.VISIBILITY_PRIVATE)
                .setCategory(Notification.CATEGORY_STATUS)
                .setAutoCancel(true);
        Intent open = activity.getPackageManager().getLaunchIntentForPackage(activity.getPackageName());
        if (open != null) {
            builder.setContentIntent(PendingIntent.getActivity(activity, NOTICE, open,
                    PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT));
        }
        try {
            manager.notify(NOTICE, builder.build());
            return true;
        } catch (SecurityException denied) {
            return false;
        }
    }

    public static boolean postPr(Context activity, String repository, int count, boolean german) {
        if (!availablePr(activity) || count < 1) return false;
        NotificationManager manager = manager(activity);
        String title = german ? "Pull-Request-Aktivität" : "Pull request activity";
        manager.createNotificationChannel(new NotificationChannel(PR_CHANNEL, title,
                NotificationManager.IMPORTANCE_DEFAULT));
        if (!availablePr(activity)) return false;
        String body = repository + " · " + count + (german ? " neue Meldungen" : " new notices");
        Notification.Builder builder = new Notification.Builder(activity, PR_CHANNEL)
                .setSmallIcon(android.R.drawable.stat_notify_sync)
                .setContentTitle(title).setContentText(body)
                .setVisibility(Notification.VISIBILITY_PRIVATE)
                .setCategory(Notification.CATEGORY_STATUS).setAutoCancel(true);
        Intent open = activity.getPackageManager().getLaunchIntentForPackage(activity.getPackageName());
        if (open != null) {
            builder.setContentIntent(PendingIntent.getActivity(activity, PR_NOTICE, open,
                    PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT));
        }
        try {
            manager.notify(PR_NOTICE, builder.build());
            return true;
        } catch (SecurityException denied) {
            return false;
        }
    }

    public static void clearPr(Context activity) {
        NotificationManager manager = manager(activity);
        if (manager != null) manager.cancel(PR_NOTICE);
    }

    public static void clear(Context activity) {
        NotificationManager manager = manager(activity);
        if (manager != null) manager.cancel(NOTICE);
    }
}
