package io.github.vgcbattle
import org.junit.Assert.*
import org.junit.Test
class ObservedOcrRegressionTest {
    @Test fun itemCounterIsNotHp(){
        val p=BattleParser()
        assertTrue(p.ingest(5000,listOf("Assault Vest 0/4","Assaut Vest 1/4","Assault Vest 4/4")).isEmpty())
        assertEquals(168,p.ingest(82000,listOf("Heatran 168/168")).single().hpMax)
        assertEquals(1,p.ingest(83000,listOf("Shedinja 1/1")).single().hpMax)
    }
    @Test fun exactMoveAliasDoesNotSuppressLaterUse(){
        val p=BattleParser()
        assertEquals("Electro Ball",p.ingest(99000,listOf("Regieleki used Electro Bal!")).single().move)
        assertTrue(p.ingest(100000,listOf("Regieleki used Electro Ball!")).isEmpty())
        assertEquals("Electro Ball",p.ingest(172000,listOf("Regieleki used Electro Bal!")).single().move)
    }
    @Test fun doubleSendoutPreservesLabels(){
        val p=BattleParser()
        val opponent=p.ingest(59000,listOf("Trainer sent out Indeedee and Salazzle!"))
        assertEquals(listOf("Indeedee","Salazzle"),opponent.map{it.pokemon})
        assertTrue(opponent.all{it.side==null&&it.reviewRequired&&it.turn==null})
        val own=p.ingest(63000,listOf("Go! Regieleki and Sneasler the Gourmet!"))
        assertEquals(listOf("Regieleki","Sneasler the Gourmet"),own.map{it.pokemon})
        assertTrue(own.all{it.side=="own"&&it.reviewRequired})
    }
    @Test fun unknownNamesRemainUnchanged(){
        val e=BattleParser().ingest(0,listOf("Gorchomp 105/185","Archalvdon 49%"))
        assertEquals(listOf("Gorchomp","Archalvdon"),e.map{it.pokemon})
    }

    @Test fun newCounterVariantsKeepOtherSmallRatios(){
        val p=BattleParser()
        assertTrue(p.ingest(5000,listOf("EAssault Vest 0/4","9 4/4","12 1/4")).isEmpty())
        assertEquals(listOf(4,157,1),p.ingest(6000,listOf("Pokemon 1/4","9 100/157","Shedinja 1/1")).map{it.hpMax})
        val hp=HudText("0/4",0.30,0.94,0.06,0.02)
        val label=HudText("EAssault Vest",0.30,0.90,0.08,0.02)
        assertTrue(RecognitionRules.hud(listOf(hp,label)).isEmpty())
    }
}
