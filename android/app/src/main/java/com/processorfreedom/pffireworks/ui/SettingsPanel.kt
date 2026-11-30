package com.processorfreedom.pffireworks.ui

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInHorizontally
import androidx.compose.animation.slideOutHorizontally
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalInspectionMode
import androidx.compose.ui.unit.dp
import com.processorfreedom.pffireworks.UiState
import com.processorfreedom.pffireworks.ui.theme.PF
import com.processorfreedom.pffireworks.ui.theme.Type

/** Staff settings: opened with OK / Menu on the remote from the idle screen. */
@Composable
fun SettingsPanel(
    state: UiState,
    onToggleSound: () -> Unit,
    onReload: () -> Unit,
    onChooseFolder: () -> Unit,
    onAutoStart: () -> Unit,
    onPairPhone: () -> Unit,
    autoStartEnabled: Boolean,
    onClose: () -> Unit,
) {
    val first = remember { FocusRequester() }
    Box(Modifier.fillMaxSize()) {
        AnimatedVisibility(state.settingsOpen, enter = fadeIn(), exit = fadeOut()) {
            Box(Modifier.fillMaxSize().background(Color.Black.copy(alpha = 0.45f)))
        }
        AnimatedVisibility(
            state.settingsOpen,
            enter = slideInHorizontally { it / 3 } + fadeIn(),
            exit = slideOutHorizontally { it / 3 } + fadeOut(),
            modifier = Modifier.align(Alignment.CenterEnd),
        ) {
            Column(
                Modifier
                    .width(400.dp)
                    .fillMaxHeight()
                    .background(PF.GlassStrong)
                    .drawBehind { drawLine(PF.Hairline, Offset(0f, 0f), Offset(0f, size.height), strokeWidth = 1.dp.toPx()) }
                    .padding(horizontal = 36.dp, vertical = 40.dp),
            ) {
                BrandLockup()
                Spacer(Modifier.height(32.dp))
                Text("PLAYER SETTINGS", style = Type.Eyebrow.copy(color = PF.Accent))
                Spacer(Modifier.height(10.dp))
                Text(state.store.name, style = Type.Heading)
                Spacer(Modifier.height(6.dp))
                val drive = if (state.library != null) "${"%,d".format(state.productCount)} on the drive" else "No drive"
                Text("${"%,d".format(state.catalogCount)} catalogue demos  ·  $drive", style = Type.Meta)
                val warnings = state.library?.index?.warnings.orEmpty()
                if (warnings.isNotEmpty()) {
                    Spacer(Modifier.height(6.dp))
                    Text("${warnings.size} drive issue${if (warnings.size == 1) "" else "s"}: ${warnings.first()}",
                        style = Type.Meta.copy(color = PF.Danger), maxLines = 2)
                }
                Spacer(Modifier.height(28.dp))
                val wide = Modifier.fillMaxWidth()
                PFButton("Sound", onToggleSound, wide.focusRequester(first), detail = if (state.muted) "Off" else "On")
                Spacer(Modifier.height(10.dp))
                PFButton("Reload the drive", onReload, wide)
                Spacer(Modifier.height(10.dp))
                PFButton("Choose the drive folder", onChooseFolder, wide)
                Spacer(Modifier.height(10.dp))
                PFButton("Start when the TV box turns on", onAutoStart, wide, detail = if (autoStartEnabled) "On" else "Off")
                if (state.pairing.available) {
                    Spacer(Modifier.height(10.dp))
                    PFButton("Phone scanner", onPairPhone, wide, detail = if (state.pairing.paired) "Paired" else "Pair")
                }
                Spacer(Modifier.weight(1f))
                PFButton("Close", onClose, wide)
                Spacer(Modifier.height(18.dp))
                Text("PF Fireworks by Processor Freedom", style = Type.Eyebrow)
            }
        }
    }
    if (state.settingsOpen && !LocalInspectionMode.current) LaunchedEffect(Unit) { runCatching { first.requestFocus() } }
}
