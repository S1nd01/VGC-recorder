package io.github.vgcbattle
import org.junit.Assert.*
import org.junit.Test
class RecognitionRulesTest {
    @Test fun ocrSuffixAndDedup() {
        val p=BattleParser()
        assertEquals("Dragon Energy",p.ingest(0,listOf("Regidrago used Dragon Energyl")).single().move)
        assertTrue(p.ingest(1000,listOf("Regidrago used Dragon Energy!")).isEmpty())
        assertEquals("Unknown Movel",RecognitionRules.normalizeMove("Unknown Movel"))
    }
    @Test fun hpRatioAndSide() {
        val p=BattleParser()
        val e=p.ingest(0,listOf("Regidrago 155/307","The opposing Garchomp fainted!"))
        assertEquals(2,e.size);assertEquals(155,e[0].hpCurrent);assertEquals(307,e[0].hpMax)
        assertEquals(50,e[0].hp);assertEquals("opponent",e[1].side)
        assertNull(RecognitionRules.hp("310/307"))
    }
    @Test fun hudRejectsUnpairedAndAmbiguous() {
        val hp=HudText("155/155",0.30,0.94,0.06,0.02)
        val mon=HudText("Capt. Falcon",0.30,0.90,0.08,0.02)
        assertTrue(RecognitionRules.hud(listOf(hp)).isEmpty())
        assertEquals("Capt. Falcon",RecognitionRules.hud(listOf(hp,mon)).single().name)
        assertTrue(RecognitionRules.hud(listOf(hp,mon,mon.copy(text="Other",x=0.31))).isEmpty())
    }
}
