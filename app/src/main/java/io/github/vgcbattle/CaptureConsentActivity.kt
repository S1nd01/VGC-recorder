package io.github.vgcbattle

import android.app.Activity
import android.content.Intent
import android.media.projection.MediaProjectionManager
import android.os.Bundle
import android.widget.Toast

class CaptureConsentActivity : Activity() {
    private val captureRequest = 51
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (RecordingService.running) { finish(); return }
        if (savedInstanceState == null) {
            val manager = getSystemService(MediaProjectionManager::class.java)
            startActivityForResult(manager.createScreenCaptureIntent(), captureRequest)
        }
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != captureRequest) return
        if (resultCode == RESULT_OK && data != null && !RecordingService.running) {
            try {
                startForegroundService(Intent(this, RecordingService::class.java)
                    .setAction(RecordingService.START).putExtra("resultCode", resultCode).putExtra("data", data))
            } catch (e: Exception) {
                Toast.makeText(this, "Impossibile avviare: ${e.message}", Toast.LENGTH_LONG).show()
            }
        }
        finish()
    }
}
