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
    private var prepared = false
    private var pendingSeek = 0
    private var filter = EventFilter()
    private lateinit var filterButton: Button
    private val events get() = report.getJSONArray("events")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        filter=EventFilterUi.restore(savedInstanceState)
        pendingSeek=savedInstanceState?.getInt("pendingSeek")?:0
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
        val filterRow=LinearLayout(this).apply{orientation=LinearLayout.HORIZONTAL}
        root.addView(filterRow)
        filterButton=VgcUi.button(this,"Filtra eventi"){EventFilterUi.show(this,events,filter){filter=it;render()}}
        filterRow.addView(filterButton,LinearLayout.LayoutParams(0,-2,1f))
        addButton(filterRow,"Azzera"){filter=EventFilter();render()}
        timeline = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        root.addView(ScrollView(this).apply { addView(timeline) }, LinearLayout.LayoutParams(-1, 0, 1f))
        render()
    }
    override fun onSaveInstanceState(outState:Bundle){
        EventFilterUi.save(outState,filter)
        outState.putInt("pendingSeek",if(prepared)video.currentPosition else pendingSeek)
        super.onSaveInstanceState(outState)
    }
    private fun key(e:JSONObject)=EventFilterUi.turn(e)?.toString()?:"UNKNOWN"
    private fun move(delta:Int){
        // Navigate only turns with recorded events; unknown is a separate group.
        val rows=EventFilterUi.rows(events)
        val groups=EventFilter.turns(rows.map{EventFilterUi.turn(it.second)}).map{it.first}
            .filter{it!="ALL"&&rows.any{row->key(row.second)==it}}
        if(groups.isEmpty())return
        val current=groups.indexOf(filter.turn)
        val index=if(current<0){if(delta>0)0 else groups.lastIndex}else (current+delta).coerceIn(0,groups.lastIndex)
        filter=filter.copy(turn=groups[index]);render()
        rows.firstOrNull{key(it.second)==filter.turn}?.let{seek(it.second)}
    }
    private fun seek(e: JSONObject) {
        pendingSeek = e.optLong("timestamp_ms").coerceIn(0, Int.MAX_VALUE.toLong()).toInt()
        if (prepared) video.seekTo(pendingSeek)
    }
    private fun render() {
        timeline.removeAllViews()
        val rows=EventFilterUi.rows(events)
        val visible=rows.filter{EventFilterUi.matches(filter,it.second)}
        filterButton.text="Filtra ("+visible.size+"/"+rows.size+")"
        VgcUi.add(this,timeline,VgcUi.label(this,EventFilterUi.summary(filter),18f))
        if(filter.turn!="ALL"&&filter.turn!="UNKNOWN"){
            val active=mutableMapOf<String,MutableSet<String>>()
            // Partial reviewed state before the first event of the selected known turn.
            for((_,e) in rows){
                if(key(e)==filter.turn)break
                if(e.optBoolean("review_required",true))continue
                val side=e.optString("side");val mon=e.optString("pokemon","")
                if(side !in listOf("own","opponent")||mon.isBlank()||mon=="null")continue
                val set=active.getOrPut(side){mutableSetOf()}
                when(e.optString("type")){"SWITCH_IN"->set.add(mon);"SWITCH_OUT","FAINT"->set.remove(mon)}
            }
            VgcUi.card(this,timeline).addView(VgcUi.label(this,"Attivi noti prima del turno: tuoi "+active["own"].orEmpty().joinToString().ifBlank{"?"}+" / avversari "+active["opponent"].orEmpty().joinToString().ifBlank{"?"},13f,true))
        }
        if(visible.isEmpty())VgcUi.add(this,timeline,VgcUi.label(this,"Nessun evento corrisponde ai filtri.",15f,true))
        var previousTurn=""
        for((i,e) in visible){
            val current=key(e)
            if(current!=previousTurn){
                VgcUi.add(this,timeline,VgcUi.label(this,if(current=="UNKNOWN")"Turno non riconosciuto" else "Turno "+current,16f))
                previousTurn=current
            }
            val type=e.optString("type")
            val label=when(type){"SWITCH_IN"->"↓";"SWITCH_OUT"->"↑";"FAINT"->"✕ KO";else->type}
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
        val context=old.optJSONObject("competitive_context")
        fun contextValue(key:String)=if(context==null||context.isNull(key))"" else context.optString(key)
        val item=field("Strumento osservato del Pokémon (se noto)",contextValue("item_observed"))
        val ability=field("Abilità osservata del Pokémon (se nota)",contextValue("ability_observed"))
        val speed=field("Velocità effettiva esatta (solo se verificata)",contextValue("effective_speed"))
        val fieldState=field("Condizioni del campo osservate",contextValue("field_state"))
        val notes=field("Evidenza delle informazioni competitive",contextValue("evidence"))
        val dialog = AlertDialog.Builder(this).setTitle("Evento verificato manualmente").setView(ScrollView(this).apply { addView(form) }).setNegativeButton("Annulla",null).setPositiveButton("Salva",null).create()
        dialog.setOnShowListener { dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
            val t = turn.text.toString().trim(); val h = hp.text.toString().trim(); val ts = time.text.toString().toLongOrNull()
            val ratio=hpRatio.text.toString().trim(); val reading=RecognitionRules.hp(ratio)
            if(ratio.isNotEmpty() && reading?.maximum==null) { Toast.makeText(this,"HP assoluti non validi",Toast.LENGTH_SHORT).show(); return@setOnClickListener }
            if(reading!=null && h.isNotEmpty() && h.toIntOrNull()!=reading.percent) { Toast.makeText(this,"HP % e assoluti non coerenti",Toast.LENGTH_SHORT).show(); return@setOnClickListener }
            if (ts == null || ts < 0 || ts >= report.optLong("duration_ms",Long.MAX_VALUE) || (t.isNotEmpty() && (t.toIntOrNull() ?: 0) <= 0) || (h.isNotEmpty() && (h.toIntOrNull() ?: -1) !in 0..100)) {
                Toast.makeText(this,"Controlla turno, tempo e HP",Toast.LENGTH_SHORT).show(); return@setOnClickListener
            }
            val itemText=item.text.toString().trim();val abilityText=ability.text.toString().trim()
            val speedText=speed.text.toString().trim();val fieldText=fieldState.text.toString().trim()
            val evidence=notes.text.toString().trim()
            val hasContext=listOf(itemText,abilityText,speedText,fieldText).any{it.isNotEmpty()}
            val exactSpeed=speedText.toIntOrNull()
            if((speedText.isNotEmpty()&&(exactSpeed==null||exactSpeed<=0))||
                listOf(itemText,abilityText).any{it.length>100}||fieldText.length>500||evidence.length>2000||
                (hasContext&&evidence.isEmpty())){
                Toast.makeText(this,"Controlla i dati competitivi e inserisci la loro evidenza",Toast.LENGTH_LONG).show();return@setOnClickListener
            }
            val e = JSONObject(old.toString()).apply {
                if(hasContext)put("competitive_context",JSONObject().put("source","user_declared")
                    .put("item_observed",if(itemText.isEmpty())JSONObject.NULL else itemText)
                    .put("ability_observed",if(abilityText.isEmpty())JSONObject.NULL else abilityText)
                    .put("effective_speed",exactSpeed?:JSONObject.NULL)
                    .put("field_state",if(fieldText.isEmpty())JSONObject.NULL else fieldText)
                    .put("evidence",evidence))
                else remove("competitive_context")
                if(isNull("event_uid"))put("event_uid",java.util.UUID.randomUUID().toString())
                if(index==null)put("event_source","manual")
                else if(isNull("event_source"))put("event_source","legacy_unknown")
                if(index!=null&&isNull("original_event")){
                    val origin=JSONObject(old.toString())
                    origin.remove("original_event")
                    put("original_event",origin)
                }
                put("review_source","manual")
                put("hp_source",if(h.isNotEmpty()||reading!=null)"manual" else JSONObject.NULL)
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
                    if(e.isNull("event_uid"))e.put("event_uid",java.util.UUID.randomUUID().toString())
                    if(e.isNull("event_source"))e.put("event_source","legacy_unknown")
                    if(e.isNull("original_event"))e.put("original_event",JSONObject(e.toString()))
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
        val deleted=if(index!=null&&replacement==null)events.getJSONObject(index) else null
        return saveEvents(list,deleted)
    }
    private fun saveEvents(list: List<JSONObject>,deleted:JSONObject?=null):Boolean {
        val next = JSONObject(report.toString()).put("events",JSONArray(list.sortedBy { it.optLong("timestamp_ms") }))
        val atomic = AtomicFile(AnalysisWorker.reportFile(this,name))
        return try {
            if(deleted!=null){
                val tombstones=next.optJSONArray("deleted_events")?:JSONArray().also{next.put("deleted_events",it)}
                val snapshot=JSONObject(deleted.toString())
                if(snapshot.isNull("event_uid"))snapshot.put("event_uid",java.util.UUID.randomUUID().toString())
                tombstones.put(JSONObject().put("source","manual_delete").put("event",snapshot))
            }
            val bytes=next.toString(2).toByteArray(Charsets.UTF_8)
            require(bytes.size<=8_000_000){"Registro troppo grande"}
            val output = atomic.startWrite()
            try { output.write(bytes); atomic.finishWrite(output) } catch(e: Exception) { atomic.failWrite(output); throw e }
            report = next; render(); true
        } catch(e: Exception) { Toast.makeText(this,"Salvataggio non riuscito",Toast.LENGTH_LONG).show(); false }
    }
    private fun addButton(parent: LinearLayout, label: String, action: () -> Unit) { val btn=VgcUi.button(this,label,action=action); if(parent.orientation==LinearLayout.HORIZONTAL) parent.addView(btn,LinearLayout.LayoutParams(0,-2,1f).apply{setMargins(0,VgcUi.dp(this@ReplayActivity,6),VgcUi.dp(this@ReplayActivity,4),VgcUi.dp(this@ReplayActivity,6))}) else VgcUi.add(this,parent,btn) }
    override fun onDestroy() { if (::video.isInitialized) video.stopPlayback(); super.onDestroy() }
}
