package com.processorfreedom.pffireworks.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.platform.LocalInspectionMode
import androidx.compose.ui.unit.dp
import com.processorfreedom.pffireworks.ui.theme.PF
import com.processorfreedom.pffireworks.ui.theme.Space
import com.processorfreedom.pffireworks.ui.theme.Type

/** First-run / no-drive screen. Written for a store owner holding a TV remote. */
@Composable
fun SetupScreen(emptyDriveAt: String?, onChooseFolder: () -> Unit, onRetry: () -> Unit, animate: Boolean = true) {
    val focus = remember { FocusRequester() }
    Box(Modifier.fillMaxSize()) {
        FireworksSky(Modifier.fillMaxSize(), intensity = 0.35f, seed = 21, animate = animate, launchBand = 0.44f..0.56f)
        Column(Modifier.fillMaxSize().padding(Space.Edge)) {
            BrandLockup()
            Spacer(Modifier.weight(0.8f))
            Row(verticalAlignment = Alignment.Top) {
                Column(Modifier.weight(1.15f)) {
                    Text(if (emptyDriveAt == null) "WELCOME" else "ALMOST THERE", style = Type.Eyebrow.copy(color = PF.Accent))
                    Spacer(Modifier.height(18.dp))
                    Text(
                        if (emptyDriveAt == null) "Plug in your PF Fireworks drive." else "Your drive has no demos yet.",
                        style = Type.Title.copy(fontSize = Type.Title.fontSize * 1.2f, lineHeight = Type.Title.lineHeight * 1.2f),
                    )
                    Spacer(Modifier.height(16.dp))
                    Text(
                        if (emptyDriveAt == null)
                            "The player finds it on its own. Demos start the moment a customer scans a product."
                        else
                            "Found the PFFireworks folder ($emptyDriveAt), but no videos in it. Add videos to PFFireworks/videos and plug it back in.",
                        style = Type.Body,
                    )
                    Spacer(Modifier.height(32.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        PFButton("Look again", onRetry, Modifier.focusRequester(focus))
                        PFButton("Choose the drive folder", onChooseFolder)
                    }
                }
                Spacer(Modifier.width(72.dp))
                Column(Modifier.weight(1f).padding(top = 30.dp)) {
                    Step(1, "Plug the USB drive into the TV box", "Use a powered USB hub if the box has one port and you also use a wired scanner.")
                    Step(2, "Wait a few seconds", "The drive is detected automatically. This screen disappears.")
                    Step(3, "Still here?", "Choose the drive folder once. Pick the drive, or the PFFireworks folder on it.")
                }
            }
            Spacer(Modifier.weight(1.2f))
        }
    }
    if (!LocalInspectionMode.current) LaunchedEffect(Unit) { runCatching { focus.requestFocus() } }
}

@Composable
private fun Step(number: Int, title: String, body: String) {
    Row(Modifier.padding(bottom = 22.dp)) {
        Text("%02d".format(number), style = Type.Numeral.copy(color = PF.Accent, fontSize = Type.Meta.fontSize * 1.5f, lineHeight = Type.Meta.lineHeight * 1.3f))
        Spacer(Modifier.width(18.dp))
        Column {
            Text(title, style = Type.Heading.copy(fontSize = Type.Meta.fontSize * 1.3f))
            Spacer(Modifier.height(4.dp))
            Text(body, style = Type.Meta.copy(color = PF.InkFaint))
        }
    }
}
