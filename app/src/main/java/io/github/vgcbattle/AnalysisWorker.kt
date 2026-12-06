package io.github.vgcbattle

import android.content.Context
import android.media.MediaMetadataRetriever
import android.util.AtomicFile
import androidx.work.Worker
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import com.google.android.gms.tasks.Tasks
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.latin.TextRecognizerOptions
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.util.concurrent.TimeUnit

class AnalysisWorker(context: Context, params: WorkerParameters) : Worker(context, params) {
    companion object {
        const val MATCH = "match"
        const val STEP_MS = 1000L
        const val TRACE = "ocr_trace"
        fun traceFile(context:Context,name:String):File {
            require(validName(name))
            return File(File(context.filesDir,"ocr-diagnostics").apply{mkdirs()},name.removeSuffix(".mp4")+".ocr.json")
        }
        fun validName(name: String) = name.matches(Regex("""match-[A-Za-z0-9_-]+\.mp4"""))
        fun workName(name: String) = "analysis:$name"
        fun reportFile(context: Context, name: String): File {
            require(validName(name))
            return File(File(context.filesDir, "reports").apply { mkdirs() }, name.removeSuffix(".mp4") + ".json")
        }
    }

    override fun doWork(): Result {
        val name = inputData.getString(MATCH) ?: return Result.failure()
        if (!validName(name)) return Result.failure()
        val source = File(File(applicationContext.filesDir, "matches"), name)
        if (!source.isFile) return Result.failure(workDataOf("error" to "Video non disponibile"))
        val retriever = MediaMetadataRetriever()
        val recognizer = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS)
        try {
            retriever.setDataSource(source.absolutePath)
            val duration = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull() ?: 0L
            require(duration > 0)
            require(duration <= 60 * 60 * 1000L) { "Video oltre 60 minuti non supportato" }
            val parser = BattleParser()
            val analysisId=java.util.UUID.randomUUID().toString()
            val trace=if(inputData.getBoolean(TRACE,false))OcrTrace() else null
            val events = JSONArray()
            var frames = 0
            var missed = 0
            var time = 0L
            while (time < duration) {
                if (isStopped || !source.isFile) return Result.failure()
                val bitmap = retriever.getFrameAtTime(time * 1000, MediaMetadataRetriever.OPTION_CLOSEST)
                if (bitmap == null) {missed++;trace?.add(time,null)} else {
                    val task = recognizer.process(InputImage.fromBitmap(bitmap, 0))
                    try {
                        val recognized = Tasks.await(task, 30, TimeUnit.SECONDS)
                        val rawLines = recognized.textBlocks.flatMap { block ->
                            block.lines.map { it.text } + listOf(block.text.replace('\n', ' '))
                        }
                        val hud = if(bitmap.width>bitmap.height) RecognitionRules.hud(
                            recognized.textBlocks.flatMap { it.lines }.mapNotNull { l ->
                                val box=l.boundingBox ?: return@mapNotNull null
                                HudText(l.text,box.exactCenterX()/bitmap.width.toDouble(),
                                    box.exactCenterY()/bitmap.height.toDouble(),box.width()/bitmap.width.toDouble(),box.height()/bitmap.height.toDouble())
                            }) else emptyList()
                        trace?.add(time,rawLines)
                        val lines=rawLines+hud.map { it.evidence }
                        parser.ingest(time, lines).forEach { e ->
                            events.put(JSONObject().apply {
                                put("event_uid",java.util.UUID.randomUUID().toString())
                                put("event_source","ocr")
                                put("timestamp_ms", e.timestampMs)
                                put("turn", e.turn ?: JSONObject.NULL)
                                put("type", e.type.name)
                                put("pokemon", e.pokemon ?: JSONObject.NULL)
                                put("species",JSONObject.NULL)
                                put("target",JSONObject.NULL)
                                put("target_species",JSONObject.NULL)
                                put("move", e.move ?: JSONObject.NULL)
                                put("hp_percent", e.hp ?: JSONObject.NULL)
                                put("hp_current", e.hpCurrent ?: JSONObject.NULL)
                                put("hp_max", e.hpMax ?: JSONObject.NULL)
                                put("side", e.side ?: JSONObject.NULL)
                                put("hp_source", if(e.type==EventType.HP_OBSERVATION) "ocr_candidate" else JSONObject.NULL)
                                put("evidence", e.evidence)
                                put("turn_source", e.turnSource)
                                put("review_required", e.reviewRequired)
                            })
                        }
                        frames++
                    } finally {
                        // Do not recycle while ML Kit is still reading the bitmap.
                        if (task.isComplete) bitmap.recycle()
                        else task.addOnCompleteListener { bitmap.recycle() }
                    }
                }
                time += STEP_MS
                if ((frames + missed) % 5 == 0) setProgressAsync(workDataOf("percent" to (time * 100 / duration).toInt().coerceAtMost(99)))
            }
            check(frames > 0) { "Nessun fotogramma decodificato" }
            if (isStopped || !source.isFile) return Result.failure()
            val report = JSONObject().apply {
                put("schema_version", 2)
                put("analysis_id",analysisId)
                put("ocr_trace_requested",trace!=null)
                put("parser_revision","3.0.0-alpha1.1")
                put("match_id", name.removeSuffix(".mp4"))
                put("platform", "Pokemon Champions")
                put("duration_ms", duration)
                put("sample_interval_ms", STEP_MS)
                put("frames_processed", frames)
                put("frames_missing", missed)
                put("status", "needs_review")
                put("events", events)
            }
            if(trace!=null){
                val ta=AtomicFile(traceFile(applicationContext,name))
                val stream=ta.startWrite()
                try {stream.write(trace.encode(name.removeSuffix(".mp4"),analysisId,duration,STEP_MS));ta.finishWrite(stream)}
                catch(e:Exception){ta.failWrite(stream);throw e}
            }
            val atomic = AtomicFile(reportFile(applicationContext, name))
            val output = atomic.startWrite()
            try {
                output.write(report.toString(2).toByteArray(Charsets.UTF_8))
                atomic.finishWrite(output)
            } catch (e: Exception) {
                atomic.failWrite(output)
                throw e
            }
            if (!source.isFile) { atomic.delete();AtomicFile(traceFile(applicationContext,name)).delete();return Result.failure() }
            if(trace==null)AtomicFile(traceFile(applicationContext,name)).delete()
            return Result.success(workDataOf("events" to events.length()))
        } catch (e: Exception) {
            return Result.failure(workDataOf("error" to (e.message ?: "Analisi non riuscita").take(500)))
        } finally {
            runCatching { recognizer.close() }
            runCatching { retriever.release() }
        }
    }
}
