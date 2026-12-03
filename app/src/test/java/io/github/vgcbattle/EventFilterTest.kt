package io.github.vgcbattle
import org.junit.Assert.*
import org.junit.Test

class EventFilterTest {
    @Test fun combinesTypeTurnReviewSide(){
        val f=EventFilter("MOVE","UNKNOWN","PENDING","own")
        assertTrue(f.matches("MOVE",null,true,"own"))
        assertFalse(f.matches("FAINT",null,true,"own"))
        assertFalse(f.matches("MOVE",1,true,"own"))
        assertFalse(f.matches("MOVE",null,false,"own"))
        assertFalse(f.matches("MOVE",null,true,"opponent"))
    }
    @Test fun switchAndHealthGroups(){
        assertTrue(EventFilter(type="SWITCH").matches("SWITCH_IN",1,true,null))
        assertTrue(EventFilter(type="SWITCH").matches("SWITCH_OUT",1,true,null))
        assertFalse(EventFilter(type="SWITCH").matches("MOVE",1,true,null))
        for(t in listOf("HP_OBSERVATION","HEAL","DAMAGE"))assertTrue(EventFilter(type="HEALTH").matches(t,null,true,null))
    }
    @Test fun markerIsNotTurnScope(){
        assertTrue(EventFilter(type="TURN").matches("TURN",2,true,null))
        assertFalse(EventFilter(type="TURN").matches("MOVE",2,true,null))
        assertTrue(EventFilter(turn="2").matches("MOVE",2,true,null))
        assertFalse(EventFilter(turn="2").matches("MOVE",null,true,null))
    }
    @Test fun knownTurnsSortedAndUnknownRetained(){
        assertEquals(listOf("ALL","UNKNOWN","2","10"),EventFilter.turns(listOf(10,null,2,2,0)).map{it.first})
        assertTrue(EventFilter(turn="UNKNOWN").matches("MOVE",0,true,null))
        assertTrue(EventFilter(side="UNKNOWN").matches("MOVE",1,false,"unknown"))
    }
    @Test fun resetShowsEveryEvent(){
        assertTrue(EventFilter().matches("FAINT",null,true,null))
        assertTrue(EventFilter().matches("TURN",8,false,"own"))
    }
}
