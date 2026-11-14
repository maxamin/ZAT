package research.ziionport.zcore.ui

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView

/** Minimal dark design system shared by every ZPort APK (no AndroidX dependency). */
object Ui {
    val BG = Color.parseColor("#0E1116"); val SURFACE = Color.parseColor("#161B22"); val BORDER = Color.parseColor("#30363D")
    val TEXT = Color.parseColor("#E6EDF3"); val MUTED = Color.parseColor("#8B949E"); val ACCENT = Color.parseColor("#58A6FF")
    val OK = Color.parseColor("#3FB950"); val WARN = Color.parseColor("#D29922"); val ERR = Color.parseColor("#F85149")

    fun dp(c: Context, v: Int) = (v * c.resources.displayMetrics.density).toInt()

    fun column(c: Context, pad: Int = 12) = LinearLayout(c).apply {
        orientation = LinearLayout.VERTICAL; setPadding(dp(c, pad), dp(c, pad), dp(c, pad), dp(c, pad))
    }
    fun row(c: Context) = LinearLayout(c).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL }

    fun label(c: Context, s: String, size: Float = 14f, color: Int = TEXT, bold: Boolean = false) = TextView(c).apply {
        text = s; textSize = size; setTextColor(color); if (bold) setTypeface(typeface, Typeface.BOLD)
        setPadding(0, dp(c, 4), 0, dp(c, 4))
    }

    fun mono(c: Context) = TextView(c).apply {
        typeface = Typeface.MONOSPACE; textSize = 12f; setTextColor(TEXT); setTextIsSelectable(true)
        background = box(c, SURFACE); setPadding(dp(c, 10), dp(c, 10), dp(c, 10), dp(c, 10))
    }

    fun input(c: Context, hint: String, multiline: Boolean = false) = EditText(c).apply {
        this.hint = hint; setHintTextColor(MUTED); setTextColor(TEXT); typeface = Typeface.MONOSPACE; textSize = 13f
        background = box(c, SURFACE); setPadding(dp(c, 10), dp(c, 8), dp(c, 10), dp(c, 8))
        inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS or
            (if (multiline) InputType.TYPE_TEXT_FLAG_MULTI_LINE else 0)
        if (multiline) { minLines = 3; maxLines = 8; gravity = Gravity.TOP }
        layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { topMargin = dp(c, 4) }
    }

    fun button(c: Context, s: String, primary: Boolean = false, onClick: (View) -> Unit) = Button(c).apply {
        text = s; isAllCaps = false; textSize = 13f; setTextColor(if (primary) BG else TEXT)
        background = box(c, if (primary) ACCENT else SURFACE)
        setPadding(dp(c, 12), 0, dp(c, 12), 0); minHeight = dp(c, 40); minimumHeight = dp(c, 40)
        layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { rightMargin = dp(c, 6); topMargin = dp(c, 6) }
        setOnClickListener(onClick)
    }

    fun box(c: Context, fill: Int) = GradientDrawable().apply { setColor(fill); cornerRadius = dp(c, 8).toFloat(); setStroke(dp(c, 1), BORDER) }

    fun badge(c: Context, s: String, color: Int) = TextView(c).apply {
        text = s; textSize = 11f; setTextColor(color); typeface = Typeface.MONOSPACE
        background = GradientDrawable().apply { cornerRadius = dp(c, 10).toFloat(); setStroke(dp(c, 1), color) }
        setPadding(dp(c, 8), dp(c, 2), dp(c, 8), dp(c, 2))
    }
}
