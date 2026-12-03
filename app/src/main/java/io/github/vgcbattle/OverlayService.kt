package io.github.vgcbattle

import android.app.*
import android.content.Intent
import android.content.pm.ServiceInfo
import android.graphics.Color
import android.graphics.PixelFormat
import android.graphics.drawable.GradientDrawable
import android.os.*
import android.provider.Settings
import android.view.*
import android.widget.*
import java.util.Locale
import kotlin.math.abs
import kotlin.math.roundToInt

class OverlayService : Service() {
    private val handler = Handler(Looper.getMainLooper())
    private var window: WindowManager? = null
    private var panel: LinearLayout? = null
    private var control: TextView? = null
    private var layout: WindowManager.LayoutParams? = null
    private val tick = object : Runnable {
        override fun run() {
            if (!Settings.canDrawOverlays(this@OverlayService)) { stopSelf(); return }
            val active = RecordingService.running
            val elapsed = if (active) (SystemClock.elapsedRealtime() - RecordingService.startedAt) / 1000 else 0
            control?.text = if (active) String.format(Locale.ROOT, "■ %02d:%02d", elapsed / 60, elapsed % 60) else if (RecordingService.starting) "Avvio…" else "● REC"
            control?.setTextColor(if (active) 0xFFFF7777.toInt() else Color.WHITE)
            handler.postDelayed(this, 500)
        }
    }

    override fun onBind(intent: Intent?) = null
    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == "vgc.HIDE_OVERLAY" || !Settings.canDrawOverlays(this)) {
            stopSelf(); return START_NOT_STICKY
        }
        if (panel != null) return START_NOT_STICKY
        try {
            val notification = buildNotification()
            if (Build.VERSION.SDK_INT >= 34) {
                startForeground(2, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
            } else startForeground(2, notification)
            showPanel()
            handler.post(tick)
        } catch (e: Exception) {
            Toast.makeText(this, "Widget non disponibile: ${e.message}", Toast.LENGTH_LONG).show()
            stopSelf()
        }
        return START_NOT_STICKY
    }

    private fun buildNotification(): Notification {
        getSystemService(NotificationManager::class.java).createNotificationChannel(
            NotificationChannel("overlay", "Widget VGC", NotificationManager.IMPORTANCE_LOW))
        val hide = PendingIntent.getService(this, 20, Intent(this, OverlayService::class.java)
            .setAction("vgc.HIDE_OVERLAY"), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        return Notification.Builder(this, "overlay").setSmallIcon(android.R.drawable.ic_menu_camera)
            .setContentTitle("Widget VGC attivo").setContentText("Nascondi il widget quando non serve")
            .setOngoing(true).addAction(Notification.Action.Builder(
                android.graphics.drawable.Icon.createWithResource(this, android.R.drawable.ic_menu_close_clear_cancel),
                "Nascondi", hide).build()).build()
    }

    private fun dp(value: Int) = (value * resources.displayMetrics.density).roundToInt()

    private fun showPanel() {
        val wm = getSystemService(WindowManager::class.java)
        window = wm
        val params = WindowManager.LayoutParams(WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.WRAP_CONTENT, WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL,
            PixelFormat.TRANSLUCENT).apply {
            gravity = Gravity.TOP or Gravity.LEFT
            x = dp(12); y = dp(100)
        }
        layout = params
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            background = GradientDrawable().apply {
                setColor(0xE6222933.toInt()); cornerRadius = dp(24).toFloat()
            }
        }
        val rec = TextView(this).apply {
            text = "● REC"; textSize = 14f; setTextColor(Color.WHITE)
            gravity = Gravity.CENTER; minHeight = dp(48); minWidth = dp(92)
            setPadding(dp(12), 0, dp(12), 0)
            contentDescription = "Registra lo schermo corrente dopo il consenso Android, o termina. Trascina per spostare."
            isClickable = true
            setOnClickListener {
                if (RecordingService.running) {
                    startService(Intent(this@OverlayService, RecordingService::class.java).setAction(RecordingService.STOP))
                } else if (!RecordingService.starting) {
                    try {
                        startActivity(Intent(this@OverlayService, WidgetCaptureConsentActivity::class.java)
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP))
                    } catch (e: Exception) {
                        Toast.makeText(this@OverlayService, "Usa il pulsante rapido o apri VGC Recorder.", Toast.LENGTH_LONG).show()
                    }
                }
            }
        }
        var startX = 0; var startY = 0; var downX = 0f; var downY = 0f; var dragged = false
        rec.setOnTouchListener { view, event ->
            when (event.actionMasked) {
                MotionEvent.ACTION_DOWN -> { startX = params.x; startY = params.y; downX = event.rawX; downY = event.rawY; dragged = false; true }
                MotionEvent.ACTION_MOVE -> {
                    val dx = event.rawX - downX; val dy = event.rawY - downY
                    if (abs(dx) > dp(8) || abs(dy) > dp(8)) dragged = true
                    if (dragged) {
                        @Suppress("DEPRECATION") val bounds = android.util.DisplayMetrics().also { wm.defaultDisplay.getRealMetrics(it) }
                        params.x = (startX + dx.toInt()).coerceIn(0, (bounds.widthPixels-row.width).coerceAtLeast(0))
                        params.y = (startY + dy.toInt()).coerceIn(0, (bounds.heightPixels-row.height).coerceAtLeast(0))
                        runCatching { wm.updateViewLayout(row, params) }
                    }
                    true
                }
                MotionEvent.ACTION_UP -> { if (!dragged) view.performClick(); true }
                MotionEvent.ACTION_CANCEL -> true
                else -> false
            }
        }
        val close = TextView(this).apply {
            text = "×"; textSize = 20f; setTextColor(Color.WHITE); gravity = Gravity.CENTER
            minWidth = dp(48); minHeight = dp(48); contentDescription = "Nascondi widget"
            setOnClickListener { stopSelf() }
        }
        row.addView(rec); row.addView(close)
        panel = row; control = rec
        wm.addView(row, params)
    }

    override fun onDestroy() {
        handler.removeCallbacksAndMessages(null)
        panel?.let { runCatching { window?.removeView(it) } }
        panel = null; control = null
        stopForeground(STOP_FOREGROUND_REMOVE)
        super.onDestroy()
    }
}
