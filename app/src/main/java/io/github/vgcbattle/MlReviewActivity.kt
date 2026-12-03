package io.github.vgcbattle

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.widget.*
import org.json.JSONObject
import java.util.Locale

/** Explicit post-match manual state review, never attached to capture or overlay. */
class MlReviewActivity:Activity() {
    private var counts:Map<String,Map<String,Int>>?=null
    private var minimum=5
    private lateinit var status:TextView
    private lateinit var result:TextView
    override fun onCreate(savedInstanceState:Bundle?) {
        super.onCreate(savedInstanceState)
        val match=intent.getStringExtra("match")?:""
        if(!AnalysisWorker.validName(match)||RecordingService.running||!AnalysisWorker.reportFile(this,match).isFile) {finish();return}
        val root=VgcUi.column(this)
        VgcUi.install(this,ScrollView(this).apply{addView(root);setFillViewport(true)})
        VgcUi.add(this,root,VgcUi.label(this,"ML Coach · revisione manuale",24f))
        VgcUi.add(this,root,VgcUi.label(this,"Solo post-partita. Nessun modello preaddestrato incluso. Le frequenze descrivono scelte osservate, non probabilità di vittoria.",14f,true))
        status=VgcUi.label(this,"Modello non caricato")
        VgcUi.add(this,root,status)
        VgcUi.add(this,root,VgcUi.button(this,"Importa modello JSON") {
            startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT).apply{type="application/json";addCategory(Intent.CATEGORY_OPENABLE)},51)
        })
        VgcUi.add(this,root,VgcUi.button(this,"Rimuovi modello locale") {
            modelFile().delete();counts=null;status.text="Modello non caricato";result.text=""
        })
        fun field(title:String,hint:String):EditText {
            VgcUi.add(this,root,VgcUi.label(this,title,13f))
            return EditText(this).apply{this.hint=hint;isSingleLine=true;VgcUi.add(this@MlReviewActivity,root,this)}
        }
        val reg=field("Regolamento","M-C")
        val version=field("Versione esatta del gioco","1.0")
        val species=field("Specie attiva inglese","Garchomp")
        val opp1=field("Avversario slot 1","Gengar")
        val opp2=field("Avversario slot 2","Incineroar")
        val hp=field("HP percentuali prima della scelta","100").apply{inputType=android.text.InputType.TYPE_CLASS_NUMBER}
        VgcUi.add(this,root,VgcUi.label(this,"Azioni legali verificate (una per riga)",13f))
        val legal=EditText(this).apply{hint="move:Protect\nmove:Earthquake\nswitch:Gengar";minLines=4;VgcUi.add(this@MlReviewActivity,root,this)}
        val confirmed=CheckBox(this).apply{text="Ho verificato stato e azioni dal replay, prima della decisione";VgcUi.add(this@MlReviewActivity,root,this)}
        result=VgcUi.label(this,"")
        VgcUi.add(this,root,VgcUi.button(this,"Confronta scelte",primary=true) {
            if(RecordingService.running){result.text="Termina la registrazione.";return@button}
            val model=counts
            if(model==null||!confirmed.isChecked){result.text="Importa un modello e conferma i dati.";return@button}
            result.text=runCatching {
                val r=PolicyModel.rank(model,reg.text.toString(),version.text.toString(),species.text.toString(),
                    listOf(opp1.text.toString(),opp2.text.toString()),requireNotNull(hp.text.toString().toIntOrNull()),
                    legal.text.toString().lines().filter{it.isNotBlank()}.map{PolicyModel.action(it)}.toSet(),minimum)
                if(r==null)"Evidenza insufficiente nel modello per queste azioni e questa patch."
                else "Supporto: "+r.support+" osservazioni compatibili · livello "+(r.level+1)+" (1 = contesto più specifico)\n"+
                    r.actions.joinToString("\n"){it.action+" · "+String.format(Locale.ROOT,"%.1f%%",it.frequency*100)+" ("+it.count+")"}+
                    "\nFrequenze condizionate alle azioni osservate tra quelle inserite, non raccomandazioni ottimali."
            }.getOrElse{"Dati non validi: "+(it.message?:"controllare i campi")}
        })
        VgcUi.add(this,root,result)
        if(modelFile().isFile) runCatching { loadModel(modelFile().readBytes()) }.onFailure { status.text="Modello locale non valido; importane uno nuovo." }
    }
    private fun modelFile()=java.io.File(filesDir,"policy-model.json")
    override fun onResume(){super.onResume();if(RecordingService.running)finish()}
    override fun onActivityResult(requestCode:Int,resultCode:Int,data:Intent?){
        super.onActivityResult(requestCode,resultCode,data)
        if(requestCode!=51||resultCode!=RESULT_OK)return
        val uri=data?.data?:return
        counts=null
        result.text=""
        try {
            val bytes=requireNotNull(contentResolver.openInputStream(uri)).use{stream->
                val out=java.io.ByteArrayOutputStream();val buffer=ByteArray(8192)
                while(true){val n=stream.read(buffer);if(n<0)break;require(out.size()+n<=8_000_000){"Modello troppo grande"};out.write(buffer,0,n)}
                out.toByteArray()
            }
            loadModel(bytes)
            val atomic=android.util.AtomicFile(modelFile())
            val out=atomic.startWrite()
            try { out.write(bytes);atomic.finishWrite(out) } catch(e:Exception) { atomic.failWrite(out);throw e }
        } catch(e:Exception){status.text="Importazione non riuscita: "+(e.message?:"formato non valido")}
    }
    private fun loadModel(bytes:ByteArray){
            require(bytes.size<=8_000_000)
            val model=JSONObject(bytes.toString(Charsets.UTF_8))
            require(model.getInt("schema_version")==1&&model.getString("kind")=="champions_empirical_policy")
            require(model.getInt("training_rows")>0)
            val support=model.getInt("min_support");require(support>=5)
            val obj=model.getJSONObject("counts")
            val parsed=mutableMapOf<String,Map<String,Int>>()
            obj.keys().forEach { key ->
                val row=obj.getJSONObject(key);val values=mutableMapOf<String,Int>()
                row.keys().forEach { a -> val n=row.getInt(a);require(n>0&&PolicyModel.action(a)==a);values[a]=n }
                parsed[key]=values
            }
            require(parsed.isNotEmpty())
            counts=parsed;minimum=support
            status.text="Modello importato · "+model.getInt("training_rows")+" esempi dichiarati. Provenienza non certificata dall'app."
    }
}
