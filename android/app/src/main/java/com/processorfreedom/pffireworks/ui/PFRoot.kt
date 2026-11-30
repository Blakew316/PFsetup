package com.processorfreedom.pffireworks.ui

import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.togetherWith
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import com.processorfreedom.pffireworks.Stage
import com.processorfreedom.pffireworks.UiState
import com.processorfreedom.pffireworks.ui.theme.PF

/** Everything on screen, driven purely by [UiState] (so it can be previewed and screenshot-tested). */
@Composable
fun PFRoot(
    state: UiState,
    actions: PFActions,
    autoStartEnabled: Boolean = false,
    animate: Boolean = true,
) {
    Box(Modifier.fillMaxSize().background(PF.Night)) {
        AnimatedContent(
            targetState = state.stage,
            contentKey = { stage -> if (stage is Stage.Playing) "playing" else stage::class.simpleName },
            transitionSpec = { fadeIn(tween(450)) togetherWith fadeOut(tween(350)) },
            label = "stage",
        ) { stage ->
            when (stage) {
                Stage.Loading -> FireworksSky(Modifier.fillMaxSize(), intensity = 0.25f, animate = animate)
                is Stage.Activation -> ActivationScreen(stage, actions.activationDigit, actions.activationDelete, actions.activate, animate)
                Stage.Idle -> IdleScreen(state, animate)
                is Stage.Playing -> PlayerScreen(
                    product = stage.product,
                    uri = if (stage.product.stream.isNotEmpty()) android.net.Uri.parse(stage.product.stream)
                        else if (stage.product.youtube.isNotEmpty() || stage.product.embed.isNotEmpty()) null
                        else state.library?.let { lib -> runCatching { lib.uriFor(stage.product) }.getOrNull() },
                    playId = stage.playId,
                    showcase = stage.showcase,
                    muted = state.muted,
                    showPrice = state.showPrice,
                    onEnded = actions.playbackEnded,
                    onFailed = { actions.playbackFailed(stage.product.name) },
                )
            }
        }
        NoticeOverlay(state.notice)
        SettingsPanel(
            state = state,
            onToggleSound = actions.toggleSound,
            onReload = actions.reload,
            onChooseFolder = actions.chooseFolder,
            onAutoStart = actions.autoStart,
            onPairPhone = actions.pairPhone,
            autoStartEnabled = autoStartEnabled,
            onClose = actions.closeSettings,
        )
        PairingScreen(state.pairing, onForget = actions.forgetPhones, onClose = actions.closePairing)
    }
}

data class PFActions(
    val reload: () -> Unit = {},
    val chooseFolder: () -> Unit = {},
    val toggleSound: () -> Unit = {},
    val autoStart: () -> Unit = {},
    val closeSettings: () -> Unit = {},
    val playbackEnded: () -> Unit = {},
    val playbackFailed: (String) -> Unit = {},
    val pairPhone: () -> Unit = {},
    val closePairing: () -> Unit = {},
    val forgetPhones: () -> Unit = {},
    val activationDigit: (Char) -> Unit = {},
    val activationDelete: () -> Unit = {},
    val activate: () -> Unit = {},
)
