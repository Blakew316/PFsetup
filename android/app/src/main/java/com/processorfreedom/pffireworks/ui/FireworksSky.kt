package com.processorfreedom.pffireworks.ui

import androidx.compose.foundation.Canvas
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.DrawScope
import com.processorfreedom.pffireworks.ui.theme.PF
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin
import kotlin.math.sqrt
import kotlin.random.Random

/**
 * A slow, elegant fireworks display drawn live: the idle screen's backdrop.
 *
 * Positions are in "sky units" (fractions of the screen height) so it looks the
 * same on any TV. Particles are capped so even low-end streaming boxes hold 60 fps.
 *
 * @param intensity 0..1 — how busy the sky is (1 on the idle screen, lower behind dialogs).
 * @param prewarmSeconds simulate this long before the first frame (used for previews and screenshots).
 */
@Composable
fun FireworksSky(
    modifier: Modifier = Modifier,
    intensity: Float = 1f,
    seed: Int = 7,
    prewarmSeconds: Float = 2.5f,
    animate: Boolean = true,
    /** Horizontal band (fractions of width) where rockets launch; keep it clear of text. */
    launchBand: ClosedFloatingPointRange<Float> = 0.18f..0.82f,
) {
    val sim = remember(seed, launchBand) { Sky(Random(seed), launchBand).also { it.prewarm(prewarmSeconds, intensity) } }
    var frame by remember { mutableLongStateOf(0L) }

    if (animate) {
        LaunchedEffect(sim, intensity) {
            var last = 0L
            while (true) {
                withFrameNanos { now ->
                    val dt = if (last == 0L) 0f else min((now - last) / 1_000_000_000f, 0.05f)
                    last = now
                    sim.step(dt, intensity)
                    frame = now
                }
            }
        }
    }

    Canvas(modifier) {
        @Suppress("UNUSED_EXPRESSION") frame // read so every frame redraws
        drawBackdrop()
        sim.draw(this)
    }
}

private fun DrawScope.drawBackdrop() {
    drawRect(Brush.verticalGradient(0f to PF.NightDeep, 0.55f to PF.Night, 1f to PF.Horizon))
    // A faint warm glow low on the horizon, like a town at night.
    drawRect(
        Brush.radialGradient(
            listOf(PF.Accent.copy(alpha = 0.06f), Color.Transparent),
            center = Offset(size.width * 0.5f, size.height * 1.15f),
            radius = size.width * 0.6f,
        )
    )
}

private class Sky(private val rnd: Random, private val band: ClosedFloatingPointRange<Float>) {
    private class Star(val x: Float, val y: Float, val r: Float, val phase: Float, val speed: Float, val base: Float)
    private class Rocket(var x: Float, var y: Float, var vx: Float, var vy: Float, val color: Color, val kind: Int)
    private class Spark(
        var x: Float, var y: Float, var vx: Float, var vy: Float,
        var life: Float, val maxLife: Float, val color: Color, val width: Float,
        val drag: Float, val gravity: Float, val streak: Float, val twinkle: Boolean,
    )

    private val stars = List(150) {
        Star(rnd.nextFloat() * 2f, rnd.nextFloat() * 0.85f, 0.6f + rnd.nextFloat() * 1.3f,
            rnd.nextFloat() * 6.28f, 0.6f + rnd.nextFloat() * 1.6f, 0.12f + rnd.nextFloat() * 0.35f)
    }
    private val rockets = ArrayList<Rocket>()
    private val sparks = ArrayList<Spark>()
    private var time = 0f
    private var nextLaunch = 0.3f
    private var aspect = 16f / 9f

    fun prewarm(seconds: Float, intensity: Float) {
        var t = 0f
        while (t < seconds) { step(1f / 30f, intensity); t += 1f / 30f }
    }

    fun step(dt: Float, intensity: Float) {
        time += dt
        nextLaunch -= dt
        if (nextLaunch <= 0f && sparks.size < 520) {
            launch()
            val gap = 1.5f + rnd.nextFloat() * 1.6f
            nextLaunch = gap / max(intensity, 0.15f)
        }
        val rIt = rockets.iterator()
        while (rIt.hasNext()) {
            val r = rIt.next()
            r.vy += 0.42f * dt
            r.x += r.vx * dt; r.y += r.vy * dt
            if (rnd.nextFloat() < 0.8f) { // ember trail
                sparks += Spark(r.x, r.y, (rnd.nextFloat() - 0.5f) * 0.02f, 0.02f, 0.5f, 0.5f,
                    PF.Accent.copy(alpha = 0.7f), 1.1f, 2.5f, 0.05f, 0f, false)
            }
            if (r.vy >= -0.04f) { burst(r); rIt.remove() }
        }
        val sIt = sparks.iterator()
        while (sIt.hasNext()) {
            val s = sIt.next()
            s.life -= dt
            if (s.life <= 0f) { sIt.remove(); continue }
            val d = 1f - s.drag * dt
            s.vx *= d; s.vy = s.vy * d + s.gravity * dt
            s.x += s.vx * dt; s.y += s.vy * dt
        }
    }

