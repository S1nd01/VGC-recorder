package io.github.vgcbattle

import java.util.Locale

data class CoachTip(val turn:Int,val title:String,val evidence:String,val question:String)
object CoachEngine {
    private fun move(e:ReportEvent)=e.move.lowercase(Locale.ROOT).trim()
    private val speed=setOf("tailwind","trick room","icy wind","electroweb")
    private val spread=setOf("dragon energy","earthquake","rock slide","heat wave","dazzling gleam","hyper voice","surf","muddy water","snarl")
    fun review(events:List<ReportEvent>,scenarios:List<DamageReview>):List<CoachTip> {
        val tips=mutableListOf<CoachTip>()
        val confirmed=events.filter{it.reviewed&&(it.turn?:0)>0&&it.side in setOf("own","opponent")}.sortedBy{it.timestampMs}
        for((turn,group) in confirmed.groupBy{it.turn!!}.toSortedMap()) {
            val moves=group.filter{it.type=="MOVE"}
            for(e in moves.filter{move(it) in speed}) {
                tips+=CoachTip(turn,"Controllo velocità",e.pokemon+" · "+e.move+" ("+e.side+")",
                    "Verificare speed tier, modificatori e ordine effettivo delle azioni. La sola mossa non dimostra che l'effetto sia attivo.")
            }
            for(guard in moves.filter{move(it)=="wide guard"}) {
                val threats=moves.filter{it.side!=guard.side&&move(it) in spread}
                if(threats.isNotEmpty()) tips+=CoachTip(turn,"Wide Guard e mosse ad area",
                    guard.pokemon+" · Wide Guard; "+threats.joinToString{it.pokemon+" · "+it.move},
                    "Controllare se la protezione è riuscita e quali bersagli erano presenti; confrontare un'opzione a bersaglio singolo, se disponibile.")
            }
            if(group.any{it.type=="FAINT"&&it.side=="own"}) {
                tips+=CoachTip(turn,"Gestione delle risorse",
                    group.filter{it.type=="FAINT"&&it.side=="own"}.joinToString{it.pokemon+" KO"},
                    "Rivedere HP, bersagli, possibili switch e Protect se disponibili. Un KO può essere un sacrificio corretto.")
            }
        }
        for(r in scenarios.filter{it.link=="reviewed"}) {
            val s=r.scenario;val t=s.event.turn ?: continue
            if(t<=0||s.event.side!="own"||!s.event.reviewed) continue
            if(s.compatible==false) tips+=CoachTip(t,"Ipotesi di danno da rivedere",s.attacker+" · "+s.move+" → "+s.defender,
                "Ricontrollare set, HP assoluti, campo e altri effetti: lo scenario è incompatibile, non dimostra una scelta errata.")
            else if(s.koChance!=null&&s.koChance>0&&s.koChance<100) tips+=CoachTip(t,"KO non garantito nello scenario",s.move+" · "+s.koChance+"% condizionato al colpo",
                "Confrontare alternative e rischio, senza assumere che il set ipotizzato sia quello reale.")
        }
        return tips.distinct().sortedBy{it.turn}
    }
}
