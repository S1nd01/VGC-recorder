package io.github.vgcbattle

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.net.Uri
import android.provider.Settings
import android.widget.*
import java.io.File

class MainActivity : Activity() {
    private lateinit var root: LinearLayout
    private val requestNotifications = 102
    private var exportMatch: String? = null
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        exportMatch = savedInstanceState?.getString("exportMatch")
        render()
    }
    override fun onResume() { super.onResume(); render() }
    private fun render() {
        root = VgcUi.column(this)
        VgcUi.install(this, ScrollView(this).apply { addView(root); setFillViewport(true) })
        VgcUi.add(this,root,VgcUi.label(this,"VGC Battle Analyzer",26f),2)
        VgcUi.add(this,root,VgcUi.label(this,"CHAMPIONS  ·  2.0.0 ALPHA1",13f,true))
        VgcUi.add(this,root,VgcUi.label(this,if (RecordingService.running) "● Registrazione attiva" else if (RecordingService.starting) "Avvio registrazione…" else "Pronto per registrare",18f))
        button("Avvia registrazione") {
            if (RecordingService.running || RecordingService.starting) { toast("Registrazione già attiva o in avvio"); return@button }
            if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), requestNotifications)
            } else requestProjection()
        }
        button("Termina registrazione") {
            if (RecordingService.running || RecordingService.starting) startService(Intent(this, RecordingService::class.java).setAction(RecordingService.STOP))
            else toast("Nessuna registrazione attiva")
        }
        button("Abilita widget flottante") {
            if (Settings.canDrawOverlays(this)) startForegroundService(Intent(this, OverlayService::class.java))
            else startActivity(Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:$packageName")))
        }
        button("Nascondi widget") { stopService(Intent(this, OverlayService::class.java)) }
        root.addView(TextView(this).apply { text = "Dopo aver autorizzato la sovrapposizione, premi nuovamente Abilita. Apri Champions e tocca REC: il widget chiede il consenso per catturare lo schermo intero, incluse eventuali notifiche o altre app. Termina prima di aprire contenuti privati. Per scegliere una sola app, avvia dalla schermata principale o dal tile." })
        button("Aggiorna archivio") { render() }
        VgcUi.add(this,root,VgcUi.label(this,"Archivio partite",22f))
        val files = File(filesDir, "matches").listFiles { f -> f.extension == "mp4" }?.sortedByDescending { it.lastModified() }.orEmpty()
        if (files.isEmpty()) VgcUi.card(this,root).addView(VgcUi.label(this,"Nessun match salvato.\nAvvia una registrazione per iniziare.",15f,true))
        files.forEach { file ->
            button("${file.nameWithoutExtension} · ${file.length()/1024} KB") {
                AlertDialog.Builder(this).setTitle(file.name).setItems(arrayOf("Riproduci", "Analizza / registro", "Esporta video MP4", "Elimina")) { _, choice ->
                    if (choice == 0) {
                        val video = VideoView(this).apply { setVideoPath(file.absolutePath); setMediaController(MediaController(this@MainActivity)); setOnPreparedListener { start() } }
                        AlertDialog.Builder(this).setTitle("Replay video").setView(video).setPositiveButton("Chiudi", null).create().apply { setOnDismissListener { video.stopPlayback() }; show() }
                    } else if (choice == 1) {
                        startActivity(Intent(this, AnalysisActivity::class.java).putExtra("match", file.name))
                    } else if (choice == 2) {
                        exportMatch = file.name
                        startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
                            addCategory(Intent.CATEGORY_OPENABLE); type = "video/mp4"
                            putExtra(Intent.EXTRA_TITLE, file.name)
                        }, 103)
                    } else AlertDialog.Builder(this).setMessage("Eliminare definitivamente questo match?").setNegativeButton("Annulla", null).setPositiveButton("Elimina") { _, _ -> if (!file.delete()) toast("Eliminazione non riuscita") else {
                            androidx.work.WorkManager.getInstance(this).cancelUniqueWork(AnalysisWorker.workName(file.name))
                            AnalysisWorker.reportFile(this, file.name).delete()
                            DamageActivity.scenarioFile(this, file.name).delete()
                        }; render() }.show()
                }.show()
            }
        }
    }
    override fun onSaveInstanceState(outState: Bundle) {
        outState.putString("exportMatch", exportMatch)
        super.onSaveInstanceState(outState)
    }
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != 103) return
        val name = exportMatch
        exportMatch = null
        val uri = data?.data
        if (resultCode != RESULT_OK || uri == null || name == null || !AnalysisWorker.validName(name)) return
        val source = File(File(filesDir, "matches"), name)
        val app = applicationContext
        Thread {
            val ok = runCatching {
                source.inputStream().use { input ->
                    requireNotNull(app.contentResolver.openOutputStream(uri)).use { output -> input.copyTo(output) }
                }
            }.isSuccess
            android.os.Handler(android.os.Looper.getMainLooper()).post {
                Toast.makeText(app, if (ok) "Video esportato" else "Esportazione non riuscita: verifica il file di destinazione", Toast.LENGTH_LONG).show()
            }
        }.start()
    }
    private fun button(label: String, action: () -> Unit) { VgcUi.add(this,root,VgcUi.button(this,label,primary=label=="Avvia registrazione",danger=label=="Termina registrazione",action=action)) }
    private fun toast(text: String) = Toast.makeText(this, text, Toast.LENGTH_SHORT).show()
    private fun requestProjection() {
        startActivity(Intent(this, CaptureConsentActivity::class.java))
    }
    override fun onRequestPermissionsResult(code: Int, permissions: Array<out String>, results: IntArray) {
        super.onRequestPermissionsResult(code, permissions, results)
        if (code == requestNotifications) requestProjection()
    }

}
