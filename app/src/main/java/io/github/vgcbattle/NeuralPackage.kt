package io.github.vgcbattle

import org.json.JSONObject
import org.json.JSONArray
import android.util.Base64

object NeuralPackage {
    fun parse(raw:ByteArray):NeuralPolicy{
        require(raw.size in 1..12_000_000)
        val pkg=JSONObject(raw.toString(Charsets.UTF_8))
        require(pkg.getInt("schema_version")==1&&pkg.getString("kind")=="vgc_neural_package")
        val bytes=Base64.decode(pkg.getString("model_base64"),Base64.DEFAULT)
        require(bytes.size in 1..8_000_000&&BatchReviewPack.hash(bytes)==pkg.getString("sha256")){"Checksum modello diverso"}
        val model=JSONObject(bytes.toString(Charsets.UTF_8))
        require(model.getInt("schema_version")==1&&model.getString("kind")=="champions_personal_mlp")
        require(model.getString("dataset_sha256").matches(Regex("[a-f0-9]{64}"))&&model.getInt("training_rows")>0)
        val arch=model.getJSONObject("architecture")
        require(arch.getInt("hashed_features")==64&&arch.getInt("hidden")==16&&arch.getString("activation")=="tanh")
        val scope=model.getJSONObject("scope")
        val params=model.getJSONObject("parameters")
        fun vector(a:JSONArray,n:Int):List<Double>{
            require(a.length()==n)
            return (0 until n).map{(a.get(it) as? Number)?.toDouble()?:error("Parametro non numerico")}
        }
        val matrix=params.getJSONArray("w");require(matrix.length()==16)
        return NeuralPolicy(scope.getString("regulation"),scope.getString("game_version"),
            (0 until 16).map{vector(matrix.getJSONArray(it),64)},
            vector(params.getJSONArray("b"),16),vector(params.getJSONArray("v"),16))
    }
}
