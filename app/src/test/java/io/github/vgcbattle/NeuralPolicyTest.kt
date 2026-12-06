package io.github.vgcbattle
import org.junit.Assert.*
import org.junit.Test

class NeuralPolicyTest {
    private fun fixture()=NeuralPolicy("m-c","1",
        List(16){i->List(64){j->((i*64+j)%17-8)/100.0}},
        List(16){(it-8)/100.0},List(16){(it-7)/100.0})
    @Test fun matchesPythonFixture(){
        val opp=listOf("gengar","incineroar")
        assertEquals(listOf(14,15,16,19,26,33,47),NeuralPolicy.features("garchomp",opp,70,"move:earthquake"))
        val r=fixture().rank("m-c","1","Garchomp",opp,70,listOf("move:Protect","move:Earthquake"))
        assertEquals("move:protect",r[0].action)
        assertEquals(0.5023926139256158,r[0].probability,1e-12)
        assertEquals(0.4976073860743842,r[1].probability,1e-12)
        assertEquals(1.0,r.sumOf{it.probability},1e-12)
    }
    @Test(expected=IllegalArgumentException::class) fun rejectsOtherPatch(){
        fixture().rank("m-c","2","Garchomp",listOf("gengar","incineroar"),70,listOf("move:protect","move:earthquake"))
    }
    @Test(expected=IllegalArgumentException::class) fun rejectsDuplicateChoices(){
        fixture().rank("m-c","1","Garchomp",listOf("gengar","incineroar"),70,listOf("move:Protect","move:protect"))
    }
}
