package io.github.vgcbattle
import org.junit.Assert.*
import org.junit.Test
class CoachEngineTest {
    @Test fun ignoresUnknownAndUnreviewed() {
        val e=ReportEvent(0,1,"MOVE","A","Tailwind",side="own")
        assertTrue(CoachEngine.review(listOf(e,e.copy(reviewed=true,turn=null)),emptyList()).isEmpty())
    }
    @Test fun guardAndSpreadSameTurn() {
        val a=ReportEvent(0,2,"MOVE","Bubbleweb","Wide Guard",side="opponent",reviewed=true)
        val b=ReportEvent(1000,2,"MOVE","Regidrago","Dragon Energy",side="own",reviewed=true)
        assertEquals("Wide Guard e mosse ad area",CoachEngine.review(listOf(a,b),emptyList()).single().title)
        assertTrue(CoachEngine.review(listOf(a,b.copy(turn=3)),emptyList()).isEmpty())
    }
    @Test fun speedControlIsNotProofOfSuccess() {
        val e=ReportEvent(0,1,"MOVE","A","Tailwind",side="own",reviewed=true)
        assertTrue(CoachEngine.review(listOf(e),emptyList()).single().question.contains("non dimostra"))
    }
}
