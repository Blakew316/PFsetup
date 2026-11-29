package com.processorfreedom.pffireworks.ui.theme

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.em
import androidx.compose.ui.unit.sp
import com.processorfreedom.pffireworks.R

/**
 * PF Fireworks design tokens: the only place colors and type are defined.
 *
 * Direction: a dark, quiet stage that lets the fireworks supply the color. The
 * brand accent is used in thin lines, small marks and type, never as large filled
 * areas. To apply Processor Freedom's official palette, change the values in
 * [Brand] only; everything else derives from it.
 */
object Brand {
    /** Primary brand accent (placeholder: warm ember gold until the official PF value is supplied). */
    val Accent = Color(0xFFE9B65C)
    /** Secondary brand accent (placeholder: cool electric blue), used sparingly in particles and focus rings. */
    val Secondary = Color(0xFF7FA8FF)
}

object PF {
    // Stage
    val Night = Color(0xFF0A0B10)
    val NightDeep = Color(0xFF050609)
    val Horizon = Color(0xFF15131C)

    // Glass surfaces: barely there, defined mostly by a hairline
    val Glass = Color(0xFF0E1016).copy(alpha = 0.72f)
    val GlassStrong = Color(0xFF0E1016).copy(alpha = 0.97f)
    val Hairline = Color.White.copy(alpha = 0.09f)
    val HairlineStrong = Color.White.copy(alpha = 0.16f)

    // Type
    val Ink = Color(0xFFF4F1EA)
    val InkMuted = Color(0xFFA9A49C)
    val InkFaint = Color(0xFF6F6B66)

    val Accent = Brand.Accent
    val AccentSoft = Brand.Accent.copy(alpha = 0.16f)
    val Secondary = Brand.Secondary
    val Danger = Color(0xFFE88C7D)

    /** Particle colors for the idle fireworks: brand hues first, then classic pyro colors, all slightly desaturated. */
    val Sparks = listOf(
        Brand.Accent, Brand.Accent, Brand.Secondary,
        Color(0xFFF2E6CF), Color(0xFFE77F7A), Color(0xFF9FD8B4), Color(0xFFC6A2F0),
    )
}

object Type {
    private val Display = FontFamily(
        Font(R.font.inter_display_light, FontWeight.Light),
        Font(R.font.inter_display_semibold, FontWeight.SemiBold),
    )
    private val Text = FontFamily(
        Font(R.font.inter_regular, FontWeight.Normal),
        Font(R.font.inter_medium, FontWeight.Medium),
        Font(R.font.inter_semibold, FontWeight.SemiBold),
    )

    // Sized for a TV viewed from 2-3 m (Compose sp on TV is already scaled for 10-foot viewing).
    val Hero = TextStyle(fontFamily = Display, fontWeight = FontWeight.Light, fontSize = 46.sp, lineHeight = 52.sp, letterSpacing = (-0.02).em, color = PF.Ink)
    val Title = TextStyle(fontFamily = Display, fontWeight = FontWeight.SemiBold, fontSize = 30.sp, lineHeight = 36.sp, letterSpacing = (-0.01).em, color = PF.Ink)
    val Heading = TextStyle(fontFamily = Text, fontWeight = FontWeight.SemiBold, fontSize = 17.sp, lineHeight = 23.sp, color = PF.Ink)
    val Body = TextStyle(fontFamily = Text, fontWeight = FontWeight.Normal, fontSize = 14.sp, lineHeight = 21.sp, color = PF.InkMuted)
    val Meta = TextStyle(fontFamily = Text, fontWeight = FontWeight.Medium, fontSize = 12.sp, lineHeight = 17.sp, color = PF.InkMuted)
    /** Small caps-style label: uppercase, generously tracked. */
    val Eyebrow = TextStyle(fontFamily = Text, fontWeight = FontWeight.Medium, fontSize = 10.sp, lineHeight = 14.sp, letterSpacing = 0.24.em, color = PF.InkFaint)
    val Numeral = TextStyle(fontFamily = Display, fontWeight = FontWeight.Light, fontSize = 24.sp, lineHeight = 28.sp, color = PF.Ink)
}

object Space {
    val Edge = 48.dp   // TV overscan-safe margin
    val L = 32.dp
    val M = 20.dp
    val S = 12.dp
    val XS = 6.dp
    val Radius = 18.dp
}
