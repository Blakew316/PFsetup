package com.processorfreedom.pffireworks.ui

import android.net.Uri
import androidx.annotation.OptIn
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInVertically
import androidx.compose.foundation.background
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
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalInspectionMode
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.media3.common.MediaItem
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.ui.AspectRatioFrameLayout
import androidx.media3.ui.PlayerView
import com.processorfreedom.pffireworks.library.Product
import com.processorfreedom.pffireworks.ui.theme.PF
import com.processorfreedom.pffireworks.ui.theme.Space
import com.processorfreedom.pffireworks.ui.theme.Type
import kotlinx.coroutines.delay

/** Full-screen demo with a restrained lower-third: what it is, how big, and (optionally) the price. */
@OptIn(UnstableApi::class)
@Composable
fun PlayerScreen(
    product: Product,
    uri: Uri?,
    playId: Long,
    showcase: Boolean,
    muted: Boolean,
    showPrice: Boolean,
    onEnded: () -> Unit,
    onFailed: () -> Unit,
) {
    var progress by remember { mutableFloatStateOf(0f) }
    var detailsVisible by remember(playId) { mutableStateOf(true) }

    Box(Modifier.fillMaxSize().background(Color.Black)) {
        if (uri != null && !LocalInspectionMode.current) {
            VideoSurface(uri, playId, muted = muted || showcase, onEnded = onEnded, onFailed = onFailed, onProgress = { progress = it })
        } else if (product.youtube.isNotEmpty() && !LocalInspectionMode.current) {
            YouTubeSurface(product.youtube, playId, muted = muted || showcase, onEnded = onEnded, onFailed = onFailed)
        } else if (product.embed.isNotEmpty() && !LocalInspectionMode.current) {
            EmbedSurface(product.embed, playId, muted = muted || showcase, onEnded = onEnded, onFailed = onFailed)
        }

        // Soft scrim only where text sits; the video stays untouched above it.
        Box(
            Modifier.fillMaxSize().background(
                Brush.verticalGradient(0.55f to Color.Transparent, 1f to Color.Black.copy(alpha = 0.78f))
            )
        )

        if (showcase) {
            Row(Modifier.align(Alignment.TopStart).padding(Space.Edge), verticalAlignment = Alignment.CenterVertically) {
                BrandLockup()
                Spacer(Modifier.width(20.dp))
                Text("SHOWCASE  ·  SCAN ANY PRODUCT TO WATCH IT WITH SOUND", style = Type.Eyebrow.copy(color = PF.InkMuted))
            }
        }

        AnimatedVisibility(
            visible = detailsVisible || showcase,
            enter = fadeIn() + slideInVertically { it / 6 },
            exit = fadeOut(),
            modifier = Modifier.align(Alignment.BottomStart),
        ) {
            LowerThird(product, showPrice)
        }

        HairlineProgress(progress, Modifier.fillMaxWidth().align(Alignment.BottomCenter))
    }

    LaunchedEffect(playId) {
        delay(9_000)
        detailsVisible = false // let the fireworks have the screen; the name returns on the next scan
    }
}

@Composable
private fun LowerThird(product: Product, showPrice: Boolean) {
    Row(
        Modifier.fillMaxWidth().padding(start = Space.Edge, end = Space.Edge, bottom = 40.dp),
        verticalAlignment = Alignment.Bottom,
    ) {
        Column(Modifier.weight(1f).widthIn(max = 900.dp)) {
            AccentRule()
            Spacer(Modifier.height(14.dp))
            val eyebrow = listOf(product.category, product.brand).filter { it.isNotBlank() }.joinToString("  ·  ")
            if (eyebrow.isNotEmpty()) {
                Text(eyebrow.uppercase(), style = Type.Eyebrow.copy(color = PF.InkMuted))
                Spacer(Modifier.height(10.dp))
            }
            Text(product.name, style = Type.Title, maxLines = 2, overflow = TextOverflow.Ellipsis)
            val facts = buildList {
                product.shots?.let { add("$it shots") }
                if (product.effects.isNotEmpty()) add(product.effects.joinToString(", ") { it.replaceFirstChar(Char::uppercase) })
            }
            if (facts.isNotEmpty() || product.description.isNotBlank()) {
                Spacer(Modifier.height(10.dp))
                Text((facts + listOfNotNull(product.description.takeIf { it.isNotBlank() })).joinToString("   ·   "),
                    style = Type.Body, maxLines = 2, overflow = TextOverflow.Ellipsis)
            }
        }
        if (showPrice && product.price.isNotBlank()) {
            Spacer(Modifier.width(40.dp))
            Column(horizontalAlignment = Alignment.End) {
                Text("PRICE", style = Type.Eyebrow)
                Spacer(Modifier.height(6.dp))
                Text(product.price, style = Type.Numeral.copy(color = PF.Ink))
            }
        }
    }
}

@OptIn(UnstableApi::class)
@Composable
private fun VideoSurface(
    uri: Uri,
    playId: Long,
    muted: Boolean,
    onEnded: () -> Unit,
    onFailed: () -> Unit,
    onProgress: (Float) -> Unit,
) {
    val context = LocalContext.current
    val player = remember { ExoPlayer.Builder(context).build().apply { playWhenReady = true } }

    DisposableEffect(player) {
        val listener = object : Player.Listener {
            override fun onPlaybackStateChanged(state: Int) { if (state == Player.STATE_ENDED) onEnded() }
            override fun onPlayerError(error: PlaybackException) = onFailed()
        }
        player.addListener(listener)
        onDispose { player.removeListener(listener); player.release() }
    }
    LaunchedEffect(playId) {
        player.setMediaItem(MediaItem.fromUri(uri))
        player.prepare()
        player.play()
    }
    LaunchedEffect(muted) { player.volume = if (muted) 0f else 1f }
    LaunchedEffect(player) {
        while (true) {
            val duration = player.duration
            if (duration > 0) onProgress(player.currentPosition.toFloat() / duration)
            delay(200)
        }
    }

    AndroidView(
        factory = {
            PlayerView(it).apply {
                useController = false
                resizeMode = AspectRatioFrameLayout.RESIZE_MODE_FIT
                setShutterBackgroundColor(android.graphics.Color.BLACK)
                setKeepContentOnPlayerReset(true)
                this.player = player
                keepScreenOn = true
            }
        },
        modifier = Modifier.fillMaxSize(),
    )
}
