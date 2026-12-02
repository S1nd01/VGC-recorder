package io.github.vgcbattle

import org.junit.Assert.*
import org.junit.Test

class BattleParserTest {
    @Test fun englishTurnAndMove() {
        val e = BattleParser().ingest(0, listOf("Turn 3", "Gengar used Shadow Ball!"))
        assertEquals(listOf(EventType.TURN, EventType.MOVE), e.map { it.type })
        assertEquals(3, e.last().turn)
        assertEquals("Shadow Ball", e.last().move)
        assertTrue(e.last().reviewRequired)
    }
    @Test fun italianSwitchAndKoWithoutTurn() {
        val e = BattleParser().ingest(1000, listOf("Incineroar rientra!", "Vai, Rillaboom!", "Garchomp è esausto!"))
        assertEquals(listOf(EventType.SWITCH_OUT, EventType.SWITCH_IN, EventType.FAINT), e.map { it.type })
        assertTrue(e.all { it.turn == null })
    }
    @Test fun deduplicatesPersistentMessage() {
        val parser = BattleParser()
        assertEquals(1, parser.ingest(0, listOf("Gengar used Protect!")).size)
        assertTrue(parser.ingest(1000, listOf("Gengar used Protect!")).isEmpty())
        assertTrue(parser.ingest(2000, listOf("Gengar used Protect!")).isEmpty())
        assertEquals(1, parser.ingest(5000, listOf("Gengar used Protect!")).size)
    }
    @Test fun explicitNewTurnAllowsRepeat() {
        val parser = BattleParser()
        parser.ingest(0, listOf("Turno 1", "Gengar usa Protect!"))
        assertEquals(2, parser.ingest(1000, listOf("Turno 2", "Gengar usa Protect!")).size)
    }
    @Test fun ambiguousTurnAndInvalidHp() {
        val e = BattleParser().ingest(0, listOf("Turn 2", "Turn 3", "Gengar 150%", "Gengar 42%"))
        assertEquals(1, e.size)
        assertNull(e.single().turn)
        assertEquals(42, e.single().hp)
    }
}
