package io.github.vgcbattle
import android.content.Context
import org.json.JSONObject
import java.io.File
import java.security.MessageDigest
import java.util.Locale

object RetentionReceipt {
    private fun hash(file:File):String {
        val digest=MessageDigest.getInstance("SHA-256")
        file.inputStream().use{input->
            val buffer=ByteArray(65536)
            while(true){val n=input.read(buffer);if(n<0)break;digest.update(buffer,0,n)}
        }
        return digest.digest().joinToString(""){String.format(Locale.ROOT,"%02x",it.toInt() and 255)}
    }
    fun verify(context:Context,name:String,raw:ByteArray){
        require(raw.size in 1..65536&&AnalysisWorker.validName(name))
        val receipt=JSONObject(raw.toString(Charsets.UTF_8))
        require(receipt.getInt("schema_version")==1&&receipt.getString("kind")=="vgc_retention_receipt")
        require(receipt.getString("match_id")==name.removeSuffix(".mp4"))
        require(receipt.opt("review_confirmed")==true&&receipt.opt("backup_verified")==true)
        val files=receipt.getJSONObject("files")
        val expected=mutableMapOf("video.mp4" to File(File(context.filesDir,"matches"),name),
            "report.json" to AnalysisWorker.reportFile(context,name))
        val damage=DamageActivity.scenarioFile(context,name)
        if(damage.exists())expected["damage.json"]=damage
        require(files.keys().asSequence().toSet()==expected.keys){"File locali modificati"}
        for((key,file) in expected){
            val info=files.getJSONObject(key)
            require(file.isFile&&file.length()==info.getLong("size")&&hash(file)==info.getString("sha256")){"Checksum diverso: "+key}
        }
    }
}
