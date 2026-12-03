package io.github.vgcbattle

import android.app.Activity
import android.content.Intent
import android.media.projection.MediaProjectionManager
import android.media.projection.MediaProjectionConfig
import android.os.Build
import android.os.Bundle
import android.widget.Toast

open class CaptureConsentActivity : Activity() {
    protected open val captureCurrentDisplay = false
    private val captureRequest = 51
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (RecordingService.running || RecordingService.starting) { closeConsent(); return }
        if (savedInstanceState == null) {
            val manager = getSystemService(MediaProjectionManager::class.java)
            try {
                // Widget mode requests the visible default display, still with system consent.
                val request = if (captureCurrentDisplay && Build.VERSION.SDK_INT >= 34)
                    manager.createScreenCaptureIntent(MediaProjectionConfig.createConfigForDefaultDisplay())
                else manager.createScreenCaptureIntent()
                startActivityForResult(request, captureRequest)
            } catch (e: Exception) {
                Toast.makeText(this, "Consenso acquisizione non disponibile: ${e.message}", Toast.LENGTH_LONG).show()
                closeConsent()
            }
        }
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != captureRequest) return
        if (resultCode == RESULT_OK && data != null && !RecordingService.running && !RecordingService.starting) {
            try {
                startForegroundService(Intent(this, RecordingService::class.java)
                    .setAction(RecordingService.START).putExtra("resultCode", resultCode).putExtra("data", data)
                    .putExtra(RecordingService.EXTRA_WIDGET_CAPTURE, captureCurrentDisplay))
            } catch (e: Exception) {
                Toast.makeText(this, "Impossibile avviare: ${e.message}", Toast.LENGTH_LONG).show()
            }
        }
        closeConsent()
    }
    private fun closeConsent() {
        if (captureCurrentDisplay && isTaskRoot) finishAndRemoveTask() else finish()
    }
}

/** Separate translucent task so the widget does not surface the archive or force rotation. */
class WidgetCaptureConsentActivity : CaptureConsentActivity() {
    override val captureCurrentDisplay = true
}

