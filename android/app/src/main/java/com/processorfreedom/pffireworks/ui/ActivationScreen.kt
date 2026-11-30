package com.processorfreedom.pffireworks.ui

import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsFocusedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.scale
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalInspectionMode
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.processorfreedom.pffireworks.Stage
import com.processorfreedom.pffireworks.account.DeviceAccount
import com.processorfreedom.pffireworks.ui.theme.PF
import com.processorfreedom.pffireworks.ui.theme.Space
import com.processorfreedom.pffireworks.ui.theme.Type

/**
 * First-run screen: the 6-digit code from the merchant's email. Typed with the remote's number keys,
 * or with only arrows + OK on the on-screen keypad (Fire TV remotes have no number keys).
 */
@Composable
fun ActivationScreen(
    stage: Stage.Activation,
    onDigit: (Char) -> Unit,
    onDelete: () -> Unit,
    onActivate: () -> Unit,
    animate: Boolean = true,
) {
    val first = remember { FocusRequester() }
    Box(Modifier.fillMaxSize()) {
        FireworksSky(Modifier.fillMaxSize(), intensity = 0.35f, seed = 21, animate = animate, launchBand = 0.44f..0.56f)
        Column(Modifier.fillMaxSize().padding(Space.Edge)) {
            BrandLockup()
            Spacer(Modifier.weight(0.8f))
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1.2f)) {
                    Text("WELCOME", style = Type.Eyebrow.copy(color = PF.Accent))
                    Spacer(Modifier.height(18.dp))
                    Text(
                        "Activate PF Fireworks",
                        style = Type.Title.copy(fontSize = Type.Title.fontSize * 1.2f, lineHeight = Type.Title.lineHeight * 1.2f),
                    )
                    Spacer(Modifier.height(12.dp))
                    Text("Enter the 6-digit code from your email", style = Type.Body)
                    Spacer(Modifier.height(28.dp))
                    CodeBoxes(stage.code)
                    Spacer(Modifier.height(20.dp))
                    when {
                        stage.busy -> Text("Activating…", style = Type.Meta.copy(color = PF.Ink))
                        stage.error != null -> Text(stage.error, style = Type.Meta.copy(color = PF.Danger), modifier = Modifier.widthIn(max = 460.dp))
                        else -> Text("Use the number keys on the remote, or the keypad.", style = Type.Meta.copy(color = PF.InkFaint))
                    }
                }
                Spacer(Modifier.width(56.dp))
                Keypad(first, onDigit, onDelete, onActivate)
            }
            Spacer(Modifier.weight(1.2f))
        }
    }
    if (!LocalInspectionMode.current) LaunchedEffect(Unit) { runCatching { first.requestFocus() } }
}

/** Six boxes; the next one to fill carries the accent outline. */
@Composable
private fun CodeBoxes(code: String) {
    Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        repeat(DeviceAccount.CODE_LENGTH) { i ->
            val shape = RoundedCornerShape(12.dp)
            val next = i == code.length
            Box(
                Modifier.size(width = 54.dp, height = 66.dp)
                    .background(Color.White.copy(alpha = if (i < code.length) 0.06f else 0.02f), shape)
                    .border(if (next) 1.5.dp else 1.dp, if (next) PF.Accent else PF.HairlineStrong, shape),
                contentAlignment = Alignment.Center,
            ) {
                Text(code.getOrNull(i)?.toString().orEmpty(), style = Type.Numeral.copy(fontSize = Type.Numeral.fontSize * 1.2f))
            }
        }
    }
}

/** 1-9, then Delete 0 Activate: a phone-style pad the remote's arrows move around naturally. */
@Composable
private fun Keypad(first: FocusRequester, onDigit: (Char) -> Unit, onDelete: () -> Unit, onActivate: () -> Unit) {
    val rows = listOf("123", "456", "789")
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        rows.forEach { row ->
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                row.forEach { d ->
                    PadKey(d.toString(), { onDigit(d) }, if (d == '1') Modifier.focusRequester(first) else Modifier)
                }
            }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            PadKey("Delete", onDelete, small = true)
            PadKey("0", { onDigit('0') })
            PadKey("Activate", onActivate, small = true, accent = true)
        }
    }
}

@Composable
private fun PadKey(
    label: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    small: Boolean = false,
    accent: Boolean = false,
    width: Dp = 92.dp,
) {
    val interaction = remember { MutableInteractionSource() }
    val focused by interaction.collectIsFocusedAsState()
    val lift by animateFloatAsState(if (focused) 1.05f else 1f, tween(160), label = "lift")
    val shape = RoundedCornerShape(12.dp)
    Box(
        modifier
            .scale(lift)
            .size(width = width, height = 54.dp)
            .background(if (focused) PF.AccentSoft else Color.White.copy(alpha = 0.03f), shape)
            .border(1.dp, if (focused || accent) PF.Accent else PF.HairlineStrong, shape)
            .clickable(interactionSource = interaction, indication = null, onClick = onClick),
        contentAlignment = Alignment.Center,
    ) {
        Text(label, style = if (small) Type.Meta.copy(color = PF.Ink) else Type.Heading.copy(fontSize = Type.Heading.fontSize * 1.2f))
    }
}
