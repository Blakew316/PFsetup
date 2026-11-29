package com.processorfreedom.pffireworks

import androidx.test.core.app.ApplicationProvider
import com.processorfreedom.pffireworks.pairing.PairingProtocol
import com.processorfreedom.pffireworks.pairing.PhoneLink
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

class PairingProtocolTest {
    @Test
    fun roomsAreRandom128BitHex() {
        val a = PairingProtocol.newRoom(); val b = PairingProtocol.newRoom()
        assertTrue(Regex("[0-9a-f]{32}").matches(a))
        assertNotEquals(a, b)
    }

    @Test
    fun pairingUrlKeepsTheRoomInTheFragment() {
        assertEquals("https://blakew316.github.io/PFsetup/#pair=abc", PairingProtocol.pairingUrl("https://blakew316.github.io/PFsetup/", "abc"))
    }

    @Test
    fun framesMatchWhatThePhoneAppSends() {
        val join = Json.parseToJsonElement(PairingProtocol.join("r1", 1)).jsonObject
        assertEquals("realtime:pf-pair-r1", join["topic"]!!.jsonPrimitive.content)
        assertEquals("phx_join", join["event"]!!.jsonPrimitive.content)

        val sent = PairingProtocol.broadcast("r1", 2, "scan", buildJsonObject { put("code", "BP2453"); put("id", "x") })
        val incoming = PairingProtocol.parse(sent)!!
        assertEquals("scan", incoming.event)
        assertEquals("BP2453", incoming.payload["code"]!!.jsonPrimitive.content)
        assertNull(PairingProtocol.parse("""{"event":"phx_reply","payload":{}}"""))
        assertNull(PairingProtocol.parse("not json"))
    }
}

/**
 * Talks to the real relay. Opt-in, because it needs the internet:
 *   ./gradlew :app:testDebugUnitTest -Dpf.liveRelay=true --tests '*LivePhoneLinkTest*'
 */
@RunWith(RobolectricTestRunner::class)
class LivePhoneLinkTest {
    @Test
    fun phoneScanReachesTheTv() {
        assumeTrue(System.getProperty("pf.liveRelay") == "true" || System.getenv("PF_LIVE_RELAY") == "true")
        val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
        val scanned = CountDownLatch(1)
        var got = ""
        val link = PhoneLink(ApplicationProvider.getApplicationContext(), BuildConfig.RELAY_URL, BuildConfig.RELAY_KEY, scope,
            onScan = { _, code -> got = code; scanned.countDown() },
            hello = { buildJsonObject { put("store", "Test") } })
        link.forgetPhones()
        link.start()
        Thread.sleep(3_000) // let the TV join

        val room = link.room
        val phone = OkHttpClient().newWebSocket(
            Request.Builder().url(BuildConfig.RELAY_URL.replace("https://", "wss://") + "/realtime/v1/websocket?apikey=${BuildConfig.RELAY_KEY}&vsn=1.0.0").build(),
            object : WebSocketListener() {
                override fun onOpen(webSocket: WebSocket, response: Response) {
                    webSocket.send(PairingProtocol.join(room, 1))
                    Thread.sleep(1_000)
                    webSocket.send(PairingProtocol.broadcast(room, 2, "scan", buildJsonObject { put("id", "t1"); put("code", "BP2453") }))
                }
            })
        assertTrue("TV never received the phone's scan", scanned.await(20, TimeUnit.SECONDS))
        assertEquals("BP2453", got)
        assertTrue(link.paired.value)
        phone.close(1000, null); link.stop(); scope.cancel()
    }
}

@RunWith(RobolectricTestRunner::class)
class LinkStoreTest {
    @Test
    fun linkedBarcodesMatchInAnyFormAndPointAtAVideo() {
        val store = com.processorfreedom.pffireworks.library.LinkStore(ApplicationProvider.getApplicationContext())
        store.link("071234567890", "videos/BP2453__Light Brigade.mp4")
        assertEquals("videos/BP2453__Light Brigade.mp4", store.videoFor("0071234567890")) // EAN-13 scan of the same box
        assertNull(store.videoFor("999"))
        assertEquals(1, store.count)
    }
}
