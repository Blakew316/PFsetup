package com.processorfreedom.pffireworks

import com.processorfreedom.pffireworks.account.AccountReplies
import com.processorfreedom.pffireworks.account.ActivateResult
import com.processorfreedom.pffireworks.account.ActivationApi
import com.processorfreedom.pffireworks.account.CheckResult
import com.processorfreedom.pffireworks.account.DeviceAccount
import com.processorfreedom.pffireworks.account.DeviceStore
import com.processorfreedom.pffireworks.account.HttpActivationApi
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test

private val TOKEN = "ab".repeat(32)

/** How the TV reads pf-activate and pf-device replies. */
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
        assertEquals(CheckResult.Active("Boom Town"), AccountReplies.check(200, """{"active":true,"store":"Boom Town"}"""))
        assertEquals(CheckResult.Revoked, AccountReplies.check(401, """{"active":false}"""))
        assertEquals(CheckResult.Revoked, AccountReplies.check(200, """{"active":false}"""))
    }

    @Test fun anythingUnclearKeepsTheTvWorking() {
        assertEquals(CheckResult.Unreachable, AccountReplies.check(401, """{"msg":"Invalid JWT"}""")) // gateway, not a verdict
        assertEquals(CheckResult.Unreachable, AccountReplies.check(500, """{"active":false}"""))
        assertEquals(CheckResult.Unreachable, AccountReplies.check(503, null))
        assertEquals(CheckResult.Unreachable, AccountReplies.check(200, "not json"))
    }
}

/** Saving, re-checking and clearing the device token. */
class DeviceAccountTest {
    private class Memory(override var token: String? = null, override var store: String = "PF Fireworks") : DeviceStore {
        override fun clear() { token = null; store = "PF Fireworks" }
    }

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
        val account = DeviceAccount(FakeApi(checkReply = AccountReplies.check(401, """{"active":false}""")), saved)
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

/**
 * Talks to the real server with an obviously wrong code (it rate-limits after 10 wrong tries an hour). Opt-in:
 *   ./gradlew :app:testDebugUnitTest -Dpf.liveRelay=true --tests '*LiveActivationTest*'
 */
class LiveActivationTest {
    @Test fun wrongCodeIsRefusedWithAMessage() {
        assumeTrue(System.getProperty("pf.liveRelay") == "true" || System.getenv("PF_LIVE_RELAY") == "true")
        val api = HttpActivationApi(BuildConfig.RELAY_URL)
        val result = api.activate("000000", "unit-test")
        assertTrue(result is ActivateResult.Refused)
        assertTrue((result as ActivateResult.Refused).message != AccountReplies.NO_INTERNET)
        assertEquals(CheckResult.Revoked, api.check("0".repeat(64)))
    }
}
