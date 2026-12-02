package io.github.vgcbattle

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.os.Bundle
import android.util.AtomicFile
import android.widget.*
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

class ReplayActivity : Activity() {
    private lateinit var name: String
    private lateinit var report: JSONObject
    private lateinit var root: LinearLayout
    private lateinit var video: VideoView
    private lateinit var timeline: LinearLayout
    private var cursor = 0
    private var prepared = false
    private var pendingSeek = 0
    private var filter = "ALL"
    private val events get() = report.getJSONArray("events")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        name = intent.getStringExtra("match") ?: ""
        if (!AnalysisWorker.validName(name)) { finish(); return }
        report = runCatching { JSONObject(AnalysisWorker.reportFile(this, name).readText()) }.getOrElse { finish(); return }
        root = VgcUi.column(this)
        VgcUi.install(this, root)
        video = VideoView(this)
        root.addView(video, LinearLayout.LayoutParams(-1, VgcUi.dp(this,180)))
        video.setMediaController(MediaController(this).apply { setAnchorView(video) })
        video.setOnPreparedListener { prepared = true; video.seekTo(pendingSeek) }
        video.setVideoPath(File(File(filesDir, "matches"), name).absolutePath)
        val nav = LinearLayout(this).apply { gravity=android.view.Gravity.CENTER_VERTICAL }
        root.addView(nav)
        addButton(nav, "← Turno") { move(-1) }
        addButton(nav, "Turno →") { move(1) }
        addButton(root, "Aggiungi evento") { edit(null) }
        addButton(root, "Assegna turno per intervallo") { assignTurn() }
        val select = Spinner(this)
        val filters = arrayOf("ALL", "SWITCH", "FAINT", "MOVE", "HP_OBSERVATION")
        val filterLabels = arrayOf("Tutti gli eventi", "Switch", "KO", "Mosse", "HP")
        select.adapter = ArrayAdapter(this, android.R.layout.simple_spinner_dropdown_item, filterLabels)
        root.addView(select)
        timeline = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        root.addView(ScrollView(this).apply { addView(timeline) }, LinearLayout.LayoutParams(-1, 0, 1f))
        select.onItemSelectedListener = object : android.widget.AdapterView.OnItemSelectedListener {
            override fun onNothingSelected(parent: AdapterView<*>?) {}
            override fun onItemSelected(parent: AdapterView<*>?, view: android.view.View?, position: Int, id: Long) { filter = filters[position]; render() }
        }
        render()
    }
    private fun key(e: JSONObject) = if (e.isNull("turn")) "?" else e.optInt("turn").toString()
    private fun turns() = (0 until events.length()).map { key(events.getJSONObject(it)) }.distinct()
    private fun move(delta: Int) {
        cursor = (cursor + delta).coerceIn(0, (turns().size - 1).coerceAtLeast(0))
        render()
        val current = turns().getOrNull(cursor) ?: return
        (0 until events.length()).map { events.getJSONObject(it) }.firstOrNull { key(it) == current }?.let { seek(it) }
    }
    private fun seek(e: JSONObject) {
        pendingSeek = e.optLong("timestamp_ms").coerceIn(0, Int.MAX_VALUE.toLong()).toInt()
        if (prepared) video.seekTo(pendingSeek)
    }
    private fun render() {
        timeline.removeAllViews()
        val t = turns().getOrNull(cursor.coerceAtMost((turns().size-1).coerceAtLeast(0)))
        val active = mutableMapOf<String, MutableSet<String>>()
        // Only reviewed, side-labelled events are used. This is partial known state, not inferred slots.
        for (i in 0 until events.length()) {
            val e = events.getJSONObject(i)
            if (t != null && key(e) == t) break
            if (e.optBoolean("review_required", true)) continue
            val side = e.optString("side")
            val mon = e.optString("pokemon", "")
            if (side !in listOf("own","opponent") || mon.isBlank() || mon == "null") continue
            val set = active.getOrPut(side) { mutableSetOf() }
            when (e.optString("type")) { "SWITCH_IN" -> set.add(mon); "SWITCH_OUT", "FAINT" -> set.remove(mon) }
        }
        VgcUi.add(this,timeline,VgcUi.label(this,if(t=="?") "Turno non riconosciuto" else "Turno ${t ?: "—"}",22f))
        VgcUi.card(this,timeline).addView(VgcUi.label(this,"Attivi noti prima del turno: tuoi ${active["own"].orEmpty().joinToString().ifBlank { "?" }} / avversari ${active["opponent"].orEmpty().joinToString().ifBlank { "?" }}",13f,true))
        for (i in 0 until events.length()) {
            val e = events.getJSONObject(i)
            if (key(e) != t) continue
            val type = e.optString("type")
            if (filter != "ALL" && !type.startsWith(filter)) continue
            val status = if (e.optBoolean("review_required", true)) "?" else "✓"
            val label = when(type) { "SWITCH_IN" -> "↓"; "SWITCH_OUT" -> "↑"; "FAINT" -> "✕ KO"; else -> type }
            val title = listOf("pokemon","move","species").map { if(e.isNull(it)) "" else e.optString(it) }.filter { it.isNotBlank() && it!="null" }.joinToString(" · ").ifBlank { e.optString("evidence",label) }
            val hpText=if(type=="HP_OBSERVATION"&&!e.isNull("hp_percent")) " · "+e.optInt("hp_percent")+"%"+(if(!e.isNull("hp_current")&&!e.isNull("hp_max")) " ("+e.optInt("hp_current")+"/"+e.optInt("hp_max")+")" else "") else ""
            VgcUi.event(this,timeline,type,e.optLong("timestamp_ms"),title+hpText,e.optBoolean("review_required",true)) {
                seek(e)
                AlertDialog.Builder(this).setItems(arrayOf("Vai al video","Correggi / conferma","Elimina evento","Scenario danno")) { _, choice ->
                    when(choice) {
                        3 -> if (e.optString("type") == "MOVE") startActivity(Intent(this, DamageActivity::class.java).putExtra("match",name).putExtra("event",e.toString())) else Toast.makeText(this,"Seleziona una mossa",Toast.LENGTH_SHORT).show()
                        1 -> edit(i)
                        2 -> AlertDialog.Builder(this).setMessage("Eliminare l'evento dal registro?").setNegativeButton("No",null).setPositiveButton("Sì") { _,_ -> change(i,null) }.show()
                    }
                }.show()
            }
        }
    }
    private fun edit(index: Int?) {
        val old = index?.let { events.getJSONObject(it) } ?: JSONObject()
        val form = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        fun field(label: String, value: String): EditText {
            form.addView(TextView(this).apply { text = label })
            return EditText(this).apply { setText(value); isSingleLine = true; form.addView(this) }
        }
        fun value(key: String) = if (old.isNull(key)) "" else old.optString(key)
        val types = EventType.values().map { it.name }
        val type = Spinner(this).apply { adapter = ArrayAdapter(this@ReplayActivity, android.R.layout.simple_spinner_dropdown_item, types); setSelection(types.indexOf(value("type")).coerceAtLeast(0)); form.addView(this) }
        val turn = field("Turno (vuoto se ignoto)",value("turn"))
        val time = field("Timestamp millisecondi",value("timestamp_ms").ifBlank { video.currentPosition.coerceAtLeast(0).toString() })
        val mon = field("Pokémon",value("pokemon"))
        val species = field("Specie inglese (se verificata)",value("species"))
        val move = field("Mossa",value("move"))
        val target = field("Bersaglio (se noto)",value("target"))
        val targetSpecies = field("Specie bersaglio (se verificata)",value("target_species"))
        val hp = field("HP % osservati",value("hp_percent"))
        val hpRatio=field("HP assoluti (es. 155/155)",if(value("hp_current").isNotBlank()&&value("hp_max").isNotBlank()) value("hp_current")+"/"+value("hp_max") else "")
        val sides = listOf("unknown","own","opponent")
        val side = Spinner(this).apply { adapter = ArrayAdapter(this@ReplayActivity,android.R.layout.simple_spinner_dropdown_item,sides); setSelection(sides.indexOf(value("side")).coerceAtLeast(0)); form.addView(this) }
        val dialog = AlertDialog.Builder(this).setTitle("Evento verificato manualmente").setView(ScrollView(this).apply { addView(form) }).setNegativeButton("Annulla",null).setPositiveButton("Salva",null).create()
        dialog.setOnShowListener { dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
            val t = turn.text.toString().trim(); val h = hp.text.toString().trim(); val ts = time.text.toString().toLongOrNull()
            val ratio=hpRatio.text.toString().trim(); val reading=RecognitionRules.hp(ratio)
            if(ratio.isNotEmpty() && reading?.maximum==null) { Toast.makeText(this,"HP assoluti non validi",Toast.LENGTH_SHORT).show(); return@setOnClickListener }
            if(reading!=null && h.isNotEmpty() && h.toIntOrNull()!=reading.percent) { Toast.makeText(this,"HP % e assoluti non coerenti",Toast.LENGTH_SHORT).show(); return@setOnClickListener }
            if (ts == null || ts < 0 || ts >= report.optLong("duration_ms",Long.MAX_VALUE) || (t.isNotEmpty() && (t.toIntOrNull() ?: 0) <= 0) || (h.isNotEmpty() && (h.toIntOrNull() ?: -1) !in 0..100)) {
                Toast.makeText(this,"Controlla turno, tempo e HP",Toast.LENGTH_SHORT).show(); return@setOnClickListener
            }
            val e = JSONObject(old.toString()).apply {
                put("timestamp_ms",ts); put("turn",t.toIntOrNull() ?: JSONObject.NULL)
                put("type",type.selectedItem.toString()); put("pokemon",mon.text.toString().trim().ifBlank { "" })
                put("move",move.text.toString().trim()); put("target",target.text.toString().trim())
                put("species",species.text.toString().trim()); put("target_species",targetSpecies.text.toString().trim())
                put("hp_percent",reading?.percent ?: h.toIntOrNull() ?: JSONObject.NULL); put("hp_current",reading?.current ?: JSONObject.NULL); put("hp_max",reading?.maximum ?: JSONObject.NULL); put("side",side.selectedItem.toString())
                put("turn_source","manual"); put("review_required",false)
                if (index == null) put("evidence","Inserimento manuale")
            }
            if (change(index,e)) dialog.dismiss()
        } }
        dialog.show()
    }
    private fun assignTurn() {
        val form=VgcUi.column(this)
        fun field(title:String, initial:String):EditText {
            form.addView(VgcUi.label(this,title))
            return EditText(this).apply { setText(initial);inputType=android.text.InputType.TYPE_CLASS_NUMBER;form.addView(this) }
        }
        val start=field("Da secondo (incluso)",(video.currentPosition/1000).toString())
        val end=field("A secondo (escluso)","")
        val number=field("Numero turno verificato","")
        val d=AlertDialog.Builder(this).setTitle("Assegna turno agli eventi non ancora confermati")
            .setView(ScrollView(this).apply{addView(form)}).setNegativeButton("Annulla",null).setPositiveButton("Applica",null).create()
        d.setOnShowListener { d.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
            val a=start.text.toString().toLongOrNull();val b=end.text.toString().toLongOrNull();val t=number.text.toString().toIntOrNull()
            if(a==null||b==null||t==null||a<0||b<=a||b>3601||t<=0) {
                Toast.makeText(this,"Intervallo o turno non valido",Toast.LENGTH_SHORT).show();return@setOnClickListener
            }
            val rows=(0 until events.length()).map { JSONObject(events.getJSONObject(it).toString()) }
            var count=0
            rows.forEach { e ->
                if(e.optBoolean("review_required",true)&&e.isNull("turn")&&e.optLong("timestamp_ms") in a*1000 until b*1000) {
                    e.put("turn",t);e.put("turn_source","manual_interval");count++
                }
            }
            if(count==0) { Toast.makeText(this,"Nessun evento idoneo",Toast.LENGTH_SHORT).show();return@setOnClickListener }
            if(saveEvents(rows)) { Toast.makeText(this,"Eventi aggiornati: "+count,Toast.LENGTH_SHORT).show();d.dismiss() }
        } }
        d.show()
    }
    private fun change(index: Int?, replacement: JSONObject?): Boolean {
        val list = (0 until events.length()).filter { it != index }.map { events.getJSONObject(it) }.toMutableList()
        replacement?.let { list.add(it) }
        return saveEvents(list)
    }
    private fun saveEvents(list: List<JSONObject>):Boolean {
        val next = JSONObject(report.toString()).put("events",JSONArray(list.sortedBy { it.optLong("timestamp_ms") }))
        val atomic = AtomicFile(AnalysisWorker.reportFile(this,name))
        return try {
            val output = atomic.startWrite()
            try { output.write(next.toString(2).toByteArray()); atomic.finishWrite(output) } catch(e: Exception) { atomic.failWrite(output); throw e }
            report = next; cursor = cursor.coerceAtMost((turns().size-1).coerceAtLeast(0)); render(); true
        } catch(e: Exception) { Toast.makeText(this,"Salvataggio non riuscito",Toast.LENGTH_LONG).show(); false }
    }
    private fun addButton(parent: LinearLayout, label: String, action: () -> Unit) { val btn=VgcUi.button(this,label,action=action); if(parent.orientation==LinearLayout.HORIZONTAL) parent.addView(btn,LinearLayout.LayoutParams(0,-2,1f).apply{setMargins(0,VgcUi.dp(this@ReplayActivity,6),VgcUi.dp(this@ReplayActivity,4),VgcUi.dp(this@ReplayActivity,6))}) else VgcUi.add(this,parent,btn) }
    override fun onDestroy() { if (::video.isInitialized) video.stopPlayback(); super.onDestroy() }
}
