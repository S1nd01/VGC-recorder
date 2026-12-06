package io.github.vgcbattle

import java.security.MessageDigest
import kotlin.math.exp
import kotlin.math.tanh

/** Same binary hashed features and MLP as ml/neural_policy.py. */
data class NeuralChoice(val action:String,val probability:Double)
class NeuralPolicy(private val regulation:String,private val version:String,
                   private val w:List<List<Double>>,private val b:List<Double>,private val v:List<Double>){
    init {
        require(PolicyModel.token(regulation)==regulation&&PolicyModel.token(version)==version)
        require(w.size==16&&w.all{it.size==64}&&b.size==16&&v.size==16)
        require((w.flatten()+b+v).all{it.isFinite()&&kotlin.math.abs(it)<=10000})
    }
    companion object {
        internal fun features(species:String,opponents:List<String>,hp:Int,action:String):List<Int>{
            val bucket=if(hp<=25)"low" else if(hp<=60)"mid" else "high"
            val tokens=listOf("species=$species","action=$action","pair=$species|$action","hp=$bucket")+
                opponents.sorted().map{"opp=$it"}+opponents.sorted().map{"oppaction=$it|$action"}
            // Big-endian first four SHA256 bytes modulo 64 equals low six bits of byte 3.
            return tokens.map{MessageDigest.getInstance("SHA-256").digest(it.toByteArray(Charsets.UTF_8))[3].toInt() and 63}.distinct().sorted()
        }
    }
    fun rank(reg:String,patch:String,mon:String,opponents:List<String>,hp:Int,legal:List<String>):List<NeuralChoice>{
        require(PolicyModel.token(reg)==regulation&&PolicyModel.token(patch)==version){"Regolamento o patch diversi dal modello"}
        val species=PolicyModel.token(mon);val opp=opponents.map{PolicyModel.token(it)}
        require(opp.size==2&&opp.distinct().size==2&&hp in 1..100)
        val choices=legal.map{PolicyModel.action(it)}.sorted()
        require(choices.size in 2..10&&choices.distinct().size==choices.size)
        val scores=choices.map{action->
            val x=features(species,opp,hp,action)
            (0 until 16).sumOf{k->v[k]*tanh(b[k]+x.sumOf{j->w[k][j]})}
        }
        val peak=scores.maxOrNull()!!
        val weights=scores.map{exp(it-peak)};val total=weights.sum()
        return choices.indices.map{NeuralChoice(choices[it],weights[it]/total)}
            .sortedWith(compareByDescending<NeuralChoice>{it.probability}.thenBy{it.action})
    }
}
