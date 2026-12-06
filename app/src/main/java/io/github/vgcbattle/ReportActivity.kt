package io.github.vgcbattle

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.widget.*
import org.json.JSONArray
import org.json.JSONObject
import java.util.Locale

class ReportActivity : Activity() {
    private lateinit var match: String
    private lateinit var root: LinearLayout
    private var exportText: String? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        match = intent.getStringExtra("match") ?: ""
        if (!AnalysisWorker.validName(match)) { finish(); return }
        render()
    }
    override fun onResume() { super.onResume(); if (::match.isInitialized && AnalysisWorker.validName(match)) render() }

    private fun value(o: JSONObject, key: String): String =
        if (o.isNull(key)) "" else o.optString(key)
    private fun event(o: JSONObject) = ReportEvent(
        o.optLong("timestamp_ms",-1), o.optInt("turn",0).takeIf { it>0 },
        value(o,"type"),value(o,"pokemon"),value(o,"move"),value(o,"target"),value(o,"side"),
        !o.optBoolean("review_required",true), o.optInt("hp_percent",-1).takeIf { it in 0..100 },
        value(o,"species"),value(o,"target_species"),o.optInt("hp_current",-1).takeIf{it>=0},o.optInt("hp_max",-1).takeIf{it>0})
    private fun damage(o: JSONObject): SavedDamage {
        val scenario=o.getJSONObject("scenario")
        val result=o.getJSONObject("result")
        require(result.optInt("generation",-1)==0 && result.optBoolean("conditional",false))
        val lo=result.getInt("min"); val hi=result.getInt("max")
        require(lo>=0 && hi>=lo)
        val chance=result.optDouble("oneHitKOChancePercent",Double.NaN).takeIf { it.isFinite() && it in 0.0..100.0 }
        return SavedDamage(event(o.getJSONObject("event")),scenario.getJSONObject("attacker").getString("name"),
            scenario.getJSONObject("defender").getString("name"),scenario.getString("move"),
            lo,hi,chance,result.optJSONObject("observed")?.let { if(it.has("compatible") && !it.isNull("compatible")) it.getBoolean("compatible") else null },
            result.getString("engine"),result.optInt("defenderCurrentHP",-1).takeIf { it>0 })
    }
    private fun render() {
        exportText=null
        root=VgcUi.column(this)
        VgcUi.install(this, ScrollView(this).apply { addView(root); setFillViewport(true) })
        line("Battle Report · v2.0.0-alpha8.1",24f)
        line(match,16f)
        val report=runCatching { JSONObject(AnalysisWorker.reportFile(this,match).readText()) }.getOrElse {
            line("Registro non disponibile o illeggibile. Avvia l'analisi dal match."); return
        }
        val events=runCatching {
            val a=report.getJSONArray("events")
            (0 until a.length()).map { event(a.getJSONObject(it)) }
        }.getOrElse { line("Eventi illeggibili."); return }
        val scenarioFile=DamageActivity.scenarioFile(this,match)
        var invalid=0
        val scenarios=if(scenarioFile.isFile) runCatching {
            val rows=JSONArray(scenarioFile.readText())
            (0 until rows.length()).mapNotNull { i ->
                runCatching { damage(rows.getJSONObject(i)) }.getOrElse { invalid++;null }
            }
        }.getOrElse { invalid++; emptyList() } else emptyList()
        val s=ReportEngine.summarize(events,scenarios)
        val out=StringBuilder()
        var sectionCard: LinearLayout? = null
        fun section(title:String) { line(title,20f); sectionCard=VgcUi.card(this,root);out.append("\n").append(title).append("\n") }
        fun row(text:String) { (sectionCard ?: root).addView(VgcUi.label(this,text,14f));out.append(text).append("\n") }
        out.append("VGC-recorder v2.0.0-alpha8.1 — ").append(match).append("\n")
        section("Qualità del registro")
        row("Eventi confermati: %d/%d; da verificare: %d".format(s.reviewed,s.total,s.total-s.reviewed))
        row("Eventi con turno ignoto: "+s.unknownTurn)
        row("Frame OCR elaborati: %d; mancanti: %d".format(report.optInt("frames_processed"),report.optInt("frames_missing")))
        row("I conteggi riguardano il registro, non garantiscono copertura completa del match.")
        section("Statistiche confermate")
        row("KO avversari osservati: %d · KO propri: %d · lato ignoto: %d".format(s.opponentFaints,s.ownFaints,s.unknownFaints))
        row("Switch in: %d · switch out: %d · mosse: %d".format(s.switchIns,s.switchOuts,s.moves))
        row("Switch in/out sono eventi separati, non numero di sostituzioni. Esito match non dedotto dai KO.")
        section("Turni da rivedere")
        if(s.turns.isEmpty()) row("Nessun turno confermato.")
        s.turns.forEach { t ->
            val mark=if(t.ownFaints+t.opponentFaints+t.unknownFaints>0) " · KO" else ""
            row("T%d%s: KO propri %d, avversari %d, ignoti %d; in/out %d/%d; mosse %d".format(t.turn,mark,t.ownFaints,t.opponentFaints,t.unknownFaints,t.switchIns,t.switchOuts,t.moves))
        }
        section("Scenari di danno")
        if(invalid>0) row("Dati scenari illeggibili/non supportati: "+invalid+" (esclusi).")
        if(s.scenarios.isEmpty()) row("Nessuno scenario disponibile. Apri una mossa dal replay.")
        s.scenarios.forEach { r ->
            val d=r.scenario
            val label=when(r.link) { "reviewed"->"evento confermato";"unreviewed"->"evento da verificare";"ambiguous"->"associazione ambigua";else->"evento modificato o assente" }
            row("T%s · %s → %s · %s: %s".format(d.event.turn ?: "?",d.attacker,d.defender,d.move,label))
            if(r.link=="stale" || r.link=="ambiguous") row("Scenario storico escluso dalla revisione corrente.")
            else {
                val chance=d.koChance?.let { String.format(Locale.ROOT,"%.2f%%",it) } ?: "n.d."
                val compat=when(d.compatible) { true->"compatibile";false->"incompatibile";null->"HP osservati non inseriti" }
                row("Range ipotetico %d–%d HP; KO condizionato al colpo: %s (HP scenario %s); %s.".format(d.min,d.max,chance,d.currentHp ?: "?",compat))
                row("Motore "+d.engine+". Set e campo inseriti manualmente, non identificati dal video.")
            }
        }
        section("Spunti di revisione")
        if(s.prompts.isEmpty()) row("Nessuna segnalazione dalle regole attuali; non è una valutazione strategica completa.")
        s.prompts.forEach { row("• "+it) }
        row("Non vengono attribuite cause dei KO, errori strategici o probabilità di vittoria automaticamente.")
        section("Coach post-partita · regole esperte")
        val coaching=CoachEngine.review(events,s.scenarios)
        row("Suggerimenti condizionali, non un modello ML addestrato. Solo eventi confermati con turno noto.")
        if(coaching.isEmpty()) row("Evidenza insufficiente per suggerimenti tattici specifici.")
        coaching.forEach { tip ->
            row("T"+tip.turn+" · "+tip.title)
            row("Evidenza: "+tip.evidence)
            row("Da valutare: "+tip.question)
        }
        exportText=out.toString()
        button("Confronto ML (modello locale)") { startActivity(Intent(this,MlReviewActivity::class.java).putExtra("match",match)) }
        if(java.io.File(java.io.File(filesDir,"matches"),match).isFile)button("Apri replay") { startActivity(Intent(this,ReplayActivity::class.java).putExtra("match",match)) }
        button("Esporta report TXT") {
            startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
                addCategory(Intent.CATEGORY_OPENABLE);type="text/plain"
                putExtra(Intent.EXTRA_TITLE,match.removeSuffix(".mp4")+"-review.txt")
            },92)
        }
    }
    private fun line(value:String,size:Float=16f) { VgcUi.add(this,root,VgcUi.label(this,value,size),4) }
    private fun button(value:String,action:()->Unit) { VgcUi.add(this,root,VgcUi.button(this,value,primary=value=="Apri replay",action=action)) }
    override fun onActivityResult(requestCode:Int,resultCode:Int,data:Intent?) {
        super.onActivityResult(requestCode,resultCode,data)
        if(requestCode!=92||resultCode!=RESULT_OK) return
        val uri=data?.data?:return
        val content=exportText?:return
        val ok=runCatching { requireNotNull(contentResolver.openOutputStream(uri)).use { it.write(content.toByteArray(Charsets.UTF_8)) } }.isSuccess
        Toast.makeText(this,if(ok) "Report esportato" else "Esportazione non riuscita",Toast.LENGTH_SHORT).show()
    }
}
