package io.github.vgcbattle

import android.app.PendingIntent
import android.content.Intent
import android.os.Build
import android.service.quicksettings.Tile
import android.service.quicksettings.TileService

class RecorderTileService : TileService() {
    override fun onStartListening() { super.onStartListening(); refresh() }

    override fun onClick() {
        super.onClick()
        if (isLocked) { unlockAndRun { toggle() } } else toggle()
    }

    // Android 10–13 require the Intent overload; API 34+ uses PendingIntent above its guard.
    @android.annotation.SuppressLint("StartActivityAndCollapseDeprecated")
    private fun toggle() {
        if (RecordingService.running || RecordingService.starting) {
            startService(Intent(this, RecordingService::class.java).setAction(RecordingService.STOP))
            return
        }
        val intent = Intent(this, CaptureConsentActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        if (Build.VERSION.SDK_INT >= 34) {
            startActivityAndCollapse(PendingIntent.getActivity(this, 40, intent,
                PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT))
        } else {
            @Suppress("DEPRECATION")
            startActivityAndCollapse(intent)
        }
    }

    private fun refresh() {
        qsTile?.apply {
            label = "VGC Recorder"
            subtitle = if (RecordingService.running || RecordingService.starting) "Termina match" else "Registra match"
            state = if (RecordingService.running || RecordingService.starting) Tile.STATE_ACTIVE else Tile.STATE_INACTIVE
            updateTile()
        }
    }
}
