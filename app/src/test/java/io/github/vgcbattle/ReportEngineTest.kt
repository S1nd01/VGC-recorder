package io.github.vgcbattle

import org.junit.Assert.*
import org.junit.Test

class ReportEngineTest {
    private val move=ReportEvent(1000,1,"MOVE","Gengar","Shadow Ball","Garchomp","own",true)
    private val damage=SavedDamage(move,"Gengar","Garchomp","Shadow Ball",30,40,50.0,true,"test",35)
    @Test fun excludesUnreviewedAndSeparatesSides() {
        val s=ReportEngine.summarize(listOf(move,ReportEvent(2000,1,"FAINT",side="own",reviewed=true),
            ReportEvent(3000,1,"FAINT",side="opponent"),ReportEvent(4000,null,"FAINT",reviewed=true)),emptyList())
        assertEquals(4,s.total); assertEquals(3,s.reviewed);assertEquals(1,s.ownFaints)
        assertEquals(0,s.opponentFaints);assertEquals(1,s.unknownFaints);assertEquals(1,s.unknownTurn)
    }
    @Test fun switchesAreSeparateEvents() {
        val s=ReportEngine.summarize(listOf(ReportEvent(1,2,"SWITCH_IN",reviewed=true),ReportEvent(2,2,"SWITCH_OUT",reviewed=true)),emptyList())
        assertEquals(1,s.switchIns);assertEquals(1,s.switchOuts);assertEquals(2,s.turns.single().turn)
    }
    @Test fun scenarioLinksOnlyToUnambiguousSnapshot() {
        assertEquals("reviewed",ReportEngine.summarize(listOf(move),listOf(damage)).scenarios.single().link)
        assertEquals("stale",ReportEngine.summarize(listOf(move.copy(target="Rotom-Wash")),listOf(damage)).scenarios.single().link)
        assertEquals("ambiguous",ReportEngine.summarize(listOf(move,move),listOf(damage)).scenarios.single().link)
        assertEquals("unreviewed",ReportEngine.summarize(listOf(move.copy(reviewed=false)),listOf(damage)).scenarios.single().link)
    }
    @Test fun emptyIsNotEvidenceOfNoActions() {
        val s=ReportEngine.summarize(emptyList(),emptyList())
        assertEquals(0,s.total);assertTrue(s.prompts.any { it.contains("Registro vuoto") })
    }
    @Test fun promptsAreConditionalNotCausal() {
        val s=ReportEngine.summarize(listOf(move,ReportEvent(2000,2,"FAINT",side="opponent",reviewed=true)),
            listOf(damage.copy(compatible=false)))
        assertTrue(s.prompts.any { it.contains("Turno 2") })
        assertTrue(s.prompts.any { it.contains("incompatibili") })
    }
}
