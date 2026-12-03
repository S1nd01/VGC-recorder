package io.github.vgcbattle
import org.junit.Assert.*
import org.junit.Test
class BatchReviewEngineTest {
    private val row=ReviewDecision(1,1,"garchomp",listOf("gengar","incineroar"),"m-c","1",70,listOf("move:protect","move:earthquake"),"move:protect",1000)
    private val counts=mapOf("m-c|1|garchomp" to mapOf("move:protect" to 6,"move:earthquake" to 2))
    @Test fun comparisonAndAbstention(){
        val result=BatchReviewEngine.review(counts,listOf(row,row.copy(turn=2,version="2",timestamp=2000)),5)
        assertEquals("move:protect",result.first().ranking!!.actions.first().action)
        assertNull(result.last().ranking)
    }
    @Test(expected=IllegalArgumentException::class) fun duplicateRejected(){
        BatchReviewEngine.review(counts,listOf(row,row),5)
    }
    @Test(expected=IllegalArgumentException::class) fun unavailableChoiceRejected(){
        BatchReviewEngine.review(counts,listOf(row.copy(chosen="move:rock slide")),5)
    }
}