    private fun launch() {
        val x = (band.start + rnd.nextFloat() * (band.endInclusive - band.start)) * aspect
        val apex = 0.14f + rnd.nextFloat() * 0.26f
        val vy = -sqrt(2f * 0.42f * (1.02f - apex))
        val palette = PF.Sparks
        rockets += Rocket(x, 1.02f, (rnd.nextFloat() - 0.5f) * 0.05f, vy, palette[rnd.nextInt(palette.size)], rnd.nextInt(10))
    }

    private fun burst(r: Rocket) {
        when {
            r.kind < 4 -> peony(r)
            r.kind < 7 -> willow(r)
            else -> ring(r)
        }
        // A soft white flash at the break.
        sparks += Spark(r.x, r.y, 0f, 0f, 0.18f, 0.18f, Color.White.copy(alpha = 0.55f), 14f, 0f, 0f, 0f, false)
    }

    private fun peony(r: Rocket) {
        val n = 70
        val speed = 0.2f + rnd.nextFloat() * 0.06f
        for (i in 0 until n) {
            val a = (i.toFloat() / n) * 2f * PI.toFloat() + rnd.nextFloat() * 0.1f
            val s = speed * (0.55f + rnd.nextFloat() * 0.45f) // filled sphere, seen from the side
            val life = 1.5f + rnd.nextFloat() * 0.7f
            sparks += Spark(r.x, r.y, cos(a) * s, sin(a) * s, life, life, r.color, 1.9f, 1.25f, 0.075f, 0.05f, rnd.nextFloat() < 0.25f)
        }
    }

    private fun willow(r: Rocket) {
        val n = 54
        val gold = PF.Accent
        for (i in 0 until n) {
            val a = (i.toFloat() / n) * 2f * PI.toFloat() + rnd.nextFloat() * 0.12f
            val s = 0.15f * (0.6f + rnd.nextFloat() * 0.4f)
            val life = 2.8f + rnd.nextFloat() * 0.9f
            sparks += Spark(r.x, r.y, cos(a) * s, sin(a) * s - 0.02f, life, life, gold, 1.5f, 1.6f, 0.05f, 0.12f, true)
        }
    }

    private fun ring(r: Rocket) {
        val n = 48
        val tilt = 0.35f + rnd.nextFloat() * 0.4f
        val speed = 0.19f
        for (i in 0 until n) {
            val a = (i.toFloat() / n) * 2f * PI.toFloat()
            val life = 1.6f + rnd.nextFloat() * 0.3f
            sparks += Spark(r.x, r.y, cos(a) * speed, sin(a) * speed * tilt, life, life, r.color, 2f, 1.1f, 0.06f, 0.04f, false)
        }
        // A small contrasting pistil in the middle.
        for (i in 0 until 16) {
            val a = rnd.nextFloat() * 2f * PI.toFloat(); val s = 0.05f * rnd.nextFloat()
            sparks += Spark(r.x, r.y, cos(a) * s, sin(a) * s, 1.1f, 1.1f, Color(0xFFF2E6CF), 1.4f, 1.4f, 0.05f, 0f, true)
        }
    }

    fun draw(scope: DrawScope) = with(scope) {
        val h = size.height
        aspect = size.width / h
        stars.forEach { s ->
            val x = (s.x % aspect) * h
            val a = s.base * (0.65f + 0.35f * sin(time * s.speed + s.phase))
            drawCircle(Color.White.copy(alpha = a), radius = s.r * h / 1080f * 1.4f, center = Offset(x, s.y * h))
        }
        val px = h / 1080f
        rockets.forEach { r ->
            drawCircle(Color(0xFFFFF4DD), radius = 2.2f * px, center = Offset(r.x * h, r.y * h))
        }
        sparks.forEach { s ->
            val t = s.life / s.maxLife // 1 at birth, 0 at death
            var alpha = (t * t * 1.2f).coerceIn(0f, 1f)
            if (s.twinkle && t < 0.55f) alpha *= if (((time * 18f + s.x * 50f).toInt() and 1) == 0) 1f else 0.25f
            if (s.width >= 10f) { // break flash
                drawCircle(s.color.copy(alpha = s.color.alpha * t), radius = s.width * px * (2f - t), center = Offset(s.x * h, s.y * h), blendMode = BlendMode.Plus)
                return@forEach
            }
            val head = Offset(s.x * h, s.y * h)
            val tail = Offset((s.x - s.vx * s.streak * 4f) * h, (s.y - s.vy * s.streak * 4f) * h)
            val color = s.color.copy(alpha = s.color.alpha * alpha)
            if (s.streak > 0f) {
                drawLine(color.copy(alpha = color.alpha * 0.55f), tail, head, strokeWidth = s.width * px, cap = StrokeCap.Round, blendMode = BlendMode.Plus)
            }
            drawCircle(color, radius = s.width * px * 0.9f, center = head, blendMode = BlendMode.Plus)
        }
    }
}
