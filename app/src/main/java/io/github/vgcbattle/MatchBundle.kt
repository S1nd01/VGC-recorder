package io.github.vgcbattle

import android.content.Context
import org.json.JSONObject
import org.json.JSONArray
import java.io.File
import java.io.OutputStream
import java.security.MessageDigest
import java.util.Locale
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

/** Stream a portable snapshot; never delete originals or send data over the network. */
object MatchBundle {
    private const val LIMIT=8_000_000L
    private fun hex(bytes:ByteArray)=bytes.joinToString(""){String.format(Locale.ROOT,"%02x",it.toInt() and 255)}
    fun write(context:Context,name:String,destination:OutputStream){
        require(AnalysisWorker.validName(name))
        val video=File(File(context.filesDir,"matches"),name)
        val reportFile=AnalysisWorker.reportFile(context,name)
        val damageFile=DamageActivity.scenarioFile(context,name)
        require(video.isFile&&video.length() in 1L..4_000_000_000L){"Video mancante o troppo grande"}
        require(reportFile.isFile&&reportFile.length() in 1L..LIMIT){"Analizza prima il video"}
        val report=reportFile.readBytes()
        val id=name.removeSuffix(".mp4")
        require(JSONObject(report.toString(Charsets.UTF_8)).getString("match_id")==id){"Registro non associato al video"}
        val damage=if(damageFile.isFile){
            require(damageFile.length() in 1L..LIMIT){"Scenari troppo grandi"}
            damageFile.readBytes().also{JSONArray(it.toString(Charsets.UTF_8))}
        }else null
        val entries=JSONObject()
        ZipOutputStream(destination).use{zip->
            zip.setLevel(0)
            fun entry(label:String,input:java.io.InputStream,limit:Long){
                val hash=MessageDigest.getInstance("SHA-256");var size=0L
                zip.putNextEntry(ZipEntry(label))
                input.use{stream->
                    val buffer=ByteArray(64*1024)
                    while(true){
                        val n=stream.read(buffer);if(n<0)break
                        size+=n;require(size<=limit){"File troppo grande"}
                        hash.update(buffer,0,n);zip.write(buffer,0,n)
                    }
                }
                zip.closeEntry();require(size>0)
                entries.put(label,JSONObject().put("size",size).put("sha256",hex(hash.digest())))
            }
            entry("video.mp4",video.inputStream(),4_000_000_000L)
            entry("report.json",report.inputStream(),LIMIT)
            if(damage!=null)entry("damage.json",damage.inputStream(),LIMIT)
            val manifest=JSONObject().put("schema_version",1).put("kind","vgc_match_bundle").put("match_id",id).put("files",entries)
            zip.putNextEntry(ZipEntry("manifest.json"))
            zip.write(manifest.toString().toByteArray(Charsets.UTF_8));zip.closeEntry()
        }
    }
}
