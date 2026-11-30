package com.processorfreedom.pffireworks.ui

import android.annotation.SuppressLint
import android.os.Handler
import android.os.Looper
import android.webkit.JavascriptInterface
import android.webkit.WebChromeClient
import android.webkit.WebView
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.Modifier
import androidx.compose.ui.viewinterop.AndroidView
import kotlinx.coroutines.delay

/**
 * A YouTube demo in YouTube's own embedded player (the IFrame Player API), full screen, no controls.
 * Used for products from the shared catalogue that have a YouTube demo but no file on the drive.
 * Reports the end of the video, or any player error, the same way the drive player does.
 */
@Composable
fun YouTubeSurface(videoId: String, playId: Long, muted: Boolean, onEnded: () -> Unit, onFailed: () -> Unit) =
    WebPlayer(youTubePage(videoId, muted), playId, onEnded, onFailed)

/**
 * A Vimeo or Wistia demo in the maker's own player, inside an iframe. [embed] is a player address the
 * app built itself from a checked video id (see streamProduct), so it is safe inside the page.
 */
@Composable
fun EmbedSurface(embed: String, playId: Long, muted: Boolean, onEnded: () -> Unit, onFailed: () -> Unit) {
    WebPlayer(embedPage(embed, muted), playId, onEnded, onFailed)
    // Some players never report the end; don't leave a finished demo on screen forever.
    val ended by rememberUpdatedState(onEnded)
    LaunchedEffect(playId) { delay(15 * 60_000L); ended() }
}

@SuppressLint("SetJavaScriptEnabled")
@Composable
private fun WebPlayer(page: String, playId: Long, onEnded: () -> Unit, onFailed: () -> Unit) {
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
                web.loadDataWithBaseURL("https://blakew316.github.io/PFsetup/", page, "text/html", "utf-8", null)
            }
        },
        onRelease = { it.destroy() },
        modifier = Modifier.fillMaxSize(),
    )
}

private const val PAGE_HEAD = """<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
<style>html,body{margin:0;height:100%;background:#000;overflow:hidden}#p,iframe{width:100vw;height:100vh;border:0;display:block}</style></head>"""

/** videoId is checked to be 11 YouTube id characters before it gets here, so it is safe inside the page. */
private fun youTubePage(videoId: String, muted: Boolean) = """
$PAGE_HEAD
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

/** Vimeo reports the end through postMessage; Wistia through its player script (E-v1.js). */
private fun embedPage(embed: String, muted: Boolean): String {
    val vimeo = embed.startsWith("https://player.vimeo.com/")
    val src = embed + when {
        !muted -> ""
        vimeo -> "&muted=1"
        else -> "&muted=true"
    }
    val wistiaId = if (vimeo) "" else embed.substringAfter("/embed/iframe/").substringBefore('?')
    val listen = if (vimeo) """
  var f = document.getElementById('f');
  function tell(m, v) { f.contentWindow.postMessage(JSON.stringify({ method: m, value: v }), 'https://player.vimeo.com'); }
  window.addEventListener('message', function (e) {
    if (e.origin !== 'https://player.vimeo.com') return;
    var d = e.data; if (typeof d === 'string') { try { d = JSON.parse(d); } catch (x) { return; } }
    if (!d) return;
    if (d.event === 'ready') { tell('addEventListener', 'ended'); tell('addEventListener', 'finish'); tell('addEventListener', 'error'); }
    else if (d.event === 'ended' || d.event === 'finish') PF.ended();
    else if (d.event === 'error') PF.failed();
  });""" else """
  window._wq = window._wq || [];
  _wq.push({ id: '$wistiaId', onReady: function (v) { v.bind('end', function () { PF.ended(); }); } });
  var s = document.createElement('script'); s.src = 'https://fast.wistia.net/assets/external/E-v1.js'; s.async = true;
  document.head.appendChild(s);"""
    return """
$PAGE_HEAD
<body><iframe id="f" src="$src" allow="autoplay; fullscreen" allowfullscreen${if (vimeo) "" else " class=\"wistia_embed\" name=\"wistia_embed\""}></iframe>
<script>$listen
</script></body></html>
""".trimIndent()
}
