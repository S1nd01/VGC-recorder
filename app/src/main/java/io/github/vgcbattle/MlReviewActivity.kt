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
    private var neural:NeuralPolicy?=null
    private lateinit var neuralStatus:TextView
    private lateinit var status:TextView
    private lateinit var result:TextView
    private lateinit var match:String
    private var batchText:String?=null
    private var batchReportHash:String?=null
    override fun onCreate(savedInstanceState:Bundle?) {
        super.onCreate(savedInstanceState)
        match=intent.getStringExtra("match")?:""
        if(!AnalysisWorker.validName(match)||(RecordingService.running || RecordingService.starting)||!AnalysisWorker.reportFile(this,match).isFile) {finish();return}
        val root=VgcUi.column(this)
        VgcUi.install(this,ScrollView(this).apply{addView(root);setFillViewport(true)})
        VgcUi.add(this,root,VgcUi.label(this,"ML Coach · revisione post-partita",24f))
        VgcUi.add(this,root,VgcUi.label(this,"Solo post-partita. Nessun modello preaddestrato incluso. Le frequenze descrivono scelte osservate, non probabilità di vittoria.",14f,true))
        status=VgcUi.label(this,"Modello non caricato")
        VgcUi.add(this,root,status)
        VgcUi.add(this,root,VgcUi.button(this,"Importa modello o pacchetto JSON") {
            startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT).apply{type="application/json";addCategory(Intent.CATEGORY_OPENABLE)},51)
        })
        VgcUi.add(this,root,VgcUi.button(this,"Rimuovi modello locale") {
            android.util.AtomicFile(modelFile()).delete();counts=null;status.text="Modello non caricato";result.text="";batchText=null;batchReportHash=null
        })
        neuralStatus=VgcUi.label(this,"Rete neurale non caricata")
        VgcUi.add(this,root,neuralStatus)
        VgcUi.add(this,root,VgcUi.button(this,"Importa pacchetto neurale") {
            startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT).apply{type="application/json";addCategory(Intent.CATEGORY_OPENABLE)},54)
        })
        VgcUi.add(this,root,VgcUi.button(this,"Rimuovi rete neurale locale") {
            android.util.AtomicFile(neuralFile()).delete();neural=null
            neuralStatus.text="Rete neurale non caricata";result.text=""
        })
        VgcUi.add(this,root,VgcUi.label(this,"Revisione automatica delle decisioni annotate (statistica)",18f))
        VgcUi.add(this,root,VgcUi.label(this,"Importa un pacchetto generato sul PC per lo stesso match. Non ricostruisce le azioni legali dal video.",14f,true))
        VgcUi.add(this,root,VgcUi.button(this,"Importa pacchetto di revisione") {
            if(counts==null){status.text="Importa prima un modello.";return@button}
            if(RecordingService.running||RecordingService.starting)return@button
            startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT).apply{type="application/json";addCategory(Intent.CATEGORY_OPENABLE)},52)
        })
        VgcUi.add(this,root,VgcUi.button(this,"Esporta confronto TXT") {
            if(batchText==null){status.text="Nessun confronto batch disponibile.";return@button}
            if(!reportUnchanged()){status.text="Registro modificato: rigenera il confronto.";batchText=null;batchReportHash=null;return@button}
            startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).apply{type="text/plain";addCategory(Intent.CATEGORY_OPENABLE);putExtra(Intent.EXTRA_TITLE,match.removeSuffix(".mp4")+"-ml-review.txt")},53)
        })
        VgcUi.add(this,root,VgcUi.label(this,"Oppure confronta manualmente una decisione",18f))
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
            if((RecordingService.running || RecordingService.starting)){result.text="Termina la registrazione.";return@button}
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
        VgcUi.add(this,root,VgcUi.button(this,"Confronta con rete neurale") {
            if(RecordingService.running||RecordingService.starting)return@button
            val model=neural
            if(model==null||!confirmed.isChecked){result.text="Importa il pacchetto neurale e verifica i dati.";return@button}
            result.text=runCatching {
                val ranking=model.rank(reg.text.toString(),version.text.toString(),species.text.toString(),
                    listOf(opp1.text.toString(),opp2.text.toString()),requireNotNull(hp.text.toString().toIntOrNull()),
                    legal.text.toString().lines().filter{it.isNotBlank()})
                ranking.joinToString("\n"){it.action+" · "+String.format(Locale.ROOT,"%.1f%%",it.probability*100)}+
                    "\nProbabilità di imitazione, non di vittoria. Nessuna legalità dedotta dal gioco."
            }.getOrElse{"Dati non validi: "+(it.message?:"controlla i campi")}
        })
        VgcUi.add(this,root,result)
        if(neuralFile().isFile)runCatching{
            require(neuralFile().length()<=12_000_000)
            neural=NeuralPackage.parse(neuralFile().readBytes())
            neuralStatus.text="Rete neurale locale caricata (sperimentale)"
        }.onFailure{neuralStatus.text="Pacchetto neurale locale non valido"}
        if(modelFile().isFile) runCatching { require(modelFile().length()<=8_000_000);loadModel(modelFile().readBytes()) }.onFailure { status.text="Modello locale non valido; importane uno nuovo." }
    }
    private fun neuralFile()=java.io.File(filesDir,"neural-package.json")
    private fun modelFile()=java.io.File(filesDir,"policy-model.json")
    override fun onResume(){super.onResume();if((RecordingService.running || RecordingService.starting))finish()}
    override fun onActivityResult(requestCode:Int,resultCode:Int,data:Intent?){
        super.onActivityResult(requestCode,resultCode,data)
        if(resultCode!=RESULT_OK||RecordingService.running||RecordingService.starting)return
        val uri=data?.data?:return
        if(requestCode==54){
            try{
                val raw=readBounded(uri,12_000_000)
                val validated=NeuralPackage.parse(raw)
                val atomic=android.util.AtomicFile(neuralFile())
                val out=atomic.startWrite()
                try{out.write(raw);atomic.finishWrite(out)}catch(e:Exception){atomic.failWrite(out);throw e}
                neural=validated;result.text=""
                neuralStatus.text="Rete neurale importata · checksum verificato, provenienza non certificata"
            }catch(e:Exception){neuralStatus.text="Importazione rifiutata, modello precedente invariato: "+(e.message?:"pacchetto non valido")}
            return
        }
        if(requestCode==53){
            val text=batchText?:return
            if(!reportUnchanged()){status.text="Registro modificato: rigenera il confronto.";batchText=null;batchReportHash=null;return}
            runCatching { requireNotNull(contentResolver.openOutputStream(uri)).use{it.write(text.toByteArray(Charsets.UTF_8))} }
                .onSuccess{status.text="Confronto esportato"}.onFailure{status.text="Esportazione non riuscita"}
            return
        }
        if(requestCode==52){
            batchText=null
            result.text=""
            try {
                val raw=readBounded(uri,2_000_000)
                val reportFile=AnalysisWorker.reportFile(this,match)
                require(reportFile.length()<=8_000_000)
                val report=reportFile.readBytes()
                val rows=BatchReviewPack.parse(raw,report,match)
                android.app.AlertDialog.Builder(this).setTitle("Conferma revisione post-partita")
                    .setMessage("Confermi che il pacchetto riguarda esattamente questo game e il tuo lato, con stati pre-azione e azioni legali verificati? La corrispondenza del registro non dimostra l'autenticità delle annotazioni.")
                    .setNegativeButton("Annulla",null).setPositiveButton("Analizza"){_,_->
                        if(!RecordingService.running&&!RecordingService.starting){
                            result.text=runCatching {
                                require(reportFile.length()<=8_000_000&&BatchReviewPack.hash(reportFile.readBytes())==BatchReviewPack.hash(report)){"Registro modificato: rigenera il pacchetto"}
                                val model=requireNotNull(counts){"Modello non caricato"}
                                val comparisons=BatchReviewEngine.review(model,rows,minimum)
                                val text=buildString {
                                    append("Revisione ML post-partita · ").append(match).append("\n")
                                    append("Decisioni confrontabili: ").append(comparisons.count{it.ranking!=null}).append("/").append(comparisons.size).append("\n")
                                    append("Frequenze osservate, non probabilità di vittoria. Possibile sovrapposizione con il training.\n")
                                    for(c in comparisons){
                                        append("\nT").append(c.decision.turn).append(" · slot ").append(c.decision.slot).append(" · ").append(c.decision.species).append("\n")
                                        append("Scelta osservata: ").append(c.decision.chosen).append("\n")
                                        val r=c.ranking
                                        if(r==null)append("Evidenza insufficiente\n")
                                        else {
                                            append("Supporto: ").append(r.support).append(" · livello ").append(r.level+1).append("\n")
                                            for(a in r.actions.take(3))append(a.action).append(" · ").append(String.format(Locale.ROOT,"%.1f%%",a.frequency*100)).append("\n")
                                        }
                                    }
                                }
                                batchText=text;batchReportHash=BatchReviewPack.hash(report);text
                            }.getOrElse{"Revisione rifiutata: "+(it.message?:"dati non validi")}
                        }
                    }.show()
            } catch(e:Exception){result.text="Pacchetto rifiutato: "+(e.message?:"dati non validi")}
            return
        }
        if(requestCode!=51)return
        batchText=null
        result.text=""
        try {
            val imported=readBounded(uri,12_000_000)
            val bytes=unwrapModel(imported)
            val validated=parseModel(bytes)
            val atomic=android.util.AtomicFile(modelFile())
            val out=atomic.startWrite()
            try { out.write(bytes);atomic.finishWrite(out) } catch(e:Exception) { atomic.failWrite(out);throw e }
            activateModel(validated)
        } catch(e:Exception){status.text="Importazione non riuscita; modello precedente invariato: "+(e.message?:"formato non valido")}
    }
    private fun readBounded(uri:android.net.Uri,limit:Int):ByteArray=
        requireNotNull(contentResolver.openInputStream(uri)).use{stream->
            val out=java.io.ByteArrayOutputStream();val buffer=ByteArray(8192)
            while(true){val n=stream.read(buffer);if(n<0)break;require(out.size()+n<=limit){"File troppo grande"};out.write(buffer,0,n)}
            out.toByteArray()
        }
    private fun unwrapModel(raw:ByteArray):ByteArray{
        val obj=JSONObject(raw.toString(Charsets.UTF_8))
        if(obj.optString("kind")!="vgc_model_package")return raw
        require(obj.getInt("schema_version")==1)
        val bytes=android.util.Base64.decode(obj.getString("model_base64"),android.util.Base64.DEFAULT)
        require(bytes.size in 1..8_000_000&&BatchReviewPack.hash(bytes)==obj.getString("sha256")){"Checksum modello diverso"}
        return bytes
    }
    private data class LoadedModel(val counts:Map<String,Map<String,Int>>,val minimum:Int,val rows:Int)
    private fun reportUnchanged():Boolean = runCatching {
        val file=AnalysisWorker.reportFile(this,match)
        batchReportHash!=null&&file.isFile&&file.length()<=8_000_000&&BatchReviewPack.hash(file.readBytes())==batchReportHash
    }.getOrDefault(false)
    private fun loadModel(bytes:ByteArray)=activateModel(parseModel(bytes))
    private fun parseModel(bytes:ByteArray):LoadedModel{
            require(bytes.size<=8_000_000)
            val model=JSONObject(bytes.toString(Charsets.UTF_8))
            require(model.getInt("schema_version")==1&&model.getString("kind")=="champions_empirical_policy")
            val trainingRows=model.getInt("training_rows");require(trainingRows>0)
            val support=model.getInt("min_support");require(support>=5)
            val obj=model.getJSONObject("counts")
            val parsed=mutableMapOf<String,Map<String,Int>>()
            obj.keys().forEach { key ->
                val row=obj.getJSONObject(key);val values=mutableMapOf<String,Int>()
                row.keys().forEach { a -> val n=row.getInt(a);require(n>0&&PolicyModel.action(a)==a);values[a]=n }
                parsed[key]=values
            }
            require(parsed.isNotEmpty())
            PolicyModel.validateCounts(parsed,trainingRows)
            return LoadedModel(parsed,support,trainingRows)
    }
    private fun activateModel(model:LoadedModel){
        counts=model.counts;minimum=model.minimum
        status.text="Modello importato · "+model.rows+" esempi dichiarati. Provenienza non certificata dall'app."
    }
}
