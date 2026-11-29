package com.processorfreedom.pffireworks.ui

import android.annotation.SuppressLint
import android.os.Handler
import android.os.Looper
import android.webkit.JavascriptInterface
import android.webkit.WebChromeClient
import android.webkit.WebView
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.Modifier
import androidx.compose.ui.viewinterop.AndroidView

/**
 * A YouTube demo in YouTube's own embedded player (the IFrame Player API), full screen, no controls.
 * Used for products from the shared catalogue that have a YouTube demo but no file on the drive.
 * Reports the end of the video, or any player error, the same way the drive player does.
 */
@SuppressLint("SetJavaScriptEnabled")
@Composable
fun YouTubeSurface(videoId: String, playId: Long, muted: Boolean, onEnded: () -> Unit, onFailed: () -> Unit) {
    val ended by rememberUpdatedState(onEnded)
    val failed by rememberUpdatedState(onFailed)
    AndroidView(
        factory = { context ->
            WebView(context).apply {
                setBackgroundColor(android.graphics.Color.BLACK)
                keepScreenOn = true
                settings.javaScriptEnabled = true
                settings.domStorageEnabled = true
                settings.mediaPlaybackRequiresUserGesture = false
                webChromeClient = WebChromeClient()
                val main = Handler(Looper.getMainLooper())
                addJavascriptInterface(object {
                    @JavascriptInterface fun ended() { main.post { ended() } }
                    @JavascriptInterface fun failed() { main.post { failed() } }
                }, "PF")
            }
        },
        update = { web ->
            if (web.tag != playId) {
                web.tag = playId
                // Our own page as the embedding origin: YouTube refuses embeds that have none.
                web.loadDataWithBaseURL("https://blakew316.github.io/PFsetup/", page(videoId, muted), "text/html", "utf-8", null)
            }
        },
        onRelease = { it.destroy() },
        modifier = Modifier.fillMaxSize(),
    )
}

/** videoId is checked to be 11 YouTube id characters before it gets here, so it is safe inside the page. */
private fun page(videoId: String, muted: Boolean) = """
<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
<style>html,body{margin:0;height:100%;background:#000;overflow:hidden}#p{width:100vw;height:100vh}</style></head>
<body><div id="p"></div>
<script>
  var tag = document.createElement('script'); tag.src = 'https://www.youtube.com/iframe_api'; tag.onerror = function(){ PF.failed(); };
  document.head.appendChild(tag);
  function onYouTubeIframeAPIReady() {
    new YT.Player('p', { videoId: '$videoId',
      playerVars: { autoplay: 1, controls: 0, rel: 0, playsinline: 1, iv_load_policy: 3, fs: 0, mute: ${if (muted) 1 else 0} },
      events: {
        onReady: function (e) { e.target.playVideo(); },
        onStateChange: function (e) { if (e.data === 0) PF.ended(); },
        onError: function () { PF.failed(); }
      } });
  }
</script></body></html>
""".trimIndent()
