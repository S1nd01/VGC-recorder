package io.github.vgcbattle

import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.os.Bundle
import android.util.AtomicFile
import android.webkit.WebView
import android.webkit.WebViewClient
import android.webkit.WebResourceRequest
import android.widget.*
import org.json.JSONArray
import org.json.JSONObject
import org.json.JSONTokener
import java.io.File

class DamageActivity : Activity() {
    companion object {
        fun scenarioFile(context: Context, name: String): File {
            require(AnalysisWorker.validName(name))
            return File(File(context.filesDir,"damage").apply { mkdirs() },name.removeSuffix(".mp4")+".json")
        }
    }
    private lateinit var web: WebView
    private lateinit var match: String
    private lateinit var event: JSONObject
    private var ready = false
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        match=intent.getStringExtra("match")?:""
        if (!AnalysisWorker.validName(match)) { finish(); return }
        event=runCatching { JSONObject(intent.getStringExtra("event")?:"") }.getOrElse { finish(); return }
        val root=VgcUi.column(this)
        VgcUi.install(this, ScrollView(this).apply { addView(root); setFillViewport(true) })
        fun text(s:String)=VgcUi.label(this,s,if(s.startsWith("Champions Damage")) 22f else 14f).also { VgcUi.add(this,root,it) }
        text("Champions Damage Calculator · scenario ipotetico")
        text("Inserire nomi inglesi, SP (0–32 per stat, totale ≤66), nature, abilità, strumenti, boosts e campo. I valori iniziali NON sono set osservati. HP opzionali in punti assoluti, non percentuali.")
        val input=EditText(this).apply { minLines=10; textSize=13f; setText(template().toString(2)); root.addView(this) }
        VgcUi.add(this,root,VgcUi.button(this,"Configura scenario (modulo)") { scenarioForm(input) })
        val output=text("Caricamento motore locale…")
        val run=VgcUi.button(this,"Calcola e salva scenario",primary=true) {}.apply { isEnabled=false; VgcUi.add(this@DamageActivity,root,this) }
        web=WebView(this).apply {
            settings.javaScriptEnabled=true
            settings.blockNetworkLoads=true
            settings.allowFileAccess=false
            settings.allowContentAccess=false
            webViewClient=object:WebViewClient(){
                override fun shouldOverrideUrlLoading(view:WebView?,request:WebResourceRequest?)=true
                override fun onPageFinished(view:WebView?,url:String?) {
                    evaluateJavascript("typeof ChampionsCalc !== 'undefined'") { v ->
                        ready=v=="true"; run.isEnabled=ready
                        output.text=if(ready) "Motore disponibile; verifica le ipotesi" else "Bundle Smogon non disponibile"
                    }
                }
            }
        }
        // Only packaged JavaScript. No JS bridge, no network, no remote pages.
        val js=runCatching { assets.open("champions.js").bufferedReader().use { it.readText() } }.getOrElse { output.text="Bundle mancante"; return }
        // Inject after the blank page has loaded, rather than relying on file URL access.
        web.webViewClient=object:WebViewClient(){
            override fun shouldOverrideUrlLoading(view:WebView?,request:WebResourceRequest?)=true
            override fun onPageFinished(view:WebView?,url:String?) {
                web.evaluateJavascript(js) {
                    web.evaluateJavascript("typeof ChampionsCalc !== 'undefined'") { v ->
                        ready=v=="true"; run.isEnabled=ready
                        output.text=if(ready) "Motore disponibile; verifica le ipotesi" else "Bundle Smogon non disponibile"
                    }
                }
            }
        }
        root.addView(web,LinearLayout.LayoutParams(1,1))
        web.loadDataWithBaseURL(null,"<html><body></body></html>","text/html","UTF-8",null)
        run.setOnClickListener {
            if(!ready) return@setOnClickListener
            val scenario=runCatching { JSONObject(input.text.toString()) }.getOrElse { output.text="JSON non valido"; return@setOnClickListener }
            run.isEnabled=false
            val code="(function(){try{return JSON.stringify({result:ChampionsCalc.compute(JSON.parse("+JSONObject.quote(scenario.toString())+"))})}catch(e){return JSON.stringify({error:String(e.message||e)})}})()"
            web.evaluateJavascript(code) { raw ->
                run.isEnabled=ready
                try {
                    val result=JSONObject(JSONTokener(raw).nextValue() as String)
                    if(result.has("error")) output.text=result.getString("error") else {
                        val value=result.getJSONObject("result")
                        save(JSONObject().put("event",event).put("scenario",scenario).put("result",value))
                        output.text=value.toString(2)+"\nScenario salvato, non prova del set avversario."
                    }
                } catch(e:Exception) { output.text="Calcolo o salvataggio non riuscito: "+e.message }
            }
        }
    }
    private fun template():JSONObject {
        fun mon(name:String)=JSONObject().put("name",name).put("nature","Serious").put("ability","").put("item","")
            .put("sp",JSONObject().put("hp",0).put("atk",0).put("def",0).put("spa",0).put("spd",0).put("spe",0))
        fun field(k:String)=event.optString(k,"").takeUnless { it=="null" }?:""
        return JSONObject().put("attacker",mon(field("species").ifBlank { field("pokemon") })).put("defender",mon(field("target_species").ifBlank { field("target") }))
            .put("move",field("move")).put("crit",false).put("field",JSONObject().put("gameType","Doubles"))
    }
    private fun scenarioForm(input:EditText) {
        val data=runCatching { JSONObject(input.text.toString()) }.getOrElse { template() }
        val form=VgcUi.column(this)
        fun field(title:String,value:String,numeric:Boolean=false):EditText {
            form.addView(VgcUi.label(this,title,13f))
            return EditText(this).apply { setText(value);isSingleLine=true
                if(numeric) inputType=android.text.InputType.TYPE_CLASS_NUMBER
                form.addView(this) }
        }
        val writers=mutableListOf<()->Unit>()
        fun mon(key:String,title:String) {
            form.addView(VgcUi.label(this,title,20f))
            val p=data.optJSONObject(key) ?: JSONObject().also { data.put(key,it) }
            for((k,label) in listOf("name" to "Specie inglese","nature" to "Natura inglese","ability" to "Abilità inglese","item" to "Strumento inglese (vuoto = nessuno)")) {
                val e=field(label,p.optString(k,""))
                writers.add { p.put(k,e.text.toString().trim()); Unit }
            }
            val sp=p.optJSONObject("sp") ?: JSONObject().also { p.put("sp",it) }
            val fields=listOf("hp","atk","def","spa","spd","spe").map { k -> k to field("SP "+k.uppercase(),sp.optInt(k,0).toString(),true) }
            writers.add {
                val points=fields.map { (k,e) -> k to requireNotNull(e.text.toString().toIntOrNull()) }
                require(points.all{it.second in 0..32}&&points.sumOf{it.second}<=66) { "SP non validi" }
                points.forEach { (k,v)->sp.put(k,v) }
            }
            val hp=field("HP attuali assoluti (vuoto = massimi)",if(p.isNull("curHP")) "" else p.optString("curHP"),true)
            writers.add { val s=hp.text.toString().trim(); if(s.isBlank()) p.remove("curHP") else p.put("curHP",requireNotNull(s.toIntOrNull()).also{require(it>0)}); Unit }
        }
        mon("attacker","Attaccante");mon("defender","Difensore")
        val move=field("Mossa inglese",data.optString("move"))
        val crit=CheckBox(this).apply { text="Colpo critico ipotizzato";isChecked=data.optBoolean("crit");form.addView(this) }
        val before=field("HP osservati prima (assoluti)",if(data.isNull("observedBeforeHP")) "" else data.optString("observedBeforeHP"),true)
        val after=field("HP osservati dopo (assoluti)",if(data.isNull("observedAfterHP")) "" else data.optString("observedAfterHP"),true)
        val dialog=AlertDialog.Builder(this).setTitle("Set e ipotesi").setView(ScrollView(this).apply{addView(form)})
            .setNegativeButton("Annulla",null).setPositiveButton("Applica",null).create()
        dialog.setOnShowListener { dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
            val ok=runCatching {
                writers.forEach { it() };data.put("move",move.text.toString().trim());data.put("crit",crit.isChecked)
                val a=before.text.toString().trim();val b=after.text.toString().trim()
                if(a.isEmpty()&&b.isEmpty()) { data.remove("observedBeforeHP");data.remove("observedAfterHP") }
                else { val x=requireNotNull(a.toIntOrNull());val y=requireNotNull(b.toIntOrNull());require(x>0&&y in 0..x);data.put("observedBeforeHP",x);data.put("observedAfterHP",y) }
                input.setText(data.toString(2))
            }.isSuccess
            if(ok) dialog.dismiss() else Toast.makeText(this,"Controlla SP e HP",Toast.LENGTH_SHORT).show()
        } }
        dialog.show()
    }
    private fun save(entry:JSONObject) {
        val file=scenarioFile(this,match)
        val rows=if(file.isFile) JSONArray(file.readText()) else JSONArray()
        rows.put(entry)
        val atomic=AtomicFile(file); val stream=atomic.startWrite()
        try { stream.write(rows.toString(2).toByteArray(Charsets.UTF_8)); atomic.finishWrite(stream) }
        catch(e:Exception){atomic.failWrite(stream);throw e}
    }
    override fun onDestroy(){ if(::web.isInitialized) web.destroy();super.onDestroy() }
}
