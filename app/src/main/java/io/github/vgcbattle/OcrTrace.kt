package io.github.vgcbattle
import org.json.JSONArray
import org.json.JSONObject

/** Optional bounded diagnostic, never a training label. */
class OcrTrace {
    companion object { const val MAX_BYTES=2_000_000 }
    private val frames=JSONArray()
    private var bytes=0
    private var omitted=0
    private var clippedFrames=0
    fun add(time:Long,lines:List<String>?){
        if(omitted>0){omitted++;return}
        val unique=lines?.filter{it.isNotBlank()}?.distinct().orEmpty()
        val clipped=unique.size>80||unique.any{it.length>240}
        val row=JSONObject().put("timestamp_ms",time).put("decoded",lines!=null)
            .put("lines",JSONArray(unique.take(80).map{it.take(240)})).put("clipped",clipped)
        val size=row.toString().toByteArray(Charsets.UTF_8).size+1
        if(bytes+size>MAX_BYTES-4096){omitted++;return}
        frames.put(row);bytes+=size
        if(clipped)clippedFrames++
    }
    fun encode(match:String,id:String,duration:Long,step:Long):ByteArray =
        JSONObject().put("schema_version",1).put("kind","vgc_ocr_trace").put("match_id",match)
            .put("analysis_id",id).put("duration_ms",duration).put("sample_interval_ms",step)
            .put("frames",frames).put("truncated",omitted>0||clippedFrames>0)
            .put("omitted_frames",omitted).put("clipped_frames",clippedFrames)
            .toString().toByteArray(Charsets.UTF_8).also{require(it.size<=MAX_BYTES)}
}
