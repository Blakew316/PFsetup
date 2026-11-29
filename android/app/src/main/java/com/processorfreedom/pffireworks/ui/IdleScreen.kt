package com.processorfreedom.pffireworks.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import com.processorfreedom.pffireworks.UiState
import com.processorfreedom.pffireworks.ui.theme.PF
import com.processorfreedom.pffireworks.ui.theme.Space
import com.processorfreedom.pffireworks.ui.theme.Type

/** The attract screen: a quiet fireworks sky, one line, the store's name. */
@Composable
fun IdleScreen(state: UiState, animate: Boolean = true) {
    Box(Modifier.fillMaxSize()) {
        FireworksSky(Modifier.fillMaxSize(), intensity = 1f, animate = animate, launchBand = 0.6f..0.9f)

        Column(Modifier.fillMaxSize().padding(Space.Edge)) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                BrandLockup()
                Spacer(Modifier.weight(1f))
                if (state.muted) {
                    MutedGlyph()
                    Spacer(Modifier.width(10.dp))
                    Text("SOUND OFF", style = Type.Eyebrow)
                }
            }

            Spacer(Modifier.weight(1f))

            Column(Modifier.widthIn(max = 600.dp)) {
                Text(
                    buildAnnotatedString {
                        append("Scan any firework\n")
                        withStyle(SpanStyle(color = PF.InkMuted)) { append("to see it light up the sky.") }
                    },
                    style = Type.Hero,
                )
            }

            Spacer(Modifier.weight(0.7f))

            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.SpaceBetween) {
                Text(state.store.name, style = Type.Heading)
                // Staff pairing code, on its own, until a phone has paired once.
                if (state.pairing.available && !state.pairing.paired && state.pairing.url.isNotEmpty()) {
                    PairingCard(state.pairing)
                }
            }
        }
    }
}
