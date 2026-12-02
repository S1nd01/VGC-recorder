package io.github.vgcbattle

import android.app.Activity
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.view.Gravity
import android.view.View
import android.view.WindowInsets
import android.widget.*

/** Native Views design system. Theme colors follow Android's day/night configuration. */
object VgcUi {
    fun dp(a: Activity, n: Int) = (n * a.resources.displayMetrics.density + 0.5f).toInt()
    fun color(a: Activity, id: Int) = a.getColor(id)
    fun panel(a: Activity, fill: Int = color(a,R.color.vgc_surface), stroke: Int = color(a,R.color.vgc_border)): GradientDrawable =
        GradientDrawable().apply { setColor(fill); cornerRadius=dp(a,16).toFloat(); setStroke(dp(a,1),stroke) }
    fun install(a: Activity, content: View) {
        // Apply insets to an outer container, not to the scrolling content.
        val outer=android.widget.FrameLayout(a).apply {
            setBackgroundColor(color(a,R.color.vgc_bg))
            addView(content,android.widget.FrameLayout.LayoutParams(-1,-1))
        }
        a.setContentView(outer)
        outer.setOnApplyWindowInsetsListener { v, insets ->
            if(android.os.Build.VERSION.SDK_INT>=30) {
                val bars=insets.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout() or WindowInsets.Type.ime())
                v.setPadding(bars.left,bars.top,bars.right,bars.bottom)
            } else {
                @Suppress("DEPRECATION")
                v.setPadding(insets.systemWindowInsetLeft,insets.systemWindowInsetTop,insets.systemWindowInsetRight,insets.systemWindowInsetBottom)
            }
            insets
        }
        outer.requestApplyInsets()
    }
    fun column(a: Activity, padding: Int=16)=LinearLayout(a).apply {
        orientation=LinearLayout.VERTICAL
        val p=dp(a,padding);setPadding(p,p,p,p)
    }
    fun label(a: Activity, value: String, size: Float=15f, muted: Boolean=false)=TextView(a).apply {
        text=value;textSize=size;setTextColor(color(a,if(muted) R.color.vgc_muted else R.color.vgc_ink))
        if(size>=20) setTypeface(typeface,Typeface.BOLD)
        setPadding(0,dp(a,5),0,dp(a,5))
    }
    fun add(a: Activity, parent: LinearLayout, view: View, gap: Int=8) {
        parent.addView(view,LinearLayout.LayoutParams(-1,-2).apply { bottomMargin=dp(a,gap) })
    }
    fun button(a: Activity, title: String, primary: Boolean=false, danger: Boolean=false, action: ()->Unit): Button {
        val accent=color(a,R.color.vgc_accent)
        val fill=if(primary) accent else color(a,R.color.vgc_surface)
        val ink=if(primary) color(a,R.color.vgc_on) else if(danger) eventColor(a,"FAINT") else color(a,R.color.vgc_ink)
        return Button(a).apply {
            text=title;isAllCaps=false;textSize=14f;minHeight=dp(a,48);minimumHeight=dp(a,48)
            setTextColor(ColorStateList(arrayOf(intArrayOf(-android.R.attr.state_enabled),intArrayOf()),intArrayOf(color(a,R.color.vgc_muted),ink)))
            background=RippleDrawable(ColorStateList.valueOf(0x22000000),panel(a,fill,if(primary) accent else color(a,R.color.vgc_border)),null)
            val h=dp(a,14);setPadding(h,dp(a,10),h,dp(a,10));setOnClickListener{action()}
        }
    }
    fun card(a: Activity, parent: LinearLayout): LinearLayout=column(a,14).also {
        it.background=panel(a);add(a,parent,it,12)
    }
    fun eventColor(a: Activity,type:String):Int {
        val dark=(a.resources.configuration.uiMode and android.content.res.Configuration.UI_MODE_NIGHT_MASK)==android.content.res.Configuration.UI_MODE_NIGHT_YES
        return Color.parseColor(when(type){
            "MOVE" -> if(dark) "#92B9FF" else "#174EA6"
            "SWITCH_IN" -> if(dark) "#81D9A2" else "#17653A"
            "SWITCH_OUT" -> if(dark) "#FFC285" else "#984408"
            "FAINT" -> if(dark) "#FFA2A6" else "#B51C2A"
            else -> if(dark) "#F6C445" else "#805B00"
        })
    }
    fun event(a: Activity,parent:LinearLayout,type:String,ms:Long,title:String,review:Boolean,action:()->Unit) {
        val tile=column(a,12)
        val accent=eventColor(a,type)
        tile.background=RippleDrawable(ColorStateList.valueOf(0x22000000),panel(a),null)
        val seconds=ms/1000
        val tag=when(type){"MOVE"->"MOSSA";"SWITCH_IN"->"↓ ENTRA";"SWITCH_OUT"->"↑ ESCE";"FAINT"->"✕ KO";else->type}
        tile.addView(label(a,String.format(java.util.Locale.ROOT,"%02d:%02d  ·  %s",seconds/60,seconds%60,tag),12f).apply{setTextColor(accent);setTypeface(typeface,Typeface.BOLD)})
        tile.addView(label(a,title,16f))
        tile.addView(label(a,if(review) "Da verificare · OCR" else "Confermato",12f,true))
        tile.isFocusable=true;tile.setOnClickListener{action()};add(a,parent,tile)
    }
}
