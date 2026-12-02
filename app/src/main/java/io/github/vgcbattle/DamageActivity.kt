package io.github.vgcbattle

import android.app.Activity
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
        return JSONObject().put("attacker",mon(field("pokemon"))).put("defender",mon(field("target")))
            .put("move",field("move")).put("crit",false).put("field",JSONObject().put("gameType","Doubles"))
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
