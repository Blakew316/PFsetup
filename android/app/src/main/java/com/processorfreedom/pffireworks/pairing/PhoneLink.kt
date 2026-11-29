package com.processorfreedom.pffireworks.pairing

import android.content.Context
import com.processorfreedom.pffireworks.pairing.PairingProtocol.string
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonObject
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger

/**
 * Keeps the TV connected to its pairing channel so the merchant's phone can send scans.
 *
 * Reconnects with backoff forever (store Wi-Fi drops); scanning with a USB scanner
 * never depends on this connection.
 */
class PhoneLink(
    context: Context,
    private val relayUrl: String,
    private val relayKey: String,
    private val scope: CoroutineScope,
    private val onScan: (id: String, code: String) -> Unit,
    /** A scan that carries the shared catalogue's demo: play it at once if the drive doesn't have the product. */
    private val onScanWithFallback: ((id: String, code: String, fallback: StreamInfo) -> Unit)? = null,
    private val onLink: (id: String, code: String, video: String) -> Unit = { _, _, _ -> },
    private val onListRequest: () -> Unit = {},
    /** The phone read a box's name (no barcode) and picked the product: play this video. */
    private val onPlay: (id: String, video: String) -> Unit = { _, _ -> },
    /** A demo from the shared catalogue (the drive doesn't have this product). */
    private val onStream: (id: String, video: String, kind: String, name: String, brand: String, category: String) -> Unit = { _, _, _, _, _, _ -> },
    private val hello: () -> JsonObject,
) {
    enum class Status { Off, Connecting, Online }

    private val prefs = context.getSharedPreferences("pairing", Context.MODE_PRIVATE)
    private val client = OkHttpClient.Builder().pingInterval(20, TimeUnit.SECONDS).build()
    private val ref = AtomicInteger(1)
    private var socket: WebSocket? = null
    private var loop: Job? = null
    @Volatile private var wasOnline = false

    private val _status = MutableStateFlow(Status.Off)
    val status: StateFlow<Status> = _status.asStateFlow()
    private val _paired = MutableStateFlow(prefs.getBoolean(KEY_PAIRED, false))
    /** True once any phone has talked to this TV; hides the pairing card from customers. */
    val paired: StateFlow<Boolean> = _paired.asStateFlow()

    val room: String
        get() = prefs.getString(KEY_ROOM, null) ?: PairingProtocol.newRoom().also { prefs.edit().putString(KEY_ROOM, it).apply() }

    val enabled get() = relayUrl.isNotBlank() && relayKey.isNotBlank()

    fun start() {
        if (!enabled || loop?.isActive == true) return
        loop = scope.launch {
            var backoff = 1_000L
            while (true) {
                val closed = kotlinx.coroutines.CompletableDeferred<Unit>()
                wasOnline = false
                connect(closed)
                val heartbeat = launch {
                    while (true) { delay(25_000); socket?.send(PairingProtocol.heartbeat(ref.getAndIncrement())) }
                }
                closed.await()
                heartbeat.cancel()
                _status.value = Status.Connecting
                if (wasOnline) backoff = 1_000
                delay(backoff)
                backoff = (backoff * 2).coerceAtMost(30_000)
            }
        }
    }

    fun stop() {
        loop?.cancel(); loop = null
        socket?.close(1000, "bye"); socket = null
        _status.value = Status.Off
    }

    /** Disconnects every paired phone by moving to a new room. */
    fun forgetPhones() {
        prefs.edit().putString(KEY_ROOM, PairingProtocol.newRoom()).putBoolean(KEY_PAIRED, false).apply()
        _paired.value = false
        socket?.close(1000, "re-pair")
    }

    fun send(event: String, payload: JsonObject) {
        socket?.send(PairingProtocol.broadcast(room, ref.getAndIncrement(), event, payload))
    }

    private fun connect(closed: kotlinx.coroutines.CompletableDeferred<Unit>) {
        _status.value = Status.Connecting
        val base = relayUrl.trimEnd('/').replaceFirst("https://", "wss://").replaceFirst("http://", "ws://")
        val request = Request.Builder().url("$base/realtime/v1/websocket?apikey=$relayKey&vsn=1.0.0").build()
        val currentRoom = room
        socket = client.newWebSocket(request, object : WebSocketListener() {
            override fun onOpen(webSocket: WebSocket, response: Response) {
                webSocket.send(PairingProtocol.join(currentRoom, ref.getAndIncrement()))
                _status.value = Status.Online
                wasOnline = true
                webSocket.send(PairingProtocol.broadcast(currentRoom, ref.getAndIncrement(), "hello", hello()))
            }

            override fun onMessage(webSocket: WebSocket, text: String) {
                val message = PairingProtocol.parse(text) ?: return
                markPaired()
                when (message.event) {
                    "ping" -> send("hello", hello())
                    "list" -> onListRequest()
                    "link" -> {
                        val code = message.payload.string("code")?.trim().orEmpty()
                        val video = message.payload.string("video").orEmpty()
                        if (code.isNotEmpty() && code.length <= 64 && video.isNotEmpty()) onLink(message.payload.string("id").orEmpty(), code, video)
                    }
                    "play" -> {
                        val video = message.payload.string("video").orEmpty()
                        if (video.isNotEmpty() && video.length <= 512) onPlay(message.payload.string("id").orEmpty(), video)
                    }
                    "stream" -> {
                        val p = message.payload
                        val video = p.string("video").orEmpty()
                        if (video.isNotEmpty() && video.length <= 512) onStream(p.string("id").orEmpty(), video, p.string("kind").orEmpty(),
                            p.string("name").orEmpty().take(120), p.string("brand").orEmpty().take(60), p.string("category").orEmpty().take(60))
                    }
                    "scan" -> {
                        val code = message.payload.string("code")?.trim().orEmpty()
                        val id = message.payload.string("id").orEmpty()
                        val fallback = (message.payload["fallback"] as? kotlinx.serialization.json.JsonObject)?.let { f ->
                            val video = f.string("video").orEmpty()
                            if (video.isEmpty() || video.length > 512) null
                            else StreamInfo(video, f.string("kind").orEmpty(), f.string("name").orEmpty().take(120),
                                f.string("brand").orEmpty().take(60), f.string("category").orEmpty().take(60))
                        }
                        if (code.isNotEmpty() && code.length <= 64) {
                            if (fallback != null && onScanWithFallback != null) onScanWithFallback.invoke(id, code, fallback) else onScan(id, code)
                        }
                    }
                }
            }

            override fun onClosed(webSocket: WebSocket, code: Int, reason: String) { closed.complete(Unit) }
            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) { closed.complete(Unit) }
        })
    }

    private fun markPaired() {
        if (!_paired.value) { _paired.value = true; prefs.edit().putBoolean(KEY_PAIRED, true).apply() }
    }

    private companion object {
        const val KEY_ROOM = "room"
        const val KEY_PAIRED = "paired"
    }
}

/** A demo from the shared catalogue, as the phone sends it. */
data class StreamInfo(val video: String, val kind: String, val name: String, val brand: String, val category: String)
