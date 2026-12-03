package io.github.vgcbattle

import android.app.Activity
import android.app.AlertDialog
import android.os.Bundle
import android.widget.*
import org.json.JSONArray
import org.json.JSONObject

object EventFilterUi {
    fun rows(events:JSONArray):List<Pair<Int,JSONObject>> =
        (0 until events.length()).mapNotNull{i->events.optJSONObject(i)?.let{i to it}}
    fun turn(e:JSONObject)=e.optInt("turn",0).takeIf{it>0}
    fun matches(filter:EventFilter,e:JSONObject)=filter.matches(e.optString("type"),turn(e),
        e.optBoolean("review_required",true),e.optString("side"))
    fun restore(state:Bundle?)=EventFilter(state?.getString("eventFilterType")?:"ALL",state?.getString("eventFilterTurn")?:"ALL",
        state?.getString("eventFilterReview")?:"ALL",state?.getString("eventFilterSide")?:"ALL")
    fun save(state:Bundle,f:EventFilter){
        state.putString("eventFilterType",f.type);state.putString("eventFilterTurn",f.turn)
        state.putString("eventFilterReview",f.review);state.putString("eventFilterSide",f.side)
    }
    fun summary(f:EventFilter):String {
        val parts=mutableListOf<String>()
        if(f.type!="ALL")parts.add(EventFilter.types.firstOrNull{it.first==f.type}?.second?:f.type)
        if(f.turn!="ALL")parts.add(if(f.turn=="UNKNOWN")"Turno non riconosciuto" else "Turno "+f.turn)
        if(f.review!="ALL")parts.add(EventFilter.reviews.firstOrNull{it.first==f.review}?.second?:f.review)
        if(f.side!="ALL")parts.add(EventFilter.sides.firstOrNull{it.first==f.side}?.second?:f.side)
        return parts.joinToString(" · ").ifBlank{"Tutti gli eventi"}
    }
    fun show(a:Activity,events:JSONArray,current:EventFilter,onApply:(EventFilter)->Unit){
        val form=VgcUi.column(a)
        fun select(label:String,values:List<Pair<String,String>>,selected:String):()->String{
            VgcUi.add(a,form,VgcUi.label(a,label,13f,true),2)
            val spinner=Spinner(a)
            spinner.adapter=ArrayAdapter(a,android.R.layout.simple_spinner_item,values.map{it.second}).apply{
                setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item)
            }
            spinner.setSelection(values.indexOfFirst{it.first==selected}.coerceAtLeast(0))
            VgcUi.add(a,form,spinner)
            return {values[spinner.selectedItemPosition.coerceIn(values.indices)].first}
        }
        val type=select("Tipo di evento",EventFilter.types,current.type)
        val turnOptions=EventFilter.turns(rows(events).map{turn(it.second)})
        val turn=select("Turno",turnOptions,current.turn)
        val review=select("Stato di verifica",EventFilter.reviews,current.review)
        val side=select("Lato",EventFilter.sides,current.side)
        VgcUi.add(a,form,VgcUi.label(a,"I filtri modificano solo la visualizzazione. I turni non riconosciuti restano ignoti.",13f,true))
        AlertDialog.Builder(a).setTitle("Filtra eventi")
            .setView(ScrollView(a).apply{addView(form)})
            .setNegativeButton("Annulla",null)
            .setNeutralButton("Azzera"){_,_->onApply(EventFilter())}
            .setPositiveButton("Applica"){_,_->onApply(EventFilter(type(),turn(),review(),side()))}.show()
    }
}
