package io.github.vgcbattle

import android.app.*
import android.content.Intent
import android.content.ComponentName
import android.service.quicksettings.TileService
import android.content.pm.ServiceInfo
import android.hardware.display.DisplayManager
import android.hardware.display.VirtualDisplay
import android.media.MediaRecorder
import android.media.projection.MediaProjection
import android.media.projection.MediaProjectionManager
import android.os.*
import android.view.WindowManager
import android.widget.Toast
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlin.math.roundToInt

class RecordingService : Service() {
    companion object {
        const val START = "vgc.START"
        const val STOP = "vgc.STOP"
        const val EXTRA_WIDGET_CAPTURE = "widget_capture"
        @Volatile var starting = false
            private set
        @Volatile var running = false
            private set
        @Volatile var startedAt = 0L
            private set
    }
    private var projection: MediaProjection? = null
    private var display: VirtualDisplay? = null
    private var recorder: MediaRecorder? = null
    private var temporary: File? = null
    private var started = false
    private var stopping = false
    private val mainHandler = Handler(Looper.getMainLooper())
    private val callback = object : MediaProjection.Callback() {
        override fun onStop() { finishRecording() }
    }
    override fun onBind(intent: Intent?) = null
    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            STOP -> finishRecording()
            START -> if (!running && !starting && !stopping) {
                starting = true
                try {
                    startForeground(1, notification(), ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION)
                    @Suppress("DEPRECATION") val token = if (Build.VERSION.SDK_INT >= 33) intent.getParcelableExtra("data", Intent::class.java) else intent.getParcelableExtra<Intent>("data")
                    requireNotNull(token)
                    val code = intent.getIntExtra("resultCode", Activity.RESULT_CANCELED)
                    if (intent.getBooleanExtra(EXTRA_WIDGET_CAPTURE, false)) {
                        // Allow the consent activity to close before sampling the display orientation.
                        // The service is already in foreground and STOP can cancel this pending start.
                        mainHandler.postDelayed({ if (!stopping) startCapture(code, token) }, 350L)
                    } else startCapture(code, token)
                } catch (e: Exception) {
                    Toast.makeText(this, "Acquisizione non riuscita: ${e.message}", Toast.LENGTH_LONG).show()
                    finishRecording()
                }
            }
            else -> stopSelf()
        }
        return START_NOT_STICKY
    }
    private fun startCapture(code: Int, token: Intent) {
        try {
            begin(code, token)
            starting = false
        } catch (e: Exception) {
            Toast.makeText(this, "Acquisizione non riuscita: ${e.message}", Toast.LENGTH_LONG).show()
            finishRecording()
        }
    }
    private fun notification(): Notification {
        val manager = getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(NotificationChannel("recorder", "Registrazione match", NotificationManager.IMPORTANCE_LOW))
        val stop = PendingIntent.getService(this, 1, Intent(this, RecordingService::class.java).setAction(STOP), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val open = PendingIntent.getActivity(this, 2, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        return Notification.Builder(this, "recorder").setSmallIcon(android.R.drawable.ic_menu_camera).setContentTitle("VGC · Registrazione match").setContentText("Premi Termina per salvare il video").setOngoing(true).setContentIntent(open).addAction(Notification.Action.Builder(android.graphics.drawable.Icon.createWithResource(this, android.R.drawable.ic_media_pause), "Termina", stop).build()).build()
    }
    @Suppress("DEPRECATION")
    private fun begin(code: Int, token: Intent) {
        val dir = File(filesDir, "matches").apply { mkdirs() }
        check(dir.isDirectory)
        val name = SimpleDateFormat("yyyyMMdd-HHmmss-SSS", Locale.US).format(Date())
        val file = File(dir, "match-$name.part")
        temporary = file
        val metrics = android.util.DisplayMetrics()
        getSystemService(WindowManager::class.java).defaultDisplay.getRealMetrics(metrics)
        val scale = minOf(1.0, 720.0 / minOf(metrics.widthPixels, metrics.heightPixels))
        fun even(value: Int) = ((value * scale).roundToInt() / 2 * 2).coerceAtLeast(2)
        val width = even(metrics.widthPixels); val height = even(metrics.heightPixels)
        val rec = if (Build.VERSION.SDK_INT >= 31) MediaRecorder(this) else MediaRecorder()
        recorder = rec
        rec.setVideoSource(MediaRecorder.VideoSource.SURFACE)
        rec.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4)
        rec.setVideoEncoder(MediaRecorder.VideoEncoder.H264)
        rec.setVideoSize(width, height)
        rec.setVideoFrameRate(30)
        rec.setVideoEncodingBitRate(3_000_000)
        rec.setOutputFile(file.absolutePath)
        rec.setOnErrorListener { _, _, _ -> finishRecording() }
        rec.prepare()
        val p = getSystemService(MediaProjectionManager::class.java).getMediaProjection(code, token) ?: error("Consenso mancante")
        projection = p
        p.registerCallback(callback, Handler(Looper.getMainLooper()))
        display = p.createVirtualDisplay("VGC", width, height, metrics.densityDpi, DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR, rec.surface, null, null) ?: error("Virtual display non disponibile")
        rec.start()
        started = true
        startedAt = SystemClock.elapsedRealtime()
        running = true
        refreshTile()
    }
    private fun finishRecording() {
        if (stopping) return
        stopping = true
        mainHandler.removeCallbacksAndMessages(null)
        starting = false
        val valid = started && runCatching { recorder?.stop() }.isSuccess
        started = false
        runCatching { display?.release() }; display = null
        runCatching { recorder?.release() }; recorder = null
        projection?.let { p -> runCatching { p.unregisterCallback(callback); p.stop() } }; projection = null
        temporary?.let { file ->
            val final = File(file.parentFile, file.nameWithoutExtension + ".mp4")
            if (valid && file.length() > 0L && file.renameTo(final)) Toast.makeText(this, "Match salvato", Toast.LENGTH_SHORT).show()
            else { file.delete(); Toast.makeText(this, "Registrazione non salvata", Toast.LENGTH_SHORT).show() }
        }
        temporary = null
        running = false
        startedAt = 0L
        refreshTile()
        stopForeground(STOP_FOREGROUND_REMOVE)
        stopSelf()
    }
    private fun refreshTile() {
        TileService.requestListeningState(this, ComponentName(this, RecorderTileService::class.java))
    }
    override fun onDestroy() { finishRecording(); super.onDestroy() }
}
