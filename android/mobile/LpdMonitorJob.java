package org.kivy.android;

import android.app.job.JobInfo;
import android.app.job.JobParameters;
import android.app.job.JobScheduler;
import android.app.job.JobService;
import android.content.ComponentName;
import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import java.io.File;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

/** OS-scheduled, separate-process public monitor using the pinned Python bootstrap. */
public final class LpdMonitorJob extends JobService {
    private static final int JOB_ID = 27103;
    private static volatile LpdMonitorJob current;
    private static volatile boolean stopped = true;
    private volatile JobParameters parameters;
    private final Handler handler = new Handler(Looper.getMainLooper());

    public static boolean schedule(Context context, boolean enabled) {
        JobScheduler scheduler = context.getSystemService(JobScheduler.class);
        if (scheduler == null) return false;
        if (!enabled) {
            scheduler.cancel(JOB_ID);
            return true;
        }
        if (scheduler.getPendingJob(JOB_ID) != null) return true;
        JobInfo info = new JobInfo.Builder(JOB_ID, new ComponentName(context, LpdMonitorJob.class))
                .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
                .setPeriodic(15 * 60 * 1000L)
                .build();
        return scheduler.schedule(info) == JobScheduler.RESULT_SUCCESS;
    }

    @Override public boolean onStartJob(JobParameters params) {
        if (current != null) return false;
        File root = new File(getFilesDir(), "app");
        // A scheduled job must not boot stale Python code immediately after an APK update.
        if (!LpdPayload.isCurrent(this, root)) return false;
        if (!new File(root, "background_monitor.py").isFile() &&
                !new File(root, "background_monitor.pyc").isFile()) return false;
        current = this;
        parameters = params;
        stopped = false;
        new Thread(() -> {
            try {
                PythonUtil.loadLibraries(root, new File(getApplicationInfo().nativeLibraryDir));
                String entry = new File(root, "background_monitor.pyc").isFile()
                        ? "background_monitor.pyc" : "background_monitor.py";
                String path = root.getAbsolutePath();
                PythonService.nativeStart(getFilesDir().getAbsolutePath(), path, entry,
                        "lpd-monitor", path, path + ":" + path + "/lib", "");
            } catch (Throwable problem) {
                Log.w("LPDMonitor", "LPD_AND_MONITOR_BOOT_FAILED " + problem.getClass().getSimpleName());
                finish();
                // This is the dedicated job process only. Do not retain a
                // dead interpreter/JobService after bootstrap failure.
                android.os.Process.killProcess(android.os.Process.myPid());
            }
        }, "lpd-monitor").start();
        return true;
    }

    @Override public boolean onStopJob(JobParameters params) {
        stopped = true;
        parameters = null;
        return false; // The periodic job remains scheduled; no immediate retry storm.
    }

    public static boolean cancelled() {
        return stopped || current == null;
    }

    public static void notify(int succeeded, int failed, boolean german) {
        LpdMonitorJob service = current;
        if (service != null && !stopped) {
            LpdBuildNotifications.post(service, succeeded, failed, german);
        }
    }

    public static void finish() {
        LpdMonitorJob service = current;
        if (service == null) return;
        CountDownLatch delivered = new CountDownLatch(1);
        service.handler.post(() -> {
            JobParameters params = service.parameters;
            service.parameters = null;
            stopped = true;
            if (params != null) service.jobFinished(params, false);
            // p4a exits the isolated process when Python returns. Let the
            // JobService handler deliver the completion before that exit.
            service.handler.post(delivered::countDown);
        });
        try {
            delivered.await(5, TimeUnit.SECONDS);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        }
    }
}
