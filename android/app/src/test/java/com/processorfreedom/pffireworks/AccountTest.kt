package com.processorfreedom.pffireworks

import com.processorfreedom.pffireworks.account.AccountReplies
import com.processorfreedom.pffireworks.account.ActivateResult
import com.processorfreedom.pffireworks.account.ActivationApi
import com.processorfreedom.pffireworks.account.CheckResult
import com.processorfreedom.pffireworks.account.DeviceAccount
import com.processorfreedom.pffireworks.account.DeviceStore
import com.processorfreedom.pffireworks.account.HttpActivationApi
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Protocol
import okhttp3.Request
import okhttp3.Response
import okhttp3.ResponseBody.Companion.toResponseBody
import okio.Buffer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test
import java.io.IOException

private val TOKEN = "ab".repeat(32)

/** The saved token and store name, in memory. */
private class Memory(override var token: String? = null, override var store: String = "PF Fireworks") : DeviceStore {
    override fun clear() { token = null; store = "PF Fireworks" }
}

/** How the TV reads pf-activate and pf_device_ping replies. */
class AccountRepliesTest {
    @Test fun activatedReplyGivesTokenAndStore() {
        assertEquals(ActivateResult.Activated(TOKEN, "Boom Town"),
            AccountReplies.activate(200, """{"token":"${TOKEN.uppercase()}","store":" Boom Town "}"""))
        assertEquals("PF Fireworks", (AccountReplies.activate(200, """{"token":"$TOKEN"}""") as ActivateResult.Activated).store)
    }

    @Test fun refusalsShowTheServersMessage() {
        assertEquals(ActivateResult.Refused("That code isn't valid."), AccountReplies.activate(400, """{"error":"That code isn't valid."}"""))
        assertEquals(ActivateResult.Refused("Slow down"), AccountReplies.activate(429, """{"error":"Slow down"}"""))
    }

    @Test fun oddRepliesStillGiveAMessage() {
        assertTrue(AccountReplies.activate(429, null) is ActivateResult.Refused)
        assertTrue(AccountReplies.activate(502, "<html>bad gateway</html>") is ActivateResult.Refused)
        assertTrue(AccountReplies.activate(200, """{"token":"short","store":"X"}""") is ActivateResult.Refused) // never save a bad token
    }

    @Test fun deviceCheck() {
        assertEquals(CheckResult.Active("Boom Town"), AccountReplies.check(200, """{"active":true,"store":" Boom Town "}"""))
        assertEquals(CheckResult.Active(""), AccountReplies.check(200, """{"active":true}"""))
        assertEquals(CheckResult.Revoked, AccountReplies.check(200, """{"active":false}"""))
    }

    @Test fun anythingUnclearKeepsTheTvWorking() {
        assertEquals(CheckResult.Unreachable, AccountReplies.check(401, """{"active":false}""")) // only a 200 is a verdict
        assertEquals(CheckResult.Unreachable, AccountReplies.check(401, """{"message":"Invalid API key"}""")) // gateway
        assertEquals(CheckResult.Unreachable, AccountReplies.check(500, """{"active":false}"""))
        assertEquals(CheckResult.Unreachable, AccountReplies.check(503, null))
        assertEquals(CheckResult.Unreachable, AccountReplies.check(200, "not json"))
        assertEquals(CheckResult.Unreachable, AccountReplies.check(200, ""))
        assertEquals(CheckResult.Unreachable, AccountReplies.check(200, "null"))
        assertEquals(CheckResult.Unreachable, AccountReplies.check(200, "{}"))
        assertEquals(CheckResult.Unreachable, AccountReplies.check(200, """[{"active":false}]"""))
        assertEquals(CheckResult.Unreachable, AccountReplies.check(200, """{"active":null}"""))
        assertEquals(CheckResult.Unreachable, AccountReplies.check(200, """{"active":"false"}""")) // text, not true / false
    }
}

/** Saving, re-checking and clearing the device token. */
class DeviceAccountTest {
    private class FakeApi(var activateReply: ActivateResult = ActivateResult.Refused("no"), var checkReply: CheckResult = CheckResult.Unreachable) : ActivationApi {
        val codes = mutableListOf<String>()
        override fun activate(code: String, label: String): ActivateResult { codes += code; return activateReply }
        override fun check(token: String) = checkReply
    }

    @Test fun successSavesTokenAndStoreName() {
        val saved = Memory(); val api = FakeApi(ActivateResult.Activated(TOKEN, "Boom Town"))
        val account = DeviceAccount(api, saved)
        assertFalse(account.isActivated)
        assertTrue(account.activate("123456", "TV") is ActivateResult.Activated)
        assertTrue(account.isActivated)
        assertEquals(TOKEN, saved.token)
        assertEquals("Boom Town", account.storeName)
        assertEquals(listOf("123456"), api.codes)
    }

    @Test fun refusedCodeSavesNothing() {
        val saved = Memory()
        val result = DeviceAccount(FakeApi(ActivateResult.Refused("That code isn't valid.")), saved).activate("000000", "TV")
        assertEquals(ActivateResult.Refused("That code isn't valid."), result)
        assertNull(saved.token)
    }

    @Test fun incompleteCodeNeverReachesTheServer() {
        val api = FakeApi()
        assertTrue(DeviceAccount(api, Memory()).activate("12 4", "TV") is ActivateResult.Refused)
        assertTrue(api.codes.isEmpty())
    }

