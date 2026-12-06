package io.github.vgcbattle

import android.content.Context
import org.json.JSONObject
import org.json.JSONArray
import java.io.File
import java.security.MessageDigest
import java.util.Locale

/** JSON-only snapshot. No video, no training labels, no source modification. */
object AnalystExport {
    private const val LIMIT=8_000_000L
    private fun read(file:File,max:Long):ByteArray {
        require(file.isFile&&file.length() in 1L..max){"File mancante o troppo grande"}
        return file.readBytes().also{require(it.size.toLong() in 1L..max)}
    }
    private fun document(raw:ByteArray):JSONObject {
        val hash=MessageDigest.getInstance("SHA-256").digest(raw).joinToString(""){String.format(Locale.ROOT,"%02x",it.toInt() and 255)}
        return JSONObject().put("encoding","utf-8").put("size",raw.size).put("sha256",hash)
            .put("json_text",raw.toString(Charsets.UTF_8))
    }
    fun build(context:Context,name:String,includeTrace:Boolean,metadata:JSONObject):ByteArray{
        require(AnalysisWorker.validName(name))
        val id=name.removeSuffix(".mp4")
        val raw=read(AnalysisWorker.reportFile(context,name),LIMIT)
        val report=JSONObject(raw.toString(Charsets.UTF_8))
        require(report.getString("match_id")==id&&report.getString("platform")=="Pokemon Champions")
        require(report.getInt("schema_version") in 1..2&&report.getLong("duration_ms") in 1L..3_600_000L)
        val events=report.getJSONArray("events")
        val docs=JSONObject().put("report",document(raw))
        val damage=DamageActivity.scenarioFile(context,name)
        if(damage.exists()){
            val bytes=read(damage,LIMIT)
            JSONArray(bytes.toString(Charsets.UTF_8))
            docs.put("damage",document(bytes))
        }
        if(includeTrace){
            val bytes=read(AnalysisWorker.traceFile(context,name),OcrTrace.MAX_BYTES.toLong())
            val trace=JSONObject(bytes.toString(Charsets.UTF_8))
            require(report.optBoolean("ocr_trace_requested")&&trace.getString("match_id")==id&&
                trace.getString("analysis_id")==report.getString("analysis_id")&&trace.getLong("duration_ms")==report.getLong("duration_ms")&&
                trace.getLong("sample_interval_ms")==report.getLong("sample_interval_ms")){"Diagnostica non associata al registro"}
            docs.put("ocr_trace",document(bytes))
        }
        return JSONObject().put("schema_version",1).put("kind","vgc_analyst_export")
            .put("match_id",id).put("platform","Pokemon Champions")
            .put("analysis_id",if(report.isNull("analysis_id"))JSONObject.NULL else report.getString("analysis_id"))
            .put("duration_ms",report.getLong("duration_ms"))
            .put("metadata",metadata).put("documents",docs)
            .put("training_eligible",false).put("contains_video",false)
            .toString().toByteArray(Charsets.UTF_8).also{require(it.size<=40_000_000){"Export troppo grande"}}
    }
}
