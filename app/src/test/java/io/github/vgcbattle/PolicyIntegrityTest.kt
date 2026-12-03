package io.github.vgcbattle
import org.junit.Test
class PolicyIntegrityTest {
    private val row=mapOf("move:protect" to 5)
    private val good=mapOf("m-c|1" to row,"m-c|1|garchomp" to row,"m-c|1|garchomp|gengar,incineroar|high" to row)
    @Test fun acceptsConsistentModel(){PolicyModel.validateCounts(good,5)}
    @Test(expected=IllegalArgumentException::class) fun rejectsWrongTotal(){PolicyModel.validateCounts(good,6)}
    @Test(expected=IllegalArgumentException::class) fun rejectsDifferentActions(){
        PolicyModel.validateCounts(good+("m-c|1" to mapOf("move:earthquake" to 5)),5)
    }
    @Test(expected=IllegalArgumentException::class) fun rejectsMissingLevel(){
        PolicyModel.validateCounts(good-"m-c|1|garchomp",5)
    }
}
