package com.processorfreedom.pffireworks.account

import android.content.Context
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.put
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import java.util.concurrent.TimeUnit

/** What the server said to a 6-digit activation code. */
sealed interface ActivateResult {
    data class Activated(val token: String, val store: String) : ActivateResult
    /** Wrong or expired code, too many tries, or no internet: [message] is shown to the merchant as is. */
    data class Refused(val message: String) : ActivateResult
}

/** What the server said about this TV's saved device token. */
sealed interface CheckResult {
    data class Active(val store: String) : CheckResult
    /** The TV was removed or the subscription ended: back to the activation screen. */
    data object Revoked : CheckResult
    /** No clear answer (Wi-Fi blip, server trouble): keep working, never lock a store out for this. */
    data object Unreachable : CheckResult
}

/** The two account calls. Blocking; call off the main thread. Kept small so tests can fake it. */
interface ActivationApi {
    fun activate(code: String, label: String): ActivateResult
    fun check(token: String): CheckResult
}

/** Where the device token and store name live between restarts. */
interface DeviceStore {
    var token: String?
    var store: String
    fun clear()
}

/**
 * This TV's PF Fireworks account: activated once with the code from the merchant's email,
 * then re-checked now and then. Only a clear "not active" from the server locks the TV.
 */
class DeviceAccount(private val api: ActivationApi, private val saved: DeviceStore) {
    val isActivated: Boolean get() = !saved.token.isNullOrBlank()
    val storeName: String get() = saved.store

    /** Sends the code; on success the token and store name are saved and the TV is activated. */
    fun activate(code: String, label: String): ActivateResult {
        val digits = code.filter(Char::isDigit)
        if (digits.length != CODE_LENGTH) return ActivateResult.Refused("Enter all $CODE_LENGTH digits of the code.")
        val result = api.activate(digits, label)
        if (result is ActivateResult.Activated) {
            saved.token = result.token
            saved.store = result.store
        }
        return result
    }

    /** Asks the server whether this TV may still play. Clears the token only when the server says no. */
    fun recheck(): CheckResult {
        val token = saved.token?.takeIf { it.isNotBlank() } ?: return CheckResult.Revoked
        val result = api.check(token)
        when (result) {
            is CheckResult.Active -> if (result.store.isNotBlank()) saved.store = result.store
            CheckResult.Revoked -> saved.clear()
            CheckResult.Unreachable -> Unit
        }
        return result
    }

    companion object {
        const val CODE_LENGTH = 6
    }
}

/** Turns the server's replies into results. Pure, so every case is unit-tested. */
object AccountReplies {
    const val NO_INTERNET = "Couldn't reach PF Fireworks. Check the TV's internet connection and try again."
    private val TOKEN = Regex("^[0-9a-fA-F]{64}$")
    private val json = Json { ignoreUnknownKeys = true; isLenient = true }

    /** pf-activate: 200 {token, store}, or 400 / 429 {error}. */
    fun activate(status: Int, body: String?): ActivateResult {
        val reply = parse(body)
        if (status == 200) {
            val token = reply?.text("token")?.trim().orEmpty()
            if (TOKEN.matches(token)) {
                return ActivateResult.Activated(token.lowercase(), reply?.text("store")?.trim().orEmpty().ifEmpty { DEFAULT_STORE })
            }
            return ActivateResult.Refused("Something went wrong. Please try again.")
        }
        reply?.text("error")?.trim()?.takeIf { it.isNotEmpty() }?.let { return ActivateResult.Refused(it.take(200)) }
        return ActivateResult.Refused(
            when (status) {
                429 -> "Too many tries. Wait a while, then try again."
                in 400..499 -> "That code didn't work. Check the email and try again."
                else -> "PF Fireworks is busy right now. Please try again in a minute."
            }
        )
    }

    /**
     * pf-device: 200 {active: true, store} or 401 {active: false}. A 401 without that body (a gateway or
     * configuration error, not a verdict on this TV) counts as no answer, so it can't lock every store out.
     */
    fun check(status: Int, body: String?): CheckResult {
        val reply = parse(body)
        val active = (reply?.get("active") as? JsonPrimitive)?.booleanOrNull
        return when {
            status == 200 && active == true -> CheckResult.Active(reply?.text("store")?.trim().orEmpty())
            (status == 200 || status == 401) && active == false -> CheckResult.Revoked
            else -> CheckResult.Unreachable
        }
    }

    private fun parse(body: String?): JsonObject? =
        body?.let { runCatching { json.parseToJsonElement(it).jsonObject }.getOrNull() }

    private fun JsonObject.text(key: String) = (this[key] as? JsonPrimitive)?.contentOrNull

    const val DEFAULT_STORE = "PF Fireworks"
}

/** The real server: two Supabase Edge Functions on the same project as the pairing relay. */
class HttpActivationApi(
    baseUrl: String,
    private val client: OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(10, TimeUnit.SECONDS).callTimeout(20, TimeUnit.SECONDS).build(),
) : ActivationApi {
    private val functions = baseUrl.trimEnd('/') + "/functions/v1"

    override fun activate(code: String, label: String): ActivateResult = try {
        post("pf-activate", buildJsonObject { put("code", code); put("platform", "android"); put("label", label.take(80)) }, AccountReplies::activate)
    } catch (_: Exception) {
        ActivateResult.Refused(AccountReplies.NO_INTERNET)
    }

    override fun check(token: String): CheckResult = try {
        post("pf-device", buildJsonObject { put("token", token) }, AccountReplies::check)
    } catch (_: Exception) {
        CheckResult.Unreachable
    }

    private fun <T> post(function: String, body: JsonObject, read: (Int, String?) -> T): T {
        val request = Request.Builder().url("$functions/$function")
            .post(body.toString().toRequestBody("application/json".toMediaType())).build()
        return client.newCall(request).execute().use { read(it.code, it.body?.string()) }
    }
}

/** Saved in the app's private preferences (backups are off, so it never leaves the box). */
class PrefsDeviceStore(context: Context) : DeviceStore {
    private val prefs = context.getSharedPreferences("device", Context.MODE_PRIVATE)
    override var token: String?
        get() = prefs.getString(KEY_TOKEN, null)
        set(value) { prefs.edit().putString(KEY_TOKEN, value).apply() }
    override var store: String
        get() = prefs.getString(KEY_STORE, null)?.takeIf { it.isNotBlank() } ?: AccountReplies.DEFAULT_STORE
        set(value) { prefs.edit().putString(KEY_STORE, value).apply() }
    override fun clear() { prefs.edit().remove(KEY_TOKEN).remove(KEY_STORE).apply() }

    private companion object {
        const val KEY_TOKEN = "token"
        const val KEY_STORE = "store"
    }
}
