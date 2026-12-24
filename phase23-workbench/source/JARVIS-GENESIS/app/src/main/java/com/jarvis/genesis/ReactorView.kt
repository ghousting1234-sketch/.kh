package com.jarvis.genesis

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RadialGradient
import android.graphics.RectF
import android.graphics.Shader
import android.os.SystemClock
import android.util.AttributeSet
import android.view.View
import kotlin.math.cos
import kotlin.math.min
import kotlin.math.sin

/** Lightweight, fully native animated reactor. No static PNG/GIF is used as the animation. */
class ReactorView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null
) : View(context, attrs) {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val oval = RectF()
    private var attached = false
    private var engineReady = false
    private var generating = false

    fun setEngineReady(ready: Boolean) {
        if (engineReady != ready) {
            engineReady = ready
            invalidate()
        }
    }

    fun setGenerating(active: Boolean) {
        if (generating != active) {
            generating = active
            invalidate()
        }
    }

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        attached = true
        postInvalidateDelayed(33L)
    }

    override fun onDetachedFromWindow() {
        attached = false
        super.onDetachedFromWindow()
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val w = width.toFloat()
        val h = height.toFloat()
        if (w <= 0f || h <= 0f) return

        val cx = w / 2f
        val cy = h / 2f
        val radius = min(w, h) * 0.34f
        val time = SystemClock.uptimeMillis() / 1000f
        val speed = if (generating) 1.35f else 0.42f
        val pulse = 1f + 0.035f * sin(time * if (generating) 5.5f else 2.0f)
        val accent = if (engineReady) Color.rgb(64, 220, 255) else Color.rgb(255, 176, 82)
        val glow = if (engineReady) Color.rgb(22, 132, 210) else Color.rgb(182, 104, 42)

        // Subtle central light bloom.
        paint.style = Paint.Style.FILL
        paint.shader = RadialGradient(cx, cy, radius * 1.42f,
            intArrayOf(withAlpha(glow, 52), withAlpha(glow, 18), Color.TRANSPARENT),
            floatArrayOf(0f, 0.56f, 1f), Shader.TileMode.CLAMP)
        canvas.drawCircle(cx, cy, radius * 1.42f, paint)
        paint.shader = null

        // Two independently rotating elliptical rings.
        canvas.save()
        canvas.rotate(time * 28f * speed, cx, cy)
        paint.color = withAlpha(accent, 195)
        paint.style = Paint.Style.STROKE
        paint.strokeWidth = dp(1.6f)
        oval.set(cx - radius * 1.18f, cy - radius * 0.54f, cx + radius * 1.18f, cy + radius * 0.54f)
        canvas.drawOval(oval, paint)
        paint.strokeWidth = dp(0.8f)
        paint.color = withAlpha(accent, 90)
        oval.inset(dp(7f), dp(7f))
        canvas.drawOval(oval, paint)
        paint.style = Paint.Style.FILL
        val nodeAngle = time * speed * 2.0f
        canvas.drawCircle(cx + radius * 1.18f * cos(nodeAngle), cy + radius * 0.54f * sin(nodeAngle), dp(4f), paint)
        canvas.restore()

        canvas.save()
        canvas.rotate(-time * 19f * speed, cx, cy)
        paint.style = Paint.Style.STROKE
        paint.strokeWidth = dp(1.1f)
        paint.color = withAlpha(accent, 125)
        oval.set(cx - radius * 0.62f, cy - radius * 1.25f, cx + radius * 0.62f, cy + radius * 1.25f)
        canvas.drawOval(oval, paint)
        paint.style = Paint.Style.FILL
        for (index in 0 until 4) {
            val angle = time * speed * 1.3f + index * (Math.PI.toFloat() / 2f)
            val x = cx + radius * 0.62f * cos(angle)
            val y = cy + radius * 1.25f * sin(angle)
            canvas.drawCircle(x, y, dp(if (generating) 3f else 2f), paint)
        }
        canvas.restore()

        // Segmented circular HUD and tick marks.
        paint.style = Paint.Style.STROKE
        paint.strokeWidth = dp(2f)
        paint.color = withAlpha(accent, 145)
        val outer = radius * 1.48f
        for (index in 0 until 48) {
            val angle = Math.toRadians((index * 7.5 - 90.0))
            val innerR = outer - if (index % 4 == 0) dp(9f) else dp(4f)
            val outerR = outer
            canvas.drawLine(
                cx + innerR * cos(angle).toFloat(), cy + innerR * sin(angle).toFloat(),
                cx + outerR * cos(angle).toFloat(), cy + outerR * sin(angle).toFloat(), paint
            )
        }

        // Reactor core with a bright centre and a rotating arc.
        val coreRadius = radius * 0.43f * pulse
        paint.style = Paint.Style.FILL
        paint.shader = RadialGradient(cx, cy, coreRadius * 1.4f,
            intArrayOf(Color.WHITE, accent, withAlpha(glow, 150), Color.TRANSPARENT),
            floatArrayOf(0f, 0.28f, 0.68f, 1f), Shader.TileMode.CLAMP)
        canvas.drawCircle(cx, cy, coreRadius * 1.4f, paint)
        paint.shader = null
        paint.style = Paint.Style.STROKE
        paint.strokeWidth = dp(2.2f)
        paint.color = withAlpha(accent, 225)
        canvas.drawArc(cx - coreRadius * 1.7f, cy - coreRadius * 1.7f,
            cx + coreRadius * 1.7f, cy + coreRadius * 1.7f,
            time * 78f * speed, if (generating) 250f else 205f, false, paint)
        paint.style = Paint.Style.FILL
        paint.color = Color.WHITE
        canvas.drawCircle(cx, cy, dp(2.5f), paint)

        if (attached) postInvalidateDelayed(if (generating) 16L else 33L)
    }

    private fun dp(value: Float): Float = value * resources.displayMetrics.density
    private fun withAlpha(color: Int, alpha: Int): Int = (color and 0x00FFFFFF) or (alpha.coerceIn(0, 255) shl 24)
}
