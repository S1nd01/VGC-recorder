package io.github.vgcbattle

data class ReviewDecision(val turn:Int,val slot:Int,val species:String,val opponents:List<String>,
    val regulation:String,val version:String,val hp:Int,val legal:List<String>,val chosen:String,val timestamp:Long)
data class ReviewComparison(val decision:ReviewDecision,val ranking:PolicyRanking?)
object BatchReviewEngine {
    fun review(counts:Map<String,Map<String,Int>>,rows:List<ReviewDecision>,minimum:Int):List<ReviewComparison>{
        require(rows.size in 1..200){"Da 1 a 200 decisioni"}
        require(rows.map{it.turn to it.slot}.distinct().size==rows.size){"Turno/slot duplicati"}
        require(rows.map{Triple(it.timestamp,it.species,it.chosen)}.distinct().size==rows.size){"Evento duplicato"}
        return rows.sortedWith(compareBy<ReviewDecision>{it.turn}.thenBy{it.slot}).map { row ->
            require(row.turn>0&&row.slot in 1..2&&row.timestamp>=0)
            val chosen=PolicyModel.action(row.chosen)
            val allowed=row.legal.map{PolicyModel.action(it)}
            require(allowed.size>=2&&allowed.size==allowed.distinct().size&&chosen in allowed&&chosen.startsWith("move:"))
            require(row.opponents.map{PolicyModel.token(it)}.distinct().size==2)
            ReviewComparison(row,PolicyModel.rank(counts,row.regulation,row.version,row.species,row.opponents,row.hp,allowed.toSet(),minimum))
        }
    }
}
