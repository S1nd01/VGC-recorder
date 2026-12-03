package io.github.vgcbattle

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.os.Bundle
import android.widget.*
import androidx.lifecycle.Observer
import androidx.work.*
import org.json.JSONObject
import java.io.File
import java.util.Locale

class AnalysisActivity : Activity() {
    private lateinit var name: String
    private lateinit var root: LinearLayout
    private lateinit var manager: WorkManager
    private lateinit var live: androidx.lifecycle.LiveData<List<WorkInfo>>
    private var info: WorkInfo? = null
    private val observer = Observer<List<WorkInfo>> { list ->
        info = list?.firstOrNull { !it.state.isFinished } ?: list?.lastOrNull()
        render()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        name = intent.getStringExtra("match") ?: ""
        if (!AnalysisWorker.validName(name)) { finish(); return }
        manager = WorkManager.getInstance(this)
        render()
        live = manager.getWorkInfosForUniqueWorkLiveData(AnalysisWorker.workName(name))
        live.observeForever(observer)
    }

    override fun onDestroy() {
        if (::live.isInitialized) live.removeObserver(observer)
        super.onDestroy()
    }

    override fun onResume() { super.onResume(); if (::manager.isInitialized) render() }

    private fun render() {
        root = VgcUi.column(this)
        VgcUi.install(this, ScrollView(this).apply { addView(root); setFillViewport(true) })
        text("Analisi partita", 24f)
        text(name, 13f)
        text("OCR sperimentale: verifica tutti gli eventi. Turni non leggibili restano sconosciuti.", 16f)
        val active = info?.state?.isFinished == false
        if (active) {
            val progress = info?.progress?.getInt("percent", 0) ?: 0
            text("Analisi: ${info?.state} · $progress%", 20f)
            VgcUi.add(this,root,ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal).apply { max=100; this.progress=progress; progressTintList=android.content.res.ColorStateList.valueOf(getColor(R.color.vgc_accent)) })
            button("Annulla analisi") { manager.cancelUniqueWork(AnalysisWorker.workName(name)) }
            return
        }
        if (info?.state == WorkInfo.State.FAILED) text("Errore: ${info?.outputData?.getString("error") ?: "analisi interrotta"}", 16f)
        val file = AnalysisWorker.reportFile(this, name)
        button(if (file.isFile) "Rianalizza (sostituisce il report)" else "Analizza video") {
            if (RecordingService.running || RecordingService.starting) {
                Toast.makeText(this, "Termina prima la registrazione", Toast.LENGTH_SHORT).show()
                return@button
            }
            if (file.isFile) {
                AlertDialog.Builder(this).setTitle("Sostituire il registro?")
                    .setMessage("La nuova analisi sostituisce le correzioni manuali e invalida i pacchetti ML associati. Esporta prima il JSON se vuoi conservarlo.")
                    .setNegativeButton("Annulla", null)
                    .setPositiveButton("Rianalizza") { _, _ -> enqueueAnalysis() }.show()
            } else enqueueAnalysis()
        }
        if (!file.isFile) return
        val report = runCatching { JSONObject(file.readText()) }.getOrElse { text("Report illeggibile", 16f); return }
        val events = report.optJSONArray("events") ?: run { text("Registro privo di eventi validi",16f); return }
        button("Replay / correggi eventi") {
            startActivity(Intent(this, ReplayActivity::class.java).putExtra("match", name))
        }
        button("Report post-partita") {
            startActivity(Intent(this, ReportActivity::class.java).putExtra("match", name))
        }
        button("Esporta JSON") {
            startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
                addCategory(Intent.CATEGORY_OPENABLE)
                type = "application/json"
                putExtra(Intent.EXTRA_TITLE, file.name)
            }, 91)
        }
        text("${events.length()} eventi candidati · ${report.optInt("frames_processed")} frame analizzati", 16f)
        if (events.length() == 0) text("Nessun evento riconosciuto. Non significa che il match fosse privo di azioni.", 16f)
        var previousTurn = ""
        for (i in 0 until events.length()) {
            val e = events.optJSONObject(i) ?: continue
            val turn = if (e.isNull("turn")) "?" else e.optInt("turn").toString()
            if (turn != previousTurn) { text("Turno $turn", 20f); previousTurn = turn }
            val seconds = e.optLong("timestamp_ms") / 1000
            val time = String.format(Locale.ROOT, "%02d:%02d", seconds / 60, seconds % 60)
            val label = when (e.optString("type")) {
                "SWITCH_IN" -> "↓ SWITCH IN"
                "SWITCH_OUT" -> "↑ SWITCH OUT"
                "FAINT" -> "✕ KO"
                else -> e.optString("type")
            }
            VgcUi.event(this,root,e.optString("type"),e.optLong("timestamp_ms"),e.optString("evidence"),e.optBoolean("review_required",true)) {
                AlertDialog.Builder(this).setTitle("Evento da verificare")
                    .setMessage("Turno: $turn (${e.optString("turn_source")})\n${e.optString("evidence")}")
                    .setPositiveButton("Chiudi", null).show()
            }
        }
    }

    private fun enqueueAnalysis() {
        if (RecordingService.running || RecordingService.starting) {
            Toast.makeText(this,"Termina prima la registrazione",Toast.LENGTH_SHORT).show(); return
        }
        val request = OneTimeWorkRequest.Builder(AnalysisWorker::class.java)
            .setInputData(workDataOf(AnalysisWorker.MATCH to name)).build()
        manager.enqueueUniqueWork(AnalysisWorker.workName(name), ExistingWorkPolicy.KEEP, request)
        text("Analisi richiesta", 16f)
    }
    private fun text(value: String, size: Float) {
        VgcUi.add(this,root,VgcUi.label(this,value,size,size<16),4)
    }
    private fun button(value: String, action: () -> Unit) {
        VgcUi.add(this,root,VgcUi.button(this,value,primary=value=="Analizza video" || value=="Replay / correggi eventi",danger=value=="Annulla analisi",action=action))
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != 91 || resultCode != RESULT_OK) return
        val uri = data?.data ?: return
        val success = runCatching {
            val source = AnalysisWorker.reportFile(this, name)
            source.inputStream().use { input ->
                requireNotNull(contentResolver.openOutputStream(uri)).use { output -> input.copyTo(output) }
            }
        }.isSuccess
        Toast.makeText(this, if (success) "JSON esportato" else "Esportazione non riuscita", Toast.LENGTH_SHORT).show()
    }
}
