package com.processorfreedom.pffireworks.ui

import android.net.Uri
import androidx.annotation.OptIn
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.media3.common.MediaItem
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.ui.AspectRatioFrameLayout
import androidx.media3.ui.PlayerView
import com.processorfreedom.pffireworks.R

/**
 * The idle screen's background: a muted, seamlessly looping fireworks film bundled with the
 * app. Its first frame shows at once (and is all that's drawn when [animate] is off); if the
 * box can't play it, the drawn fireworks sky takes over.
 */
@Composable
fun IdleBackdrop(animate: Boolean, modifier: Modifier = Modifier) {
    var failed by remember { mutableStateOf(false) }
    Box(modifier.fillMaxSize().background(Color.Black)) {
        if (failed) {
            FireworksSky(Modifier.fillMaxSize(), intensity = 1f, animate = animate, launchBand = 0.6f..0.9f)
        } else {
            Image(
                painterResource(R.drawable.idle_poster), contentDescription = null,
                contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize(),
            )
            if (animate) LoopingVideo(onFailed = { failed = true })
        }
        // Keeps the headline and store name readable over bright bursts.
        Box(Modifier.fillMaxSize().background(Brush.horizontalGradient(0f to Color.Black.copy(alpha = 0.72f), 0.6f to Color.Transparent)))
        Box(Modifier.fillMaxSize().background(Brush.verticalGradient(0.6f to Color.Transparent, 1f to Color.Black.copy(alpha = 0.6f))))
    }
}

@OptIn(UnstableApi::class)
@Composable
private fun LoopingVideo(onFailed: () -> Unit) {
    val context = LocalContext.current
    val lifecycle = LocalLifecycleOwner.current.lifecycle
    val player = remember {
        ExoPlayer.Builder(context).build().apply {
            setMediaItem(MediaItem.fromUri(Uri.parse("android.resource://${context.packageName}/${R.raw.idle_fireworks}")))
            repeatMode = Player.REPEAT_MODE_ONE
            volume = 0f
            playWhenReady = true
            prepare()
        }
    }
    DisposableEffect(player, lifecycle) {
        val errors = object : Player.Listener {
            override fun onPlayerError(error: PlaybackException) = onFailed()
        }
        // Only plays while the app is on screen; released as soon as a demo starts.
        val visibility = LifecycleEventObserver { _, event ->
            when (event) {
                Lifecycle.Event.ON_START -> player.play()
                Lifecycle.Event.ON_STOP -> player.pause()
                else -> Unit
            }
        }
        player.addListener(errors)
        lifecycle.addObserver(visibility)
        onDispose {
            lifecycle.removeObserver(visibility)
            player.removeListener(errors)
            player.release()
        }
    }
    AndroidView(
        factory = {
            PlayerView(it).apply {
                useController = false
                resizeMode = AspectRatioFrameLayout.RESIZE_MODE_ZOOM
                setShutterBackgroundColor(android.graphics.Color.TRANSPARENT)
                setKeepContentOnPlayerReset(true)
                this.player = player
            }
        },
        modifier = Modifier.fillMaxSize(),
    )
}
