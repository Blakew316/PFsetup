package com.processorfreedom.pffireworks.ui

import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsFocusedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.scale
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.processorfreedom.pffireworks.ui.theme.PF
import com.processorfreedom.pffireworks.ui.theme.Type
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.sin

/** The PF monogram: a thin dotted burst ring around the letters, drawn rather than shipped as an image. */
@Composable
fun PFMark(size: Dp = 44.dp, modifier: Modifier = Modifier) {
    Box(modifier.size(size), contentAlignment = Alignment.Center) {
        Canvas(Modifier.size(size)) {
            val r = this.size.minDimension / 2f
            val rays = 24
            for (i in 0 until rays) {
                val a = i * 2f * PI.toFloat() / rays
                for (t in 0..2) {
                    val d = r * (0.80f + t * 0.09f)
                    drawCircle(PF.Accent.copy(alpha = 0.35f + t * 0.25f), radius = r * 0.028f,
                        center = Offset(center.x + d * cos(a), center.y + d * sin(a)))
                }
            }
        }
        Text("PF", style = Type.Heading.copy(fontSize = (size.value * 0.30f).sp(), color = PF.Ink))
    }
}

private fun Float.sp() = androidx.compose.ui.unit.TextUnit(this, androidx.compose.ui.unit.TextUnitType.Sp)

/** Brand lockup used in screen corners: mark + "PF FIREWORKS". */
@Composable
fun BrandLockup(modifier: Modifier = Modifier) {
    Row(modifier, verticalAlignment = Alignment.CenterVertically) {
        PFMark(34.dp)
        Spacer(Modifier.width(12.dp))
        Text("PF FIREWORKS", style = Type.Eyebrow.copy(color = PF.InkMuted))
    }
}

/** A short accent rule: the brand color appears as a line, never a block. */
@Composable
fun AccentRule(width: Dp = 40.dp, modifier: Modifier = Modifier) {
    Box(modifier.width(width).height(2.dp).background(PF.Accent, RoundedCornerShape(1.dp)))
}

/** Hairline-bordered glass container. */
@Composable
fun Glass(modifier: Modifier = Modifier, strong: Boolean = false, content: @Composable () -> Unit) {
    val shape = RoundedCornerShape(16.dp)
    Box(
        modifier
            .background(if (strong) PF.GlassStrong else PF.Glass, shape)
            .border(1.dp, PF.Hairline, shape),
    ) { content() }
}

/** TV-friendly button: hairline at rest, accent outline and a gentle lift when focused by the remote. */
@Composable
fun PFButton(
    label: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    detail: String? = null,
) {
    val interaction = remember { MutableInteractionSource() }
    val focused by interaction.collectIsFocusedAsState()
    val lift by animateFloatAsState(if (focused) 1.03f else 1f, tween(160), label = "lift")
    val shape = RoundedCornerShape(12.dp)
    Row(
        modifier
            .scale(lift)
            .background(if (focused) PF.AccentSoft else Color.White.copy(alpha = 0.03f), shape)
            .border(1.dp, if (focused) PF.Accent else PF.HairlineStrong, shape)
            .clickable(interactionSource = interaction, indication = null, onClick = onClick)
            .padding(horizontal = 18.dp, vertical = 11.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.SpaceBetween,
    ) {
        Text(label, style = Type.Meta.copy(color = PF.Ink))
        if (detail != null) {
            Spacer(Modifier.width(24.dp))
            Text(detail, style = Type.Meta.copy(color = if (focused) PF.Accent else PF.InkFaint))
        }
    }
}

/** Minimal barcode glyph with a slow scanning line: tells customers what to do without words. */
@Composable
fun ScanGlyph(modifier: Modifier = Modifier, width: Dp = 64.dp, height: Dp = 40.dp) {
    val sweep by rememberInfiniteTransition(label = "scan").animateFloat(
        0f, 1f, infiniteRepeatable(tween(2200, easing = LinearEasing), RepeatMode.Reverse), label = "sweep",
    )
    Canvas(modifier.size(width, height)) {
        val bars = listOf(2f, 1f, 3f, 1f, 1f, 2f, 1f, 3f, 2f, 1f, 1f, 2f, 3f, 1f, 2f)
        val unit = size.width / (bars.sum() + bars.size)
        var x = 0f
        bars.forEachIndexed { i, w ->
            if (i % 2 == 0) drawRect(PF.Ink.copy(alpha = 0.75f), topLeft = Offset(x, 0f),
                size = androidx.compose.ui.geometry.Size(w * unit, size.height))
            x += (w + 1) * unit
        }
        val y = size.height * sweep
        drawLine(PF.Accent, Offset(-4f, y), Offset(size.width + 4f, y), strokeWidth = 2.5f, cap = StrokeCap.Round)
    }
}

/** Thin progress line for video playback. */
@Composable
fun HairlineProgress(progress: Float, modifier: Modifier = Modifier) {
    Canvas(modifier.height(2.dp)) {
        drawRect(Color.White.copy(alpha = 0.12f))
        drawRect(PF.Accent, size = androidx.compose.ui.geometry.Size(size.width * progress.coerceIn(0f, 1f), size.height))
    }
}

/** Small speaker-off glyph. */
@Composable
fun MutedGlyph(modifier: Modifier = Modifier, color: Color = PF.InkMuted) {
    Canvas(modifier.size(18.dp)) {
        val w = size.width; val h = size.height
        val body = androidx.compose.ui.graphics.Path().apply {
            moveTo(w * 0.08f, h * 0.36f); lineTo(w * 0.28f, h * 0.36f); lineTo(w * 0.52f, h * 0.14f)
            lineTo(w * 0.52f, h * 0.86f); lineTo(w * 0.28f, h * 0.64f); lineTo(w * 0.08f, h * 0.64f); close()
        }
        drawPath(body, color)
        drawLine(color, Offset(w * 0.66f, h * 0.36f), Offset(w * 0.94f, h * 0.64f), strokeWidth = 1.6f * density, cap = StrokeCap.Round)
        drawLine(color, Offset(w * 0.94f, h * 0.36f), Offset(w * 0.66f, h * 0.64f), strokeWidth = 1.6f * density, cap = StrokeCap.Round)
    }
}

