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
    private var eventFilter = EventFilter()
    private var traceEnabled=false
    private var analystMetadata=JSONObject()
    private var analystIncludeTrace=false
    private val observer = Observer<List<WorkInfo>> { list ->
        info = list?.firstOrNull { !it.state.isFinished } ?: list?.lastOrNull()
        render()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        eventFilter = EventFilterUi.restore(savedInstanceState)
        traceEnabled=savedInstanceState?.getBoolean("traceEnabled",false)?:false
        analystMetadata=runCatching{JSONObject(savedInstanceState?.getString("analystMetadata")?:"{}")}.getOrDefault(JSONObject())
        analystIncludeTrace=savedInstanceState?.getBoolean("analystIncludeTrace",false)?:false
        name = intent.getStringExtra("match") ?: ""
        if (!AnalysisWorker.validName(name)) { finish(); return }
        manager = WorkManager.getInstance(this)
        render()
        live = manager.getWorkInfosForUniqueWorkLiveData(AnalysisWorker.workName(name))
        live.observeForever(observer)
    }

    override fun onSaveInstanceState(outState:Bundle) {
        EventFilterUi.save(outState,eventFilter);outState.putBoolean("traceEnabled",traceEnabled)
        outState.putString("analystMetadata",analystMetadata.toString());outState.putBoolean("analystIncludeTrace",analystIncludeTrace);super.onSaveInstanceState(outState)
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
        val hasVideo=File(File(filesDir,"matches"),name).isFile
        if(!hasVideo)text("Video rimosso: registro conservato. Rianalisi e replay video non disponibili.",14f)
        if(hasVideo)VgcUi.add(this,root,CheckBox(this).apply{
            text="Salva diagnostica OCR (opzionale, max 2 MB; può includere testo privato)"
            isChecked=traceEnabled
            setOnCheckedChangeListener{_,checked->traceEnabled=checked}
        })
        if(hasVideo)button(if (file.isFile) "Rianalizza (sostituisce il report)" else "Analizza video") {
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
        text("Parser del registro: "+report.optString("parser_revision","precedente / ignoto"),13f)
        text("Diagnostica: "+if(report.optBoolean("ocr_trace_requested")&&AnalysisWorker.traceFile(this,name).isFile) "presente (verifica associazione in export)" else "assente; abilita prima della rianalisi",13f)
        if(hasVideo)button("Replay / correggi eventi") {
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
        button("Esporta JSON Analyst (senza video)") { analystExportDialog(report) }
        val traceFile=AnalysisWorker.traceFile(this,name)
        if(report.optBoolean("ocr_trace_requested")&&traceFile.isFile)button("Esporta diagnostica OCR"){
            AlertDialog.Builder(this).setTitle("Esportare testo OCR grezzo?")
                .setMessage("Può contenere notifiche, nomi o altro testo privato. Verifica prima di condividere. Non è un dataset di training.")
                .setNegativeButton("Annulla",null).setPositiveButton("Esporta"){_,_->
                    startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).apply{
                        addCategory(Intent.CATEGORY_OPENABLE);type="application/json";putExtra(Intent.EXTRA_TITLE,traceFile.name)
                    },95)
                }.show()
        }
        if(report.optBoolean("ocr_trace_requested")&&traceFile.isFile)button("Esporta registro + diagnostica (ZIP)"){
            AlertDialog.Builder(this).setTitle("Esportare coppia diagnostica?")
                .setMessage("Solo JSON e testo OCR, senza video. Il testo può contenere informazioni private: verifica prima di condividere.")
                .setNegativeButton("Annulla",null).setPositiveButton("Esporta"){_,_->
                    startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).apply{
                        addCategory(Intent.CATEGORY_OPENABLE);type="application/zip";putExtra(Intent.EXTRA_TITLE,name.removeSuffix(".mp4")+".diagnostics.zip")
                    },96)
                }.show()
        }
        if(traceFile.isFile)button("Elimina diagnostica OCR"){
            AlertDialog.Builder(this).setMessage("Eliminare solo il testo diagnostico? Video e registro restano.")
                .setNegativeButton("Annulla",null).setPositiveButton("Elimina"){_,_->android.util.AtomicFile(traceFile).delete();render()}.show()
        }
        if(hasVideo)button("Esporta pacchetto PC (ZIP)") {
            if(RecordingService.running||RecordingService.starting){Toast.makeText(this,"Termina la registrazione",Toast.LENGTH_SHORT).show();return@button}
            startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).apply{
                addCategory(Intent.CATEGORY_OPENABLE);type="application/zip";putExtra(Intent.EXTRA_TITLE,name.removeSuffix(".mp4")+".zip")
            },94)
        }
        text("${events.length()} eventi candidati · ${report.optInt("frames_processed")} frame analizzati", 16f)
        button("Filtra eventi") { EventFilterUi.show(this,events,eventFilter) { eventFilter=it;render() } }
        if(eventFilter!=EventFilter())button("Azzera filtri"){eventFilter=EventFilter();render()}
        val visible=EventFilterUi.rows(events).filter{EventFilterUi.matches(eventFilter,it.second)}
        text(EventFilterUi.summary(eventFilter)+" · "+visible.size+"/"+events.length()+" eventi",14f)
        if (events.length() == 0) text("Nessun evento riconosciuto. Non significa che il match fosse privo di azioni.", 16f)
        else if(visible.isEmpty())text("Nessun evento corrisponde ai filtri.",16f)
        var previousTurn = ""
        for ((_,e) in visible) {
            val turn = EventFilterUi.turn(e)?.toString() ?: "?"
            if (turn != previousTurn) { text(if(turn=="?")"Turno non riconosciuto" else "Turno $turn", 20f); previousTurn = turn }
            VgcUi.event(this,root,e.optString("type"),e.optLong("timestamp_ms"),e.optString("evidence"),e.optBoolean("review_required",true)) {
                AlertDialog.Builder(this).setTitle("Evento da verificare")
                    .setMessage("Turno: $turn (${e.optString("turn_source")})\n${e.optString("evidence")}")
                    .setPositiveButton("Chiudi", null).show()
            }
        }
    }

    private fun analystExportDialog(report:JSONObject){
        val form=VgcUi.column(this)
        fun field(title:String,key:String):EditText{
            form.addView(VgcUi.label(this,title))
            return EditText(this).apply{
                isSingleLine=true
                setText(if(analystMetadata.isNull(key))"" else analystMetadata.optString(key))
                filters=arrayOf(android.text.InputFilter.LengthFilter(80))
                form.addView(this)
            }
        }
        val reg=field("Regolamento (se verificato)","regulation")
        val patch=field("Versione del gioco (se verificata)","game_version")
        form.addView(VgcUi.label(this,"Esito verificato"))
        val choices=listOf("unknown","win","loss","draw")
        val outcome=Spinner(this).apply{
            adapter=ArrayAdapter(this@AnalysisActivity,android.R.layout.simple_spinner_dropdown_item,listOf("Ignoto","Vittoria","Sconfitta","Pareggio"))
            setSelection(choices.indexOf(analystMetadata.optString("result")).coerceAtLeast(0));form.addView(this)
        }
        val trace=CheckBox(this).apply{
            text="Includi diagnostica OCR (può contenere testo privato)"
            isChecked=false
            isEnabled=report.optBoolean("ocr_trace_requested")&&AnalysisWorker.traceFile(this@AnalysisActivity,name).isFile
            form.addView(this)
        }
        AlertDialog.Builder(this).setTitle("Export Analyst")
            .setMessage("Inserisci solo informazioni verificate; lascia vuoti i dati sconosciuti. Include registro e scenari di danno, non il video. Non certifica la qualità per il training.")
            .setView(ScrollView(this).apply{addView(form)})
            .setNegativeButton("Annulla",null).setPositiveButton("Esporta"){_,_->
                fun value(s:String):Any=s.trim().ifBlank{""}.let{if(it.isEmpty())JSONObject.NULL else it}
                analystMetadata=JSONObject().put("source","user_declared").put("regulation",value(reg.text.toString()))
                    .put("game_version",value(patch.text.toString())).put("result",if(outcome.selectedItemPosition==0)JSONObject.NULL else choices[outcome.selectedItemPosition])
                analystIncludeTrace=trace.isChecked
                startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).apply{
                    addCategory(Intent.CATEGORY_OPENABLE);type="application/json";putExtra(Intent.EXTRA_TITLE,name.removeSuffix(".mp4")+".analyst.json")
                },97)
            }.show()
    }

    private fun enqueueAnalysis() {
        if (RecordingService.running || RecordingService.starting) {
            Toast.makeText(this,"Termina prima la registrazione",Toast.LENGTH_SHORT).show(); return
        }
        val request = OneTimeWorkRequest.Builder(AnalysisWorker::class.java)
            .setInputData(workDataOf(AnalysisWorker.MATCH to name,AnalysisWorker.TRACE to traceEnabled)).build()
        traceEnabled=false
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
        if(requestCode==97&&resultCode==RESULT_OK){
            val uri=data?.data?:return
            val app=applicationContext
            val match=name
            val meta=JSONObject(analystMetadata.toString())
            val include=analystIncludeTrace
            analystIncludeTrace=false
            Thread{
                val outcome=runCatching{
                    require(WorkManager.getInstance(app).getWorkInfosForUniqueWork(AnalysisWorker.workName(match)).get().all{it.state.isFinished}){"Analisi in corso"}
                    val raw=AnalystExport.build(app,match,include,meta)
                    requireNotNull(app.contentResolver.openOutputStream(uri)).use{it.write(raw)}
                }
                android.os.Handler(android.os.Looper.getMainLooper()).post{
                    Toast.makeText(app,if(outcome.isSuccess)"Export Analyst salvato" else "Esportazione fallita: "+(outcome.exceptionOrNull()?.message?:"errore"),Toast.LENGTH_LONG).show()
                }
            }.start()
            return
        }
        if(requestCode==96&&resultCode==RESULT_OK){
            val uri=data?.data?:return
            val app=applicationContext
            val match=name
            Thread{
                val outcome=runCatching{
                    val rf=AnalysisWorker.reportFile(app,match)
                    val tf=AnalysisWorker.traceFile(app,match)
                    require(rf.length() in 1L..8_000_000L&&tf.length() in 1L..OcrTrace.MAX_BYTES.toLong())
                    val reportRaw=rf.readBytes();val traceRaw=tf.readBytes()
                    require(reportRaw.size<=8_000_000&&traceRaw.size<=OcrTrace.MAX_BYTES)
                    val report=JSONObject(reportRaw.toString(Charsets.UTF_8));val trace=JSONObject(traceRaw.toString(Charsets.UTF_8))
                    require(report.getString("match_id")==match.removeSuffix(".mp4")&&
                        trace.getString("match_id")==report.getString("match_id")&&report.getBoolean("ocr_trace_requested")&&
                        trace.getString("analysis_id")==report.getString("analysis_id")&&trace.getLong("duration_ms")==report.getLong("duration_ms")){
                        "Diagnostica non associata al registro attuale"
                    }
                    java.util.zip.ZipOutputStream(requireNotNull(app.contentResolver.openOutputStream(uri))).use{zip->
                        val files=JSONObject()
                        for((filename,raw) in listOf("report.json" to reportRaw,"trace.ocr.json" to traceRaw)){
                            val sha=java.security.MessageDigest.getInstance("SHA-256").digest(raw)
                                .joinToString(""){String.format(Locale.ROOT,"%02x",it.toInt() and 255)}
                            files.put(filename,JSONObject().put("size",raw.size).put("sha256",sha))
                            zip.putNextEntry(java.util.zip.ZipEntry(filename));zip.write(raw);zip.closeEntry()
                        }
                        val manifest=JSONObject().put("schema_version",1).put("kind","vgc_diagnostic_bundle")
                            .put("match_id",report.getString("match_id")).put("analysis_id",report.getString("analysis_id")).put("files",files)
                        zip.putNextEntry(java.util.zip.ZipEntry("manifest.json"))
                        zip.write(manifest.toString().toByteArray(Charsets.UTF_8));zip.closeEntry()
                    }
                }
                android.os.Handler(android.os.Looper.getMainLooper()).post{
                    Toast.makeText(app,if(outcome.isSuccess)"Coppia diagnostica esportata" else "Esportazione fallita: "+(outcome.exceptionOrNull()?.message?:"errore"),Toast.LENGTH_LONG).show()
                }
            }.start()
            return
        }
        if(requestCode==95&&resultCode==RESULT_OK){
            val uri=data?.data?:return
            val app=applicationContext
            val match=name
            Thread{
                val outcome=runCatching{
                    val file=AnalysisWorker.traceFile(app,match)
                    val rf=AnalysisWorker.reportFile(app,match)
                    require(file.length() in 1L..OcrTrace.MAX_BYTES.toLong()&&rf.length() in 1L..8_000_000L)
                    val raw=file.readBytes();require(raw.size<=OcrTrace.MAX_BYTES)
                    val trace=JSONObject(raw.toString(Charsets.UTF_8))
                    val report=JSONObject(rf.readText())
                    require(trace.getString("match_id")==match.removeSuffix(".mp4")&&
                        report.getBoolean("ocr_trace_requested")&&trace.getString("analysis_id")==report.getString("analysis_id")){"Diagnostica non associata al registro attuale"}
                    requireNotNull(app.contentResolver.openOutputStream(uri)).use{it.write(raw)}
                }
                android.os.Handler(android.os.Looper.getMainLooper()).post{
                    Toast.makeText(app,if(outcome.isSuccess)"Diagnostica esportata" else "Esportazione fallita: "+(outcome.exceptionOrNull()?.message?:"errore"),Toast.LENGTH_LONG).show()
                }
            }.start()
            return
        }
        if(requestCode==94&&resultCode==RESULT_OK){
            val uri=data?.data?:return
            val app=applicationContext
            val match=name
            Thread {
                val outcome=runCatching {
                    requireNotNull(app.contentResolver.openOutputStream(uri)).use{MatchBundle.write(app,match,it)}
                }
                android.os.Handler(android.os.Looper.getMainLooper()).post{
                    Toast.makeText(app,if(outcome.isSuccess)"Pacchetto esportato: verifica sul PC" else "Esportazione fallita: "+(outcome.exceptionOrNull()?.message?:"errore"),Toast.LENGTH_LONG).show()
                }
            }.start()
            return
        }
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
