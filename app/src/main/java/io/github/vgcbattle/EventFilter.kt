package io.github.vgcbattle

/** View-only filters; never mutate or renumber the recorded events. */
data class EventFilter(
    val type:String="ALL",
    val turn:String="ALL",
    val review:String="ALL",
    val side:String="ALL"
) {
    fun matches(kind:String,number:Int?,needsReview:Boolean,actorSide:String?):Boolean {
        val typeMatches=when(type){
            "ALL"->true
            "SWITCH"->kind=="SWITCH_IN"||kind=="SWITCH_OUT"
            "HEALTH"->kind in listOf("HP_OBSERVATION","DAMAGE","HEAL")
            else->kind==type
        }
        val turnMatches=when(turn){
            "ALL"->true
            "UNKNOWN"->number==null||number<=0
            else->number!=null&&number>0&&number.toString()==turn
        }
        val reviewMatches=when(review){"ALL"->true;"REVIEWED"->!needsReview;"PENDING"->needsReview;else->false}
        val sideMatches=when(side){"ALL"->true;"UNKNOWN"->actorSide!="own"&&actorSide!="opponent";else->actorSide==side}
        return typeMatches&&turnMatches&&reviewMatches&&sideMatches
    }
    companion object {
        val types=listOf("ALL" to "Tutti i tipi","MOVE" to "Mosse","TURN" to "Indicatori di turno",
            "FAINT" to "KO","SWITCH" to "Switch (tutti)","SWITCH_IN" to "Entrate","SWITCH_OUT" to "Uscite",
            "HEALTH" to "HP / danni / cure","HP_OBSERVATION" to "HP osservati","DAMAGE" to "Danni","HEAL" to "Cure")
        val reviews=listOf("ALL" to "Tutti gli stati","REVIEWED" to "Confermati","PENDING" to "Da verificare")
        val sides=listOf("ALL" to "Entrambi / ignoti","own" to "Miei Pokémon","opponent" to "Avversari","UNKNOWN" to "Lato ignoto")
        fun turns(numbers:List<Int?>):List<Pair<String,String>> =
            listOf("ALL" to "Tutti i turni","UNKNOWN" to "Turno non riconosciuto")+
                numbers.filterNotNull().filter{it>0}.distinct().sorted().map{it.toString() to "Turno $it"}
    }
}
