package io.github.vgcbattle
import org.junit.Assert.*
import org.junit.Test
class PolicyModelTest {
    @Test fun rankAndAbstain(){
        val counts=mapOf("m-c|1.0|garchomp|gengar,incineroar|high" to mapOf("move:protect" to 6,"move:earthquake" to 2))
        val legal=setOf("move:protect","move:earthquake")
        val r=PolicyModel.rank(counts,"M-C","1.0","Garchomp",listOf("Incineroar","Gengar"),70,legal,5)!!
        assertEquals("move:protect",r.actions.first().action)
        assertEquals(0.75,r.actions.first().frequency,0.0001)
        assertNull(PolicyModel.rank(counts,"M-C","2.0","Garchomp",listOf("Gengar","Incineroar"),70,legal,5))
    }
}
