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
    private var retentionMatch:String?=null
    companion object { @Volatile private var retentionBusy=false }
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        exportMatch = savedInstanceState?.getString("exportMatch")
        retentionMatch=savedInstanceState?.getString("retentionMatch")
        render()
    }
    override fun onResume() { super.onResume(); render() }
    private fun render() {
        root = VgcUi.column(this)
        VgcUi.install(this, ScrollView(this).apply { addView(root); setFillViewport(true) })
        VgcUi.add(this,root,VgcUi.label(this,"VGC Battle Analyzer",26f),2)
        VgcUi.add(this,root,VgcUi.label(this,"CHAMPIONS  ·  2.0.0 ALPHA8.3",13f,true))
        VgcUi.add(this,root,VgcUi.label(this,if (RecordingService.running) "● Registrazione attiva" else if (RecordingService.starting) "Avvio registrazione…" else "Pronto per registrare",18f))
        if(retentionBusy){VgcUi.add(this,root,VgcUi.label(this,"Verifica ricevuta in corso. Non chiudere l’app.",16f));button("Aggiorna"){render()};return}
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
        val reportOnly=File(filesDir,"reports").listFiles{f->f.extension=="json"&&AnalysisWorker.validName(f.nameWithoutExtension+".mp4")&&!File(File(filesDir,"matches"),f.nameWithoutExtension+".mp4").exists()}?.sortedByDescending{it.lastModified()}.orEmpty()
        VgcUi.add(this,root,VgcUi.label(this,"Video: %.1f MB · registri senza video: %d · spazio libero: %.1f GB".format(files.sumOf{it.length()}/1e6,reportOnly.size,filesDir.usableSpace/1e9),14f,true))
        if (files.isEmpty()&&reportOnly.isEmpty()) VgcUi.card(this,root).addView(VgcUi.label(this,"Nessun match salvato.\nAvvia una registrazione per iniziare.",15f,true))
        files.forEach { file ->
            button("${file.nameWithoutExtension} · ${file.length()/1024} KB") {
                AlertDialog.Builder(this).setTitle(file.name).setItems(arrayOf("Riproduci", "Analizza / registro", "Esporta video MP4", "Rimuovi solo video (ricevuta PC)", "Elimina tutto")) { _, choice ->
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
                    } else if(choice==3){
                        if(retentionBusy||RecordingService.running||RecordingService.starting){toast("Operazione non disponibile");return@setItems}
                        retentionMatch=file.name
                        startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT).apply{type="application/json";addCategory(Intent.CATEGORY_OPENABLE)},104)
                    } else AlertDialog.Builder(this).setMessage("Eliminare definitivamente questo match?").setNegativeButton("Annulla", null).setPositiveButton("Elimina") { _, _ -> if (!file.delete()) toast("Eliminazione non riuscita") else {
                            androidx.work.WorkManager.getInstance(this).cancelUniqueWork(AnalysisWorker.workName(file.name))
                            AnalysisWorker.reportFile(this, file.name).delete()
                            DamageActivity.scenarioFile(this, file.name).delete()
                            android.util.AtomicFile(AnalysisWorker.traceFile(this,file.name)).delete()
                        }; render() }.show()
                }.show()
            }
        }
        reportOnly.forEach { file ->
            val name=file.nameWithoutExtension+".mp4"
            button(file.nameWithoutExtension+" · dati conservati (senza video)") {
                startActivity(Intent(this,AnalysisActivity::class.java).putExtra("match",name))
            }
        }
    }
    override fun onSaveInstanceState(outState: Bundle) {
        outState.putString("exportMatch", exportMatch)
        outState.putString("retentionMatch",retentionMatch)
        super.onSaveInstanceState(outState)
    }
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if(requestCode==104){
            val match=retentionMatch;retentionMatch=null
            val uri=data?.data
            if(resultCode!=RESULT_OK||match==null||uri==null||retentionBusy)return
            AlertDialog.Builder(this).setTitle("Rimuovere definitivamente il video?")
                .setMessage("Usa solo una ricevuta generata dal tuo PC dopo revisione e backup verificato. La ricevuta non è firmata. Il video non sarà più riproducibile; registro e scenari restano. Confermi?")
                .setNegativeButton("Annulla",null).setPositiveButton("Verifica e rimuovi"){_,_->
                    retentionBusy=true
                    render()
                    Thread{
                        val result=runCatching{
                            require(!RecordingService.running&&!RecordingService.starting)
                            val manager=androidx.work.WorkManager.getInstance(applicationContext)
                            require(manager.getWorkInfosForUniqueWork(AnalysisWorker.workName(match)).get().all{it.state.isFinished}){"Analisi in corso"}
                            val raw=requireNotNull(contentResolver.openInputStream(uri)).use{stream->
                                val out=java.io.ByteArrayOutputStream();val buffer=ByteArray(4096)
                                while(true){val n=stream.read(buffer);if(n<0)break;require(out.size()+n<=65536);out.write(buffer,0,n)}
                                out.toByteArray()
                            }
                            RetentionReceipt.verify(applicationContext,match,raw)
                            require(!RecordingService.running&&!RecordingService.starting)
                            require(File(File(filesDir,"matches"),match).delete()){"Rimozione non riuscita"}
                        }
                        runOnUiThread{
                            retentionBusy=false
                            toast(if(result.isSuccess)"Video rimosso; dati conservati" else "Rifiutato: "+(result.exceptionOrNull()?.message?:"errore"))
                            if(!isFinishing&&!isDestroyed)render()
                        }
                    }.start()
                }.show()
            return
        }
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
