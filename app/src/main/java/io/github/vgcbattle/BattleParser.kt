package io.github.vgcbattle

import java.util.Locale

enum class EventType { TURN, SWITCH_IN, SWITCH_OUT, FAINT, MOVE, DAMAGE, HEAL, HP_OBSERVATION }

data class BattleEvent(
    val timestampMs: Long,
    val turn: Int?,
    val type: EventType,
    val pokemon: String? = null,
    val move: String? = null,
    val hp: Int? = null,
    val evidence: String,
    val turnSource: String,
    val reviewRequired: Boolean = true,
    val side: String? = null,
    val hpCurrent: Int? = null,
    val hpMax: Int? = null
)

/** Heuristic candidates, not a simulator or a verified Champions message grammar. */
class BattleParser {
    private var turn: Int? = null
    private var lastTimestamp = -1L
    private val lastSeen = mutableMapOf<String, Long>()
    private val options = RegexOption.IGNORE_CASE
    private val marker = Regex("""^(?:turn|turno)\s*[:#]?\s*(\d{1,3})[.!]?$""", options)
    private val name = """([\p{L}\p{N}][\p{L}\p{N} .:'’♀♂-]{0,47}?)"""
    private val patterns = listOf(
        EventType.MOVE to Regex("""^$name\s+(?:used|ha usato|usa)\s+(.{1,65}?)[!.]?$""", options),
        EventType.FAINT to Regex("""^$name\s+(?:fainted|è esausto|è esausta|è andato KO|è andata KO|va KO)[!.]?$""", options),
        EventType.SWITCH_IN to Regex("""^(?:go[!,]?|vai[!,]?|avanti[!,]?)\s+$name[!.]?$""", options),
        EventType.SWITCH_IN to Regex("""^.{1,48}?\s+(?:sent out|manda in campo|ha mandato in campo)\s+$name[!.]?$""", options),
        EventType.SWITCH_OUT to Regex("""^$name[,!]?\s+(?:come back|rientra|torna indietro)[!.]?$""", options),
        EventType.SWITCH_OUT to Regex("""^.{1,48}?\s+(?:withdrew|ha ritirato|ritira)\s+$name[!.]?$""", options),
        EventType.DAMAGE to Regex("""^$name\s+(?:lost\s+HP|lost\s+\d{1,3}%\s+of its health|ha perso PS|ha subito danni)[!.]?$""", options),
        EventType.HEAL to Regex("""^$name\s+(?:restored its HP|recovered HP|ha recuperato PS)[!.]?$""", options),
        EventType.HP_OBSERVATION to Regex("""^$name\s+(\d{1,4}\s*/\s*\d{1,4}|\d{1,3}\s*%)$""", options)
    )

    fun ingest(timestampMs: Long, lines: List<String>): List<BattleEvent> {
        require(timestampMs >= 0 && timestampMs >= lastTimestamp)
        lastTimestamp = timestampMs
        val normalized = lines.map { it.trim().replace(Regex("""\s+"""), " ") }
            .filter { it.isNotBlank() && it.length <= 180 }.distinct()
        val markers = normalized.mapNotNull { marker.matchEntire(it)?.groupValues?.get(1)?.toIntOrNull() }
            .filter { it > 0 }.distinct()
        val observed = markers.singleOrNull()?.takeIf { turn == null || it >= turn!! }
        val events = mutableListOf<BattleEvent>()
        if (observed != null && observed != turn) {
            turn = observed
            lastSeen.clear()
            events += BattleEvent(timestampMs, turn, EventType.TURN,
                evidence = normalized.first { marker.matchEntire(it)?.groupValues?.get(1)?.toIntOrNull() == observed },
                turnSource = "explicit")
        }
        val effectiveTurn = if (markers.size > 1 || (markers.isNotEmpty() && observed == null)) null else turn
        val source = when {
            effectiveTurn == null -> "unknown"
            observed != null -> "explicit"
            else -> "last_seen"
        }
        lastSeen.entries.removeAll { timestampMs - it.value > 2500 }
        normalized.forEach { line ->
            for(candidate in parse(line, timestampMs, effectiveTurn, source)) {
            val key = listOf(candidate.type, candidate.turn, candidate.pokemon?.lowercase(Locale.ROOT),
                candidate.move?.lowercase(Locale.ROOT), candidate.hp,candidate.hpCurrent,candidate.hpMax,candidate.side).joinToString("|")
            val previous = lastSeen.put(key, timestampMs)
            if (previous == null || timestampMs - previous > 2500) events += candidate
            }
        }
        return events
    }

    private fun parse(line: String, time: Long, t: Int?, source: String): List<BattleEvent> {
        for ((type, regex) in patterns) {
            val m = regex.matchEntire(line) ?: continue
            val pokemon = m.groupValues[1].replace(Regex("""^(?:the opposing|opposing|il nemico|l'avversario)\s+""", options), "").trim()
            val hp = if (type == EventType.HP_OBSERVATION) RecognitionRules.hp(m.groupValues[2]) else null
            if (type == EventType.HP_OBSERVATION && (hp == null || RecognitionRules.isSelectionCounter(pokemon,hp))) continue
            val ownEntry = type==EventType.SWITCH_IN && Regex("""^(?:go[!,]?|vai[!,]?|avanti[!,]?)\s+""",options).containsMatchIn(line)
            val side = when {
                m.groupValues[1].trim()!=pokemon -> "opponent"
                ownEntry -> "own"
                else -> null
            }
            // Double send-outs are candidate pairs; preserve nicknames and full OCR evidence.
            val pair = if(type==EventType.SWITCH_IN) pokemon.split(Regex("""\s+and\s+""",options)) else listOf(pokemon)
            val names=if(pair.size==2&&pair.all{it.isNotBlank()}&&pair[0]!=pair[1])pair else listOf(pokemon)
            return names.map { label ->
                BattleEvent(time,t,type,label,if(type==EventType.MOVE) RecognitionRules.normalizeMove(m.groupValues[2]) else null,
                    hp?.percent,line,source,side=side,hpCurrent=hp?.current,hpMax=hp?.maximum)
            }
        }
        return emptyList()
    }
}
