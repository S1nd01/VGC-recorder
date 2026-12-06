package io.github.vgcbattle

import java.util.Locale
import kotlin.math.abs
import kotlin.math.roundToInt

data class HpReading(val current: Int?, val maximum: Int?, val percent: Int)
data class HudText(val text: String, val x: Double, val y: Double, val width: Double, val height: Double)
data class HudReading(val name: String, val hp: HpReading, val evidence: String)

/** Conservative rules: no fuzzy species matching, no inferred turn from elapsed time. */
object RecognitionRules {
    private val knownMoves = listOf("Dragon Energy","Dual Wingbeat","Tailwind","Sticky Web","Wide Guard",
        "Toxic Spikes","Sucker Punch","Protect","Shadow Ball","Fake Out","Trick Room","Earthquake",
        "Rock Slide","Heat Wave","Grassy Glide","Dragon Claw","Electro Ball")
    fun normalizeMove(raw: String): String {
        val clean=raw.trim().trimEnd('!','.','|')
        // Exact OCR alias observed in a reviewed debugging sample; no arbitrary fuzzy matching.
        if(clean.equals("Electro Bal",true))return "Electro Ball"
        return knownMoves.firstOrNull { it.equals(clean,true) } ?:
            knownMoves.firstOrNull { clean.length==it.length+1 && clean.last() in listOf('l','I','1') &&
                clean.dropLast(1).equals(it,true) } ?: clean
    }
    // The pre-battle selection counter 0/4 ... 4/4 was paired with an item label.
    // Narrow rejection: do not reject all small HP ratios or assign an item to a Pokémon.
    fun isSelectionCounter(label:String,reading:HpReading):Boolean =
        reading.maximum==4 && (label.trim().lowercase(Locale.ROOT) in setOf("assault vest","assaut vest","eassault vest") || label.trim().matches(Regex("[0-9]+")))
    fun hp(text: String): HpReading? {
        val ratio=Regex("""^(\d{1,4})\s*/\s*(\d{1,4})$""").matchEntire(text.trim())
        if(ratio!=null) {
            val a=ratio.groupValues[1].toInt(); val b=ratio.groupValues[2].toInt()
            if(b<=0||a>b) return null
            return HpReading(a,b,(100.0*a/b).roundToInt())
        }
        val percent=Regex("""^(\d{1,3})\s*%$""").matchEntire(text.trim())?.groupValues?.get(1)?.toIntOrNull()
        return percent?.takeIf{it in 0..100}?.let{HpReading(null,null,it)}
    }
    /** Relative HUD zones based on the first screenshot, experimental for landscape only.
     * Accept only a unique nearby name line above a numeric observation. */
    fun hud(lines: List<HudText>): List<HudReading> {
        fun zone(t:HudText) = when {
            t.x<0.55 && t.y>0.72 -> 1
            t.x>0.45 && t.y<0.28 -> 2
            else -> 0
        }
        fun isName(t:HudText) = t.text.length in 2..40 &&
            t.text.matches(Regex("""[\p{L}][\p{L}\p{N} .:'’♀♂-]*""")) &&
            !t.text.contains(Regex("""\b(used|usa|turn|turno|battle|communicating|fight|switch|fainted)\b""",RegexOption.IGNORE_CASE))
        return lines.mapNotNull { number ->
            val h=hp(number.text) ?: return@mapNotNull null
            val z=zone(number)
            if(z==0 || (z==1 && h.maximum==null) || (z==2 && h.maximum!=null)) return@mapNotNull null
            val candidates=lines.filter { n -> zone(n)==z && isName(n) &&
                number.y-n.y in 0.008..0.10 && abs(number.x-n.x)<0.075 }
                .sortedBy { abs(number.x-it.x)+abs(number.y-it.y) }
            val best=candidates.firstOrNull() ?: return@mapNotNull null
            if(candidates.size>1) {
                val second=candidates[1]
                if(abs(number.x-second.x)+abs(number.y-second.y) -
                    (abs(number.x-best.x)+abs(number.y-best.y)) < 0.025) return@mapNotNull null
            }
            if(isSelectionCounter(best.text,h))return@mapNotNull null
            HudReading(best.text,h,best.text+" "+number.text)
        }.distinct()
    }
}