    @Test fun switchedOffClearsTheToken() {
        val saved = Memory(TOKEN, "Boom Town")
        val account = DeviceAccount(FakeApi(checkReply = AccountReplies.check(200, """{"active":false}""")), saved)
        assertEquals(CheckResult.Revoked, account.recheck())
        assertNull(saved.token)
        assertFalse(account.isActivated)
    }

    @Test fun noInternetKeepsTheToken() {
        val saved = Memory(TOKEN, "Boom Town")
        val account = DeviceAccount(FakeApi(checkReply = CheckResult.Unreachable), saved)
        assertEquals(CheckResult.Unreachable, account.recheck())
        assertEquals(TOKEN, saved.token)
        assertEquals("Boom Town", account.storeName)
    }

    @Test fun activeReplyUpdatesTheStoreName() {
        val saved = Memory(TOKEN, "Old Name")
        val api = FakeApi(checkReply = CheckResult.Active("New Name"))
        val account = DeviceAccount(api, saved)
        account.recheck()
        assertEquals("New Name", account.storeName)
        api.checkReply = CheckResult.Active("") // a blank name never wipes the saved one
        account.recheck()
        assertEquals("New Name", account.storeName)
    }
}

/** The 5-minute check-in over HTTP, against a fake server: what the TV sends, and what each reply does. */
class CheckInTest {
    /** Answers every call with [reply], or fails like a dropped connection when it is null. Keeps the requests. */
    private class FakeServer(var reply: Pair<Int, String>? = null) : Interceptor {
        val requests = mutableListOf<Request>()
        override fun intercept(chain: Interceptor.Chain): Response {
            requests += chain.request()
            val (status, body) = reply ?: throw IOException("no internet")
            return Response.Builder().request(chain.request()).protocol(Protocol.HTTP_1_1).code(status).message("")
                .body(body.toResponseBody("application/json".toMediaType())).build()
        }
    }

    private val server = FakeServer()
    private val api = HttpActivationApi("https://pf.example/", "pub-key", OkHttpClient.Builder().addInterceptor(server).build())

    @Test fun sendsTheTokenToTheDatabaseFunction() {
        server.reply = 200 to """{"active":true,"store":"Boom Town"}"""
        DeviceAccount(api, Memory(TOKEN, "Boom Town")).recheck()
        val request = server.requests.single()
        assertEquals("POST", request.method)
        assertEquals("https://pf.example/rest/v1/rpc/pf_device_ping", request.url.toString())
        assertEquals("pub-key", request.header("apikey"))
        assertNull(request.header("Authorization"))
        assertEquals("application/json", request.body!!.contentType()!!.let { "${it.type}/${it.subtype}" })
        assertEquals("""{"p_token":"$TOKEN"}""", Buffer().also { request.body!!.writeTo(it) }.readUtf8())
    }

    @Test fun activeKeepsTheTokenAndUpdatesTheStore() {
        server.reply = 200 to """{"active":true,"store":"New Name"}"""
        val saved = Memory(TOKEN, "Old Name")
        val account = DeviceAccount(api, saved)
        assertEquals(CheckResult.Active("New Name"), account.recheck())
        assertTrue(account.isActivated)
        assertEquals(TOKEN, saved.token)
        assertEquals("New Name", saved.store)
    }

    @Test fun switchedOffClearsTheTokenAndStore() {
        server.reply = 200 to """{"active":false}"""
        val saved = Memory(TOKEN, "Boom Town")
        val account = DeviceAccount(api, saved)
        assertEquals(CheckResult.Revoked, account.recheck())
        assertFalse(account.isActivated)
        assertNull(saved.token)
        assertEquals("PF Fireworks", saved.store)
    }

    @Test fun noAnswerKeepsTheToken() {
        val saved = Memory(TOKEN, "Boom Town")
        val account = DeviceAccount(api, saved)
        val replies = listOf(null, 500 to """{"active":false}""", 503 to "", 401 to """{"message":"Invalid API key"}""",
            200 to "<html>bad gateway</html>", 200 to "")
        for (reply in replies) {
            server.reply = reply
            assertEquals("reply $reply", CheckResult.Unreachable, account.recheck())
            assertTrue(account.isActivated)
            assertEquals(TOKEN, saved.token)
            assertEquals("Boom Town", saved.store)
        }
        assertEquals(replies.size, server.requests.size)
    }

    @Test fun activationStillUsesTheEdgeFunction() {
        server.reply = 200 to """{"token":"$TOKEN","store":"Boom Town"}"""
        assertEquals(ActivateResult.Activated(TOKEN, "Boom Town"), api.activate("123456", "TV"))
        assertEquals("https://pf.example/functions/v1/pf-activate", server.requests.single().url.toString())
        server.reply = null
        assertEquals(ActivateResult.Refused(AccountReplies.NO_INTERNET), api.activate("123456", "TV"))
    }
}

/**
 * Talks to the real server with an obviously wrong code (it rate-limits after 10 wrong tries an hour) and an
 * unknown device token. Opt-in:
 *   ./gradlew :app:testDebugUnitTest -Dpf.liveRelay=true --tests '*LiveActivationTest*'
 */
class LiveActivationTest {
    @Test fun wrongCodeIsRefusedWithAMessage() {
        assumeTrue(System.getProperty("pf.liveRelay") == "true" || System.getenv("PF_LIVE_RELAY") == "true")
        val api = HttpActivationApi(BuildConfig.RELAY_URL, BuildConfig.RELAY_KEY)
        val result = api.activate("000000", "unit-test")
        assertTrue(result is ActivateResult.Refused)
        assertTrue((result as ActivateResult.Refused).message != AccountReplies.NO_INTERNET)
        assertEquals(CheckResult.Revoked, api.check("0".repeat(64)))
    }
}
