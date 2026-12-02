package io.github.vgcbattle

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.content.pm.PackageManager
import android.media.projection.MediaProjectionManager
import android.os.Build
import android.os.Bundle
import android.widget.*
import java.io.File

class MainActivity : Activity() {
    private lateinit var root: LinearLayout
    private val requestCapture = 101
    private val requestNotifications = 102
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        render()
    }
    override fun onResume() { super.onResume(); render() }
    private fun render() {
        root = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(32,32,32,32) }
        setContentView(ScrollView(this).apply { addView(root) })
        root.addView(TextView(this).apply { text = "VGC Battle Analyzer"; textSize = 26f })
        root.addView(TextView(this).apply { text = "Registrazione locale · 0.1 alpha"; textSize = 16f })
        button("Avvia registrazione") {
            if (RecordingService.running) { toast("Registrazione già attiva"); return@button }
            if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), requestNotifications)
            } else requestProjection()
        }
        button("Termina registrazione") {
            if (RecordingService.running) startService(Intent(this, RecordingService::class.java).setAction(RecordingService.STOP))
            else toast("Nessuna registrazione attiva")
        }
        button("Aggiorna archivio") { render() }
        root.addView(TextView(this).apply { text = "Match registrati"; textSize = 20f })
        val files = File(filesDir, "matches").listFiles { f -> f.extension == "mp4" }?.sortedByDescending { it.lastModified() }.orEmpty()
        if (files.isEmpty()) root.addView(TextView(this).apply { text = "Nessun match salvato." })
        files.forEach { file ->
            button("${file.nameWithoutExtension} · ${file.length()/1024} KB") {
                AlertDialog.Builder(this).setTitle(file.name).setItems(arrayOf("Riproduci", "Elimina")) { _, choice ->
                    if (choice == 0) {
                        val video = VideoView(this).apply { setVideoPath(file.absolutePath); setMediaController(MediaController(this@MainActivity)); setOnPreparedListener { start() } }
                        AlertDialog.Builder(this).setTitle("Replay video").setView(video).setPositiveButton("Chiudi", null).create().apply { setOnDismissListener { video.stopPlayback() }; show() }
                    } else AlertDialog.Builder(this).setMessage("Eliminare definitivamente questo match?").setNegativeButton("Annulla", null).setPositiveButton("Elimina") { _, _ -> if (!file.delete()) toast("Eliminazione non riuscita"); render() }.show()
                }.show()
            }
        }
    }
    private fun button(label: String, action: () -> Unit) { root.addView(Button(this).apply { text = label; setOnClickListener { action() } }) }
    private fun toast(text: String) = Toast.makeText(this, text, Toast.LENGTH_SHORT).show()
    private fun requestProjection() {
        val manager = getSystemService(MediaProjectionManager::class.java)
        startActivityForResult(manager.createScreenCaptureIntent(), requestCapture)
    }
    override fun onRequestPermissionsResult(code: Int, permissions: Array<out String>, results: IntArray) {
        super.onRequestPermissionsResult(code, permissions, results)
        if (code == requestNotifications) requestProjection()
    }
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == requestCapture && resultCode == RESULT_OK && data != null) {
            startForegroundService(Intent(this, RecordingService::class.java).setAction(RecordingService.START).putExtra("resultCode", resultCode).putExtra("data", data))
            toast("Apri Pokémon Champions; termina dalla notifica o da questa app.")
        }
    }
}
