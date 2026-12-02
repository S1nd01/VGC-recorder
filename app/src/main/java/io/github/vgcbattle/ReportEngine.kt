package io.github.vgcbattle

data class ReportEvent(val timestampMs: Long, val turn: Int?, val type: String,
    val pokemon: String = "", val move: String = "", val target: String = "",
    val side: String = "", val reviewed: Boolean = false, val hp: Int? = null, val species: String = "", val targetSpecies: String = "", val hpCurrent: Int? = null, val hpMax: Int? = null)
data class SavedDamage(val event: ReportEvent, val attacker: String, val defender: String,
    val move: String, val min: Int, val max: Int, val koChance: Double?,
    val compatible: Boolean?, val engine: String, val currentHp: Int?)
data class DamageReview(val scenario: SavedDamage, val link: String)
data class TurnReview(val turn: Int, val ownFaints: Int, val opponentFaints: Int,
    val unknownFaints: Int, val switchIns: Int, val switchOuts: Int, val moves: Int)
data class BattleSummary(val total: Int, val reviewed: Int, val unknownTurn: Int,
    val ownFaints: Int, val opponentFaints: Int, val unknownFaints: Int,
    val switchIns: Int, val switchOuts: Int, val moves: Int, val turns: List<TurnReview>,
    val scenarios: List<DamageReview>, val prompts: List<String>)

object ReportEngine {
    fun summarize(events: List<ReportEvent>, scenarios: List<SavedDamage>): BattleSummary {
        val known = events.filter { it.reviewed }
        fun count(list: List<ReportEvent>, type: String, side: String? = null) =
            list.count { it.type == type && (side == null || it.side == side) }
        fun unknownFaints(list: List<ReportEvent>) =
            list.count { it.type == "FAINT" && it.side !in setOf("own","opponent") }
        val turns = known.filter { (it.turn ?: 0) > 0 }.groupBy { it.turn!! }.toSortedMap().map { (turn, group) ->
            TurnReview(turn,count(group,"FAINT","own"),count(group,"FAINT","opponent"),
                unknownFaints(group),count(group,"SWITCH_IN"),count(group,"SWITCH_OUT"),count(group,"MOVE"))
        }
        // Match the exact event snapshot, disregarding only its review flag.
        val linked = scenarios.map { s ->
            val candidates = events.filter { it.type == "MOVE" &&
                it.copy(reviewed=false) == s.event.copy(reviewed=false) }
            DamageReview(s,when {
                candidates.isEmpty() -> "stale"
                candidates.size != 1 -> "ambiguous"
                !candidates.single().reviewed -> "unreviewed"
                else -> "reviewed"
            })
        }
        val prompts = mutableListOf<String>()
        if (events.isEmpty()) prompts += "Registro vuoto: non dedurre l'assenza di azioni."
        if (known.size < events.size) prompts += "Verificare gli eventi OCR prima di interpretare i conteggi."
        if (events.any { (it.turn ?: 0) <= 0 }) prompts += "Assegnare i turni mancanti quando il video lo consente."
        if (unknownFaints(known)>0) prompts += "Indicare il lato dei KO non attribuiti."
        for (t in turns.filter { it.ownFaints+it.opponentFaints+it.unknownFaints>0 })
            prompts += "Turno " + t.turn + ": rivedere il posizionamento e il contesto dei KO; non implica un errore."
        if (known.any { it.type=="MOVE" } && linked.none { it.link=="reviewed" })
            prompts += "Aggiungere scenari di danno per mosse confermate, con ipotesi esplicite."
        if (linked.any { it.link=="stale" || it.link=="ambiguous" })
            prompts += "Ricalcolare gli scenari non più associabili in modo univoco al replay."
        if (linked.any { it.link=="reviewed" && it.scenario.compatible==false })
            prompts += "Verificare ipotesi, HP e condizioni degli scenari incompatibili; non concludere che vi sia un errore di gioco."
        return BattleSummary(events.size,known.size,events.count { (it.turn ?: 0)<=0 },
            count(known,"FAINT","own"),count(known,"FAINT","opponent"),unknownFaints(known),
            count(known,"SWITCH_IN"),count(known,"SWITCH_OUT"),count(known,"MOVE"),turns,linked,prompts)
    }
}
