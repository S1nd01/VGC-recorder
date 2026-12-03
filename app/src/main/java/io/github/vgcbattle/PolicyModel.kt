package io.github.vgcbattle

import java.util.Locale

data class PolicyChoice(val action:String,val count:Int,val frequency:Double)
data class PolicyRanking(val level:Int,val support:Long,val actions:List<PolicyChoice>)
object PolicyModel {
    private val pattern=Regex("[a-z0-9][a-z0-9 .'-]{0,79}")
    fun token(raw:String):String=raw.trim().lowercase(Locale.ROOT).also{require(pattern.matches(it)){"Nome inglese o versione non validi"}}
    fun action(raw:String):String {
        val parts=raw.trim().split(":",limit=2)
        require(parts.size==2&&parts[0] in listOf("move","switch")){"Usa move:nome o switch:specie"}
        return parts[0]+":"+token(parts[1])
    }
    /** All three hierarchy levels must represent the same observations. */
    fun validateCounts(counts:Map<String,Map<String,Int>>, trainingRows:Int) {
        require(trainingRows>0&&counts.isNotEmpty())
        fun sum(row:Map<String,Int>)=row.values.sumOf{it.toLong()}
        val totals=LongArray(3)
        val fromFine=mutableMapOf<String,MutableMap<String,Long>>()
        val fromSpecies=mutableMapOf<String,MutableMap<String,Long>>()
        fun accumulate(target:MutableMap<String,MutableMap<String,Long>>,key:String,row:Map<String,Int>){
            val dest=target.getOrPut(key){mutableMapOf()}
            for((action,n) in row)dest[action]=(dest[action]?:0L)+n
        }
        for((key,row) in counts){
            val parts=key.split("|")
            require(parts.size in listOf(2,3,5)&&row.isNotEmpty()&&row.all{it.value>0&&action(it.key)==it.key})
            require(parts.take(2).all{token(it)==it})
            require(sum(row)<=trainingRows.toLong())
            if(parts.size>=3) require(token(parts[2])==parts[2])
            if(parts.size==5){
                val opponents=parts[3].split(",")
                require(opponents.size==2&&opponents.distinct().size==2&&opponents.sorted()==opponents&&opponents.all{token(it)==it})
                require(parts[4] in listOf("low","mid","high"))
                accumulate(fromFine,parts.take(3).joinToString("|"),row)
            }
            if(parts.size==3)accumulate(fromSpecies,parts.take(2).joinToString("|"),row)
            totals[when(parts.size){2->0;3->1;else->2}]+=sum(row)
        }
        require(totals.all{it==trainingRows.toLong()}){"Conteggi del modello incoerenti"}
        for((key,row) in counts) {
            val expected=when(key.split("|").size){2->fromSpecies[key];3->fromFine[key];else->continue}
            require(expected==row.mapValues{it.value.toLong()}){"Gerarchia del modello incoerente"}
        }
        require(fromFine.keys.all{it in counts}&&fromSpecies.keys.all{it in counts})
    }
    fun rank(counts:Map<String,Map<String,Int>>, regulation:String, version:String, species:String,
             opponents:List<String>, hp:Int, legal:Set<String>, minimum:Int):PolicyRanking? {
        require(hp in 1..100&&opponents.size==2&&minimum>=5&&legal.size>=2)
        val prefix=token(regulation)+"|"+token(version)
        val mon=prefix+"|"+token(species)
        val bucket=if(hp<=25)"low" else if(hp<=60)"mid" else "high"
        val keys=listOf(mon+"|"+opponents.map{token(it)}.sorted().joinToString(",")+"|"+bucket,mon,prefix)
        val allowed=legal.map{action(it)}.toSet()
        keys.forEachIndexed { index,key ->
            val filtered=counts[key].orEmpty().filter{it.key in allowed&&it.value>0}
            val total=filtered.values.sumOf{it.toLong()}
            if(total>=minimum) return PolicyRanking(index,total,filtered.entries.sortedWith(compareByDescending<Map.Entry<String,Int>>{it.value}.thenBy{it.key}).map{PolicyChoice(it.key,it.value,it.value.toDouble()/total)})
        }
        return null
    }
}
