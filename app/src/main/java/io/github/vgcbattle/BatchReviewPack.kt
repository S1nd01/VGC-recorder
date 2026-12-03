package io.github.vgcbattle

import org.json.JSONObject
import org.json.JSONArray
import java.security.MessageDigest
import java.util.Locale

/** Only accepts a pack tied to the exact current reviewed report; no reconstruction from OCR. */
object BatchReviewPack {
    fun hash(bytes:ByteArray)=MessageDigest.getInstance("SHA-256").digest(bytes).joinToString(""){String.format(Locale.ROOT,"%02x",it.toInt() and 255)}
    private fun strings(a:JSONArray)=(0 until a.length()).map{a.getString(it)}
    fun parse(bytes:ByteArray,reportBytes:ByteArray,match:String):List<ReviewDecision>{
        require(bytes.size<=2_000_000&&reportBytes.size<=8_000_000)
        val pack=JSONObject(bytes.toString(Charsets.UTF_8))
        val report=JSONObject(reportBytes.toString(Charsets.UTF_8))
        val id=match.removeSuffix(".mp4")
        require(pack.getInt("schema_version")==1&&pack.getString("kind")=="champions_review_pack")
        require(report.getInt("schema_version") in 1..2)
        require(report.getString("platform")=="Pokemon Champions"&&report.getString("match_id")==id&&pack.getString("match_id")==id){"Match diverso"}
        require(hash(reportBytes)==pack.getString("report_sha256")){"Registro modificato: rigenera il pacchetto"}
        val duration=report.getLong("duration_ms")
        val events=report.getJSONArray("events")
        val index=mutableMapOf<Triple<Int,String,String>,MutableList<Long>>()
        for(i in 0 until events.length()){
            val e=events.getJSONObject(i)
            if(e.opt("review_required")!=false||e.optString("side")!="own"||e.optString("type")!="MOVE"||e.isNull("species")||e.isNull("move")||e.isNull("turn"))continue
            val key=runCatching{Triple(e.getInt("turn"),PolicyModel.token(e.getString("species")),"move:"+PolicyModel.token(e.getString("move")))}.getOrNull()?:continue
            index.getOrPut(key){mutableListOf()}.add(e.getLong("timestamp_ms"))
        }
        val rows=pack.getJSONArray("rows")
        require(rows.length() in 1..200)
        return (0 until rows.length()).map{i->
            val r=rows.getJSONObject(i)
            require(r.getString("game_id")==pack.getString("game_id"))
            val turn=r.getInt("turn");val species=PolicyModel.token(r.getString("species"));val chosen=PolicyModel.action(r.getString("chosen"))
            val timestamp=r.getLong("event_timestamp_ms")
            require(timestamp in 0 until duration&&index[Triple(turn,species,chosen)]==listOf(timestamp)){"Evento non confermato o ambiguo"}
            ReviewDecision(turn,r.getInt("slot"),species,strings(r.getJSONArray("opponents")),r.getString("regulation"),r.getString("game_version"),
                r.getInt("hp_percent"),strings(r.getJSONArray("legal_actions")),chosen,timestamp)
        }
    }
}
